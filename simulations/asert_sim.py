#!/usr/bin/env python3
# Copyright (c) 2026 The Olive developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or http://www.opensource.org/licenses/mit-license.php.
"""Simulation of Olive's difficulty algorithm, aserti3-2d (doc/olive/spec/03-consensus.md
section 3.4), to choose the half-life tau.

Blocks are found by a Poisson process: at hashrate H (in units of "one block per
600 s at difficulty 1") a block of difficulty D takes an exponential time with mean
600 * D / H. Targets follow the exact integer aserti3-2d computation (16 fractional
bits, cubic approximation), anchored at genesis as in Olive, with Bitcoin's
pow_limit. Timestamps obey the median-time-past and 2-hour future rules.

Scenarios (30 days each unless noted, several seeds averaged):

  steady       constant hashrate
  jump_up      hashrate x100 on day 5 (a large pool starts merge-mining)
  jump_down    hashrate /100 on day 5 (a large pool stops)
  flapping     hashrate alternates between 1 and 10 every 24 hours
  timewarp     a miner with 30% of the hashrate dates its blocks 2 hours ahead
  launch_low   anchor difficulty 1,000x too low for the hashrate at launch (first 3 days)
  launch_high  anchor difficulty 1,000x too high (first 10 days)

Usage: asert_sim.py [--seeds N] [--half-lives 3600,43200,172800] [--markdown]
       asert_sim.py --launch-table 43200 [--seeds N] [--markdown]
Deterministic for given arguments.
"""

import argparse
import math
import random
import statistics

SPACING = 600
POW_LIMIT = (1 << 224) - 1
DAY = 86_400
# Hashrates and difficulties are relative to BASE, far above the minimum difficulty,
# so that ASERT can lower the difficulty when hashrate falls (it never goes below
# pow_limit's difficulty 1).
BASE = 1e6


def asert_target(anchor_target, time_diff, height_diff, half_life, pow_limit=POW_LIMIT, spacing=SPACING):
    """aserti3-2d, as src/pow.cpp CalculateASERT (written from the BCH specification)."""
    numerator = (time_diff - spacing * (height_diff + 1)) * 65536
    exponent = abs(numerator) // half_life
    if numerator < 0:
        exponent = -exponent
    shifts = exponent >> 16
    frac = exponent - shifts * 65536
    factor = 65536 + ((195766423245049 * frac + 971821376 * frac ** 2 + 5127 * frac ** 3 + 2 ** 47) >> 48)
    target = anchor_target * factor
    shifts -= 16
    target = target << shifts if shifts >= 0 else target >> -shifts
    if target == 0:
        return 1
    return min(target, pow_limit)


def difficulty(target):
    return POW_LIMIT / target


