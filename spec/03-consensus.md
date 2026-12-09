# 3. Blocks, proof of work and difficulty (phase 3)

## 3.1 Block timing and limits

| Item | Value | Status |
|---|---|---|
| Target block interval | 600 s | proposed (as Bitcoin) |
| Blocks per "year" in this spec | 52,560 | definition |
| Maximum block weight | adaptive between 4,000,000 and 16,000,000 weight units (3.1.1) | decided (02 §2.6 for throughput) |
| Default block template (policy) | 8,000,000 weight units, capped by the current limit | decided |
| Witness scale factor | 4 | proposed (as Bitcoin) |
| Coinbase maturity | 100 blocks | proposed (as Bitcoin) |
| Median-time-past window / future-time limit | 11 blocks / 2 hours | proposed (as Bitcoin) |

### 3.1.1 Adaptive block weight limit (decided)

The weight limit of block h is

```
L(h) = min(16,000,000, max(4,000,000, 2 × median weight of blocks h−4,032 … h−1))
```

with missing blocks before height 1 counted as weight 0, so the limit
starts at 4,000,000, **and at most the limit one window earlier times
1,054,766 / 1,000,000** (growth cap, decided 2026-12-08, issue 29):

```
L(h) = max(4,000,000, min(L0(h), ⌊L(h − 4,032) × 1,054,766 / 1,000,000⌋))
```

where L0 is the formula above and L(h − 4,032) is taken as 4,000,000 when
h − 4,032 < 1. 1,054,766 / 1,000,000 ≈ 2^(1/13), so the limit at most
doubles in a year: 8M no sooner than a year after launch, 16M no sooner
than two. Demand that doubles yearly is not slowed. Under the median rule
alone a majority of miners could take the limit to 16M in 4–7 weeks at no
cost, with its own zero-fee transactions; the cap leaves that possible
but slow enough for the community to respond (`notes/block-stuffing.md`
compares the rules considered). The limit can double only after more than half of
the blocks in four weeks have been at least half full, so it follows
real demand and keeps blocks scarce while demand is low, which lets a fee
market form early. 16,000,000 stays the hard ceiling. A miner who wants
to raise the limit must fill more than half of four weeks' blocks, paying
the fees of those transactions, part of which go to later miners (04 §4.6).
The parameters (window, factor, floor, ceiling, growth cap) are deployment
variables. The ceiling of 16,000,000 is decided (2026-12-08, after the
phase 6b simulations): lowering it would halve a capacity that is already
below Bitcoin's traffic; a majority stuffing blocks is met by the growth
cap (decided 2026-12-08, issue 29).

**Implementation (phase 3c).** "Median" is the lower median: the window's
weights are sorted and the value at position ⌊(N−1)/2⌋ (counting from 0)
is used, so with N = 4,032 the limit reaches 2w only when at least 2,017
blocks weigh w or more. Each block index entry stores the block's weight
(`CBlockIndex::nWeight`, saved in the block index database) when its data
arrives. A block is checked against the limit on arrival when the data of
every earlier block is present (the usual case); because block data may
arrive out of order, the limit is also checked when the block is
connected (`ConnectBlock`), where all earlier blocks are connected. A block
over the 16,000,000 ceiling is always rejected on arrival. Reject
reasons: `bad-blk-length` (witness-stripped size × 4 over the limit) and
`bad-blk-weight`. Related rules:

- A transaction's witness-stripped size × 4 may not exceed the floor,
  4,000,000 (`bad-txns-oversize`), so every valid transaction fits in a
  block at the floor, as in Bitcoin.
- The block-wide sigops limit stays at 80,000 cost units. Olive script-tree
  spends use a per-input validation budget instead of sigops (02 §2.4), so
  this limit only bounds legacy-style signature opcodes in outputs and
  coinbase scripts.
- The P2P message limit and the serialized block size bound are 16 MB
  (a block at the ceiling).
- The block template uses `-blockmaxweight` (default 8,000,000) capped by
  the current limit; `getblocktemplate` reports the current limit as
  `weightlimit` and `sizelimit`.
- The mempool fee estimator assumes blocks of 4,000,000 weight (the
  floor), so its estimates are cautious once the limit has grown; so does
  the `-maxuploadtarget` reserve for new blocks (4 MB per 10 minutes).
- Each block index entry keeps its limit (`CBlockIndex::nWeightLimit`, in
  the block index database), which the cap of the block one window later
  needs; `GetBlockWeightLimit` fills in missing ones from the weights.
- Regtest: `-testblockweightwindow=N` shortens the window for tests, and
  `-testblockweightgrowth=<ppm>` changes the cap (0: none).

