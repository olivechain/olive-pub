# 2. Transactions and signatures (phase 2b)

## 2.1 Activation

All rules in this section form one buried deployment, `pqonly`.

| Network | `pqonly` active from |
|---|---|
| main, testnet3, testnet4, signet | height 1 (the genesis block has no spendable outputs) |
| regtest | disabled by default; tests enable it with `-testactivationheight=pqonly@<height>` |

Keeping it off by default on regtest keeps Bitcoin Core's functional test
suite usable as a regression baseline while Olive's own tests switch it on.
Before activation, regtest behaves like Bitcoin.

## 2.2 Allowed outputs

After activation, the scriptPubKey of every new output, coinbase outputs
included, MUST be one of:

1. **Olive script-tree output**: `OP_2 <32 bytes>`, i.e. witness version 2
   with a 32-byte program (the script-tree root, 2.3);
2. **Null data**: any script whose first byte is `OP_RETURN` (provably
   unspendable, never enters the UTXO set).

Every other scriptPubKey is consensus-invalid: P2PK, P2PKH, P2SH, P2WPKH,
P2WSH, P2TR, bare scripts, other witness versions, and witness version 2
with a program length other than 32. Because no elliptic-curve output can
be created, none can ever be spent on main, test or signet, and the
elliptic-curve opcodes need no special handling outside the leaf scripts.

Upgrades stay possible inside version 2: unknown leaf versions and
`OP_SUCCESSx` opcodes succeed (2.4), so new spending rules can be added by
soft fork. A new output type would need a coordinated upgrade.

## 2.3 Script-tree outputs

The output construction follows BIP-360 (Pay-to-Merkle-Root, P2MR):

- Leaf hash: `TaggedHash("TapLeaf", leaf_version ‖ ser(script))`.
- Branch hash: `TaggedHash("TapBranch", min(a, b) ‖ max(a, b))`, children
  ordered lexicographically.
- The witness program is the root itself: no internal key and no tweak.
- Addresses: bech32m with prefix `ol` (main), `tol` (test networks) and
  `bcrt` (regtest). Witness version 2 encodes as `z`, so mainnet addresses
  start with `ol1z`.

**Spending.** The witness stack is `[inputs…, script, control block]`,
with an optional annex last (first byte `0x50`) as in BIP-341.

1. Fail if fewer than two elements remain after removing the annex.
2. The control block has length 1 + 32m with 0 ≤ m ≤ 128. Its first
   byte's high seven bits (`c[0] & 0xfe`) are the leaf version; the low
   bit MUST be 1. The remaining bytes are the m sibling hashes.
3. Compute the leaf hash of `script` and hash up the path with TapBranch.
   Fail if the result differs from the witness program.
4. Execute `script` under the rules for its leaf version, with the
   remaining elements as the initial stack.

**Difference from BIP-360:** when m = 0 (a tree with one leaf), Olive
executes the script. BIP-360 instead lets a depth-0 tree be spent without
running its script, to discourage single-leaf elliptic-curve outputs.
Olive has no elliptic-curve leaves, so that reason does not apply, and the
common single-key wallet saves 32 bytes per input.

## 2.4 Leaf version 0xc0: Olive script

Leaf version `0xc0` runs BIP-342 tapscript with the following changes. All
other leaf versions succeed unconditionally and are non-standard.

**Removed (the script fails if executed):** `OP_CHECKSIG`,
`OP_CHECKSIGVERIFY`, `OP_CHECKSIGADD`. (`OP_CHECKMULTISIG` and
`OP_CHECKMULTISIGVERIFY` already fail in tapscript.)

**Added**, taking three of tapscript's `OP_SUCCESSx` code points
(provisional numbers):

| Opcode | Byte | Stack in → out | Behaviour |
|---|---|---|---|
| `OP_CHECKSIGSLHDSA` | `0xf0` | sig pubkey → result | Verify an SLH-DSA signature. Pushes 1 if valid; pushes 0 if `sig` is empty. |
| `OP_CHECKSIGSLHDSAVERIFY` | `0xf1` | sig pubkey → (nothing) | As above, then `OP_VERIFY` (an empty signature fails). |
| `OP_CHECKSIGSLHDSAADD` | `0xf2` | sig n pubkey → n or n+1 | For k-of-n multisig, like `OP_CHECKSIGADD`: `n` is a number of at most 4 bytes; pushes n+1 for a valid signature and n for an empty one. |

