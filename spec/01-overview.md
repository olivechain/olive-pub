# 1. Overview and threat model

## 1.1 Goals

1. **No elliptic curves protect coins.** Every output on Olive is a script
   tree whose spending conditions use only hash-based signatures
   (SLH-DSA-SHA2-128s), hash locks and time locks. No public key appears
   on chain before an output is spent, and the key revealed at spend time
   is a hash-based key.
2. **A fair start for Bitcoin holders.** A Bitcoin holder who registers an
   address before the cut-off can claim, one-for-one, the balance that
   address holds at the snapshot. Nothing is minted at genesis. Coins
   nobody registers are never minted to anyone; they fund block rewards.
3. **Bitcoin's monetary shape.** 21,000,000 OLV cap; block rewards halve
   about every four years (smoothly rather than in steps).
4. **Few new trust assumptions.** Security comes from SHA-256d proof of
   work, merge-mined with Bitcoin. Notaries are a temporary safety net with
   a fixed sunset. Registrars are untrusted: everything they publish can
   be checked by anyone.
5. **Conservative engineering.** Bitcoin Core code base, UTXO model,
   Bitcoin's script system minus elliptic-curve operations, no smart
   contracts at launch.

## 1.2 Non-goals

- Protecting coins on Bitcoin itself. Olive is a separate chain; Bitcoin's
  own migration (BIP-360 and later proposals) is independent.
- Ethereum or other chains' holders.
- General-purpose programmability. A later layer may add it.
- Privacy beyond Bitcoin's. Registration publicly links a Bitcoin address
  to an Olive address (05).

## 1.3 Cryptographic primitives

| Use | Primitive | Notes |
|---|---|---|
| Transaction, signet-block and notary signatures | SLH-DSA-SHA2-128s (FIPS 205) | public key 32 bytes, signature 7,856 bytes, NIST security category 1; stateless; up to 2^64 signatures per key |
| Proof of work | SHA-256d over the 80-byte header (own or parent-chain header) | same as Bitcoin |
| Script-tree commitments | BIP-341 tagged hashes (TapLeaf, TapBranch) | as in BIP-360 (P2MR) |
| Transaction and block Merkle trees, txids | SHA-256d | as in Bitcoin |
| Claims and registration commitments | SHA-256 tagged hashes | 05 |

SLH-DSA-SHA2-128s was chosen because its security rests only on properties
of SHA-256 and it has the smallest signatures of the SLH-DSA sets
(SHA2-192s: 16,224 bytes; SHA2-256s: 29,792 bytes). Lattice signatures
(ML-DSA, FN-DSA) are smaller but rest on structured-lattice assumptions,
whose long-term outlook is less certain after recent quantum algorithms
for structured module lattices (asymptotic results that do not break
deployed ML-DSA).

Measured cost of the vendored implementation (phase 2a, portable SHA-256,
one core of an Apple-silicon Mac in a Linux VM, 2026-12-05): key
generation 31 ms, signing 238 ms, verification 0.24 ms. On the same
machine libsecp256k1 verifies a Schnorr signature in 0.016 ms. One
SLH-DSA verification therefore costs about 15 Schnorr verifications, but
per byte of signature it is about eight times cheaper (31 ns against
253 ns per byte), which is what matters for bounding block validation
time (02 §2.4).

## 1.4 Adversaries and assumptions

| Adversary | Capability | What Olive assumes or does |
|---|---|---|
| **Q**: quantum adversary | From an unknown time T_Q, derives a secp256k1 private key from its public key | **A1:** T_Q is later than the registration cut-off. Pre-registrations (path A) are then safe forever. Direct claims (path B) also assume T_Q is later than their end height `H_D`; if a break is shown publicly earlier, the quantum canary ends path B at once (05 §5.8). A silent break before `H_D` can steal unregistered entries with exposed public keys; registration is the protection. |
| Hash attacker (classical or quantum) | Generic attacks on SHA-256 | **A2:** SHA-256 keeps its preimage, second-preimage and collision resistance at the levels SLH-DSA category 1 and Bitcoin assume. Grover's algorithm gives at most a square-root speed-up for preimage search. |
| **M**: miners | Up to a large share of the merge-mining hashrate | Any small proof-of-work chain can be reorganized by a hashrate majority. Notary checkpoints bound how deep a reorganization can reach during the bootstrap period (06); exchanges should wait for a checkpoint. |
| **N**: notaries | Fewer than t of the n notary keys are malicious or compromised | **A3:** with t > n/2, two conflicting checkpoints require at least 2t − n notaries to sign both, which is publicly provable. Notaries cannot produce blocks or censor transactions, and the chain does not stop if they go silent. |
| **R**: registrars | Collect and publish registrations | Untrusted. A registrar can refuse or lose a registration, but cannot forge one: each needs a Bitcoin signature that everyone re-checks when building the genesis block. Holders can register through several registrars, anchor their own, or claim directly after launch. |
| **P**: network | Eclipse, partition, delay | Bitcoin Core's peer-to-peer protections. No node-count voting anywhere in the protocol. |
| Implementation bugs | Consensus failures, crashes | Small, reviewable changes on top of Bitcoin Core; unit, functional and fuzz tests; external audit before mainnet. |

**A4:** Bitcoin's history up to the cut-off block plus a safety margin
(at least 100 confirmations) does not change. The genesis block commits to
the hash of the cut-off block.

## 1.5 Exposure on Olive

Olive outputs commit only to a hash (the script-tree root). A spend reveals
one leaf script, its Merkle path and an SLH-DSA public key and signature.
None of these help a quantum adversary: SLH-DSA is designed to resist
quantum attacks, and the unrevealed leaves stay hidden behind hashes. In
BIP-360's terms, Olive outputs resist both long-exposure attacks (no key at
rest) and short-exposure attacks (a key revealed in the mempool is a
hash-based key).
