# 6. Notary checkpoints (phase 3)

## 6.1 Purpose

While Olive's merged-mining hashrate is small, a miner with more hashrate
than the rest of the network could rewrite recent history (Namecoin's
early years, CoiledCoin and Bitcoin Gold show the risk). Notary
checkpoints limit how far back such a rewrite can reach during the
bootstrap period. They are a temporary safety net, not a consensus
mechanism: blocks are still produced and ordered by proof of work, the
chain does not stop if notaries go silent, and the rule switches off for
good at a fixed height.

## 6.2 Notary set

- n notaries, each with an SLH-DSA-SHA2-128s key; the n public keys and
  the threshold t are fixed in the chain parameters: t = 5 of n = 7, each
  key on a dedicated signing machine. Notaries have no role in claims and
  cannot end direct claims (05 §5.8).
- **Who holds the keys (decided):** at launch, all seven keys are held by
  the project owner in separate places, and the release notes say so
  openly. As soon as independent parties or merge-mining pools are
  willing, a release moves to a mixed set: the owner keeps 3 keys and 4
  independent parties hold one each, threshold 5, so that neither side can
  certify alone. See `../notes/notaries.md`.
- Safety: two conflicting checkpoints need at least 2t − n = 3 notaries to
  sign both, which is publicly provable. Liveness: checkpoints keep coming
  while at least 5 notaries are online, so 2 can be lost.
- The set changes only with a software release. A node that does not
  know a new key simply ignores checkpoints signed with it, which removes
  a constraint and never adds one.

## 6.3 Checkpoint format

Every K = 36 blocks (about 6 hours), once block h (a multiple of K) has at
least 6 confirmations on the chain a notary sees as best, the notary
signs:

```
cp_hash = TaggedHash("OLV/checkpoint",
                     genesis_hash ‖ ser32(h) ‖ block_hash(h) ‖ prev_cp_hash)
```

with context string `OLV/notary/1`. `prev_cp_hash` is the `cp_hash` of
the previous checkpoint (all zeros for the first), so checkpoints form a
single sequence. A **checkpoint** is `(h, block_hash, prev_cp_hash,
signer bitmap (1 byte), t signatures)`, about 39 KB for t = 5. It is
valid if at least t distinct notaries in the bitmap signed `cp_hash`.

## 6.4 Distribution

- **Peer to peer:** a new message `checkpoint`, relayed like a block
  announcement; nodes keep every valid checkpoint they have seen.
- **In blocks:** miners include each new checkpoint once, in an
  `OP_RETURN` output of a coinbase (`"OLV" ‖ 0x03 ‖ checkpoint`). This is
  policy, not consensus: making it mandatory would let notaries stop the
  chain by not signing. Including checkpoints in blocks means a node
  syncing from scratch learns them from the chain itself. At t = 5, one
  checkpoint every 36 blocks costs under 0.03% of block weight.

## 6.5 Enforcement

A node that knows a valid checkpoint for height h with block hash B:

1. rejects any block at height h whose hash is not B, together with all
   of its descendants;
2. if its active chain conflicts, invalidates the conflicting branch and
   switches to the most-work valid chain containing B, as soon as it has
   that chain;
3. accepts a checkpoint only if its `prev_cp_hash` matches the latest
   checkpoint it already knows, or it is the first one.

Between checkpoints, ordinary most-work fork choice applies. A
reorganization can therefore reach back at most to the latest
checkpoint: about K + 6 = 42 blocks, typically less.

## 6.6 Equivocation

Two valid checkpoints with the same `prev_cp_hash` (or the same height)
but different contents prove that at least 2t − n notaries signed both. A
node that sees such a pair:

- stops enforcing checkpoints from that point on, falls back to pure
  most-work fork choice, and stays on its current chain unless more work
  appears elsewhere;
- logs a prominent warning and reports it through RPC
  (`getblockchaininfo` warnings);
- relays both checkpoints, so every node learns of the equivocation.

Equivocation is then a public, permanent record of misbehaviour by the
signers involved.

## 6.7 Bitcoin anchoring

Once a day, the notaries publish the latest `cp_hash` in a Bitcoin
transaction: `OP_RETURN "OLV" ‖ 0x04 ‖ cp_hash ‖ ser32(h)`. This is not
needed for consensus (Olive nodes do not run Bitcoin nodes). It gives
every checkpoint a public timestamp that no one can backdate, lets anyone
check years later which Olive chain the notaries had certified at a
given Bitcoin height, and makes equivocation provable from Bitcoin data
alone.

## 6.8 Sunset

Checkpoint enforcement ends for good at the first of:

- Olive height **210,240** (about four years), fixed in the code; or
- a valid **sunset message**, `TaggedHash("OLV/sunset", genesis_hash ‖
  ser32(h))` signed by t notaries, which ends enforcement at height h.

