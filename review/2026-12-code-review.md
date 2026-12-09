# Code review and audit, December 2026 (phase 7a)

Internal review of everything Olive changes relative to Bitcoin Core v32.1,
before the public testnet. It does not replace the external audit planned
for phase 7; it should make that audit cheaper by removing what an
internal pass can find.

## Summary

| ID | Severity | Area | Finding | Status |
|---|---|---|---|---|
| C-1 | Critical | Olive script | Copying 7,857-byte elements lets a script re-hash them for 2–3 witness bytes each: 7.4 s of validation per MB of witness | **Fixed** (consensus rule) |
| C-2 | Critical | Direct claims | The Bitcoin signature does not commit to the fee; any relay or miner can take a claim as fee | **Fixed** (consensus rule) |
| H-1 | High | Wallet | SLH-DSA keys derive from BIP32 EC keys whose master xpub is stored in clear and exported; one broken EC key yields every SLH-DSA key | **Fixed** after the review (option 2, hash-only key tree; issue 30) |
| H-2 | High (latent) | assumeutxo | Snapshots lack Olive's block-index state; a snapshot node would split | Mitigated; open (issue 18) |
| M-1 | Medium | Notary tools | `notary-sign` signs a blind hash taken from an online node | **Fixed** (new commands); runbook to follow |
| L-1 | Low | Notary P2P | Signatures of a resent checkpoint were checked before the duplicate test | **Fixed** |
| L-2 | Low | Canary | Every canary-shaped output costs an unmetered Schnorr check | **Fixed**: at most one canary output per block, which must be valid |
| L-3 | Low | Mempool | A direct claim's Bitcoin signature is checked before fee checks | Fixed |
| L-4 | Low | Headers sync | AuxPoW proofs enlarge the headers-sync redownload buffer | Fixed (cap); `nMinimumChainWork` at launch |
| L-5 | Low | P2P | 16 MB messages: partial messages can hold ~2 GB across 125 peers | **Fixed**: unrequested inbound messages above 4 MB share 8 slots |
| L-6 | Low | Branding | `CURRENCY_UNIT` is still "BTC" in RPC help and errors | Fixed |
| L-7 | Low | Docs | The vendored SLH-DSA README said the code was unmodified | **Fixed** |

Eleven areas were found sound; they are listed under "Checked and found
sound" below.

## Scope and method

- **Code:** `git diff v32.1 main` over `src/`, without tests and the vendored
  SLH-DSA library: 115 files, about 6,100 added lines. Tests (about 7,700
  added lines) were read where they define behaviour.
- **Areas:** script and signature verification, transaction and block
  validation, adaptive weight limit, ASERT, AuxPoW, emission and releases,
  claims (both paths, canary, Bitcoin signatures), notary checkpoints and
  their P2P relay, mempool and block assembly, block-index storage,
  wallet key derivation and storage, descriptors, PSBT fields, the new RPCs
  and `olive-util` notary tools.
- **Method:** reading the diff with an attacker's questions (who controls
  each input, what it costs them, what it costs a node), checking
  arithmetic bounds, and measuring where cost was in doubt. Measurements
  were taken on the build machine (one core, x86-64 with SHA-NI).
- **Not covered in depth:** the vendored SLH-DSA C code (relied on
  upstream's NIST ACVP results and Olive's own known-answer tests in
  `slhdsa_tests`), the Python tools in `contrib/olive`, the GUI (not built).
  The review was done by one reviewer; findings were not independently
  reproduced by a second person.

## Findings

### C-1 Olive script: hashing cost from copies of large elements

**Problem.** Leaf version 0xc0 raises the stack element limit from 520 to
7,857 bytes so that SLH-DSA signatures fit, and, like tapscript, has no
opcode limit. A script such as

```
OP_3DUP OP_RIPEMD160 OP_DROP OP_RIPEMD160 OP_DROP OP_RIPEMD160 OP_DROP  (repeated)
```

