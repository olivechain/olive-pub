# 7. Parameters and open questions

Status: **decided** = agreed with the owner; **proposed** = this draft's
recommendation; **deploy** = a variable fixed in the genesis release (see
`../deployment.md`); **open** = needs a decision. Network identity values
are in `../phase1.md`.

## 7.1 Parameters

| Area | Parameter | Value | Status | Section |
|---|---|---|---|---|
| Signatures | Scheme | SLH-DSA-SHA2-128s (FIPS 205); key version byte reserved for a smaller standardized set (unknown versions succeed and are not charged to the validation budget) | decided / proposed | 01, 02 |
| | Context strings | `OLV/tx/1` (scripts), `OLV/notary/1` (checkpoints) | proposed | 02 §2.5, 06 §6.3 |
| Outputs | Allowed scriptPubKeys | witness v2 with 32-byte root; `OP_RETURN` | proposed | 02 §2.2 |
| | Single-leaf trees | execute the script (unlike BIP-360) | proposed | 02 §2.3 |
| Script | New opcodes | `0xf0` CHECKSIGSLHDSA, `0xf1` …VERIFY, `0xf2` …ADD | proposed (numbers provisional) | 02 §2.4 |
| Blocks | Maximum weight (ceiling) | 16,000,000 WU | **decided** | 03 §3.1 |
| | Adaptive limit | 2 × median of last 4,032 blocks, between 4M and 16M WU | **decided** | 03 §3.1.1 |
| | Growth cap | at most the limit 4,032 blocks earlier × 1,054,766 / 1,000,000 (doubling in a year) | **decided** | 03 §3.1.1 |
| | Default block template | 8,000,000 WU, capped by the limit (policy) | **decided** | 03 §3.1 |
| | Fee smoothing `FEE_POOL_PERCENT` | 50% of fees into the reward pool | **decided** (value: deploy) | 04 §4.6 |
| | Consensus fee floor, tail emission | not adopted | **decided** | notes/fee-market.md |
| Proof of work | Algorithm | SHA-256d, own or AuxPoW from height 1 | decided | 03 |
| Difficulty | Algorithm and half-life | aserti3-2d, 12 hours | proposed | 03 §3.4 |
| | Anchor target | from expected launch hashrate | deploy | 03 §3.4 |
| Supply | Cap | 21,000,000 OLV | decided | 04 |
| | Emission divisor D / slow start R | 303,311 / 4,320 | proposed | 04 §4.2 |
| Team | Share of block rewards `TEAM_BLOCK_SHARE` | 0 by default | **decided** (variable) | 04 §4.3 |
| | Share of unclaimed balances `TEAM_PERCENT` | e.g. 50 | deploy | 04 §4.4 |
| | Cap `TEAM_CAP` | proposed 1,050,000 OLV (5%) | deploy | 04 §4.4 |
| | Vesting `TEAM_VEST_BLOCKS` | proposed 210,240 (4 years) | deploy | 04 §4.4 |
| | `TEAM_OUTPUTS` | several keys held by the owner | deploy | 04 §4.4 |
| Claims | Design | hybrid: pre-registration (path A) and direct claims (path B) | **decided** | 05 |
| | Registration conflicts | first registration wins | **decided** | 05 §5.4 |
| | Signature formats | BIP-322 simple and full; legacy for P2PKH, P2SH-P2WPKH, P2WPKH | **decided** | 05 §5.4 |
| | `REG_CUTOFF_HEIGHT`, `SNAPSHOT_HEIGHT` | a Bitcoin height around mid-2027 | deploy | 05 §5.1 |
| | `DIRECT_CLAIM_END` (H_D) | 52,560 (1 year) | **decided** | 04 §4.5, 05 §5.1 |
| | `REG_CLAIM_END` (H_R) | proposed 210,240 (4 years) | deploy | 05 §5.1 |
| | Ending path B early | only by the quantum canary (no key can end it) | proposed | 05 §5.8 |
| | `CANARY_REWARD` | proposed 100 OLV, paid from the reward pool | deploy | 05 §5.8 |
| | `MIN_CLAIM` / `DUST_DESTINATION` | 10,000 sat / pool or team | deploy | 05 §5.10 |
| Addresses | Bech32 prefixes `HRP_MAIN` / `HRP_TEST` | `ol` / `tol` (or `olv` / `tolv`) | deploy | ../deployment.md |
| Notaries | Holders | owner (7 keys) at launch, then owner 3 + 4 independent, threshold 5 | **decided** | 06 §6.2 |
| | Sunset | fixed height 210,240, then Bitcoin's practice (no checkpoints) | **decided** | 06 §6.8 |

## 7.2 Open questions

Tracked in [../open-issues.md](../open-issues.md).