Notaries can only shorten their own role. Nothing can extend it except a
new software release that users choose to run.

**After the sunset**, Olive follows Bitcoin Core's current practice: no
checkpoints of any kind, only a minimum-chain-work value and an
`assumevalid` block hash updated in each release, which protect new nodes
during initial sync without overriding proof of work. An early sunset triggered
by hashrate (Olive's difficulty staying above a set fraction of the parent
chain's) was considered and is not proposed: a miner could raise its
hashrate briefly to trigger the sunset and then attack.

## 6.9 Implementation (phase 3g)

- `src/notary.*`: `NotaryCheckpoint` and `NotarySunset` (serialization,
  `cp_hash`, sunset hash), signature checks under the context
  `OLV/notary/1`, the coinbase output (`OP_RETURN` push of `"OLV" 0x03 ‖
  checkpoint`) and its parser. Signatures are listed in the order of the
  bitmap; a bitmap bit beyond the number of notaries is invalid.
- `Consensus::Params`: `notary_pubkeys` (empty: no checkpoints),
  `notary_threshold` (5), `notary_interval` (36), `notary_sunset_height`
  (210,240). **No network has notary keys yet**: they are added when the
  owner creates them (open issue 21). Regtest with `-test=notary` uses
  seven public test keys (seeds of 48 bytes of 1…7), for tests only.
- `ChainstateManager::ProcessNotaryCheckpoint` applies 6.5 and 6.6: rule 3
  (the next checkpoint of the sequence; others are `out-of-order`), rule 1
  in `ContextualCheckBlockHeader` (`checkpoint-mismatch` for a header whose
  chain does not contain the latest checkpoint at or below its height),
  rule 2 (every known block at the checkpointed height with another hash
  is invalidated with its descendants, then the best chain is activated),
  and equivocation (two valid checkpoints for the same height or the same
  previous checkpoint: enforcement stops for good, a node warning is set,
  and the flag is stored).
- Accepted checkpoints, the equivocation flag and the sunset height are
  kept in the block index database and reloaded at startup; `-reindex`
  relearns checkpoints from the coinbases.
- Miners include the latest accepted checkpoint not yet seen in a
  connected coinbase, with room reserved in the block template. Nodes
  process checkpoints found in connected coinbases after the chain is
  activated.
- RPC: `getnotaryinfo`, `submitcheckpoint`, `submitnotarysunset`; on
  regtest with `-test=notary`, the hidden `createnotarycheckpoint` and
  `createnotarysunset` sign with the test keys.
- P2P (second part): the `checkpoint` message carries one serialized
  checkpoint. A node relays each checkpoint it accepts to all peers, and
  both checkpoints of an equivocation; a new peer is sent the latest
  checkpoint (and the equivocation pair, if any). An invalid checkpoint
  counts as misbehaviour; out-of-order or inactive ones are ignored. A node
  that syncs from scratch learns checkpoints from the coinbases of the
  chain it connects, and the latest one from its peers: if a heavier
  conflicting chain is offered, the coinbase carrying the latest
  checkpoint may never be connected, so the P2P message is what brings it.
- After an equivocation, the blocks that were invalidated only because of
  checkpoints (recorded in the block index database) get their failure
  flags reset, so most-work fork choice applies to them again.
- Notary tools (second part): `olive-util notary-keygen` (prints a new
  48-byte secret seed and the public key), `notary-pubkey <seed-file>`,
  `notary-sign-checkpoint <seed-file> <genesis> <height> <block-hash>
  <prev-cp-hash>` and `notary-sign-sunset <seed-file> <genesis> <height>`.
  The signing commands rebuild the hash from what is signed and print it
  with the signature; notaries check the block hash against sources they
  trust, and the hash against the coordinator's (`getcheckpointhash`,
  `getsunsethash`). The coordinator builds the message from the signatures
  (`combinecheckpoint`, `combinesunset`) and submits it. Seeds stay on the
  notaries' machines. (`notary-sign <seed-file> <hash>` signs a raw hash;
  it shows nothing of what the hash commits to, so it is kept only for
  compatibility: audit 2026-12, M-1.)
- Not yet: Bitcoin anchoring (6.7, a notary-side tool for the daily
  `OP_RETURN` transaction), and automatic signing (6.10 recommends that
  signing machines sign automatically for their own node's best chain).
- Tests: `olive_notary_tests` and `feature_olive_notary.py` (also relay, `-reindex`, the tools, and the reset after an equivocation).

## 6.10 Operational guidance

- Exchanges and other services SHOULD credit deposits only when the block
  is covered by a checkpoint and has the usual number of confirmations.
- Notary signing machines SHOULD sign automatically, only for the chain
  their own fully validating node considers best, and SHOULD refuse to
  sign a checkpoint that would reorganize more than a few blocks without
  a human decision.
