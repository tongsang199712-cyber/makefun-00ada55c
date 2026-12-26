"""Solana 1H paper bot B: concentrated momentum (bars-replay/v1).

Faster than a trend follower: symbols are ranked by 3h/8h momentum
confirmed by a short EMA stack (6h over 24h) and proximity to the
12h high, then only the top 2 names are held at larger weight.
Risk is tighter: 5% stop, 16% take-profit, quicker trend-break
exit, and a shorter re-entry cooldown so the 72-bar final window
still sees enough trades. Deterministic, paper money only,
standard library plus the vendored makefun_bars shim.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

FAST, SLOW = 6, 24
MOM_FAST, MOM_SLOW, HIGH_BARS = 3, 8, 12
MAX_HOLDINGS = 2
TARGET_WEIGHT_BPS = 3800
BUY_SCORE, SELL_SCORE = 0.017, -0.006
STOP_LOSS, TAKE_PROFIT = -0.05, 0.16  # tight stop: top-2 concentration needs it
MAX_IMPACT_BPS, SLIPPAGE_BPS = 75, 160

history = {}
last_trade_seq = {}


def ema(values, span):
    if not values:
        return None
    alpha = 2.0 / (span + 1.0)
    out = float(values[0])
    for value in values[1:]:
        out += alpha * (float(value) - out)
    return out


def score_symbol(closes):
    if len(closes) < SLOW:
        return None
    price = float(closes[-1])
    if price <= 0:
        return None
    stack = ema(closes[-FAST * 3:], FAST) / ema(closes[-SLOW * 2:], SLOW) - 1.0
    mom_fast = price / float(closes[-1 - MOM_FAST]) - 1.0
    mom_slow = price / float(closes[-1 - MOM_SLOW]) - 1.0
    recent_high = float(max(closes[-HIGH_BARS:]))
    # Near the high = breakout strength; far below it = falling knife.
    proximity = price / recent_high - 1.0 if recent_high > 0 else 0.0
    if proximity < -0.14:
        return -0.05 + mom_fast  # hard veto on deep drawdowns
    return 1.6 * stack + 1.15 * mom_fast + 0.7 * mom_slow + 0.45 * proximity


def on_batch(state, batch):
    fresh = set()
    for bar in batch["bars"]:
        symbol = bar["symbol"]
        fresh.add(symbol)
        closes = history.setdefault(symbol, [])
        closes.append(int(bar["c"]))
        if len(closes) > 240:
            del closes[:-240]
    if state.warming_up:
        return []
    scores = {}
    for symbol in fresh:
        value = score_symbol(history.get(symbol, []))
        if value is not None:
            scores[symbol] = value
    orders = []
    max_orders = int(state.hello["caps"]["max_orders_per_bar"])
    min_notional = int(state.hello["fees"]["min_notional_quote_units"])
    held = dict(state.positions)
    for symbol, holding in list(held.items()):
        if len(orders) >= max_orders:
            break
        value = state.value(symbol, holding.qty)
        pnl = (value / holding.cost - 1.0) if holding.cost > 0 else 0.0
        score = scores.get(symbol)
        cooled = state.seq - last_trade_seq.get(symbol, -99) >= 1  # 1-bar exit cooldown
        if pnl <= STOP_LOSS or pnl >= TAKE_PROFIT or (cooled and score is not None and score < SELL_SCORE):
            orders.append({"side": "sell", "symbol": symbol, "qty": holding.qty,
                           "max_slippage_bps": SLIPPAGE_BPS})
            last_trade_seq[symbol] = state.seq
            del held[symbol]
    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    cash_left = state.cash
    for symbol, score in ranked:
        if len(orders) >= max_orders or len(held) >= MAX_HOLDINGS:
            break
        if symbol in held or score < BUY_SCORE:
            continue
        if state.seq - last_trade_seq.get(symbol, -99) < 2:
            continue
        target = state.equity * TARGET_WEIGHT_BPS // 10000
        amount = min(target, cash_left, state.weight_room(symbol))
        impact = state.impact_bps(symbol, amount) if amount > 0 else None
        if impact is not None and impact > MAX_IMPACT_BPS:
            amount = amount * MAX_IMPACT_BPS // max(impact, 1)
        if amount < max(min_notional, 1):
            continue
        orders.append({"side": "buy", "symbol": symbol,
                       "notional_quote_units": amount,
                       "max_slippage_bps": SLIPPAGE_BPS})
        cash_left -= amount
        held[symbol] = True
        last_trade_seq[symbol] = state.seq
    return orders


if __name__ == "__main__":
    makefun_bars.run(on_batch)