Rules shared by the three opcodes:

- `pubkey` is a key version byte followed by the key. Version `0x00`
  (SLH-DSA-SHA2-128s) has a 32-byte key, so the element is 33 bytes. Any
  other version byte makes the check succeed without verification and
  without a charge to the validation budget, so that a smaller
  standardized SLH-DSA set (for example from NIST SP 800-230) can be added
  later by soft fork, with a charge that fits its own signature size; such
  keys are non-standard until then. A version `0x00` element of the wrong
  size fails the script.
- `sig` is empty, or 7,856 bytes (hash type `SIGHASH_DEFAULT`), or 7,857
  bytes whose last byte is the hash type. The allowed hash types are those
  of BIP-341 (`0x01`, `0x02`, `0x03`, `0x81`, `0x82`, `0x83`); `0x00` MUST
  NOT be given explicitly. Any other size or hash type fails the script.
- A non-empty signature that does not verify fails the script (no
  "false" result), as in BIP-342.
- Verification is `slhdsa::Verify(sig[0:7856], sighash, ctx, pubkey)` with
  context string `ctx = "OLV/tx/1"` (8 ASCII bytes) and `sighash` from 2.5.

**Stack element size.** Tapscript keeps Bitcoin's 520-byte limit on stack
elements, which a 7,856-byte signature cannot meet. In leaf version 0xc0
the limit is raised to **7,857 bytes**, for both the initial stack and
push opcodes. The 1,000-element stack limit is unchanged.

**No copies of large elements.** Tapscript has no opcode limit, so a
script that copies an element and hashes the copy, again and again, does
work proportional to the element's size for every few bytes of script.
With 7,857-byte elements that is about 2,600 hashed bytes per witness byte
(audit 2026-12, finding C-1: 7.4 s of validation per MB of witness). In
leaf version 0xc0, an opcode that copies a stack element fails the script
if that element is larger than 520 bytes: `OP_DUP`, `OP_2DUP`, `OP_3DUP`,
`OP_OVER`, `OP_2OVER`, `OP_PICK`, `OP_TUCK`, and `OP_IFDUP` when it
duplicates. Opcodes that move or consume elements (`OP_ROLL`, `OP_ROT`,
`OP_2ROT`, `OP_SWAP`, `OP_TOALTSTACK`, …) are unaffected. Each large
element is then hashed or compared at most once, so the work of a script
stays proportional to its witness size. A signature cannot be checked
twice; each check needs its own signature in the witness.
`OP_IFDUP` fails on an element larger than 520 bytes even when it is
false, so it cannot rescan one for a byte of script (second review, R-1).

**Hashing and deep stack access are budgeted.** In leaf version 0xc0 the
hash opcodes (`OP_RIPEMD160`, `OP_SHA1`, `OP_SHA256`, `OP_HASH160`,
`OP_HASH256`) charge 32 + the size of the hashed element to the validation
budget (witness size + 50, the budget that also pays 7,856 per signature
check), and `OP_PICK` and `OP_ROLL` charge their depth. A script that runs
out of budget fails (`SCRIPT_ERR_TAPSCRIPT_VALIDATION_WEIGHT`). This keeps
the bytes hashed and the stack entries moved below the witness size: the
worst case falls from about 0.6 s to about 6 ms per MB of witness
(`notes/worst-case-validation.md`). A hash lock on a 32-byte preimage
costs 64.

**Validation budget.** As in BIP-342, each input starts with a budget of
50 + (serialized size of its witness). Each executed SLH-DSA opcode with
a non-empty signature under key version `0x00` subtracts **7,856**; the
script fails if the budget goes negative. The charge comes before the key
and the signature size are checked, so any non-empty signature under
version `0x00` costs a full verification, and a short one fails unless
the witness carries other bytes to pay for it. Unknown key versions are
not charged: they verify nothing, and a charge of 7,856 could not be paid
by a scheme with shorter signatures (a soft fork can add a charge for a
new version but cannot remove one; changed 2026-12-08, before this rule
was the BIP-342 order, which charged unknown versions too). Every verification must therefore be paid for by a
signature's worth of witness bytes, which bounds a block at 16,000,000
weight units to about 2,000 verifications: about 0.5 s on one
Apple-silicon core with the current portable code, and less with Bitcoin
Core's parallel script checking. For comparison, Bitcoin's worst case
under the BIP-342 budget, about 80,000 Schnorr verifications in a
4,000,000-weight block, takes about 1.3 s on the same core.