hashes three 7,857-byte elements for every 7 bytes of script. Measured:
**7.4 s per MB of witness** (RIPEMD-160), against 0.48 s with tapscript's
520-byte elements. A block at the 4M floor could take about 30 s to
validate, one at the 16M ceiling about 2 minutes. The transactions are
standard, so they also cost every relaying node about 3 s per 400k-weight
transaction.

**Fix.** In Olive script, opcodes that copy an element (`OP_DUP`, `OP_2DUP`,
`OP_3DUP`, `OP_OVER`, `OP_2OVER`, `OP_PICK`, `OP_TUCK`, `OP_IFDUP` when it
duplicates) fail with `SCRIPT_ERR_OLIVE_LARGE_COPY` if that element is
larger than 520 bytes. Elements can still be moved and consumed. Each large
element is then hashed or compared at most once, so work stays
proportional to witness size. The moving opcodes (`OP_ROLL`, `OP_2ROT`,
`OP_TOALTSTACK`, `OP_FROMALTSTACK`) now move instead of copying. This
gives the same results for every script version, without the copying cost.

A side effect: a signature can no longer be checked twice. The validation
budget already made that pointless.

**Tests:** `olive_script_tests/large_element_copies` covers each copying
opcode at 520 and 521 bytes, the moving opcodes with large elements, and the
attack script. Spec: 02 §2.4.

### C-2 Direct claims: the fee was not signed

**Problem.** A direct claim (spec 05 §5.6) is a transaction whose only
input carries the claim annex with a Bitcoin signature. The signed message
committed to the chain, the Bitcoin script and the Olive destination, but
not to the amount. Nothing else signs the transaction, so anyone who saw a
claim could rebuild it with a smaller output, down to zero. A relaying
node could do this and replace the original through RBF, since the copy
pays a higher fee; a miner could do it directly. Either way, the whole
entry went to the miner as a fee. The destination could not be changed,
but the claim could be wiped out.

**Fix.** The claim message gains a line `Fee: <amount> OLV`, written with
eight decimals. Consensus computes fee = entry amount − output value,
rejects outputs above the entry amount, and verifies the signature over
the message with that fee. `getclaimmessage` and `createdirectclaim` take
the same `fee` argument, which replaces `fee_rate`. By default the fee is
1 sat/vB for a 200-byte Bitcoin signature. To pay a different fee, the
holder signs a new message.

**Tests:** `feature_olive_direct_claims.py` lowers the output of a valid
claim (to 0.001 OLV less, and to zero) and expects `bad-claim-btcsig`. It
also raises the output above the entry and expects `bad-claim-direct-tx`,
and gives another fee to `createdirectclaim`. Unit test: the message format.
Spec: 05 §5.6.

### H-1 Wallet: SLH-DSA keys reduce to the secrecy of EC public keys

**Problem.** Wallet descriptors are `mr(slh(xprv/360h/…/*h))`. Each SLH-DSA
seed is HMAC-SHA512 of a hardened BIP32 child's EC private key
(`SLHKey::FromECKey`). Hardened derivation needs the parent's private key,
and a quantum computer gets that from the parent's public key. The public
form of the descriptor holds the master **xpub**. It is:

- stored unencrypted in `wallet.dat`, even when the wallet is encrypted
  (checked: `strings wallet.dat` shows `mr(slh(tpub…`);
- printed by `listdescriptors` without private keys;
- the usual thing to share for watch-only wallets, coordinators and
  PSBT global xpubs.

So a quantum attacker who obtains a public descriptor, or a stolen
encrypted wallet file, breaks one EC key and derives every SLH-DSA key in
the wallet. Wallet encryption gives no protection against that attacker.
Olive's coins are post-quantum on chain, but the wallet's keys are not.

