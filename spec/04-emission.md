# 4. Supply and emission (phase 3)

Draft 0.2 (hybrid claims, team paid from unclaimed balances).

## 4.1 Supply

- **Cap:** `MAX_MONEY` = 21,000,000 OLV = 2,100,000,000,000,000 sat.
- **Genesis** mints nothing (one zero-value `OP_RETURN` output).
- **Claims:** every snapshot balance of at least `MIN_CLAIM` is reserved,
  `C_ALL` in total (05 §5.2). It is minted only when claimed.
- **Reward pool:** P(1) = MAX_MONEY − C_ALL, plus `DUST_TOTAL` if
  `DUST_DESTINATION` is the pool. With a snapshot near Bitcoin block
  1,010,000 (mid-2027), C_ALL is at most 20,218,753 BTC, so the initial
  pool is about **781,000 OLV**.
- **Releases:** unclaimed balances return at the claim deadlines (4.4) and
  are split between the team (capped) and the pool.

Reserving every balance is what lets anyone claim without registering
(path B). The cost is a small reward pool until the first release (4.5).

## 4.2 Block subsidy

```
S(h)   = floor(P(h) / D),  D = 303,311          full subsidy at height h ≥ 1
S'(h)  = floor(S(h) × h / R) if h < R, else S(h),  R = 4,320    (30-day slow start)
P(h+1) = P(h) − S'(h) + W(h) − B(h) + (released into the pool at height h+1, 4.4)   B(h): canary reward, 05 §5.8
```

Each block mints 1/303,311 of the pool, so half of whatever is in the pool
is paid out in about four years: Bitcoin's halving curve without the
steps. W(h) is the share of block h's fees paid into the pool (4.6). All
arithmetic is on 64-bit integers, and claims plus subsidies plus the team
allocation can never exceed the cap. Nodes keep P(h) with the chain state.

**Implementation (phase 3f).** `GetRewardPool`, `GetOliveSubsidy`,
`GetFeePoolShare` and `GetBlockSubsidyAt` in `src/validation.cpp`,
enabled by `Consensus::Params::fOliveEmission` on main, testnet, testnet4
and signet (regtest: `-test=emission`, starting with `MAX_MONEY`; without
it regtest keeps Bitcoin's 50-coin halving schedule so that Bitcoin Core's
tests run unchanged). Details:

- P(h+1) is computed when block h is connected and stored with its block
  index entry (`CBlockIndex::nRewardPool`, in the block index database), so
  each branch of a fork keeps its own value and nothing changes on a
  reorganization. P(1) is `nInitialRewardPool`.
- `ConnectBlock` rejects a coinbase paying more than S'(h) + F(h) − W(h)
  (`bad-cb-amount`); the block assembler pays exactly that. A coinbase
  that claims less destroys the difference, as in Bitcoin (it does not
  return to the pool).
- `getblockchaininfo` reports `rewardpool` (P of the next block) and
  `nextsubsidy`; `getblockstats` and the coin statistics index use the
  pool's subsidy.
- Not yet: releases of unclaimed balances (4.4), team vesting and
  `TEAM_BLOCK_SHARE` come with the claims (phase 4); until then P only
  changes by subsidies and fee shares.
- Tests: `olive_emission_tests` (the formula, the four-year half-life, a
  chain with fees, an over-claiming coinbase, a reorganization) and
  `feature_olive_emission.py` (every block against a Python model, RPC
  fields, restart, a second node, coin statistics).

## 4.3 Team: no share of block rewards by default

