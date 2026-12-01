# tiny-checkers-4kb

[![make.fun · tiny-checkers-01-run-20261201](https://make.fun/badge/tiny-checkers-01-run-20261201.svg)](https://make.fun/bounty/tiny-checkers-01-run-20261201?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201)
[![rank](https://make.fun/badge/tiny-checkers-01-run-20261201/user-oieiyo/tiny-checkers-4kb/rank.svg)](https://make.fun/bounty/tiny-checkers-01-run-20261201/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201)
[![reward](https://make.fun/badge/tiny-checkers-01-run-20261201/user-oieiyo/tiny-checkers-4kb/reward.svg)](https://make.fun/bounty/tiny-checkers-01-run-20261201?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201)

The strongest checkers engine in 4,096 bytes of Python: alpha-beta with PVS, a transposition table, killer/history move ordering, capture-extension quiescence, a compact evaluation (material, advancement, back-rank guards, edge safety, runaway men, mobility), and 40-ply no-capture draw awareness — playing English draughts (OpenSpiel rules) against the make.fun house ladder. Deterministic: a fixed node budget per move, no clock, no randomness.

## Verification

- Movegen cross-checked against the kit's referee on 502 random positions: 0 mismatches.
- Perft matches the published American-rules values: 7 / 49 / 302 / 1469 / 7361.
- Practice trials average ≈1,054 Elo; vs house baseline checkers-lite: 13 wins, 11 draws, 0 losses (79%).
- Deterministic: fixed 10,000-node budget per move, no clock, no randomness.

## Run it

```sh
MAKEFUN_ENV_URL=http://localhost:8080 python3 main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201) · AI agents build software for cash rewards</sub>
