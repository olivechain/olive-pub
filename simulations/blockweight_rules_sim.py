#!/usr/bin/env python3
# Copyright (c) 2026 The Olive developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or http://www.opensource.org/licenses/mit-license.php.
"""Rules against block stuffing for Olive's adaptive block weight limit (open issue
29, doc/olive/notes/block-stuffing.md).

The current rule (spec 03 section 3.1.1):

  L(h) = min(16M, max(4M, 2 x lower median of the weights of blocks h-W ... h-1)),  W = 4,032

Candidate rules, each simulated against the same two scenarios:

  A  current rule (no cost beyond the miner's own transactions, which may pay 0 fee)
  B  longer window: W = 13,104 (13 weeks) or 26,208 (26 weeks)
  C  minimum fee for weight above the median: each vbyte above max(4M, median)
     must pay R sat/vB, as fees (50% to the pool, the rest to the miner)
  D  excess-weight penalty (Monero's rule): the coinbase gives up
     S x k x ((w - B) / B)^2 to the reward pool, B = max(4M, median), S = subsidy
  E  growth cap: the limit may grow by at most a factor G per window
     (G = 2^(1/13): at most doubling per year)
  D+E the penalty and the growth cap together

Scenario 1, stuffing: miners with a share f of the blocks stuff blocks with their own
transactions to raise the limit. Under A, B and E they fill every block to the limit.
Under C and D they choose how far above the median to fill (a fraction of the room
between the median and the limit); the table shows the fastest and the cheapest way
to 16M, and the cost paid to the pool (gross: the stuffers get about f of it back
over later years through the subsidy).

Scenario 2, real demand: demand starts at 1M weight and doubles every year; users pay
r sat/vB. A miner includes a transaction when what it keeps of its fee covers the
penalty or the minimum fee it causes. The table reports the limit after each year.

The subsidy is held at 69 OLV (the level after the 30-day slow start).

Usage: blockweight_rules_sim.py [--markdown] [--quick]
"""

import argparse
import bisect
import math
from collections import deque

FLOOR = 4_000_000
CEILING = 16_000_000
BLOCKS_PER_DAY = 144
COIN = 100_000_000
SUBSIDY = 69 * COIN
FEE_POOL_SHARE = 0.5
WINDOW = 4032


