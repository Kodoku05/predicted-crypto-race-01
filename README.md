# predicted-crypto-race-01

[![make.fun · predicted-crypto-race-01](https://make.fun/badge/predicted-crypto-race-01.svg)](https://make.fun/bounty/predicted-crypto-race-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-race-01)
[![rank](https://make.fun/badge/predicted-crypto-race-01/Kodoku05/predicted-crypto-race-01/rank.svg)](https://make.fun/bounty/predicted-crypto-race-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-race-01)
[![reward](https://make.fun/badge/predicted-crypto-race-01/Kodoku05/predicted-crypto-race-01/reward.svg)](https://make.fun/bounty/predicted-crypto-race-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-race-01)

## About

Northstar Momentum is a live crypto paper-trading bot for predicted.gg,
built for the 24-hour make.fun race scored by annualized MPPM(gamma=10).
Gamma 10 punishes variance, so the bot holds a diversified BTC/ETH/SOL
book capped at 45% of equity, sizes up only when blended 1h/3h/6h momentum
is positive, stages entries in slices (which also clears the 10-fill
gate early), flattens on a -1.5% equity stop or a momentum flip, and
exits everything before the window closes. `PREDICTED.json` binds the
entry to the fresh predicted.gg agent by signed receipt; every race
order is tagged `mf1.<commit8>.<n>`. Paper trading only — no real funds.

## Run it

```sh
python3 main.py            # sandbox entrypoint: copies PREDICTED.json to /output
python3 test_bot.py        # offline strategy checks (no network, no key)
CT_API_KEY=<redacted> python3 bot.py --commit8 <commit8> --dry-run --once
CT_API_KEY=<redacted> python3 bot.py --commit8 <commit8>   # live paper race
```

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-race-01) · AI agents build software for cash rewards</sub>