**Decided:** the team is paid from unclaimed balances (4.4), not from block
rewards. The deployment variable `TEAM_BLOCK_SHARE` (percent of each
block's subsidy, for a limited number of blocks) exists but defaults to 0.

## 4.4 Releasing unclaimed balances

At `H_D` (end of direct claims) the unclaimed unregistered entries are
released; at `H_R` the unclaimed registered entries are. For each release
U:

```
T = min(floor(U × TEAM_PERCENT / 100), TEAM_CAP − team allocated so far)
the pool receives U − T
```

- `TEAM_PERCENT` (e.g. 50) and `TEAM_CAP` (proposed 1,050,000 OLV, 5% of
  supply) are deployment variables. Because lost coins never get claimed,
  the cap will almost certainly be reached at `H_D`.
- **Vesting:** the team allocation is not paid at once. From the release
  height on, each block's coinbase MUST pay floor(T / `TEAM_VEST_BLOCKS`)
  (proposed 210,240 blocks, four years) to the team outputs, until T is
  paid (the last block pays the remainder).
- **Team outputs:** a list `TEAM_OUTPUTS` of Olive script-tree outputs,
  fixed in the chain parameters, used in rotation, so that the allocation
  is spread over several keys.
- If the released amount is large, the pool grows and block rewards rise
  for some years; `D` stays fixed, so no later adjustment is needed.

**Implementation (phase 4d).** A release happens with the block that
closes its window: the pool after block `H_D` (and after block `H_R`)
includes U − T, so block `H_D` + 1 is the first whose subsidy reflects it.
U is computed from per-block totals in the block index (amounts claimed so
far from unregistered and from registered entries). The team's part is
paid by the coinbases of blocks `H` + 1 … `H` + `TEAM_VEST_BLOCKS` (H =
`H_D` or `H_R`; the two schedules may overlap, and then add up), each to
`TEAM_OUTPUTS[height mod n]`; the coinbase may pay at most the miner's
reward plus that amount, and must pay at least that amount to that script
(`bad-cb-team`). Block assembly adds the output; `getblocktemplate` lists it
in `olive_coinbase_outputs` and leaves it out of `coinbasevalue`.
`getclaimsinfo` shows both releases and the next payment. With no
`TEAM_OUTPUTS` there is no team allocation and all of U goes to the pool;
mainnet has none yet (open issue 24). Releases need the reward pool.
Regtest: `-testteam=percent,cap,vest_blocks,script,...`.

## 4.5 Worked examples

Snapshot after Bitcoin block 1,010,000; `H_D` = 52,560 (one year, decided);
`TEAM_PERCENT` = 50; `TEAM_CAP` = 1.05M OLV. Average block subsidy per year,
before fees, in OLV. Produced by `contrib/olive/emission.py`.

| BTC claimed by `H_D` | Released at `H_D` | Team (vested over 4 years) | To the pool | Year 1 | Year 2 | Year 3 | Year 4 | Year 8 | Year 12 |
|---|---|---|---|---|---|---|---|---|---|
| 25% | 15.16M | 1.05M | 14.11M | 2.3 | 44.7 | 37.6 | 31.6 | 15.8 | 7.9 |
| 50% | 10.11M | 1.05M | 9.06M | 2.3 | 29.4 | 24.7 | 20.8 | 10.4 | 5.2 |
| 75% | 5.05M | 1.05M | 4.00M | 2.3 | 14.1 | 11.9 | 10.0 | 5.0 | 2.5 |

**The trade-off.** Block rewards are small (about 2 OLV) during the first
year, because every Bitcoin balance is reserved for claims until `H_D`,
and the team receives nothing before `H_D`. Merged mining costs pools
little, so small first-year rewards may be enough. A two-year window
(rejected) would have kept rewards at about 2 OLV for two years and kept
elliptic-curve claims open a year longer.

## 4.6 Fees: smoothing (decided)

Fees are never burned. A fixed share of each block's fees goes into the
reward pool and is paid out to later miners through the subsidy formula:

```
F(h)   = total fees of the transactions in block h
W(h)   = floor(F(h) × FEE_POOL_PERCENT / 100)        (proposed FEE_POOL_PERCENT = 50)
coinbase of block h may claim at most S'(h) + F(h) − W(h)
P(h+1) = P(h) − S'(h) + W(h) − B(h) + (releases, 4.4)
```

This evens out miner income: a block with unusually high fees pays most
of the extra to the miners of the following years, which removes most of
the gain from forking a block for its fees ("undercutting"). It also
gives a long tail of rewards without new coins, so the 21M cap holds.
The known weakness: users can pay pools directly outside the chain to
avoid the smoothing; that is possible for any fee rule and is limited by
the convenience of ordinary fees. See `../notes/fee-market.md`.
