"""Hourly Solana bars: EMA momentum rotation, capital-preservation first."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

hist = {}  # symbol -> hourly closes

def ema(vals, span):
    k = 2.0 / (span + 1)
    e = vals[0]
    for v in vals[1:]:
        e = v * k + e * (1 - k)
    return e

def on_batch(state, batch):
    for bar in batch["bars"]:
        try:
            hist.setdefault(bar["symbol"], []).append(float(bar["c"]))
        except Exception:
            pass
    if getattr(state, "warming_up", False):
        return []
    orders = []
    scored = []
    for sym, vals in hist.items():
        if len(vals) >= 30 and vals[-1] > 0:
            fast, slow = ema(vals[-30:], 6), ema(vals[-30:], 24)
            scored.append(((fast / slow - 1.0), sym))
    scored.sort(reverse=True)
    keep = {s for m, s in scored[:3] if m > 0.001}
    for sym, held in list(state.positions.items()):
        if sym not in keep and held.qty > 0:
            orders.append({"side": "sell", "symbol": sym, "qty": held.qty,
                           "max_slippage_bps": 300})
    budget = state.cash // 4
    for m, sym in scored[:3]:
        if m <= 0.001 or sym in state.positions or budget <= 0:
            continue
        amt = min(budget, state.max_buy(sym)) if hasattr(state, "max_buy") else budget
        if amt > 0:
            orders.append({"side": "buy", "symbol": sym,
                           "notional_quote_units": amt, "max_slippage_bps": 300})
            budget -= amt
    return orders[:10]

makefun_bars.run(on_batch)
