# Olive

**A hash-based successor chain for Bitcoin holders.**

Olive is the design and a working prototype of a Bitcoin-derived chain in
which every coin is protected by hash-based signatures only
(SLH-DSA-SHA2-128s, FIPS 205). Signatures, proof of work and every
commitment reduce to properties of SHA-256. Nothing is minted at genesis:
every Bitcoin balance in a snapshot is reserved and can be claimed
one-for-one.

Designed and developed by **Yongge Wang**, Professor of Cybersecurity
(yongge.wang@gmail.com, https://en.wikipedia.org/wiki/Yongge_Wang), 2026.

> **Prototype.** Olive is a research prototype. The binaries published here
> run only the Olive demo network and a local test mode; coins on them have
> no value. There is no Olive main network.

| | |
|---|---|
| Paper | [Olive: A Hash-Based Successor Chain for Bitcoin Holders](paper/olive.pdf) (IACR ePrint, December 2026) |
| Live demo | http://demo.olivechain.org:8080/ — status page, faucet and the configuration to join |
| Desktop wallet | **Olive-Qt 0.2.1** for Windows, macOS (Apple silicon) and Linux: [download](https://github.com/olivechain/olive-pub/releases/tag/v0.2.1), [user guide](wallet/README.md) |
| Downloads | [Releases](https://github.com/olivechain/olive-pub/releases): v0.2.1, the wallet with a full node (Windows, macOS, Linux); v0.1.0, the command-line node and tools |
| Specification | [spec/](spec/) |

## Why

Shor's algorithm breaks the elliptic-curve signatures that protect every
bitcoin. Published 2026 estimates put the attack on secp256k1 at under
half a million physical qubits and minutes of run time, and about 6 to
7 million BTC sit under public keys that are already exposed.

The usual post-quantum replacement, ML-DSA, rests on structured lattices.
In 2026, AI-assisted cryptanalysis produced new results on lattice schemes,
among them an asymptotic quantum algorithm for module lattices. None of
them breaks ML-DSA at its standardized parameters, but a store of value
cannot revoke keys after a break. Olive therefore uses the most
conservative assumption available: the security of SHA-256, on which
Bitcoin already depends.

## How it works

- **Outputs** commit to a Merkle root of scripts (as in BIP-360); there is no
  public key on chain until an output is spent, and no elliptic-curve
  opcode exists.
- **Signatures** are SLH-DSA-SHA2-128s (7,856 bytes). Keys carry a version
  byte, so a shorter standardized set can be added by soft fork.
- **Validation cost** is bounded by a per-input budget and a rule against
  copying large stack elements: a full block's signatures check in about a
  third of a second on one core.
- **Bitcoin balances** are claimed in two ways: by pre-registration, signed
  with the Bitcoin key before a cut-off and safe even if elliptic curves
  break later, or by a direct claim with a Bitcoin signature during the
  first year.
- **Quantum canary.** A signature under a public key with no known discrete
  logarithm ends direct claims on the spot and earns its publisher a reward.
- **Consensus.** Merged mining with Bitcoin, the ASERT difficulty rule,
  notary checkpoints that expire after four years, and a block weight limit
  that follows demand between 4 and 16 million weight units but can at most
  double in a year.
- **Supply.** 21 million OLV; rewards with a smooth four-year half-life,
  paid from a pool that unclaimed balances refill.

## Measured cost

| | SLH-DSA-SHA2-128s (Olive) | Bitcoin Schnorr |
|---|---|---|
| Signature | 7,856 bytes | 64 bytes |
| One-input, two-output payment | 8,448 weight units | 616 weight units |
| Payments per block | 1,893 (16M weight units) | 6,493 (Bitcoin's 4M) |
| Verification | 2,221 SHA-256 compressions, 0.18 ms | |
| Signing | 0.17 s | |

The paper compares lattice signatures, stateful hash-based signatures and
the 3,856-byte parameter set of NIST's draft SP 800-230 (section 5).

## Try it

**With the desktop wallet (easiest).** Install Olive-Qt from
[Releases](https://github.com/olivechain/olive-pub/releases/tag/v0.2.1)
and follow the [wallet user guide](wallet/README.md): it creates a wallet
with a 24-word recovery phrase, gets test coins from the faucet with one
menu click, and sends payments signed with SLH-DSA. The wallet runs a full
Olive node: it checks every block and signature itself, but keeps only the
most recent 2 GB of blocks by default. Release v0.2.1 is the current wallet;
v0.1.0, the command-line release, remains available. Both run only the demo
network and a local test mode.

**From the command line.** Download the v0.1.0 archive for your system,
check it against `SHA256SUMS`, and follow [demo/README.md](demo/README.md).

## What is in this repository

| Folder | Contents |
|---|---|
| [paper/](paper/) | The paper (PDF and LaTeX source) |
| [spec/](spec/) | The protocol specification: transactions, consensus, emission, claims, notary checkpoints, parameters |
| [design-notes/](design-notes/) | Notes behind design decisions: block size, block stuffing, fee market, notaries, simulations, the eight-node network simulation, worst-case validation |
| [review/](review/) | The record of the three internal code reviews and their findings |
| [bench/](bench/) | The signature cost benchmark used in the paper |
| [paper-scripts/](paper-scripts/) | The script and data behind the paper's tables and figures |
| [simulations/](simulations/) | Difficulty and block-weight simulations |
| [reference/](reference/) | Python reference code: the wallet key tree and the ASERT rule |
| [wallet/](wallet/) | User guide for the Olive-Qt desktop wallet |
| [demo/](demo/) | How to join the demo network from the command line |
| [timestamps/](timestamps/) | Proofs that fix the date of this work |

The prototype node is a fork of Bitcoin Core v32.1. Its source code is not
published at this time; the specification and the paper are meant to be
complete enough for an independent implementation.

## Authorship and date

The development history is kept in a private repository. At the time of
publication its main branch was at commit
`b51c5b70cd68ce8423e9dca3b604b569aebbc2c0`. The files in [timestamps/](timestamps/) record when
this repository's contents and that commit hash existed.

## License

- Paper, specification, design notes, review and this README:
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). You may share
  and adapt them if you credit the author.
- Scripts and reference code (`bench/`, `paper-scripts/`, `simulations/`,
  `reference/`): MIT license.
- Release binaries: free to use for evaluation and testing; all other rights
  reserved. They contain Bitcoin Core (MIT) and slhdsa-c (ISC), whose
  licenses come with them.

See [LICENSE.md](LICENSE.md).

## Citation

```bibtex
@misc{wang2026olive,
  author = {Yongge Wang},
  title  = {Olive: A Hash-Based Successor Chain for Bitcoin Holders},
  howpublished = {Cryptology ePrint Archive},
  year   = {2026},
  note   = {\url{https://github.com/olivechain/olive-pub}}
}
```