**Fast-start nodes (assumeutxo; decided 2026-12-08, open issue 18).** A node
may start from a UTXO snapshot (`loadtxoutset`) and validate the history
in the background, as in Bitcoin Core. Blocks after the snapshot need
block-index state the UTXO set does not hold, so the snapshot metadata
(format version 3) carries an `OliveSnapshotState` after the coins count,
as a length-prefixed byte string:

| Field | Used for |
|---|---|
| base height; weights and limits of the last `BLOCK_LIMIT_WINDOW` blocks up to the base | the adaptive weight limit and its growth cap (this section) |
| the reward pool after the base block | the subsidy (04 §4.2) |
| claims totals and canary height after the base block; claims totals at `H_D` and `H_R` if passed | claims, releases and team payments (04 §4.4, 05) |
| the latest notary checkpoint at or below the base block, if any | notary enforcement (06) |

The chain parameters commit to `TaggedHash("Olive/snapshotstate", …)` of
every field but the checkpoint (`AssumeutxoData::olive_state_hash`, next
to the UTXO set hash), and separately to the checkpoint
(`olive_notary_hash`: height, block hash and previous checkpoint hash,
zero if none). The checkpoint must also carry valid notary signatures and
name a block of the headers chain below the base; it is seeded only as
`ProcessNotaryCheckpoint` would accept it. Each block's weight limit is
kept in the block index database, so a restart keeps the snapshot's
limits; `dumptxoutset` refuses while the node's own snapshot is
unvalidated.
`loadtxoutset` refuses a snapshot whose state does not match, writes the
state into the block index, and background validation recomputes it and
checks the hash again when it reaches the base block (a mismatch stops
the node, as a UTXO hash mismatch does). `dumptxoutset` reports
`olive_state_hash`. Regtest: `-testassumeutxo=height,blockhash,utxo_hash,chain_tx_count,olive_state_hash`
adds a snapshot for tests (`[,olive_notary_hash]` optional).

**Consensus cleanup from genesis (implemented, phase 3b).** Olive
enforces these rules of BIP-54 (Consensus Cleanup) from height 1 (buried
deployment `cleanup`; regtest: `-testactivationheight=cleanup@N`): transactions whose
witness-stripped size is exactly 64 bytes are invalid (this closes the
Merkle-tree ambiguity, which matters for the merged-mining proofs below and
for light clients), and the coinbase `nLockTime` must equal the block
height minus one, with `nSequence` not final, so coinbase transactions are
unique without BIP-30 checks. BIP-54's timewarp and legacy-sigops rules are
harmless but redundant here (ASERT has no retarget boundary to exploit, and
no legacy scripts can be spent after `pqonly`), so they are not added;
Bitcoin Core v32.1 already applies them as mining and relay policy. Reject
reasons: `bad-txns-64-byte`, `bad-cb-locktime`, `bad-cb-sequence`. The
block assembler and `contrib/signet/miner` already build compliant
coinbases.

## 3.2 Proof of work

A block header is valid if **either**

1. its own SHA-256d hash is at or below the target encoded in `nBits`
   (ordinary mining, exactly as in Bitcoin), **or**
2. it carries a valid **AuxPoW** proof (3.3): the header of a block of
   another SHA-256d chain whose hash meets the Olive target and whose
   coinbase commits to the Olive block hash.

Both kinds are valid from height 1. Work is counted the same way for both
(from `nBits`), so the fork-choice rule (most cumulative work, subject to
notary checkpoints, 06) does not distinguish them.

## 3.3 Merged mining (AuxPoW)

Olive uses the merged-mining format of Namecoin (also used by Dogecoin and
others), so existing pool software can add Olive with little work.

**Version field.** In an AuxPoW block, bit 8 of `nVersion` (`0x100`) is
set and bits 16–31 hold Olive's chain ID. Proposed chain ID: `0x4f4c`
("OL"); it must be checked against the chain IDs pools already use.
Blocks without bit 8 use ordinary proof of work. Olive does not use BIP-9
version-bit signalling (all soft forks are active from genesis), so the
top bits are free for the chain ID.

**AuxPoW data**, serialized after the 80-byte header when bit 8 is set:

| Field | Meaning |
|---|---|
| parent coinbase transaction | the parent block's coinbase |
| parent block hash | unused, kept for format compatibility |
| coinbase Merkle branch and index | proves the coinbase is in the parent header's Merkle root; index MUST be 0 |
| chain Merkle branch and index | proves the Olive block hash is in the merged-mining Merkle root |
| parent block header | 80 bytes |

