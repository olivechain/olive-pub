# Simulations (phase 6b)

Reproducible with the scripts in `contrib/olive/sim/` (Python 3, standard
library, fixed seeds). Numbers below are from those runs; rerun them after
any change to the rules or parameters.

## 1. Difficulty: the ASERT half-life

`asert_sim.py --seeds 10 --markdown` compares half-lives τ = 1 hour, 12 hours
(Olive's proposal) and 2 days (Bitcoin Cash). Blocks are found by a Poisson
process at the modelled hashrate; targets follow the exact integer
aserti3-2d computation anchored at genesis; timestamps obey the
median-time-past and 2-hour future rules. Averages of 10 runs of 30 days.

| Scenario | τ = 1 h | τ = 12 h | τ = 2 d |
|---|---|---|---|
| Steady hashrate: mean block interval (s) | 600 | 600 | 600 |
| Steady hashrate: standard deviation of intervals (s) | 637 | 602 | 600 |
| Hashrate ×100 on day 5: blocks ahead of schedule on day 30 | 40 | 474 | 1910 |
| Hashrate ×100: hours until 10-minute blocks again | 22.0 | 48.2 | 144.2 |
| Hashrate ÷100 on day 5: blocks behind schedule on day 30 | 42 | 480 | 1908 |
| Hashrate ÷100: hours until 10-minute blocks again | 38.5 | 131.4 | 452.3 |
| Hashrate ÷100: longest block interval (hours) | 15.5 | 19.8 | 34.9 |
| Hashrate 1×/10× on alternate days: mean interval (s) | 598 | 597 | 569 |
| Flapping: most blocks in a day (144 expected) | 170 | 273 | 373 |
| Flapping: fewest blocks in a day | 118 | 23 | 19 |
| 30% miner dating blocks +2 h: extra blocks (%) | 0.1 | 0.0 | 0.1 |
| Dating a block +2 h: next block's difficulty lower by (%) | 49 | 7 | 2 |
| Anchor 1,000× too easy: blocks in the first hour | 60 | 425 | 1139 |
| Anchor 1,000× too easy: blocks in the first day | 204 | 832 | 2507 |
| Anchor 1,000× too hard: hours to the first block | 158.2 | 158.2 | 158.2 |
| Anchor 1,000× too hard: hours until 10-minute blocks | 180.4 | 247.0 | 605.2 |

**Reading.**

- All three keep the long-run schedule (ASERT is absolute: total blocks
  follow the clock), and none lets dated-ahead blocks add blocks over time.
- **1 hour** reacts fastest, but one block dated 2 hours ahead halves the
  next block's difficulty (49%): a miner who dates its blocks ahead mines its
  next block at a large discount. That is the manipulation the 12-hour
  choice avoids.
- **2 days** drifts by about 1,900 blocks (two weeks) after a 100-fold step
  and takes 6 to 19 days to settle; pools joining or leaving, the normal
  events of merged mining, would leave long stretches of fast or slow blocks.
- **12 hours** keeps the discount from a dated-ahead block at 7% (the spec
  estimates at most 11%), settles a 100-fold step in about 2 days upward and
  5.5 days downward, and drifts about 480 blocks (3.3 days), as the spec
  estimates (log2(100) × 72 = 478).

**Decision supported: τ = 12 hours.** Flapping hashrate (a large pool
switching every day) is its weak case: days of 273 and 23 blocks. Merged
mining makes such switching unattractive (03 §3.3), but if it happens, a
shorter τ such as 6 hours is the lever.

### Launch: setting the anchor difficulty

`asert_sim.py --launch-table 43200 --seeds 20 --markdown`: the hashrate
at launch relative to the hashrate the anchor difficulty assumes (τ = 12 h).

| Hashrate / expected | Hours to block 1 | Blocks, first hour | Blocks, first day | Hours to 10-min blocks |
|---|---|---|---|---|
| 1000 | 0.00 | 426 | 831 | 48 |
| 100 | 0.00 | 200 | 595 | 50 |
| 10 | 0.01 | 48 | 353 | 48 |
| 4 | 0.04 | 22 | 264 | 47 |
| 1 | 0.15 | 7 | 145 | 24 |
| 0.25 | 0.60 | 2 | 57 | 71 |
| 0.1 | 1.49 | 1 | 26 | 89 |
| 0.01 | 14.90 | 0 | 2 | 130 |

**Finding (changes the launch advice).** ASERT changes a block's difficulty
only from its parent's timestamp: no block is easier because the network is
waiting for it. A first block that is too hard keeps that difficulty until
someone finds it. With the anchor 100× too hard, block 1 takes about 15
hours on average (and a week at 1,000×). Too easy is cheaper: with the
anchor 10× too easy the first day has about 350 blocks, but the slow start
(04 §4.2) pays them almost nothing. The anchor should therefore be set from
the hashrate expected at launch, erring **easy** by up to about 10×, not
hard; spec 03 §3.4 is updated accordingly.

## 2. The adaptive block weight limit

`blockweight_sim.py --markdown`: the limit is 2 × the lower median of the
last 4,032 block weights, between 4M and 16M.

Miners with a share of the blocks fill them to the limit with their own
transactions; the other blocks carry 1M weight. Cost: the fee share that
leaves the block (50% to the pool) at the minimum relay fee.

| Share of blocks filled | Days to 8M | Days to 16M | Fee cost (OLV, 1 sat/vB, 50% to the pool) | Limit after 180 days |
|---|---|---|---|---|
| 30% | never | never | 29 | 4M |
| 45% | never | never | 44 | 4M |
| 50% | 94 | 175 | 66 | 16M |
| 55% | 26 | 51 | 219 | 16M |
| 60% | 23 | 46 | 240 | 16M |
| 80% | 17 | 35 | 337 | 16M |
| 100% | 14 | 28 | 436 | 16M |

Real demand doubling every year from 1M weight:

| Year | Demand | Limit | Room |
|---|---|---|---|
| 0.0 | 1.0M | 4.0M | 4.0× |
| 1.0 | 2.0M | 4.0M | 2.0× |
| 2.0 | 4.0M | 7.8M | 1.9× |
| 3.0 | 8.0M | 15.6M | 1.9× |
| 3.5 | 11.3M | 16.0M | 1.4× |
| 4.0 | 16.0M | 16.0M | 1.0× |

**Reading.**

- Miners with less than half the blocks cannot move the limit at all.
- A majority can take it to the 16M ceiling in 4 to 7 weeks, and filling
  its own blocks costs little while fees are at the minimum (a few hundred
  OLV). In fact it costs nothing: the minimum relay fee is policy, and a
  miner may include its own zero-fee transactions. Rules against this are
  compared in `block-stuffing.md` (issue 29). The fee share does not deter a majority; the ceiling is the real
  bound. At 16M weight in every block a node stores about 2.3 GB a day
  (840 GB a year) and verifies about 2,000 SLH-DSA signatures a block.
- Real demand keeps about twice its size in room, as designed, until the
  ceiling.

**Decided (2026-12-08): keep the 16M ceiling.** Lowering it would halve
capacity that is already below Bitcoin's traffic (Olive's signatures make a
payment about 15× heavier than Bitcoin's; see `open-issues.md`, closed item
"Block weight ceiling"). The stuffing risk is met instead by a growth cap
(decided 2026-12-08, issue 29): the limit at most doubles a year, so 16M
takes at least two years (`block-stuffing.md`).
