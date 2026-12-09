# 5. Snapshot, registration and claims (phase 4)

Draft 0.2 (hybrid design, agreed 2026-12-06). Every Bitcoin balance in a
snapshot is reserved at genesis and can be claimed one-for-one. There are
two ways to claim it:

| | Path A: pre-registration | Path B: direct claim |
|---|---|---|
| When the holder acts | before the cut-off, by signing with the Bitcoin key a statement that names an Olive address | after launch, by signing a claim with the Bitcoin key |
| Who checks the Bitcoin signature | the genesis builder (off chain, reproducible) | Olive nodes, at claim time |
| What spends the claim | an SLH-DSA signature from the registered Olive key | the Bitcoin signature itself |
| Safe against a quantum break after the cut-off | yes | no: ends at `H_D` or when the quantum canary fires (5.8) |
| Claim window | until Olive height `H_R` | until Olive height `H_D` |

Path A is the protected route and is recommended to every holder who can
use it. Path B lets holders who never heard of the registration still
claim, without asking anyone's permission.

## 5.1 Timeline

| Step | When | Variable |
|---|---|---|
| Registration opens | at the release of the registration tool | `REG_OPEN_HEIGHT` (Bitcoin) |
| Registration cut-off | Bitcoin block `REG_CUTOFF_HEIGHT` | set at deployment |
| Snapshot | balances after Bitcoin block `SNAPSHOT_HEIGHT` (≥ the cut-off) | set at deployment |
| Data deadline | cut-off + 2,016 blocks | registration batch files must be published |
| Genesis built | after the snapshot block has at least 100 confirmations | — |
| Launch | Olive height 1 | — |
| Direct claims end | Olive height `H_D` = 52,560 (one year, decided), or earlier only by the canary | `DIRECT_CLAIM_END` |
| Registered claims end | Olive height `H_R` (proposed 210,240, four years) | `REG_CLAIM_END` |

## 5.2 The claims set

The genesis builder is a deterministic program. Anyone with a Bitcoin full
node synced past the snapshot and the published registration batches gets
the same output.

1. For every output script in Bitcoin's UTXO set after `SNAPSHOT_HEIGHT`,
   sum the values of its UTXOs. Scripts whose total is below `MIN_CLAIM`
   are left out; their total is `DUST_TOTAL` (5.10).
2. Apply the registrations (5.4): an entry whose script has a valid
   registration gets that registration's Olive script. First registration
   wins.
3. Sort entries by Bitcoin output script (bytewise) and number them
   i = 0 … N−1.
4. Compute the claims root and the totals: `C_ALL` (all entries) and
   `C_REG` (registered entries).

Leaf:

```
leaf_i = TaggedHash("OLV/claim/leaf", ser32(i) ‖ ser(btc_spk_i) ‖ ser64(amount_i) ‖ ser(olive_spk_i))
```

`olive_spk_i` is empty for an unregistered entry. Inner nodes use
`TaggedHash("OLV/claim/node", left ‖ right)` in the RFC 6962 tree shape.

Size: Bitcoin's UTXO set has on the order of 10^8 outputs, grouped into
fewer scripts. A proof for 2^26 entries is 26 hashes (832 bytes), and a
node tracks claimed entries in a bitmap of N bits (8 MB for 6.7 × 10^7
entries).

## 5.3 Genesis commitment

The genesis coinbase has a zero-value output
`OP_RETURN "OLV" ‖ 0x02 ‖ root ‖ ser32(N) ‖ ser64(C_ALL) ‖ ser64(C_REG) ‖
ser32(SNAPSHOT_HEIGHT) ‖ snapshot block hash`, and its coinbase message is
the hash of the snapshot block. Nodes take the same values from the chain
parameters.

## 5.4 Path A: registration (before the cut-off)

Unchanged from draft 0.1 except where noted.

**Statement** (UTF-8, `\n` line ends, no trailing newline):

```
Olive registration v1
Bitcoin: <btc>
Olive: <olive>
```

`<btc>` is a Bitcoin address of any type, or `script:<hex>` for an output
script with no address form; `<olive>` is an Olive mainnet address.

**Signature formats (decided):** BIP-322 simple or full, for any script;
and the legacy `signmessage` format (recoverable ECDSA, BIP-137 header
byte, including the header variants used by Electrum and Trezor) for
P2PKH, P2SH-P2WPKH and P2WPKH.