**Validity** (as in Namecoin Core's `CAuxPow::check`):

1. The parent header's SHA-256d hash is at or below the Olive target.
2. The coinbase branch links the parent coinbase to the parent header's
   Merkle root at index 0.
3. The parent coinbase's scriptSig contains the merged-mining marker
   `fa be 6d 6d` ("\xfa\xbe" "mm") exactly once, followed by the chain
   Merkle root, the tree size (a power of two, 4 bytes) and a nonce
   (4 bytes); the chain branch length must match the tree size.
4. The chain branch links the Olive block hash to that root, at the slot
   index derived from the nonce, the chain ID and the tree size.
5. The parent block's chain ID (from its `nVersion`) differs from
   Olive's, so an Olive block cannot serve as its own parent.
6. The parent coinbase, serialized without witness, is at most 100,000
   bytes (Bitcoin's largest standard transaction). This differs from
   Namecoin, which has no limit; it bounds the memory headers sync spends
   per header (audit L-4).

The parent chain is not checked to be Bitcoin: any SHA-256d block whose
hash meets the Olive target is acceptable, as in Namecoin. "Merge-mined
with Bitcoin" describes where the hashrate is expected to come from.

**Header size.** AuxPoW headers are a few hundred bytes to a few
kilobytes instead of 80 bytes. Bitcoin Core's headers-first sync and its
pre-sync memory bounds assume 80-byte headers; phase 3e adapts them (see
the implementation notes below), following Namecoin Core, which is itself
based on Bitcoin Core.

**Implementation (phase 3e).** `CPureBlockHeader` (the 80-byte header,
whose hash is the block hash) and `CBlockHeader`, which adds an optional
`CAuxPow` serialized after it when bit 8 of `nVersion` is set (`src/auxpow.*`,
`src/primitives/pureheader.*`, Namecoin's layout). Proof of work is checked by
`CheckProofOfWork(const CBlockHeader&, …)` wherever Bitcoin Core checked a
header's hash: header and block acceptance, the pre-sync check of incoming
headers, and reading blocks from disk. Details:

- The parent coinbase is serialized without witness (its txid is what the
  Merkle branch proves). Both Merkle branches are limited to 30 levels.
- The marker `fa be 6d 6d` is required (Namecoin also accepts a legacy form
  without it); the parent must not have bit 8 set or Olive's chain ID.
- Ordinary blocks may use any version; only AuxPoW blocks must carry chain
  ID `0x4f4c` (`Consensus::Params::nAuxpowChainId`, open issue 4).
- Reject reasons: `bad-auxpow` (the debug message names the failed rule,
  such as `auxpow-wrong-index`) and `high-hash` (the parent's hash misses
  the target).
- Storage: block index entries keep the 80-byte header only. The AuxPoW of
  each accepted header is stored in the block index database (key `A` +
  block hash), so headers can be served with it after the block data is
  pruned; on startup, index entries of merge-mined blocks skip the PoW
  re-check (as in Namecoin). Headers sent to peers (`headers` messages and
  announcements) and `getblockheader` (hex) include the AuxPoW; REST
  `/rest/headers/` keeps returning 80-byte headers.
- Header sync: the redownload buffer keeps each AuxPoW (about 1 kB per
  merge-mined header instead of 48 bytes); a `headers` message of 2,000
  merge-mined headers is about 2 MB, within the 16 MB message limit.
- The AuxPoW counts toward the block's serialized size and weight.
- Pool RPCs (phase 3h): `createauxblock <address>` returns the block hash
  to commit to, the chain ID, the target (`target` big-endian, `_target`
  little-endian as in Namecoin), bits, height and coinbase value;
  `submitauxblock <hash> <auxpow>` attaches the proof and submits the block
  (true if accepted). As in Namecoin, a block is reused for the same
  address while the tip is unchanged (up to 60 seconds), and blocks are
  forgotten when the tip changes. Whole blocks can still be submitted with
  `submitblock`.
- Tests: `olive_auxpow_tests` (every rule, serialization, the slot rule) and
  `feature_olive_auxpow.py` (relay, `submitheader`, restart, a new node
  syncing merge-mined headers from scratch, invalid proofs).

**Pool adapter (phase 5).** Olive provides a reference merged-mining
adapter and runs an open pool, so that hashrate does not depend on one
operator at launch.

*Implementation (phase 5a).* `contrib/olive/mergemine/mm_proxy.py` is a
JSON-RPC proxy between a Bitcoin pool and its Bitcoin node: it adds the
commitment to `coinbaseaux.flags` of each template, builds the AuxPoW for
every submitted share that meets Olive's target and sends it with
`submitauxblock`, and passes on to Bitcoin only blocks that meet Bitcoin's
target. `mmlib.py` builds commitments for several auxiliary chains (chain
Merkle tree, Namecoin's slot rule). The open pool itself is an operational
task (open issue 26).

## 3.4 Difficulty: ASERT

Olive uses aserti3-2d, the absolutely scheduled exponential algorithm used
by Bitcoin Cash since November 2020:

```
target(next) = anchor_target × 2^((t_parent − t_anchor_parent − T × (h_parent − h_anchor + 1)) / τ)
```

computed in the specification's fixed-point arithmetic (16 fractional
bits, cubic approximation of 2^x), clamped to `powLimit`. Reference:
https://upgradespecs.bitcoincashnode.org/2020-11-15-asert

| Parameter | Value | Status |
|---|---|---|
| T (ideal block time) | 600 s | proposed |
| τ (half-life) | 43,200 s (12 hours) | supported by simulation (phase 6b, `notes/simulations.md`) |
| Anchor block | the genesis block, with t_anchor_parent = genesis time − T, so block 1's target is the anchor target | proposed |
| Anchor target | set at launch from the expected merged-mining hashrate | open |
| `powLimit` | 2^224 − 1 (difficulty 1) | as Bitcoin |

**Implementation (phase 3d).** `CalculateASERT` and
`GetNextASERTWorkRequired` in `src/pow.cpp`, enabled by
`Consensus::Params::fPowUseASERT` on main, testnet, testnet4 and signet
(regtest: `-test=asert`). Each network anchors at its genesis block with
`nASERTAnchorBits` (the genesis `nBits` until the mainnet value is set at
launch), `nASERTAnchorParentTime` = genesis time − 600 and
`nASERTHalfLife` = 43,200. Details:

- Test networks keep Bitcoin's minimum-difficulty exception: a block more
  than 20 minutes after its parent may use `powLimit`. ASERT never reads
  earlier targets, so such blocks do not distort the following ones.
- Header pre-sync (`PermittedDifficultyTransition`) requires the exact
  ASERT value, computed from the parent's timestamp and height.
- An anchor target above 2^239 (only regtest, whose limit is 2^255) is
  shifted right by 16 bits before the multiplication to stay within 256
  bits; mainnet's limit is 2^224, so the specification's arithmetic applies
  unchanged there.
- Tests: `olive_asert_tests` checks the C++ code against vectors from an
  independent Python implementation of the specification
  (`test/functional/test_framework/asert.py`,
  `contrib/olive/gen_asert_vectors.py`) and basic properties (exact
  doublings per half-life, monotonicity, bounds, block 1 gets the anchor);
  `feature_olive_asert.py` mines a regtest chain ahead of and behind
  schedule and checks every block's bits against the Python code. Bitcoin
  Cash Node's published aserti3-2d vectors have not been run yet (open
  issue 19).

**Why 12 hours.** The half-life trades responsiveness against
manipulation:

- A miner may date a block up to 2 hours ahead. With τ = 12 h that raises
  the next target by at most a factor 2^(2/12) ≈ 1.12, i.e. about 11% lower
  difficulty (with BCH's 2 days, about 3%; with 1 hour, a factor of 4).
- ASERT keeps the chain's height tied to the clock: if hashrate jumps by a
  factor F and stays, the chain settles log2(F) × τ ahead of schedule. A
  100-fold jump (a large pool joining) leaves the chain about 80 hours
  (roughly 480 blocks, 0.2% of the first four years' blocks) ahead; with
  BCH's 2-day half-life it would be about 1,900 blocks.
- Merged mining costs miners almost nothing extra, so Olive should not see
  the profit-switching oscillations that motivated BCH's long half-life;
  its hashrate changes come in steps, as pools join or leave.

**Launch.** The mainnet genesis block is regenerated at launch (05), so
its timestamp is close to the start of mining and can serve as the ASERT
anchor. If the anchor target were difficulty 1, the first large pool would
mine thousands of blocks in minutes while ASERT caught up (log2 of the
hashrate ratio, times 72 blocks per doubling with τ = 12 h). Two measures
limit this:

1. the anchor target is set from the hashrate expected at launch, erring
   **easy** by up to about 10×. ASERT changes a block's difficulty only
   from its parent's timestamp, so a first block that is too hard keeps its
   difficulty until someone finds it: 100× too hard means about 15 hours
   for block 1. Too easy costs little, because of the slow start (phase 6b
   simulations, `notes/simulations.md`);
2. the **slow start** in 04: block rewards ramp up linearly over the first
   4,320 blocks (30 days), so early blocks mint little whatever their pace.

## 3.5 Fork choice

Nodes follow the valid chain with the most cumulative work that is
consistent with every valid notary checkpoint they know (06). Node count
never matters: there is no voting by nodes.