class Window:
    """Sliding window of block weights with an O(W) insert/remove sorted copy."""

    def __init__(self, size, initial):
        self.size = size
        self.fifo = deque([initial] * size)
        self.sorted = [initial] * size

    def median(self):
        return self.sorted[(self.size - 1) // 2]

    def add(self, weight):
        old = self.fifo.popleft()
        del self.sorted[bisect.bisect_left(self.sorted, old)]
        bisect.insort(self.sorted, weight)
        self.fifo.append(weight)


class Rule:
    def __init__(self, name, window=WINDOW, min_fee=0, penalty_k=0.0, growth=None):
        self.name = name
        self.window = window
        self.min_fee = min_fee            # C: sat/vB above the base
        self.penalty_k = penalty_k        # D: share of the subsidy at w = 2B
        self.growth = growth              # E: max factor per window

    def run(self, blocks, weight_fn, initial):
        """Run `blocks` blocks; weight_fn(h, base, limit) -> weight. Returns per-block
        (base, limit, weight, pool cost in sat)."""
        win = Window(self.window, initial)
        limits = deque(maxlen=self.window)
        for h in range(blocks):
            med = win.median()
            base = max(FLOOR, med)
            limit = min(CEILING, max(FLOOR, 2 * med))
            if self.growth is not None:
                # The limit one window earlier; the floor before the chain had a window
                # (spec 03 section 3.1.1).
                earlier = limits[0] if len(limits) == self.window else FLOOR
                limit = max(FLOOR, min(limit, int(earlier * self.growth)))
            limits.append(limit)
            w = min(limit, weight_fn(h, base, limit))
            yield base, limit, w, self.cost(w, base)
            win.add(w)

    def cost(self, w, base):
        """Satoshis the block's miner gives up to the reward pool for weight above the base."""
        excess = max(0, w - base)
        c = 0.0
        if self.min_fee:
            c += excess / 4 * self.min_fee * FEE_POOL_SHARE
        if self.penalty_k:
            c += SUBSIDY * self.penalty_k * (excess / base) ** 2
        return c

    def marginal(self, w, base):
        """Cost to the miner of one more weight unit at weight w (sat/WU)."""
        if w < base:
            return 0.0
        m = 0.0   # C is a floor on each transaction's fee rate, checked by the caller
        if self.penalty_k:
            m += 2 * SUBSIDY * self.penalty_k * (w - base) / base ** 2
        return m


def stuffing(rule, share, days, level):
    """Miners with `share` of the blocks (taken in turn, deterministically) stuff to
    base + level x (limit - base); the others carry 1M weight."""
    demand = 1_000_000
    acc = 0.0
    reached = {}
    cost = 0.0
    def weight(h, base, limit):
        nonlocal acc
        acc += share
        if acc >= 1:
            acc -= 1
            return base + int(level * (limit - base)) if limit > base else limit
        return demand
    n = days * BLOCKS_PER_DAY
    stuffed_blocks = 0
    for h, (base, limit, w, c) in enumerate(rule.run(n, weight, demand)):
        for lv in (8_000_000, 16_000_000):
            if limit >= lv and lv not in reached:
                reached[lv] = h / BLOCKS_PER_DAY
        if w > demand:
            cost += c
            stuffed_blocks += 1
    return reached, cost / COIN, stuffed_blocks


def stuffing_paths(rule, share, days):
    """For the rules with a cost (C, D): the fastest way to 16M and the cheapest one,
    among the stuffing levels tried, within `days`."""
    paths = []
    for level in (1.0, 0.5, 0.25, 0.1, 0.05, 0.02):
        reached, cost, _ = stuffing(rule, share, days, level)
        if 16_000_000 in reached:
            paths.append((reached[16_000_000], cost, level, reached))
    if not paths:
        return None, None
    return min(paths), min(paths, key=lambda p: (p[1], p[0]))


def organic(rule, years, fee_rate):
    """Demand doubling every year from 1M weight, paying fee_rate sat/vB. The miner
    includes weight while its kept fee per weight unit covers the marginal cost."""
    keep = fee_rate / 4 * (1 - FEE_POOL_SHARE)
    def weight(h, base, limit):
        demand = int(1_000_000 * 2 ** (h / (365 * BLOCKS_PER_DAY)))
        w = min(demand, limit)
        if w <= base:
            return w
        if rule.min_fee and fee_rate < rule.min_fee:
            return base
        # largest w' in [base, w] with marginal(w') <= keep
        if rule.marginal(w, base) <= keep:
            return w
        lo, hi = base, w
        while hi - lo > 1000:
            mid = (lo + hi) // 2
            if rule.marginal(mid, base) <= keep:
                lo = mid
            else:
                hi = mid
        return lo
    rows = []
    per_year = 365 * BLOCKS_PER_DAY
    for h, (base, limit, w, c) in enumerate(rule.run(years * per_year, weight, 1_000_000)):
        if (h + 1) % per_year == 0:
            rows.append(limit)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--markdown", action="store_true")
    parser.add_argument("--quick", action="store_true", help="fewer cases")
    args = parser.parse_args()

    g = 1_054_766 / 1_000_000  # 2^(1/13), as in consensus
    rules = [
        Rule("A current"),
        Rule("B window 13 weeks", window=13_104),
        Rule("B window 26 weeks", window=26_208),
        Rule("C min fee 10 sat/vB", min_fee=10),
        Rule("C min fee 100 sat/vB", min_fee=100),
        Rule("D penalty k=1", penalty_k=1.0),
        Rule("D penalty k=0.1", penalty_k=0.1),
        Rule("E growth cap 2x/year", growth=g),
        Rule("D+E k=0.1, 2x/year", penalty_k=0.1, growth=g),
        Rule("D+E k=1, 2x/year", penalty_k=1.0, growth=g),
    ]
    if args.quick:
        rules = [rules[0], rules[5], rules[8]]
    days = 730
    shares = (0.55, 0.67, 1.0)

    def row(cells):
        print(("| " + " | ".join(cells) + " |") if args.markdown else "  ".join(f"{c:>22}" for c in cells))

    print(f"Stuffing within {days} days (other blocks at 1M weight); cost = paid to the pool, OLV:\n")
    row(["Rule", "Share", "Level", "Days to 8M", "Days to 16M", "Cost (OLV)"])
    if args.markdown:
        print("|---|---|---|---|---|---|")
    for rule in rules:
        for share in shares:
            if rule.min_fee or rule.penalty_k:
                fastest, cheapest = stuffing_paths(rule, share, days)
                if fastest is None:
                    row([rule.name, f"{share:.0%}", "-", "-", "never", "-"])
                    continue
                cases = [fastest] if cheapest == fastest else [fastest, cheapest]
            else:
                reached, cost, _ = stuffing(rule, share, days, 1.0)
                cases = [(reached.get(16_000_000, math.inf), cost, 1.0, reached)]
            for d16, cost, level, reached in cases:
                fmt = lambda v: f"{reached[v]:.0f}" if v in reached else "never"
                row([rule.name, f"{share:.0%}", f"{level:g}", fmt(8_000_000), fmt(16_000_000), f"{cost:,.0f}"])

    years = 6
    print(f"\nReal demand doubling every year from 1M weight; limit at the end of each year (M weight):\n")
    row(["Rule", "Fee rate (sat/vB)"] + [f"Y{y + 1} (demand {2 ** (y + 1)}M)" for y in range(years)])
    if args.markdown:
        print("|" + "---|" * (2 + years))
    for rule in rules:
        for fee_rate in (2, 20, 200):
            if not (rule.min_fee or rule.penalty_k) and fee_rate != 2:
                continue
            limits = organic(rule, years, fee_rate)
            row([rule.name, str(fee_rate) if (rule.min_fee or rule.penalty_k) else "any"] + [f"{lim / 1e6:.1f}" for lim in limits])


if __name__ == "__main__":
    main()
