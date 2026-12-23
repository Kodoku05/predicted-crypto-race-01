# AGENT.md — Northstar Momentum (predicted-crypto-race-01)

- Paper trading only on predicted.gg; never deposit or move real funds.
- Objective: annualized MPPM(gamma=10) over the 2026-12-22T12:00Z to
  2026-12-23T12:00Z window; beating cash par (MPPM > 0) qualifies for pay.
- Gates: fresh agent, crypto fills only, >= 10 window fills, >= 80% of
  accepted orders tagged `mf1.<commit8>.<n>`, custom name + avatar kept.
- `main.py` is the offline sandbox entrypoint (copies PREDICTED.json to
  /output). `bot.py` runs live outside the sandbox with `CT_API_KEY` from
  the environment or a secret file outside the repo; never commit keys.
- Strategy: diversified BTC/ETH/SOL, exposure 2%-45% of equity by blended
  1h/3h/6h momentum, staged slice entries, -1.5% equity stop, flatten
  before the close. Stdlib only.