**Registrars, batches and anchors:** as in draft 0.1. A record is
`ser(statement) ‖ format (1 byte: 1 = BIP-322 simple, 2 = BIP-322 full,
3 = legacy) ‖ ser(signature)`. Batch file `"OLVREG01" ‖ count ‖ records`;
RFC 6962 tree with leaves `TaggedHash("OLV/reg/leaf", record)` and nodes
`TaggedHash("OLV/reg/node", left ‖ right)`; anchor output `OP_RETURN
"OLV" ‖ 0x01 ‖ batch_root ‖ ser32(count)` (40 bytes) confirmed at a
height from `REG_OPEN_HEIGHT` to `REG_CUTOFF_HEIGHT`; batch files
published by the data deadline. Registrars are untrusted, anyone can run
one, and holders can anchor their own.

**Implementation (phase 4e).** `contrib/olive/claims/`: `registrar.py`
(statements, records, batch files, anchor scripts, receipts, finding
anchors on Bitcoin) and `build_claims.py` (the genesis builder of 5.2: a
UTXO snapshot from `utxo_to_sqlite.py`, the anchors and the batch files in,
`claims.json`, the totals and the genesis commitment of 5.3 out, with a log
of every record). Signatures are checked by an Olive node through
`verifybitcoinmessages`, the code that checks direct claims. A valid
registration of a script with no balance in the snapshot still binds it
(the order of registrations does not depend on balances). `CScript
ClaimsCommitmentScript()` gives the same commitment output in C++.

**Rule (decided): first registration wins.** Anchors are ordered by
(height, position in block, output index) and records by their order in
the batch; the first valid record for a script binds it.

## 5.5 Claiming a registered entry (path A)

Entry i with non-empty `olive_spk_i` is a **virtual coin** with outpoint
(`CLAIM_TXID`, i), value `amount_i` and scriptPubKey `olive_spk_i`, where
`CLAIM_TXID = TaggedHash("OLV/claim/txid", root)`. An input spending it
carries the annex `0x50 ‖ 0x01 ‖ ser(btc_spk_i) ‖ ser64(amount_i) ‖
ser(olive_spk_i) ‖ ser(Merkle path)` and is valid if:

1. the height is at most `H_R`;
2. the leaf rebuilt from the annex and i hashes up to the claims root;
3. entry i has not been claimed;
4. the input validates as an ordinary spend of an Olive script-tree output
   (02), i.e. with the registered SLH-DSA key. The signature hash covers
   the annex.

**Implementation (phase 4a).** `src/claims.{h,cpp}` hold the tree, paths,
annex format and commitment. Before a block's inputs are checked,
`AddClaimCoins` adds a coin for each input spending `CLAIM_TXID`, built from
the input's annex once rules 1–3 pass; the input's script is then checked
like any other (rule 4). Rule 3 uses **marker coins**: a claim of entry i
adds the coin (`TaggedHash("OLV/claimed", root)`, i), value 0, script
`OP_FALSE`, to the UTXO set, so the coins database itself records what was
claimed, and `DisconnectBlock` removes the marker when the block is undone.
Rejection reasons: `bad-claim-annex` (missing or malformed),
`bad-claim-type` (direct claims, not yet enabled), `bad-claim-expired`,
`bad-claim-unregistered`, `bad-claim-proof`, `bad-claim-claimed`. The
mempool, relay policy (the annex is standard only on claim inputs) and the
wallet signer (`signrawtransactionwithwallet` with `prevtxs` keeps the annex
and commits to it) support claims. On regtest, `-claimsfile=<json>` defines
the claims set; `getclaimsinfo` and `getclaim <index>` show it, and with the
file loaded `getclaim` returns the annex to use, and
`createclaimtransaction <index> [address] [fee_rate]` builds the unsigned
claim with the virtual coin as `prevtxs` for `signrawtransactionwithwallet`
(phase 4b). `-coinstatsindex` counts the marker coins and the claimed
amounts, so its statistics match a scan of the UTXO set.

## 5.6 Path B: direct claim (after launch)

Any entry, registered or not, can be claimed directly until `H_D`, unless
the canary has fired. (A registered entry can also be claimed this way;
its funds still go only to its registered Olive script, so direct claims
cannot take a registered entry away from its owner.)

**Claim message** (UTF-8, signed with BIP-322 or the legacy format as in
5.4):

```
Olive claim v1
Chain: <hex of the Olive genesis block hash>
Bitcoin: <btc>
Olive: <olive>
Fee: <fee>
```

- `<fee>` is the transaction fee the holder pays out of the entry, in OLV
  with exactly eight decimals (e.g. `0.00005000 OLV`). The fee is signed
  because a direct claim carries no other signature: without it, anyone
  relaying the claim, or the miner, could lower the output and take the
  entry as a fee (audit 2026-12, finding C-2). To pay another fee, the
  holder signs a new message.
- For an unregistered entry, `<olive>` is any Olive address the holder
  chooses; for a registered entry it MUST equal the registered address.
