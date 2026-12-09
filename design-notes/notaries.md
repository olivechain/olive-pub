# Research note: who should hold the notary keys?

2026-12-06. Input to spec 06. Notaries sign checkpoints every 36 blocks;
nodes refuse to reorganize below the latest checkpoint. Notaries cannot
make blocks, censor transactions, or touch claims, and the rule ends at a
fixed height. The question is who holds the keys during those years.

| # | Scenario | Advantages | Disadvantages |
|---|---|---|---|
| A | **No notaries**: proof of work and ASERT only | No trusted party; simplest code; strongest "fair launch" story | A small merge-mined chain can be rewritten by any large Bitcoin pool at almost no cost (CoiledCoin was destroyed this way in 2012); exchanges need very many confirmations or will not list |
| B | **Checkpoints hard-coded in each software release** (Bitcoin 2010–2014) | No live keys to steal or coerce; easy to audit | Protection only up to the last release (weeks or months); users must upgrade; the developers still choose the checkpoints |
| C | **Owner holds all keys** (e.g. 5 of 7, on separate devices and places) | Works with an anonymous launch; quick to set up; checkpoints every 6 hours | One party can certify a chain, or stop certifying; theft or coercion of the owner affects the whole set; critics will call it central control |
| D | **Seven independent parties** (known people, companies, foundations) | Most credible; no single party controls checkpoints; collusion is needed to misbehave, and equivocation is provable | Hard to recruit while anonymous; named parties can be pressured; checkpoints stop if three of seven go offline |
| E | **Mixed**: owner 3 keys, 4 independent, threshold 5 | The owner cannot certify alone; independents cannot certify without the owner, so no outside group can take over | The owner can still stop checkpoints (by withholding); recruiting four parties is still needed |
| F | **Merge-mining pools as notaries** | Pools are already pseudonymous businesses with an interest in a stable chain; recruited naturally once they merge-mine | Pools are exactly the parties able to attack; hashrate concentration becomes notary concentration; not available on day one |
| G | **"First anchored in Bitcoin wins"** instead of keys | No keys at all | Anyone can anchor any chain, including an attacker's private chain; needs Bitcoin header validation in Olive nodes; complex and not convincing |

## Decision (2026-12-06)

C at launch, then E, then the fixed sunset, after which Olive follows
Bitcoin Core's current practice (no checkpoints; minimum chain work and
`assumevalid` only). G is not planned: anchoring cannot tell an honest
chain from an attacker's.

## Original recommendation

Start with **C**, stated openly in the release notes, with the fixed
sunset at height 210,240 and equivocation proofs public. Plan a move to
**E** (or **E** with pools as the independents, i.e. F) as soon as
independent parties or pools are willing: replacing keys needs only a
software release, and nodes that miss it lose protection but never
follow a wrong chain. If no notary scheme is acceptable, **B** is the
fallback, with exchanges told to wait for a release checkpoint.