def simulate(half_life, hashrate, duration, seed, anchor_difficulty=1.0, liar_share=0.0, liar_ahead=7200):
    """Mine blocks until `duration` seconds; hashrate(t) gives the hashrate at time t,
    relative to the one that finds blocks every 600 s at anchor difficulty 1 (both
    scaled by BASE). Returns a list of (real time, timestamp, difficulty) per block."""
    rng = random.Random(seed)
    anchor_target = int(POW_LIMIT / (anchor_difficulty * BASE))
    genesis_time = 0
    anchor_parent_time = genesis_time - SPACING
    now = 0.0
    times = [genesis_time]  # block timestamps, genesis first
    blocks = []
    height = 0
    while True:
        target = asert_target(anchor_target, times[-1] - anchor_parent_time, height, half_life)
        d = difficulty(target)
        # Exponential waiting time with piecewise-constant hashrate: integrate work.
        work = rng.expovariate(1.0) * SPACING * d
        while True:
            h = hashrate(now) * BASE
            step = 3600.0 - (now % 3600.0)  # hashrate changes only on the hour
            if work <= h * step:
                now += work / h
                break
            work -= h * step
            now += step
        if now > duration:
            return blocks
        mtp = sorted(times[-11:])[len(times[-11:]) // 2]
        stamp = int(now)
        liar = bool(liar_share) and rng.random() < liar_share
        if liar:
            stamp = int(now) + liar_ahead
        stamp = max(stamp, mtp + 1)
        times.append(stamp)
        height += 1
        blocks.append((now, stamp, d, liar))


def summary(blocks, start=0.0, end=None):
    sel = [b for b in blocks if b[0] >= start and (end is None or b[0] < end)]
    intervals = [b2[0] - b1[0] for b1, b2 in zip(sel, sel[1:])]
    return sel, intervals


def scenario_results(half_life, seeds):
    out = {}

    def avg(f):
        return statistics.mean(f(s) for s in range(seeds))

    # Steady: mean interval and its spread.
    def steady(s):
        b = simulate(half_life, lambda t: 1.0, 30 * DAY, s)
        _, iv = summary(b)
        return statistics.mean(iv), statistics.pstdev(iv)
    vals = [steady(s) for s in range(seeds)]
    out["steady_mean"] = statistics.mean(v[0] for v in vals)
    out["steady_sd"] = statistics.mean(v[1] for v in vals)

    # Jump up x100 on day 5: blocks ahead of schedule at day 30, hours until the
    # 144-block moving average interval is back within 10% of 600 s.
    def jump(s, factor):
        b = simulate(half_life, lambda t: 1.0 if t < 5 * DAY else factor, 30 * DAY, s)
        ahead = len(b) - 30 * DAY / SPACING
        settle = None
        after = [x for x in b if x[0] >= 5 * DAY]
        for i in range(144, len(after)):
            window = (after[i][0] - after[i - 144][0]) / 144
            if abs(window - SPACING) <= 0.1 * SPACING:
                settle = (after[i][0] - 5 * DAY) / 3600
                break
        longest = max((b2[0] - b1[0] for b1, b2 in zip(b, b[1:]) if b2[0] >= 5 * DAY), default=0)
        return ahead, settle if settle is not None else float("nan"), longest
    vals = [jump(s, 100.0) for s in range(seeds)]
    out["up_ahead"] = statistics.mean(v[0] for v in vals)
    out["up_settle_h"] = statistics.mean(v[1] for v in vals)
    vals = [jump(s, 0.01) for s in range(seeds)]
    out["down_behind"] = -statistics.mean(v[0] for v in vals)
    out["down_settle_h"] = statistics.mean(v[1] for v in vals)
    out["down_longest_h"] = statistics.mean(v[2] for v in vals) / 3600

    # Flapping between 1 and 10 every day.
    def flapping(s):
        b = simulate(half_life, lambda t: 1.0 if int(t // DAY) % 2 == 0 else 10.0, 30 * DAY, s)
        _, iv = summary(b, start=2 * DAY)
        per_day = [sum(1 for x in b if d * DAY <= x[0] < (d + 1) * DAY) for d in range(2, 30)]
        return statistics.mean(iv), max(per_day), min(per_day)
    vals = [flapping(s) for s in range(seeds)]
    out["flap_mean"] = statistics.mean(v[0] for v in vals)
    out["flap_max_day"] = statistics.mean(v[1] for v in vals)
    out["flap_min_day"] = statistics.mean(v[2] for v in vals)

    # A 30% miner dating blocks 2 hours ahead: extra blocks over 30 days. (Its share
    # of blocks stays its share of hashrate in this model, which draws the miner of
    # each block by hashrate; what it gains is cheaper blocks for everyone after its own.)
    out["timewarp_extra_pct"] = avg(lambda s: (len(simulate(half_life, lambda t: 1.0, 30 * DAY, s, liar_share=0.3)) /
                                              len(simulate(half_life, lambda t: 1.0, 30 * DAY, s)) - 1) * 100)
    # The difficulty of the block after a lie, relative to the one before it.
    def lie_discount(s):
        b = simulate(half_life, lambda t: 1.0, 10 * DAY, s, liar_share=0.3)
        ratios = [b2[2] / b1[2] for b1, b2 in zip(b, b[1:]) if b1[3]]
        return (1 - statistics.mean(ratios)) * 100
    out["lie_discount_pct"] = avg(lie_discount)

    # Launch with the anchor 1,000x too low: blocks in the first hour and day.
    def launch_low(s):
        b = simulate(half_life, lambda t: 1000.0, 3 * DAY, s, anchor_difficulty=1.0)
        return sum(1 for x in b if x[0] < 3600), sum(1 for x in b if x[0] < DAY)
    vals = [launch_low(s) for s in range(seeds)]
    out["low_first_hour"] = statistics.mean(v[0] for v in vals)
    out["low_first_day"] = statistics.mean(v[1] for v in vals)

    # Launch with the anchor 1,000x too high: hours to the first block, and to
    # 10-minute blocks (144-block average within 10% of 600 s).
    def launch_high(s):
        b = simulate(half_life, lambda t: 1.0, 40 * DAY, s, anchor_difficulty=1000.0)
        first = b[0][0] / 3600 if b else float("nan")
        settle = float("nan")
        for i in range(144, len(b)):
            if abs((b[i][0] - b[i - 144][0]) / 144 - SPACING) <= 0.1 * SPACING:
                settle = b[i][0] / 3600
                break
        return first, settle
    vals = [launch_high(s) for s in range(seeds)]
    out["high_first_h"] = statistics.mean(v[0] for v in vals)
    out["high_settle_h"] = statistics.mean(v[1] for v in vals)
    return out


ROWS = [
    ("steady_mean", "Steady hashrate: mean block interval (s)", "{:.0f}"),
    ("steady_sd", "Steady hashrate: standard deviation of intervals (s)", "{:.0f}"),
    ("up_ahead", "Hashrate x100 on day 5: blocks ahead of schedule on day 30", "{:.0f}"),
    ("up_settle_h", "Hashrate x100: hours until 10-minute blocks again", "{:.1f}"),
    ("down_behind", "Hashrate /100 on day 5: blocks behind schedule on day 30", "{:.0f}"),
    ("down_settle_h", "Hashrate /100: hours until 10-minute blocks again", "{:.1f}"),
    ("down_longest_h", "Hashrate /100: longest block interval (hours)", "{:.1f}"),
    ("flap_mean", "Hashrate 1x/10x on alternate days: mean interval (s)", "{:.0f}"),
    ("flap_max_day", "Flapping: most blocks in a day (144 expected)", "{:.0f}"),
    ("flap_min_day", "Flapping: fewest blocks in a day", "{:.0f}"),
    ("timewarp_extra_pct", "30% miner dating blocks +2 h: extra blocks (%)", "{:.1f}"),
    ("lie_discount_pct", "Dating a block +2 h: next block's difficulty lower by (%)", "{:.0f}"),
    ("low_first_hour", "Anchor 1,000x too easy: blocks in the first hour", "{:.0f}"),
    ("low_first_day", "Anchor 1,000x too easy: blocks in the first day", "{:.0f}"),
    ("high_first_h", "Anchor 1,000x too hard: hours to the first block", "{:.1f}"),
    ("high_settle_h", "Anchor 1,000x too hard: hours until 10-minute blocks", "{:.1f}"),
]


def launch_table(half_life, seeds, markdown):
    """Hashrate at launch relative to the one the anchor expects, and what follows."""
    rows = []
    for ratio in (1000, 100, 10, 4, 1, 0.25, 0.1, 0.01):
        def run(s):
            b = simulate(half_life, lambda t: ratio, 30 * DAY, s)
            settle = float("nan")
            for i in range(144, len(b)):
                if abs((b[i][0] - b[i - 144][0]) / 144 - SPACING) <= 0.1 * SPACING:
                    settle = b[i][0] / 3600
                    break
            return (b[0][0] / 3600 if b else float("nan"), sum(1 for x in b if x[0] < 3600),
                    sum(1 for x in b if x[0] < DAY), settle)
        vals = [run(s) for s in range(seeds)]
        rows.append((ratio, *(statistics.mean(v[i] for v in vals) for i in range(4))))
    head = ("Hashrate / expected", "Hours to block 1", "Blocks, first hour", "Blocks, first day", "Hours to 10-min blocks")
    if markdown:
        print("| " + " | ".join(head) + " |")
        print("|---|---|---|---|---|")
        for r in rows:
            print(f"| {r[0]:g} | {r[1]:.2f} | {r[2]:.0f} | {r[3]:.0f} | {r[4]:.0f} |")
    else:
        for r in rows:
            print(f"{r[0]:>10g} {r[1]:10.2f} {r[2]:8.0f} {r[3]:8.0f} {r[4]:8.0f}")


def label(half_life):
    return f"tau = {half_life // 3600} h" if half_life < 2 * DAY else f"tau = {half_life // DAY} d"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--half-lives", default="3600,43200,172800")
    parser.add_argument("--markdown", action="store_true")
    parser.add_argument("--launch-table", type=int, metavar="TAU", help="instead: launch outcomes by hashrate/anchor ratio for half-life TAU (s)")
    args = parser.parse_args()
    if args.launch_table:
        launch_table(args.launch_table, args.seeds, args.markdown)
        return
    half_lives = [int(x) for x in args.half_lives.split(",")]
    results = {h: scenario_results(h, args.seeds) for h in half_lives}
    if args.markdown:
        print("| Scenario | " + " | ".join(label(h) for h in half_lives) + " |")
        print("|---|" + "---|" * len(half_lives))
    for key, text, fmt in ROWS:
        cells = [fmt.format(results[h][key]) if not math.isnan(results[h][key]) else "–" for h in half_lives]
        if args.markdown:
            print(f"| {text} | " + " | ".join(cells) + " |")
        else:
            print(f"{text:<66}" + "".join(f"{c:>12}" for c in cells))


if __name__ == "__main__":
    main()