- The genesis hash binds the claim to this chain, so a copy of Olive
  cannot reuse claims made here.

**Claim transaction.** A transaction whose input spends (`CLAIM_TXID`, i)
with the annex `0x50 ‖ 0x02 ‖ ser(btc_spk_i) ‖ ser64(amount_i) ‖
ser(olive_spk_i) ‖ ser(Merkle path) ‖ ser(olive_dest) ‖ format (1 byte) ‖
ser(Bitcoin signature)`. Its scriptSig and witness are otherwise empty.
The input is valid if:

1. the height is at most `H_D` and the canary has not fired;
2. the leaf rebuilt from the annex and i hashes up to the claims root, and
   entry i has not been claimed;
3. `olive_dest` is a valid Olive output script, and equals `olive_spk_i`
   if that is non-empty;
4. the transaction has exactly one output paying `olive_dest`, worth at
   most `amount_i` (direct claims carry no other inputs); its fee is
   `amount_i` minus that output;
5. the Bitcoin signature over the claim message (built from the genesis
   hash, `btc_spk_i`, `olive_dest` and that fee) verifies for `btc_spk_i`.

Bitcoin signatures are checked with Bitcoin Core's own script interpreter
on BIP-322's virtual transactions, in a separate context with Bitcoin's
rules; the elliptic-curve opcodes stay disabled in Olive's own scripts.

**Mempool and front-running.** The signature commits to the destination
and the fee, so someone who sees a claim in the mempool can neither
redirect it nor turn it into a fee while elliptic curves are unbroken.
It does not commit to the transaction's version, lock time or sequence,
so anyone can change the claim's txid without changing what it pays:
spend the claimed coins only once the claim is confirmed. The default fee
of `getclaimmessage` assumes a 200-byte Bitcoin signature; with a much
larger one (a BIP-322 "full" signature, for example) the fee rate can fall
below the relay minimum, and the holder signs again with a higher fee. Competing claims of the same entry
conflict like double spends.

**Cost.** Direct-claim inputs are checked against a separate budget per
block (proposed: 2,000 direct claims) and pay at least the normal fee
rate, so that the verification cost stays bounded.

**Implementation (phase 4c).** The witness of a direct-claim input is the
annex alone (one element; BIP 341 never reads a lone element as an annex,
and no script runs for this input). `AddClaimCoins` checks rules 1–5 and
turns the entry into a coin of `olive_dest`; `CheckInputScripts` skips the
input. Signature formats in the annex (numbered as in registration
records, 5.4): 3 legacy (65 bytes; the BIP-137
header gives only the recovery id and key encoding, so the headers used by
Electrum and Trezor for segwit keys work; the key's P2PKH, and if
compressed its P2WPKH and P2SH-P2WPKH, scripts are accepted), 1 BIP-322
simple (the serialized witness stack), 2 BIP-322 full (the serialized
`to_sign`, one input and one `OP_RETURN` output, version 0 or 2; no proof
of funds). BIP-322 checks use Bitcoin's script flags, with upgradable
witness versions, leaf versions, `OP_SUCCESS`, unknown key types and the
taproot annex forbidden; witness version 2 is thus never a valid Bitcoin
signer. Sighash types other than `ALL`/`DEFAULT` are not refused: every
type commits to the input's prevout, which commits to the message.
Addresses in messages are Bitcoin mainnet addresses (`script:<hex>`
otherwise, e.g. P2PK); the chain hash is written as RPCs show it. The
official BIP-322 vectors pass (`olive_claims_bitcoin_tests`). Rejection
reasons: `bad-claim-dest`, `bad-claim-direct-tx`, `bad-claim-btcsig`,
`bad-claim-canary`, `bad-claim-expired`, `bad-blk-direct-claims` (more than
`max_direct_claims_per_block` in a block; block assembly keeps to it).
When a window closes or the canary fires, the claims it ends leave the
mempool. RPCs: `getclaimmessage <index> [address] [fee]` and `createdirectclaim
<index> <address> <signature> [fee]` (the same fee; by default 1 sat/vB
for a 200-byte Bitcoin signature); `getclaimsinfo` reports the
amounts claimed by kind of entry, whether direct claims are open, the
canary height and the canary key. Regtest: `-testclaimwindows=H_D,H_R` and
`-testcanarykey=<x-only key>` (a key that stands in for K, so that tests
can fire the canary).

## 5.7 What can go wrong

| Party | Can | Cannot |
|---|---|---|
| Registrar | refuse or lose a registration | forge one, or change a batch after anchoring |
| Quantum attacker after the cut-off, before `H_D` | claim unregistered entries with exposed public keys by path B, if the canary does not fire first | touch registered entries (their funds go only to the registered Olive address) |
| Quantum attacker after `H_D` | nothing: no elliptic-curve signature is accepted | — |
| Bitcoin reorganization at the snapshot | — | change anything buried under 100 blocks |