## 2.5 Signature hash

The message signed is a 32-byte hash:

```
sighash = TaggedHash("OliveSighash",
                     genesis_hash ‖ 0x00 ‖ SigMsg(hash_type, ext_flag = 1) ‖ ext)
```

- `genesis_hash` (32 bytes, internal byte order) identifies the network,
  so a signature for one Olive network or a future fork of it never
  verifies on another.
- `0x00` is the epoch byte, and `SigMsg` is BIP-341's common signature
  message with all of its fields (spend type, amounts and scriptPubKeys of
  all inputs, outputs according to the hash type, annex hash).
- `ext` is BIP-342's extension: `tapleaf_hash ‖ key_version (0x00) ‖
  codesep_pos`.

The FIPS 205 context string `OLV/tx/1` separates Olive transactions from
every other use of SLH-DSA, including a future Bitcoin soft fork that
might use the same keys; the genesis hash separates Olive networks from
each other. Signatures made outside scripts use their own context
strings, such as `OLV/notary/1` for notary checkpoints (06).

## 2.6 Transaction size and block capacity

A one-input, two-output payment with a single-key leaf:

| Part | Bytes | Weight units |
|---|---|---|
| Non-witness data (version, outpoint, sequence, 2 outputs of 43 bytes, locktime, counts) | 137 | 548 |
| Witness: marker and flag, item count, signature (7,856 + 3), leaf script `<33-byte versioned key> OP_CHECKSIGSLHDSA` (35 + 1), control block (1 + 1) | 7,900 | 7,900 |
| **Total** | 8,037 | 8,448 (2,112 vbytes) |

At 4,000,000 weight units (Bitcoin's limit) a block holds about 470 such
payments (0.8 per second); at the proposed 16,000,000, about 1,890 (3.2
per second). The witness discount is kept: witness data does not grow the
UTXO set, which is the reason for the discount in Bitcoin as well.

**Policy defaults** (not consensus): Bitcoin Core's standardness rules
adapted to Olive outputs; a dust threshold recomputed from the size of an
SLH-DSA input (about 2,015 vbytes; with the 43-byte output, 6,174 sat at
3 sat/vB); and a
maximum standard transaction weight of 400,000 (about 49 inputs), which
could be raised for consolidations.

## 2.7 Wallet keys

- **Key generation.** `slhdsa::KeyGenFromSeed` takes 48 bytes (SK.seed,
  SK.prf, PK.seed). Wallets derive them from a **hash-only key tree**, with
  no elliptic-curve step anywhere (audit 2026-12, H-1: the earlier scheme
  took each key from a BIP-32 EC private key, so anyone who obtained an
  `xpub` above it, for example from a public descriptor or an encrypted
  wallet file, and broke that one EC key with a quantum computer could
  derive every SLH-DSA key). The tree follows SLIP-0010's hardened
  derivation, with HMAC outputs used directly:

  ```
  master:   I = HMAC-SHA512(key = "Olive SLH-DSA seed v1", data = seed)   (seed: 16-64 bytes)
            k = I[0:32], c = I[32:64]
  child i:  i >= 2^31 (hardened only; there is no other kind)
            I = HMAC-SHA512(key = c_parent, data = 0x00 || k_parent || ser32(i))
            k_i = I[0:32], c_i = I[32:64]
  SLH-DSA key of a node:
            seed48 = HMAC-SHA512(key = "Olive SLH-DSA keygen", data = k)[0:48]
            (SK.seed, SK.prf, PK.seed) = seed48[0:16], [16:32], [32:48]
  key ID:   TaggedHash("Olive/keyid", k || c); fingerprint = key ID[0:4]
  ```

  `ser32` is big-endian, as in BIP-32. The key ID and fingerprint are
  hashes of the node's secret, so they identify a key without helping
  anyone derive it; they replace BIP-32's hash of a public key in
  descriptors and key origins.

  **Extended keys** are written `olvprv` (main network) or `tolvprv` (test
  networks) followed by Base58Check of 73 bytes: `c ‖ k ‖ depth (1) ‖
  parent fingerprint (4) ‖ child number (4)`. A master has depth 0, no
  parent and child number 0; any other key has a hardened child number.
  Only the canonical encoding is accepted. There is no extended public
  key: hash-based keys have no public derivation.

  **Test vectors** (also checked against the independent Python
  implementation in `test/functional/test_framework/olive_keys.py`):

  | Input | Output |
  |---|---|
  | seed `000102…0f`, master key ID | `474a5635a865d2929e50c44a85ff163f4ff092c9c4bdda28080a9562d8c07500` (as printed, byte-reversed) |
  | same, master | `olvprv2kxniwvCzTZrhdh4QXvYvdKN8m7SGVrJtN1ioXuY7GWL2HoU6LJWaJcjFshiC7U6bqeiRzeXXV1PPCShy7LsCxqgf2XfBHZHjozxKmxxLi` |
  | same, `m/360h` | `olvprv9yVtUJmBH62S5mThaWtbG9c2sfNG6P2FVuKd7vi1u7cZNPVnd7xpRWckjWF3pt9xF7FiDwDsFhH3w48zD9QWY19EeeVDQTP3BQ4oG9GmZ` |
  | same, SLH-DSA key of `m/360h/1h/0h/0h/0h` | `00065622c9ee740a6ed9693b6b8c7284dd7ad38f49c256de0968f5105be5c4eac3` |
  | seed `01…01` (32 bytes), SLH-DSA key of the master | `00b0503ee8ff262d9961273521cd918a988515fbde8ddc746b197669540460debe` |

  Wallets keep their own Olive master, drawn from 32 random bytes, apart
  from any EC keys of the same wallet. A wallet that backs up a BIP-39
  mnemonic uses the BIP-39 seed as `seed`; the different HMAC key makes the
  Olive tree independent of the BIP-32 tree of the same mnemonic, so
  nothing exposed on the Bitcoin side (account `xpub`s, for example)
  touches Olive keys.
- **Recovery phrase (2.7.1).** A wallet with private keys is made from a
  24-word recovery phrase: BIP-39 with the English word list (2,048 words,
  SHA-256 of the list `2f5eed53a4727b4bf8880d8f3f199efc90e58503646d9ff8eff3a2ed3b24dbda`),
  256 bits of fresh entropy and an 8-bit checksum. The 64-byte BIP-39 seed,
  `PBKDF2-HMAC-SHA512(phrase, "mnemonic" || passphrase, 2048 iterations)`,
  is the `seed` of the Olive tree above and also the seed of the wallet's
  BIP-32 tree; the two use different HMAC keys and are independent. The
  optional passphrase must be printable ASCII (so no Unicode normalization is
  needed); the phrase is accepted in any case and spacing and stored nowhere:
  `createwallet` returns it once. Restoring (`createwallet` with
  `recovery_phrase`) derives the same descriptors, keeps 20 Olive keys ahead
  (the gap limit) and rescans the whole chain the node has; a pruned node
  can only scan the blocks it kept, and says so. Test vectors (BIP-39
  reference vectors, checked against python-mnemonic, and the Olive master
  of a phrase):

  | Phrase | Passphrase | Olive master (main network) |
  |---|---|---|
  | `abandon amount liar amount expire adjust cage candy arch gather drum bullet absurd math era live bid rhythm alien crouch range attend journey unaware` (entropy `000102…1f`) | none | key ID `04538256776f591bfd05cab552eb5ccd9b6e6cf47af1f46feb7dd4e0312585b3`; `olvprvvKuXeJ7gTqRQPz9vKVcjZGrRaw9neefBsajdZabJ3yK8JCTJr1RNPaCfX6Qtb56K4mR2d3sYUiKGhX1CmWe8Zac7ncPX4bMSxS6L9XSGq` |

  Implementation: `src/wallet/mnemonic.cpp`; tests `wallet/test/mnemonic_tests.cpp`
  and `test/functional/wallet_olive_recovery.py` (with an independent check
  through `hashlib` and `test_framework/olive_keys.py`).
- **Costs.** With accelerated SHA-256 (phase 2b part 7) about 17 ms per
  key and 140 ms per signature on an x86 core with SHA-NI (58 ms and
  444 ms with the portable code; earlier laptop measurements: 31 ms and
  240 ms). Wallets therefore keep only 20 Olive keys ahead (2.9.1).
  Hardware-wallet chips are much slower, which matters for the phase 5
  hardware-wallet work.
- **Signing.** Hedged signing (16 bytes of fresh randomness per signature)
  SHOULD be the default; the deterministic variant is allowed.
- **Reuse.** SLH-DSA is stateless and safe for 2^64 signatures per key, so
  address reuse is not a signature-security problem, only a privacy one.
- **Descriptors.** `mr(TREE)` for a script-tree output, with the tree
  syntax of `tr()` (`{A,B}` for a branch) and leaves `slh(KEY)` (single
  key, `<key> OP_CHECKSIGSLHDSA`) and `multi_slh(k,KEY,…)` (k-of-n,
  `OP_CHECKSIGSLHDSA` then `OP_CHECKSIGSLHDSAADD`, then `k OP_NUMEQUAL`).
  `KEY` is a 33-byte versioned public key in hex (optionally with its
  origin, `[fingerprint/path]key`), or an Olive extended key with a path
  of hardened steps and an optional hardened wildcard:
  `olvprv…/360h/0h/0h/0h/*h` (private form) or `olvkey(<key ID>)/…/*h`
  (public form, which names the key without revealing it and expands only
  from the wallet's cache of derived public keys). Elliptic-curve keys
  (`xprv`, `xpub`, WIF) are refused. Signing picks the satisfiable leaf
  with the smallest witness.

## 2.8 Signet

The default signet challenge becomes a script-tree output controlled by
the signet operators' SLH-DSA keys. Blocks are signed with the same
opcodes, over BIP-325's synthetic transactions, whose structure already
keeps a block signature from ever being valid as a transaction signature;
the 7,856-byte signature goes in the coinbase's signet commitment as in
BIP-325. Nodes verify signet solutions with `SCRIPT_VERIFY_OLIVE_V2` and
the signet genesis hash as chain id (without the flag a script-tree
challenge would accept any solution). The operator key is made with an
ordinary Olive wallet and the existing `contrib/signet/miner` signs
through `walletprocesspsbt`; see `doc/olive/signet.md`. The default
challenge stays `OP_TRUE` until the operator key exists (deployment
variable `SIGNET_CHALLENGE`). *Done in phase 2b part 5.*

## 2.9 Implementation plan (phase 2b pull requests)

1. `pqonly` deployment and the output whitelist (2.1, 2.2), with unit tests.
   *Done.*
2. Script-tree verification, leaf version 0xc0, the SLH-DSA opcodes,
   signature hash and budget (2.3–2.5), with script test vectors and
   unit tests. *Done:* consensus flag `SCRIPT_VERIFY_OLIVE_V2`, set from
   the `pqonly` height and in the mandatory policy flags; the genesis
   hash is passed to the signature hash through
   `PrecomputedTransactionData::m_olive_chain_id`. Witness v2 spends are
   made standard (annex excluded) so the mempool accepts them.
3. Policy: standardness (a `Solver` type for script-tree outputs), dust,
   mempool tests. *Done:* `TxoutType::WITNESS_V2_SCRIPTTREE`
   (`witness_v2_scripttree` in RPC output; addresses unchanged); dust
   threshold from a single-key SLH-DSA spend (6,174 sat at 3 sat/vB);
   annexes, unknown leaf versions, remaining `OP_SUCCESSx` and unknown key
   versions non-standard; functional test `feature_olive_scripttree.py`.
   The 400,000 standard weight limit is kept.
4. Wallet: key derivation, descriptors, addresses, signing, PSBT fields;
   functional tests on regtest with `pqonly` active. *Part 4a done:* key
   derivation (`SLHKey`), `mr()`/`slh()`/`multi_slh()` descriptors,
   signing (`SignTransaction`, PSBT signing with a provider) including
   partial k-of-n signatures, size estimation. *Part 4b done:* the wallet
   (below).

### 2.9.1 Wallet behaviour (phase 2b part 4b)

- **Address type `olive`.** New wallets get `mr(slh(olvprv…/360h/c'/0h/0h/*h))`
  (receive) and `.../0h/1h/*h` (change), with coin type `c` = 0 on mainnet
  and 1 elsewhere. Where `pqonly` is in force (every network except plain
  regtest) `olive` is the default address and change type; elsewhere these
  descriptors are created only when `-addresstype=olive` or
  `-changetype=olive` is given, because SLH-DSA keys take about 60 ms each
  to derive.
- **Keypool.** Olive descriptors keep at most 20 keys ahead
  (`MAX_OLIVE_KEYPOOL_SIZE`, the BIP-44 gap limit); a rescan of a restored
  wallet must therefore not skip more than 20 unused addresses in a row.
- **Locked wallets.** Derived SLH-DSA public keys are cached in the wallet
  file (record `walletdescriptorslhcache`), so a locked wallet still hands
  out pre-derived addresses and recognizes payments.
- **Exporting keys.** `listdescriptors` shows non-ranged derived keys as
  their 33-byte SLH-DSA public keys, so a co-signer or a watch-only wallet
  can import them; ranged keys show `olvkey(<key ID>)`, which needs the
  private key to expand. `listdescriptors true` shows the `olvprv` key.
- **Backups.** A wallet's Olive master is drawn from 32 random bytes,
  apart from its HD seed. A backup of the HD seed or an `xprv` alone does
  **not** recover Olive funds: back up the wallet file, or
  `listdescriptors true`, which includes the `olvprv` keys.
- **Storage.** Olive extended keys are wallet records of their own
  (`walletdescriptorolivekey`, or `walletdescriptorcolivekey` when
  encrypted with the wallet's master key), keyed by key ID. The descriptor
  record holds only the public form, so an encrypted wallet file reveals
  nothing from which an Olive key could be derived.
- **PSBT.** Partial SLH-DSA signatures travel as proprietary input fields:
  key `0xFC ‖ 0x05 "olive" ‖ 0x00 ‖ versioned pubkey (33) ‖ leaf hash (32)`,
  value the signature; the last signer produces the final witness. Since
  phase 5b two more subtypes, on inputs and on outputs, carry what a signer
  that holds only its seed needs (as BIP 371 does for taproot):
  `0x01` leaf script, key `… ‖ control block`, value `script ‖ leaf
  version`; and `0x02` key origin, key `… ‖ versioned pubkey (33)`, value
  `compact size n ‖ n leaf hashes ‖ fingerprint (4) ‖ path (4 bytes per
  step)` — the origin of the key-tree node the SLH-DSA key comes from
  (fingerprint of the root Olive key, hardened path).
  A signer uses a leaf from the PSBT only if its control block leads to the
  output being spent. Olive inputs in PSBTs default to `SIGHASH_DEFAULT`, as
  taproot inputs do.
- **Hardware wallets and air-gapped signers (phase 5b).** Hash-based keys
  have no public derivation, so the signer hands out public keys:
  `deriveolivekeys "mr(slh(olvprv…/*h))" [begin,end]` gives each as a public
  descriptor with its origin, `mr(slh([fingerprint/path]pubkey))`, which a
  watch-only wallet imports (`slh()` accepts an origin before a literal
  key). The watch-only wallet's PSBTs then carry the fields above, and
  `signolivepsbt <psbt> [olvprv,…]` signs them from the PSBT and the
  Olive extended key alone, as a device would: for each key origin it
  derives the hardened path, makes the SLH-DSA key and uses it only if the
  public key matches. It is the reference for device firmware; signing
  takes about 140 ms on a desktop core and much longer on wallet chips.
- **Change.** Where `pqonly` is in force, or when the wallet default is
  Olive or a recipient is an Olive address, change goes to an Olive
  address.
5. Signet signer and regenerated signet test blocks. *Done.*
6. Rewrite the 11 unit-test suites still pinned to Bitcoin's networks.
   *Done:* nine suites and two functional tests pass after re-encoding
   their vectors with `contrib/olive/convert_test_vectors.py` or making
   them network-independent; `bip324_tests` checks the official vectors
   with Bitcoin's magic passed explicitly and adds Olive-magic vectors;
   `miner_tests` runs on regtest (phase 3a); `mining_mainnet.py` was
   replaced by `feature_olive_asert.py` (phase 3d). Open issue 15 is
   closed.
7. Performance: route the vendored library's SHA-256 through Bitcoin
   Core's accelerated implementation (SHA-NI, ARMv8), with known-answer
   tests unchanged. *Done:* `SHA256Transform` drives the library's
   compression function (switchable with `slhdsa::UseAcceleratedSHA256`).
   On the build machine (x86 with SHA-NI): key generation 58 → 17 ms,
   signing 444 → 140 ms, verification 0.43 → 0.15 ms, so a full 16 MWU
   block of about 2,000 verifications takes about 0.3 s on one core.
