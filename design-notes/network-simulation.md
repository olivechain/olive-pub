# Network simulation (phase 6, December 9, 2026)

The simulation script (in the private development repository) runs eight regtest nodes with Olive's
rules switched on together and checks that they stay in agreement through
partitions, reorganizations, full blocks, claims, releases, team vesting and
notary checkpoints. It is not part of the default test run (about 15
minutes on 2 cores):

```
sim_olive_network.py --report=report.json [--seed=2026] [--rounds=5]
```

## Setup

- 8 nodes; links form a ring with two chords (0–4, 2–6).
- Rules: script-tree outputs only from block 1 (`pqonly`), the reward pool
  with its slow start (`-test=emission`), a claims set (10 + 6 BTC
  unregistered, 8 + 4 BTC registered), claim windows ending at H_D = 230 and
  H_R = 260, team allocation 50% capped at 7 BTC over 30 blocks to three
  outputs made with the offline team-key procedure, notary checkpoints
  (`-test=notary`: 7 notaries, threshold 5, interval 36) and an adaptive
  block weight window of 4 blocks.
- Miners: nodes 0, 1, 2 with shares 50/30/20 (seed 2026). Wallet users:
  nodes 3–6. Node 7: the team wallet, later an attacker.
- Clock: simulated (mock time), 600 s per block; transaction relay timers
  advance one simulated second per step.

At the end of every phase all nodes must agree on the tip, the reward pool,
the claims state (`getclaimsinfo`) and the UTXO set (MuHash).

## Results (seed 2026)

| Phase | What happened | Result |
|---|---|---|
| A bootstrap | 200 blocks by three miners (94 / 66 / 40) | all agree; pool 20,999,649.86 OLV |
| B traffic | SLH-DSA payments between users; two claims (one unregistered with an Olive destination, one registered) | payment 2,112 vB / 8,448 WU; reaches all 8 mempools in 7–18 simulated s (mean 13); blocks reach all nodes in 11–18 ms |
| C load | 5 rounds: 320 SLH-DSA payments signed in parallel on 4 nodes (80–95 s per round), one block each | 321 txs, 2,704,304 WU per block; a node that had the transactions in its mempool validated the block in 0.11–0.16 s; the weight limit rose from 4,000,000 to 4,219,064 WU after the first window of heavy blocks (exactly the growth cap, ×1.054766) and no further within the next window |
| D partition | the network split into {0, 1, 6, 7} and {2, 3, 4, 5} across H_D; 10 blocks on one side, 6 on the other; a double spend (one payment per side); a claim made 3 blocks before H_D on the smaller side only | rejoin in 0.31 s, 6-block reorganization on the smaller side; the payment on the winning side has 10 confirmations and the other shows as conflicted (−10) in its wallet; the late claim was mined on the losing branch and is gone after the reorganization (see lessons); release at H_D: 10 released, 5 team, 5 pool, on every node |
| E notaries | node 7, cut off 3 blocks before a checkpoint height, mined a private chain of 20 blocks (to 269); the honest chain reached 254 and a 5-of-7 checkpoint for block 252 was relayed | on reconnection node 7 learned the checkpoint and returned to the honest chain although its own chain was 15 blocks longer; no honest node followed the longer chain |
| F releases and resync | blocks to 293; node 5 reindexed; node 6 deleted its chain data and synced from peers | releases: direct 10 / 5 / 5, registered 8 / 2 / 6 (cap reached); team outputs received exactly 7 BTC in rotation and the team wallet sees all of it; fresh sync of 293 blocks in 1.3 s; all 8 nodes agree on tip, pool, claims, notary state and MuHash |

## Lessons

1. **A claim close to H_D can be lost in a reorganization.** A claim that
   is mined only in blocks that are later reorganized away, after the
   window has closed, cannot be mined again: the balance is released. This
   is the rule working as specified, but users and wallets need to know it.
   Claim tools should warn as H_D approaches, and the claim guide should
   recommend claiming well before the end of the window.
2. **TRUC packages cannot carry SLH-DSA spends** (found in the Delving
   Bitcoin discussion, not by the simulation): the smallest spend is
   2,112 vB, above BIP 431's 1,000 vB child limit.
3. **Restoring team keys needs an early timestamp.** A wallet skips blocks
   older than its keys' timestamp (Bitcoin Core behavior since 2023). In the
   simulation, a team wallet created "after" the simulated blocks missed
   payments until it was created on the simulated clock. On a real network
   the same happens if a key is restored with `"timestamp":"now"` after
   payments arrived; the team-key procedure now says to import with
   timestamp 0 when restoring to spend.
4. **Validation stays cheap at full blocks.** 321 SLH-DSA verifications
   plus the rest of a 2.7M WU block took about 0.1–0.16 s on a 2-core
   machine, with signatures already in the cache from mempool acceptance.
   The cold-cache worst case is in `design-notes/worst-case-validation.md`.

## Not covered here

ASERT under hashrate swings (`simulations/asert_sim.py` and the
ASERT tests), merged mining (functional tests
of the private repository), the canary, and wide-area latency:
all nodes run on one machine.