**Resolution (2026-12-08).** The owner chose option 2. Wallet keys now come
from a hash-only key tree (SLIP-0010-style hardened HMAC chain, no EC step;
spec 02 §2.7 with test vectors), written `olvprv…`, shown in public
descriptors as `olvkey(<key ID>)` and stored in their own encrypted
record. `slh()` refuses EC keys. `wallet_olive.py` checks that an encrypted
wallet file holds neither the key nor its secret bytes.

**Options considered:**

1. Keep BIP32 for paths, but keep EC public keys out of anything stored in
   clear or exported. Store the descriptor in an encrypted record, and give
   watch-only users only the derived SLH-DSA public keys, as
   `deriveolivekeys` already does. This is the smallest change, but
   descriptor tooling expects xpubs, so it would break watch-only and
   coordinator setups that pass descriptors around.
2. Derive SLH-DSA seeds with a hash-only hierarchy (for example
   SLIP-0010-style hardened HMAC chains from a master secret, with no EC
   step). Paths stay, xpubs disappear, and a public descriptor names keys
   by fingerprint only. This is cleaner, but it is a new standard that
   hardware wallets would also have to adopt.
3. Keep the current scheme and document that Olive wallet backups,
   descriptors and xpubs must be treated as secret. This is the cheapest
   option and the weakest one.

Recommendation: option 2 before mainnet, option 1 as a stopgap for the
testnet.

### H-2 assumeutxo snapshots lack Olive block-index state (latent)

**Problem** (already recorded as issue 18; the review confirms it and
adds the notary checkpoints). A node that loads a UTXO snapshot has no
block data below the snapshot. Olive keeps per-block state in the block index, filled in when
blocks are connected:

- the weights of the window behind the adaptive limit (`nWeight`);
- the reward pool (`nRewardPool`);
- the claimed totals and the canary height (`nClaimed*`, `nCanaryHeight`);
- notary checkpoints read from coinbases.

On a snapshot node these are zero below the base, so the first blocks after
it would get the 4M floor as their weight limit. They would also get a
wrong reward pool and wrong team payments. The node would reject valid
blocks and fork off. No Olive network has snapshot data today; only
regtest does, for upstream's tests.

**Mitigation.** `ActivateSnapshot` now refuses snapshots on any network
that uses the reward pool, claims or notaries.

**Remaining:** the weight window still applies on plain regtest. Before
any Olive network ships snapshot data, snapshots must carry this state
(issue 18).

### M-1 Notary signing showed only a hash

**Problem.** The documented workflow was `getcheckpointhash` on an online
node, then `olive-util notary-sign <seed> <hash>` on the signing machine.
The 32-byte hash does not show what it commits to. A compromised or
misconfigured online node could get notaries to sign a checkpoint for
another block, or a sunset (sunsets use their own tagged hash, which looks
identical to the signer).

**Fix.** New commands rebuild the hash on the signing machine and print
what was signed:

- `olive-util notary-sign-checkpoint <seed> <genesis> <height> <block-hash> <prev-cp-hash>`
- `olive-util notary-sign-sunset <seed> <genesis> <height>`

Notaries should check the block hash against sources they trust. The
raw-hash command remains for compatibility; its help now points to the new
ones.

**Remaining:** update the notary runbook in `testnet-launch.md` when
notary keys are collected.

### Low findings

- **L-1 Notary duplicate checks (fixed).** `ProcessNotaryCheckpoint`
  verified 5–7 SLH-DSA signatures (about 1 ms) under `cs_main` before
  noticing that it already held the checkpoint. Peers may resend
  checkpoints without penalty. Exact duplicates are now answered before any
  signature check.
- **L-2 Canary outputs.** Until the canary fires, `BlockFiresCanary`
  verifies a BIP-340 signature for every canary-shaped `OP_RETURN` output
  in a block. These checks are not metered: about 50,000 per 16M block,
  roughly 2 s. That is below Bitcoin's tapscript worst case (80,000
  Schnorr checks per 4M block), but it is free to the attacker. Options:
  accept canaries only in the coinbase or as a transaction's first output,
  or count them as sigops. *Fixed:* a block holds at most one canary output,
  and it must be valid (spec 05 §5.8); the mempool and block assembly
  follow.
