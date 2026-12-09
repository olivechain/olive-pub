# Research note: fee floor, fee smoothing or adaptive block limit?

2026-12-06. Input to spec 03 and 04. All options except the first two
change consensus, so they are easiest to add before launch.

The problem: Olive's subsidy halves about every four years. With blocks
of up to 16M weight units and little demand at first, blocks will be
mostly empty, fees will stay near the minimum, and when the subsidy is
small the chain's security will depend on fees. Fee-only mining is also
unstable: with high fee variance, miners gain by forking blocks rich in
fees ("undercutting", Carlsten et al., CCS 2016).

| Option | How it works | Advantages | Disadvantages |
|---|---|---|---|
| 1. Nothing | Fixed 16M maximum; fees set by the market | Simplest; like Bitcoin | Fees near zero while blocks are empty; security depends on demand that may not come; Bitcoin Cash shows the outcome |
| 2. Policy only | Node default: 8M block template, minimum relay fee | No consensus change; can be tuned in any release | Miners can ignore it; no guarantee |
| 3. Consensus fee floor | Every transaction must pay at least a fixed fee per weight unit | Guaranteed revenue per byte; makes filling 16 MB blocks with junk costly | Fixed in OLV: if OLV's price rises 100 times the floor becomes prohibitive, if it falls the floor means nothing; changing it needs a fork |
| 4. Fee smoothing | A fixed share of each block's fees (e.g. 50%) goes into the reward pool and is paid out through the subsidy formula over future blocks | Smooths miner income, which removes most of the gain from undercutting; gives a long, non-inflationary tail of rewards; keeps the 21M cap | Users and miners can bypass it with fees paid outside the chain (direct payments to pools); more consensus code |
| 5. Adaptive maximum | The block limit follows recent usage, e.g. at most twice the median weight of the last ~4,000 blocks, never below 4M or above 16M (similar ideas: Monero's dynamic block size, Bitcoin Cash's adaptive limit since 2024) | Keeps blocks scarce while demand is low, so a fee market forms early; grows automatically with real demand; 16M stays a hard ceiling | More consensus code; miners can push the median up with their own transactions (costly only if fees are paid); the growth rate must be chosen carefully |
| 6. Tail emission | A small permanent subsidy (Monero: 0.6 XMR per block) | Guaranteed security budget | Breaks the 21M cap, a core promise; critics argue it does not guarantee security either |

A 2026 study (Lee, arXiv:2606.05503) found that combining a base fee, a
fee floor and an adaptive maximum raises the point at which miners
deviate in a fee-only regime.

## Decision (2026-12-06)

Adopted: 5 (adaptive limit, spec 03 §3.1.1) and 4 (fee smoothing, spec
04 §4.6), with 2 as the node default. Not adopted: 3 and 6.

## Original recommendation

Adopt **5** (adaptive maximum between 4M and 16M) and **4** (fee
smoothing, e.g. 50% of fees through the pool), and keep **2** as policy.
Do not adopt **3** (it depends on a price the chain cannot know) or **6**
(it breaks the 21M cap). Merged mining makes this less urgent than for a
standalone chain, because pools earn Bitcoin anyway, but fee income is
still what keeps pools merge-mining once the subsidy is small.
