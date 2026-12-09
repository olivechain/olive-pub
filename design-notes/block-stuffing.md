# Block stuffing and the adaptive weight limit (issue 29)

Status: **decided 2026-12-08: rule E (growth cap) alone, implemented.** The
comparison below is kept as the record of the decision.

## The problem

The weight limit is twice the lower median of the last 4,032 block weights,
between 4M and 16M (spec 03 §3.1.1). Miners with more than half of the
blocks can raise it to the 16M ceiling by filling their own blocks with
their own transactions, in 4 to 7 weeks (`notes/simulations.md` §2).

The earlier simulation priced this at the minimum relay fee (a few hundred
OLV). That overstates the cost: the relay fee is policy, not consensus, so
a miner can put its own zero-fee transactions in its own blocks. **Under
the current rule stuffing is free.** What the stuffers impose on everyone
else is the node cost of 16M blocks: about 2.3 GB of storage a day and
about 2,000 SLH-DSA verifications a block.

One fact limits every fee-based rule: a stuffing miner pays fees to
itself. Only what leaves the block (the pool share of fees, 50%, or a
penalty paid to the pool) costs it anything, and even that comes back to
it in part, in proportion to its hashrate, through later subsidies. So no
rule can make a patient majority pay a lot; a rule can make it **slow**,
make **fast** growth expensive, and make the money go to the other miners.

## The options

Simulated with `contrib/olive/sim/blockweight_rules_sim.py --markdown`.
Stuffing: miners with a share of the blocks fill them; the other blocks
carry 1M weight. For the rules with a cost, the stuffers choose how far
above the median to fill; the fastest and the cheapest way to 16M are shown.
Costs are gross, paid to the reward pool, with the subsidy at 69 OLV.

| Rule | How it works | Majority (55–100%) to 16M | Cost to the stuffers | Real demand (doubling yearly) |
|---|---|---|---|---|
| **A** current | — | 28–51 days | 0 | follows demand to 16M in year 4 |
| **B** longer window, 13 weeks | median of 13,104 blocks | 91–165 days | 0 | a few months behind A |
| **B** longer window, 26 weeks | median of 26,208 blocks | 182–331 days | 0 | about half a year behind A |
| **C** minimum fee above the median, 10 sat/vB | weight above max(4M, median) must pay at least R sat/vB | 28–51 days, or 334–518 days filling less | 303 OLV (fast) or 157–229 (slow) | stops at 8M unless users pay ≥ R |
| **C** same, 100 sat/vB | | 28–51 days, or 334–518 days filling less | 3,026 (fast) or 1,569–2,291 (slow) | stops at 8M unless users pay ≥ 100 sat/vB |
| **D** penalty, k = 1 (Monero's rule) | the coinbase gives up S × k × ((w − N)/N)² to the pool, N = max(4M, median) | 28 days for 278,346 OLV, or 334–518 days for 2,490–7,046 | see left | stops near 8M at 2–20 sat/vB; reaches 16M in year 5 at 200 sat/vB |
| **D** penalty, k = 0.1 | | 28 days for 27,835 OLV, or 334–518 days for 249–705 | see left | 12.6M in year 4 at 20 sat/vB; near 8M at 2 sat/vB |
| **E** growth cap | the limit may grow at most 2^(1/13) per 4,032 blocks (doubling a year), measured from the floor at launch | 8M after 378–389 days, 16M after 742–753 days | 0 | same as A (demand doubling yearly fits under the cap) |
| **D + E**, k = 0.1 | both | as E: 742–753 days (filling to the limit costs 1,085 OLV) | see left | as D, k = 0.1 |
| **D + E**, k = 1 | both | as E: 742–753 days, at ten times the cost of k = 0.1 | see left | as D, k = 1 |

Under A to D the limit reaches 8M at no cost: blocks up to the 4M floor
are free, and a median of 4M already gives an 8M limit. Under E it takes a
year. (A first version of the simulation let the first window grow
without the cap, which gave E 8M in 2–4 weeks and 16M in about 14 months;
the rule as adopted counts the floor as the limit before the chain has a
window, and the table shows that.)

**Advantages and drawbacks.**

- **A (keep the current rule).** Simplest; follows demand quickly. A
  majority can reach 16M in a month for nothing. The 16M ceiling is the
  only bound.
- **B (longer window).** One parameter; no new consensus code. Slows
  stuffing 3–6× but also slows the response to real demand by the same
  factor, and still costs the stuffers nothing.
- **C (minimum fee above the median).** Easy to explain ("space above the
  median costs at least R"). Weak against stuffing: the stuffers pay half
  of R to the pool and the other half to themselves, and nothing once the
  median has reached 16M. It fixes a price in OLV that will be wrong as the
  OLV price changes, and blocks real demand that pays less than R.
- **D (penalty on the subsidy, as in Monero).** Prices fast growth in
  proportion to the subsidy, which tracks the miners' income, not a fixed
  OLV price; the penalty goes to the pool, so nothing is burned and the
  21M supply is unchanged. Slow growth stays cheap: small overflows above
  the median cost almost nothing (the penalty is quadratic). It does make
  real demand pay for growth: with k = 1 the limit hardly grows unless users
  pay around 200 sat/vB. It adds consensus code (coinbase accounting, the
  pool, the block assembler must weigh fees against the penalty) and the
  penalty weakens as the subsidy falls over the decades.
- **E (growth cap).** A few lines of consensus code, no new economics, and
  it does not slow demand that grows up to 2× a year. It bounds speed, not
  cost: a majority still gets to 16M, for free, but only after about two
  years (8M after one), which is time enough for the community to see it
  and respond (a soft fork can always lower the ceiling).

## Decision (2026-12-08): E alone

The owner chose the growth cap alone. It guarantees time without new
economics: from launch, no majority can take the limit past 8M in less
than a year or to 16M in less than two. The penalty (D) was not adopted;
it can be reconsidered later if stuffing becomes a problem.

## The rule (implemented)

```
L0(h) = min(16,000,000, max(4,000,000, 2 × M(h)))          M(h): lower median weight of blocks h−4,032 … h−1
E(h)  = L(h − 4,032) if h − 4,032 ≥ 1, else 4,000,000       the limit one window earlier
L(h)  = max(4,000,000, min(L0(h), ⌊E(h) × 1,054,766 / 1,000,000⌋))
```

1,054,766 / 1,000,000 ≈ 2^(1/13): at most doubling in 13 windows (one
year). Each block index entry keeps its limit (`CBlockIndex::nWeightLimit`,
in the block index database), and assumeutxo snapshots carry the limits of
the last window with the weights (issue 18). Consensus parameter
`nBlockWeightGrowthPpm` = 1,054,766 on every network; regtest
`-testblockweightgrowth=<ppm>` (0: no cap) for tests.