- **L-3 Direct claims in the mempool.** `AddClaimCoins` runs the BIP-322
  script check in `PreChecks`, before the fee checks. An invalid claim gets
  its peer disconnected, so the cost is one check per connection. Consider
  moving the check after the fee checks. *Fixed:* the
  mempool adds the claim coins without the signature check and verifies
  the Bitcoin signatures in `PolicyScriptChecks`, after the fee, size and
  package checks (`CheckDirectClaimSignatures`). Block validation is
  unchanged.
- **L-4 AuxPoW in headers sync.** The redownload buffer keeps each
  header's AuxPoW: about 1 kB typically, more if a parent coinbase is
  padded. That costs the attacker proof of work above the minimum chain
  work, which is still zero before launch. Set `nMinimumChainWork` once the
  chain has history, and consider a size cap on AuxPoW coinbases. *Fixed:*
  a new consensus rule limits the parent coinbase to 100,000 bytes
  (serialized without witness; spec 03 §3.3 rule 6, `auxpow-coinbase-too-large`),
  which bounds an AuxPoW at about 102 kB. Setting `nMinimumChainWork` stays
  a launch step (`deployment.md`).
- **L-5 Message size.** `MAX_PROTOCOL_MESSAGE_LENGTH` follows
  `MAX_BLOCK_SERIALIZED_SIZE` (16 MB). Partial messages from 125 inbound
  peers could hold about 2 GB. Consider a lower limit for messages other
  than blocks. *Fixed:* with BIP-324 the message type is encrypted with the
  payload, so a node cannot apply a per-type limit when the length arrives.
  Instead, unrequested inbound messages above Bitcoin's 4 MB limit share
  eight slots across all peers (`LargeMessageSlot`). A ninth such message
  disconnects its peer. Outbound peers, and inbound peers that owe us blocks
  (after R-2 of the second review), are not limited. The worst case is 125 × 4 MB +
  8 × 16 MB for inbound peers, about 630 MB, against about 2 GB before.
