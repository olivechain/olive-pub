#!/usr/bin/env python3
# Copyright (c) 2026 The Olive developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or http://www.opensource.org/licenses/mit-license.php.
"""Simulation of Olive's adaptive block weight limit (doc/olive/spec/03-consensus.md
section 3.1.1):

  L(h) = min(16M, max(4M, 2 x lower median of the weights of blocks h-4032 ... h-1))

Two questions:

1. Can miners who fill their blocks with their own transactions raise the limit,
   how fast, and at what cost? Miners with a share f of the blocks fill every block
   they find to the limit; the others' blocks carry the real demand (1M weight).
   The cost is the fee share that leaves the block (04 section 4.6: 50% of fees go
   to the pool) at the minimum relay fee of 1 sat/vB.
2. Does the limit follow real demand? Demand grows from 1M weight and doubles
   every year; every miner fills blocks up to the demand.

Usage: blockweight_sim.py [--markdown] [--seed N]
"""

import argparse
import random
from collections import deque

WINDOW = 4032
FLOOR = 4_000_000
CEILING = 16_000_000
BLOCKS_PER_DAY = 144
COIN = 100_000_000
MIN_FEE_PER_VB = 1          # sat/vB
FEE_POOL_SHARE = 0.5


class Limit:
    """The limit from the weights of the last WINDOW blocks (missing ones count as 0)."""

    def __init__(self, initial=0):
        self.window = deque([initial] * WINDOW, maxlen=WINDOW)

    def value(self):
        weights = sorted(self.window)
        median = weights[(WINDOW - 1) // 2]
        return min(CEILING, max(FLOOR, 2 * median))

    def add(self, weight):
        self.window.append(weight)


def stuffing(share, days, rng, demand=1_000_000):
    """Miners with `share` of the blocks fill them to the limit."""
    limit = Limit(initial=demand)
    reached = {}
    junk_vbytes = 0
    for h in range(days * BLOCKS_PER_DAY):
        cur = limit.value()
        for level in (8_000_000, 16_000_000):
            if cur >= level and level not in reached:
                reached[level] = h / BLOCKS_PER_DAY
        if rng.random() < share:
            junk_vbytes += max(0, cur - demand) // 4
            limit.add(cur)
        else:
            limit.add(min(demand, cur))
    cost = junk_vbytes * MIN_FEE_PER_VB * FEE_POOL_SHARE / COIN
    return reached, cost, limit.value()


def organic(years, growth_per_year=2.0, start=1_000_000):
    limit = Limit(initial=start)
    rows = []
    for h in range(years * 365 * BLOCKS_PER_DAY):
        t = h / (365 * BLOCKS_PER_DAY)
        demand = start * growth_per_year ** t
        cur = limit.value()
        limit.add(min(int(demand), cur))
        if h % (BLOCKS_PER_DAY * 365 // 2) == 0:
            rows.append((t, int(demand), cur))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--markdown", action="store_true")
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    rng = random.Random(args.seed)

    print("Block stuffing (other blocks at 1M weight), over 180 days:\n")
    head = ("Share of blocks filled", "Days to 8M", "Days to 16M", "Fee cost (OLV, 1 sat/vB, 50% to the pool)", "Limit after 180 days")
    if args.markdown:
        print("| " + " | ".join(head) + " |")
        print("|---|---|---|---|---|")
    for share in (0.3, 0.45, 0.5, 0.55, 0.6, 0.8, 1.0):
        reached, cost, final = stuffing(share, 180, rng)
        cells = (f"{share:.0%}", f"{reached[8_000_000]:.0f}" if 8_000_000 in reached else "never",
                 f"{reached[16_000_000]:.0f}" if 16_000_000 in reached else "never", f"{cost:,.0f}", f"{final / 1e6:.0f}M")
        print(("| " + " | ".join(cells) + " |") if args.markdown else "  ".join(f"{c:>12}" for c in cells))

    print("\nDemand doubling every year, from 1M weight:\n")
    if args.markdown:
        print("| Year | Demand (weight) | Limit | Room |")
        print("|---|---|---|---|")
    for t, demand, cur in organic(6):
        cells = (f"{t:.1f}", f"{demand / 1e6:.1f}M", f"{cur / 1e6:.1f}M", f"{cur / demand:.1f}x")
        print(("| " + " | ".join(cells) + " |") if args.markdown else "  ".join(f"{c:>10}" for c in cells))


if __name__ == "__main__":
    main()