About a third of Bitcoin's supply (several million BTC, including the
early P2PK outputs) has public keys already visible on chain. Those
holders are the ones who benefit most from registering (path A).

## 5.8 The quantum canary

Path B ends early only on **public, objective proof** that elliptic curves
are broken. No person or key can end it.

- The canary key is a secp256k1 point with no known private key:
  `K = lift_x(SHA256("Olive quantum canary v1" ‖ ser32(j)))` for the
  smallest j that gives a valid x-coordinate (a "nothing up my sleeve"
  point; the generator procedure is published with the genesis release).
- Anyone who publishes, in an Olive transaction output
  `OP_RETURN "OLV" ‖ 0x05 ‖ sig ‖ payout`, a valid BIP-340 signature by K
  over the message `TaggedHash("OLV/canary", genesis hash ‖ payout)` has
  demonstrated a discrete-logarithm break. `payout` is an Olive script-tree
  output script (34 bytes: `OP_2`, a 32-byte push). From the next block on,
  direct claims are invalid for good.
- **Canary reward (decided 2026-12-08, issue 23).** The coinbase of the
  block in which the canary first fires (on that chain) must pay
  `CANARY_REWARD` to `payout`, on top of the miner's reward; the amount
  comes out of the reward pool:

  ```
  B(h)   = min(CANARY_REWARD, P(h) − S'(h))      if the canary first fires in block h, else 0
  coinbase of block h may claim at most S'(h) + F(h) − W(h) + B(h), and must pay B(h) to payout
  P(h+1) = P(h) − S'(h) + W(h) − B(h) + (releases, 04 §4.4)
  ```

  `CANARY_REWARD` is a small bounty for revealing a break (deployment
  variable, proposed 100 OLV). The signature commits to `payout`, so
  nobody who sees the transaction can copy the signature into another
  output with their own payout. Later canary outputs, after the canary has
  fired, are still valid but earn nothing. The canary output must be in an
  ordinary transaction, never in the coinbase (`bad-cb-canary-output`).
  Reject reason for an unpaid reward: `bad-cb-canary`.

**Implementation (phase 4c; reward 2026-12).** K is computed at startup
(`CanaryKey()`); the canary output is `OP_RETURN` followed by one 102-byte (`OP_PUSHDATA1`)
push. `getcanarymessage <address>` gives the message to sign for a payout
address; `getclaimsinfo` reports `canaryreward`. The block assembler,
`generateblock` and `getblocktemplate` (in `olive_coinbase_outputs`) add the
reward output; the coin statistics index counts it as coins from the pool
(`GetCanaryRewardOutput`). Each block
index records the height at which the canary fired, so a reorganization
that removes the block reopens direct claims.

**One canary check per block** (audit 2026-12, L-2). On networks with a
claims set, an output of exactly that form (`OP_RETURN`, one 102-byte push
starting with `"OLV" ‖ 0x05`) is a canary output. A block may hold at most
one canary output, and its signature must be valid, before or after the
canary has fired (`bad-blk-canary-count`, `bad-canary-sig`). Before this
rule every canary-shaped output cost an unmetered signature check, about
50,000 per 16M block. The mempool rejects transactions with more than one
canary output or an invalid one (`bad-canary-count`, `bad-canary-sig`),
and block assembly takes at most one canary transaction per block. Other
`OP_RETURN` outputs, including ones with the tag but another length, are
not affected.

The canary cannot stop an attacker who breaks elliptic curves quietly and
prefers to steal through path B. Against that, the defences are the fixed
end `H_D`, which everyone knows from day one, and path A.

## 5.9 Unclaimed balances

At `H_D`, every unregistered entry that is still unclaimed is released, and
at `H_R` every registered entry that is still unclaimed is released. A
released amount U is split as described in 04 §4.4: at most the team cap
to the team, vested over time; the rest to the reward pool.

Implemented in phase 4d (see 04 §4.4 for the details).

## 5.10 Balances below the minimum

Scripts holding less than `MIN_CLAIM` (proposed 10,000 sat) in total are
not in the claims set. Their total `DUST_TOTAL` goes, according to the
deployment variable `DUST_DESTINATION`, either to the reward pool at
genesis or to the team allocation (counted against the team cap).

## 5.11 Notes for holders

- Registering or claiming publicly links a Bitcoin address to an Olive
  address.
- Coins on exchanges at the snapshot belong to the exchanges.
- Registration (path A) is the only route that stays safe if elliptic
  curves are broken before `H_D`.