- **L-6 Currency unit.** `CURRENCY_UNIT` is still "BTC" (for example "fee
  rate in BTC/kvB"). Changing it touches about 22 functional tests. This
  belongs to the renaming follow-up. *Fixed:* `CURRENCY_UNIT` is "OLV";
  RPC help, errors and GUI units follow (five functional tests needed
  changes, fewer than estimated).
- **L-7 Vendored README (fixed).** It now records the SHA-256 hook added to
  `sha2_256.c`.

### Informational

- **I-1 Performance.** SLH-DSA-SHA2-128s on the build machine: signing
  takes 133 ms and verifying 136 µs. A 16M block of one-input payments has
  about 2,000 signatures, about 0.3 s on one core. There is no signature
  cache for SLH-DSA; the script-execution cache covers transactions already
  validated for the mempool.
- **I-2 Canary semantics.** The canary is a tripwire for whoever is first
  to break the key and wants to warn. An attacker who wants to steal would
  not fire it. Direct claims in the block that fires it are still valid.
  Both behaviours match spec 05, but they are worth stating in user
  documentation.
- **I-3 Regtest claim windows.** `-testclaimwindows` does not check that
  H_D < H_R. This affects regtest only.

## Checked and found sound

- **Signature hash.** Olive script uses its own tag (`OliveSighash`) and
  commits to the genesis hash before the BIP-341 message. Every caller
  sets `m_olive_chain_id`: mempool, block, signet, PSBT, wallet and
  fee bumping. If it is missing, verification fails closed.
- **Validation budget.** Each non-empty signature is charged 7,856 units,
  unknown key versions included, against witness size plus 50. With C-1
  fixed, total verification is bounded by witness bytes.
- **Witness v2 rules.** The control block must have its low bit set, have a
  valid size and at most 128 nodes. The annex is handled as in BIP-341.
  Unknown leaf versions are non-standard. The `OP_SUCCESSx` handling
  excludes 0xf0–0xf2.
- **Claims Merkle proofs.** They match RFC 9162 inclusion verification,
  with tagged leaf and node hashes. The leaf hash binds the entry's index,
  which also keys the claimed marker.
- **Double claims.** Within one block, the marker added after each
  transaction blocks a second claim of the same entry. In the mempool,
  claims of the same entry conflict on the outpoint. On a reorg,
  `DisconnectBlock` removes the marker and leaves the virtual coin absent.
- **Legacy Bitcoin signatures.** The BIP-137 header only selects the key
  encoding. P2SH is accepted only as P2SH-P2WPKH of the recovered key, so a
  key signature cannot claim an arbitrary P2SH entry.
- **Emission, releases and team vesting.** The products stay below 2^63.
  Releases are counted once, at H_D and at H_R. Vesting splits the
  team's amount exactly. The miner, `getblocktemplate` and `ConnectBlock`
  agree.
- **Adaptive weight limit.** It uses the lower median and is checked in
  `ConnectBlock`, where all ancestors are known, and also early when their
  data is present. `nWeight` is persisted.
- **ASERT.** The fixed-point arithmetic cannot overflow for 64-bit times.
  Targets are clamped to [1, powLimit]. Header presync checks the exact
  ASERT target.
- **AuxPoW.** The merged-mining marker must appear exactly once, followed
  by the root. The tree size is a power of two of the branch length (at
  most 30). The slot is fixed by nonce and chain ID. The parent must not be
  merge-mined and must not carry Olive's chain ID. Bitcoin's version bits
  cannot carry chain ID 0x4f4c. Headers are served with their AuxPoW, or
  not at all.
- **Notary equivocation.** It compares signed content, not signatures, so
  re-signing by a different subset of notaries is not mistaken for
  equivocation.
- **Secret keys.** SLH-DSA secret keys are held in secure allocators.
  `notary-keygen` draws 48 bytes from `GetStrongRandBytes`.

## Second review (independent, 2026-12-08)

A reviewer with no part in writing the code went through every change
made after this report (C-1, C-2, the hash-only key tree, and the fixes for
L-2 and L-5). Its findings:

| ID | Severity | Finding | Status |
|---|---|---|---|
| R-1 | High | `OP_IFDUP` on a false, all-zero 7,857-byte element copied and scanned it without pushing anything, for one byte of script: about 3 µs each, 12 s per 4M block | **Fixed**: in Olive script, `OP_IFDUP` fails on any element above 520 bytes before scanning it |
| R-2 | Medium | The eight shared slots for large inbound messages could be held indefinitely by peers that trickle bytes, and honest inbound peers sending requested blocks were then disconnected | **Fixed**: peers that owe us blocks (blocks or block transactions in flight) do not need a slot; the slots cover only unrequested large messages |
| R-3 | Low | All canary signatures of a block were checked before the one-per-block count | **Fixed**: count first, then check the single signature |
| R-4 | Low | Descriptor errors repeated the whole key expression, including an `olvprv` or WIF key | **Fixed**: errors show the first 12 characters only |
| R-5 | Low | Block assembly did not count a canary-shaped coinbase output | **Fixed**: it takes the block's one canary output |
| R-6 | Low/Info | The canary rule applies from genesis, so it must not reach a live claims network as a change | Accepted: no claims network is live; the rule ships with the first one |
| R-7 | Info | Direct claims do not commit to version, lock time or sequence, so their txid is malleable (the payout is not) | Documented (spec 05 §5.6) |
| R-8 | Info | The default claim fee assumes a 200-byte signature | Documented (spec 05 §5.6) |
| R-9 | Info | The Olive master is not covered by HD-seed or `xprv` backups | Documented (spec 02 §2.9.1) |
| R-10 | Info | Some strings holding `olvprv` text are not cleansed | Accepted (as for `xprv` in Bitcoin Core) |
| B-1 | Medium | Benchmarks after R-1: Olive script still allowed Bitcoin's own worst pattern, copying 520-byte elements and hashing them (0.5–0.6 s per MB, about 10 s at the 16M ceiling), and deep `OP_ROLL` (0.23 s per MB) | **Fixed**: hashing (32 + input size) and `OP_PICK`/`OP_ROLL` (depth) draw on the validation budget; worst case now about 6 ms per MB besides signatures (`notes/worst-case-validation.md`) |

The reviewer also flagged, without fully tracing it, that `headers` messages
of merge-mined blocks can exceed 4 MB from inbound peers, and would then use
the unrequested slots (issue 31, with L-4). It confirmed as sound:

- **Interpreter.** The moving opcodes keep their behaviour for every
  script version.
- **Claims.** The direct-claim fee checks.
- **Key tree.** Domain separation, hardened-only derivation, canonical
  encoding and key IDs.
- **Wallet.** Encryption, decryption checks, loading and imports.
- **Slot accounting.** No slot leaks or double releases on any path.
- **Snapshot guard and notary.** The snapshot guard, the notary duplicate
  check and the notary signing commands.

## Third review (independent, 2026-12-08, phase 7b)

An independent reviewer read the code added since the second review: the
fast-start snapshots with Olive state (issue 18), the canary reward
(issue 23), the growth cap of the weight limit (issue 29), the AuxPoW
coinbase cap (L-4) and the mempool order of direct-claim signatures (L-3).
It reproduced S-1 and S-2 with scratch functional tests.

| ID | Severity | Finding | Status |
|---|---|---|---|
| S-1 | High | `nWeightLimit` was written to the block index database but not loaded back. After a restart, a snapshot node recomputed the window's limits from unknown weights (0), so its growth cap fell to the floor and it rejected valid heavy blocks: a chain split that outlasted background validation (`BLOCK_FAILED_VALID`) | Fixed |
| S-2 | High | A canary output placed in the coinbase was valid and paid the reward, but the coin statistics index and the block assembler looked for it only outside the coinbase: `-coinstatsindex` nodes aborted on an assertion (remotely, once any canary signature is public) | Fixed |
| S-3 | Low | The snapshot's notary checkpoint was not committed by the chain parameters (a snapshot could drop it or carry an older one), and seeding skipped the equivocation, sunset, sequence and rule 2 checks | Fixed |
| S-4 | Info | If the canary payout script equals the team output script, one coinbase output could satisfy both payments | Fixed |
| S-5 | Info | Block index format changed (`nWeightLimit`) without migration | Accepted before launch: `-reindex` for older data directories |
| S-6 | Info | `dumptxoutset` on a node still validating its own snapshot wrote an incomplete Olive state; a code comment called the AuxPoW cap "rule 1a" | Fixed |

**Fixes.**

- **S-1:** `LoadBlockIndexGuts` loads `nWeightLimit`. `GetBlockWeightLimit`
  keeps a computed limit only when every weight it used is known (no block
  weighs 0); a limit below a snapshot's window comes from the database or
  the snapshot, never from a guess. `feature_olive_assumeutxo.py` now
  restarts the snapshot node before background validation, with heavy
  blocks that move the cap above the floor, and checks the limit.
- **S-2:** consensus rule: the coinbase may not hold a canary output
  (`bad-cb-canary-output`, spec 05 §5.8); the canary is published in an
  ordinary transaction. Tested in `feature_olive_direct_claims.py`.
- **S-3:** `AssumeutxoData::olive_notary_hash` commits to the checkpoint
  (height, block hash, previous checkpoint hash; zero if none), and
  `loadtxoutset` refuses a snapshot whose checkpoint does not match.
  Seeding follows `ProcessNotaryCheckpoint`'s gating; a checkpoint that a
  known header conflicts with is not seeded and is left to arrive by
  relay. `dumptxoutset` reports `olive_notary_hash`.
- **S-4:** the team payment check does not count the canary amount when
  both go to the same script.
- **S-6:** `dumptxoutset` refuses while a snapshot is unvalidated.

**Found while fixing S-1.** Once limits computed from unknown weights were
no longer kept, the fill-in of missing limits, which called itself for
each uncomputed ancestor, took exponential time on chains with unknown
weights (`miner_tests` hung). It now computes the missing limits oldest
first, each from the one before, with no recursion; the new fuzz target
`olive_weight_limit` checks the result against the spec formula in any
query order.

**Checked and found sound by the reviewer:** the snapshot state covers
everything later blocks read (weights and limits of the window, the pool,
the claims totals and values at H_D/H_R, the canary height); hash before
shape checks; background validation recomputes every applied field;
state survives an unclean shutdown after `loadtxoutset`; growth-cap
arithmetic matches the spec with no overflow and shallow recursion, and
is fork-consistent; all weight-limit callers hold `cs_main` and arrival
checks run only with complete data; canary reward accounting (never more
than the pool after the subsidy, consistent "first fires", reorgs,
payout commitment, exact shape check); the deferred direct-claim
signature check on single, package, test-accept, reorg and reload paths;
the AuxPoW cap measurement; the new regtest options.

New fuzz targets: `olive_canary_payout`, `olive_snapshot_metadata` and
`olive_weight_limit` (the memoized limit against the spec formula), in
`src/test/fuzz/olive_snapshot_canary.cpp`; each ran 15 minutes with no
findings (1.9 M, 5.8 M and 3.8 M runs).

## Change after the third review (2026-12-08, while writing the paper)

| ID | Area | Issue | Status |
|---|---|---|---|
| P-1 | Olive script | The validation budget charged 7,856 for every non-empty signature, also under unknown key versions (the BIP-342 order). A scheme with shorter signatures, the reason the key version byte exists (NIST SP 800-230), could then never be added by key version: its signature cannot pay 7,856 from its own witness, and a soft fork can add a charge but not remove one. | **Fixed**: unknown key versions are not charged (they verify nothing); version `0x00` is charged as before. `EvalChecksigOlive`, `olive_script_tests` (`upgradable` cases, `validation_budget`), spec 02 §2.4. |

This is a consensus change made after the three review rounds. It only
removes a charge on a branch that does no work, so it cannot add
validation cost. Reviewed and accepted by the owner on 2026-12-08; it has
not been through an outside review. Unit
tests (389 suites) and the Olive functional tests pass.

## Changes made in this phase

- `src/script/interpreter.cpp`, `script_error.{h,cpp}`: C-1.
- `src/claims_bitcoin.{h,cpp}`, `src/validation.cpp` (`AddClaimCoins`),
  `src/rpc/blockchain.cpp`, `src/rpc/client.cpp`: C-2.
- `src/validation.cpp`: snapshot guard (H-2) and the notary duplicate
  check (L-1).
- `src/bitcoin-util.cpp`: `notary-sign-checkpoint` and
  `notary-sign-sunset` (M-1).
- Tests: `olive_script_tests`, `olive_claims_bitcoin_tests`,
  `feature_olive_direct_claims.py`, `feature_olive_notary.py`.
- Specs: 02 §2.4 (copy rule) and 05 §5.6 (fee line, rules 4–5, RPCs).

## Next steps

1. ~~Owner decision on H-1 (issue 30).~~ Done: hash-only key tree.
2. ~~Snapshot format with Olive state (issue 18).~~ Done, reviewed in the
   third review below.
3. ~~The Low findings (issue 31).~~ Done.
4. External audit (phase 7): give the auditors this report, the specs, and
   the fuzz targets in `src/test/fuzz/olive.cpp`. Ask them to cover the
   vendored SLH-DSA code and the `contrib/olive` tools, which this pass did
   not cover in depth.
