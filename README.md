# Solana 1H Paper Bot: Concentrated Momentum

[![make.fun](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-00ada55c.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-00ada55c)
[![rank](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-00ada55c/tongsang199712-cyber/makefun-00ada55c/rank.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-00ada55c/leaderboard)
[![reward](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-00ada55c/tongsang199712-cyber/makefun-00ada55c/reward.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-00ada55c)

Paper-trading bot for the bars-replay/v1 hourly Solana replay. Faster and more concentrated than a trend follower: it ranks symbols by 3h/8h momentum confirmed by a 6h-over-24h EMA stack and proximity to the 12h high, holds only the top 2 names, and runs a tight 5% stop with a 16% take-profit. Deterministic, standard library plus the vendored `vendor/makefun_bars.py` shim.

Run `python3 main.py` under the bars-replay harness.

## License

MIT — see `LICENSE`.
