# Simulations

Python 3, standard library only, deterministic for the given seeds. Results
and their reading are in `doc/olive/notes/simulations.md`.

| Script | What it simulates |
|---|---|
| `asert_sim.py` | The ASERT difficulty (exact integer aserti3-2d) under hashrate steps, flapping pools, dated-ahead blocks and a mis-set launch anchor, for several half-lives; `--launch-table TAU` gives launch outcomes by hashrate/anchor ratio |
| `blockweight_sim.py` | The adaptive block weight limit under block stuffing by a share of the miners, and under real demand growth |
| `../emission.py` | The reward pool and team releases by share of balances claimed (spec 04) |

```
contrib/olive/sim/asert_sim.py --seeds 10 --markdown
contrib/olive/sim/asert_sim.py --launch-table 43200 --seeds 20 --markdown
contrib/olive/sim/blockweight_sim.py --markdown
```
