# Olive protocol specification (phase 0)

Version 0.3, December 2026, as implemented in the Olive prototype. Status: **prototype specification.**
Nothing here is final until it is implemented, tested and reviewed;
consensus code also needs an external audit before mainnet.

Olive (ticker OLV) is a post-quantum chain for Bitcoin holders: a fork of
Bitcoin Core v32.1 in which every spend is authorized by hash-based
signatures (SLH-DSA-SHA2-128s, NIST FIPS 205), Bitcoin balances are
mirrored by registration and claim, supply is capped at 21 million, and
blocks are secured by SHA-256d proof of work merge-mined with Bitcoin,
with temporary notary checkpoints during the bootstrap period.

## Documents

| File | Contents | Implemented in |
|---|---|---|
| [01-overview.md](01-overview.md) | Goals, non-goals, threat model, security assumptions | — |
| [02-transactions.md](02-transactions.md) | Output types, script-tree outputs, SLH-DSA opcodes, signature hash, validation cost, wallet keys | phase 2b |
| [03-consensus.md](03-consensus.md) | Block timing, proof of work, merged mining (AuxPoW), difficulty (ASERT), block limits | phase 3 |
| [04-emission.md](04-emission.md) | Supply, emission formula, slow start, team share, worked examples | phase 3 |
| [05-registration-and-claims.md](05-registration-and-claims.md) | Snapshot, pre-registration and direct claims, quantum canary, unclaimed balances | phase 4 |
| [06-notary-checkpoints.md](06-notary-checkpoints.md) | Notary set, checkpoint format and enforcement, Bitcoin anchoring, sunset | phase 3 |
| [07-parameters.md](07-parameters.md) | Every parameter with its value and status, and the open questions for the owner | — |

`contrib/olive/emission.py` reproduces the numbers in 04-emission.md. Deployment-time variables
are listed in [../deployment.md](../deployment.md); research notes are in [../design-notes/](../design-notes/).

## Conventions

- MUST, MUST NOT, SHOULD and MAY are used as in RFC 2119.
- Amounts are in satoshis (1 OLV = 10^8 sat) unless an OLV unit is shown.
- "Bitcoin" means Bitcoin mainnet. Heights are block heights.
- `TaggedHash(tag, x)` = SHA256(SHA256(tag) ‖ SHA256(tag) ‖ x), as in BIP-340.
- Integers are serialized little-endian unless stated; `ser()` is Bitcoin's
  serialization (compact-size length prefix for byte strings).
- Status labels in 07-parameters.md: **decided** (agreed by the owner before
  this draft), **proposed** (this draft's recommendation), **open** (needs an
  owner decision).

## Changes in draft 0.2 (owner decisions of 2026-12-06)

1. **Hybrid claims** (05): every snapshot balance is reserved at genesis.
   Holders can pre-register before the cut-off (path A, safe against a
   later quantum break) or claim directly after launch with a Bitcoin
   signature (path B) until a fixed height. Path B ends early only if
   someone publishes a signature for a key with no known private key (the
   quantum canary); no person or key can end it.
2. **Team paid from unclaimed balances** (04): no share of block rewards
   by default; a percentage of released unclaimed balances, capped (5% of
   supply proposed) and vested over four years.
3. **Decided:** 16M weight-unit blocks, first registration wins, legacy
   message signatures accepted for single-key addresses.
4. **Consequence to review:** with every balance reserved, block rewards
   are small (about 2 OLV) until direct claims end (04 §4.5).
5. **Later on 2026-12-06:** direct claims last one year; adaptive block
   weight limit between 4M and 16M (03 §3.1.1); half of each block's fees
   go into the reward pool (04 §4.6); notary keys held by the owner at
   launch, then a mixed 3 + 4 set, then Bitcoin's current practice after
   the sunset (06).

## Refinements made in draft 0.1

1. Claims are reserved at genesis rather than paid from the same
   remainder as block rewards (04).
2. Exact integer emission rule with a 30-day slow start (04).
3. Single-leaf script trees execute their script (02); BIP-360 treats
   them as anyone-can-spend.
4. Network magic "Ol"/"Ot"/"Or" and bech32 prefixes `ol`/`tol` (addresses
   `ol1z…`).

## Note on this public copy

This specification is published as written in the development repository.
Mentions of `deployment.md`, `phase1.md`, `open-issues.md`, numbered open
issues and source files (`src/...`, `test/...`) refer to that repository,
which is not public. The specification itself is complete without them.
