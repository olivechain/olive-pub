# Research note: block size, signature size and the fee market

2026-12-06. Input to spec 03 §3.1 and 07.

## Capacity

A one-input, two-output payment, with each signature scheme in a
single-key script leaf (the public key is revealed in the leaf, so the
figure that matters is public key plus signature):

| Scheme | Public key + signature (bytes) | Weight of the payment (WU) | Payments per 16M-WU block | Share of Bitcoin's count |
|---|---|---|---|---|
| Bitcoin Taproot key path (reference, 4M-WU block) | 64 | 616 | 6,500 | 100% |
| SLH-DSA-SHA2-128s (FIPS 205, current choice) | 7,888 | 8,447 | 1,890 | 29% |
| SLH-DSA variant limited to 2^40 signatures per key (Kudinov and Nick, IACR ePrint 2025/2203) | 4,068 | 4,627 | 3,460 | 53% |
| Same, 2^30 signatures | 3,472 | 4,031 | 3,970 | 61% |
| ML-DSA-44 (FIPS 204, module lattices) | 3,732 | 4,295 | 3,730 | 57% |
| Falcon-512 / FN-DSA (NTRU lattices) | about 1,563 | about 2,130 | about 7,500 | about 116% |

Limited-use hash-based signatures give about the same size as ML-DSA
without new assumptions. Only Falcon is much smaller, and it rests on
structured (NTRU) lattices and needs careful constant-time Gaussian
sampling to sign safely.

NIST's draft SP 800-230 (initial public draft, April 2026) adds six
SLH-DSA parameter sets limited to 2^24 signatures per key, with smaller
signatures and faster verification than FIPS 205. Once final, such a set
can be added to Olive through a key version byte (02 §2.4) without
changing addresses or the hash-only assumption. Wallets would then have
to stop using a key well before its limit; one fresh key per received
payment, which wallets do anyway, keeps keys far below it.

## Cost of running a node at 16M WU

Worst case, every block full: about 15 MB per block, 2.2 GB per day,
800 GB per year (8M WU: 400 GB per year; Bitcoin today: roughly 80 GB per
year). Bandwidth averages about 25 KB/s. Signature checking takes about
0.5 s per full block on one core. The UTXO set, which every node must keep,
does not grow with signature size (outputs are 43 bytes). Disk is the main
cost; pruned nodes keep only recent blocks.

The 2016 position paper "On Scaling Decentralized Blockchains" (Croman et
al.) measured how quickly blocks reached 90% of nodes and advised keeping
blocks at or below 4 MB at 10-minute intervals. Networks and block relay
(compact blocks) have improved since, but 16M should be a ceiling that
is rarely reached, not a target.

## Fees and security after the subsidy

- Carlsten, Kalodner, Weinberg and Narayanan (ACM CCS 2016) showed that
  when fees replace the subsidy, miners gain from "undercutting" (forking
  a block rich in fees and leaving part of the fees for others), which
  makes the chain less stable.
- Lee (arXiv:2606.05503, June 2026) finds that a base fee, a fee floor and
  an adaptive maximum block size together raise the point at which miners
  deviate in a fee-only regime.
- Bitcoin Cash shows what happens when capacity far exceeds demand: blocks
  of a few hundred kilobytes carry fees of thousandths of a BCH, against a
  subsidy of 3.13 BCH.
- Monero keeps a permanent tail emission of 0.6 XMR per block; critics
  (for example CoinShares research, 2025) argue that perpetual inflation
  does not guarantee security either.
- Merged mining changes the question for Olive: pools earn Bitcoin anyway,
  so Olive's fees mainly decide whether pools bother to merge-mine, while
  any large Bitcoin pool could attack Olive at little cost. Notary
  checkpoints cover the early years.

## Recommendation

1. Consensus maximum 16M WU (decided), reached through the adaptive limit
   (decided, spec 03 §3.1.1).
2. Default block template in the node software 8M WU (decided), capped by
   the current limit.
3. A key version byte in the SLH-DSA opcodes from the start, so that a
   smaller standardized parameter set can be added by soft fork.
4. Before launch, decide whether to add a fee floor or an adaptive limit
   (both are consensus changes and are easier before launch).
5. Keep lattice signatures out at launch; revisit if confidence in
   structured lattices recovers, as an opt-in key version.
