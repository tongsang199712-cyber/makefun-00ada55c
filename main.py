"""Solana 1H paper bot: concentrated momentum, top 2 only.
Rank by 3h/8h momentum + 6h/24h EMA stack + closeness to 12h
high; >14% below that high is vetoed as a falling knife. Max 2
names ~38% each, enter >+1.7%, leave <-0.6%, hard-exit -5%/+16%.
Paper money, stdlib only, vendored makefun_bars (bars-replay/v1).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

FAST, SLOW, MOM_F, MOM_S, HIGH = 6, 24, 3, 8, 12
MAX_HOLD, WEIGHT_BPS, BUY_AT, SELL_AT = 2, 3800, 0.017, -0.006
STOP, TAKE, MAX_IMPACT, SLIP = -0.05, 0.16, 75, 160
closes_by_symbol, last_trade = {}, {}


def ema(values, span):
    alpha, out = 2.0 / (span + 1.0), float(values[0])
    for v in values[1:]:
        out += alpha * (float(v) - out)
    return out


def score(closes):
    if len(closes) < SLOW or min(closes[-HIGH:]) <= 0 or closes[-1 - MOM_S] <= 0:
        return None
    price = float(closes[-1])
    stack = ema(closes[-18:], FAST) / ema(closes[-48:], SLOW) - 1.0
    mom_fast = price / float(closes[-1 - MOM_F]) - 1.0
    mom_slow = price / float(closes[-1 - MOM_S]) - 1.0
    proximity = price / float(max(closes[-HIGH:])) - 1.0
    if proximity < -0.14:
        return -0.05 + mom_fast
    return 1.6 * stack + 1.15 * mom_fast + 0.7 * mom_slow + 0.45 * proximity


def on_batch(state, batch):
    fresh = set()
    for bar in batch["bars"]:
        fresh.add(bar["symbol"])
        hist = closes_by_symbol.setdefault(bar["symbol"], [])
        hist.append(int(bar["c"]))
        del hist[:-240]
    if state.warming_up:
        return []
    scores = {s: v for s in fresh if (v := score(closes_by_symbol[s])) is not None}
    orders, held = [], dict(state.positions)
    max_orders = int(state.hello["caps"]["max_orders_per_bar"])
    min_notional = int(state.hello["fees"]["min_notional_quote_units"])
    for symbol, pos in list(held.items()):
        if len(orders) >= max_orders:
            break
        pnl = state.value(symbol, pos.qty) / pos.cost - 1.0 if pos.cost > 0 else 0.0
        cooled = state.seq - last_trade.get(symbol, -99) >= 1
        weak = cooled and symbol in scores and scores[symbol] < SELL_AT
        if pnl <= STOP or pnl >= TAKE or weak:
            orders.append({"side": "sell", "symbol": symbol, "qty": pos.qty,
                           "max_slippage_bps": SLIP})
            last_trade[symbol] = state.seq
            del held[symbol]
    cash = state.cash
    for symbol, value in sorted(scores.items(), key=lambda kv: -kv[1]):
        if len(orders) >= max_orders or len(held) >= MAX_HOLD:
            break
        if symbol in held or value < BUY_AT or state.seq - last_trade.get(symbol, -99) < 2:
            continue
        amount = min(state.equity * WEIGHT_BPS // 10000, cash, state.weight_room(symbol))
        impact = state.impact_bps(symbol, amount) if amount > 0 else None
        if impact and impact > MAX_IMPACT:
            amount = amount * MAX_IMPACT // impact
        if amount < max(min_notional, 1):
            continue
        orders.append({"side": "buy", "symbol": symbol,
                       "notional_quote_units": amount, "max_slippage_bps": SLIP})
        cash -= amount
        held[symbol] = True
        last_trade[symbol] = state.seq
    return orders


if __name__ == "__main__":
    makefun_bars.run(on_batch)
