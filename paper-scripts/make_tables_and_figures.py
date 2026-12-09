#!/usr/bin/env python3
"""Recompute the tables and figures of the Olive paper.

Usage: make_tables_and_figures.py [--out DIR] [--bench CSV]

Reads the per-repetition signature benchmark (data/slhdsa_param_bench.csv,
made by contrib/olive/bench/slhdsa_param_bench.c) and writes, into DIR:

  slhdsa_param_bench_summary.csv        Table "measured cost"
  paper_payment_weight_by_scheme.csv    Table and figure "payment weight"
  paper_olive_today_vs_limited_set.csv  Table "today vs the 2^24 set"
  paper_emission_series.csv, paper_emission_year_averages.csv, fig_emission.pdf
  paper_weight_limit_series.csv, fig_weight_limit.pdf
  fig_payment_weight.pdf

Needs Python 3 with numpy, pandas and matplotlib. Everything except the
benchmark input is computed from the consensus formulas in the paper.
"""
import argparse
import bisect
import collections
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent

plt.rcParams.update({
    "font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9, "legend.fontsize": 8,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.spines.top": False, "axes.spines.right": False,
    "legend.frameon": False, "axes.titlelocation": "left", "savefig.bbox": "tight", "savefig.dpi": 400,
    "pdf.fonttype": 42, "xtick.direction": "out", "ytick.direction": "out",
})
BLUE, ORANGE, GREY, RED = "#0072B2", "#D55E00", "#7A7A7A", "#CC3311"


# ---------------------------------------------------------------- benchmark
def bench_summary(bench_csv, out):
    df = pd.read_csv(bench_csv)
    summ = df.groupby(["set", "op"], sort=False).agg(
        n=("ms", "size"), median_ms=("ms", "median"), min_ms=("ms", "min"), max_ms=("ms", "max"),
        mean_compressions=("sha256_compressions", "mean"), min_c=("sha256_compressions", "min"),
        max_c=("sha256_compressions", "max"), pk_bytes=("pk_bytes", "first"), sig_bytes=("sig_bytes", "first")).reset_index()
    summ["ns_per_compression"] = 1e6 * summ["median_ms"] / summ["mean_compressions"]
    summ.to_csv(out / "slhdsa_param_bench_summary.csv", index=False)
    return summ


# ------------------------------------------------------------ payment weight
def compact_size(n):
    return 1 if n < 253 else 3


def push_len(n):
    return 1 if n <= 75 else 2 if n <= 255 else 3


NONWITNESS = 137  # version 4, counts 2, input 41, two 43-byte outputs, lock time 4


def payment_weight(pk, sig):
    """Witness bytes and weight of a one-input, two-output payment from a single-key leaf."""
    key = pk + 1                                   # version byte
    leaf = push_len(key) + key + 1                 # <key> OP_CHECKSIG...
    wit = 2 + 1 + compact_size(sig) + sig + compact_size(leaf) + leaf + 1 + 1
    return wit, 4 * NONWITNESS + wit


SCHEMES = [
    ("SLH-DSA-SHA2-128f (FIPS 205)", "hash", 32, 17088),
    ("SLH-DSA-SHA2-128s (FIPS 205; Olive today)", "hash", 32, 7856),
    ("Kudinov-Nick, 2^40 signatures", "hash", 32, 4036),
    ("SLH-DSA-SHA2-128-24 (SP 800-230 draft)", "hash", 32, 3856),
    ("XMSS-SHA2_10_256 (RFC 8391)", "hash", 68, 2500),
    ("ML-DSA-44 (FIPS 204)", "lattice", 1312, 2420),
    ("FN-DSA-512 / Falcon-512 (padded)", "lattice", 897, 666),
]


def capacity_table(out):
    rows = []
    for name, fam, pk, sig in SCHEMES:
        wit, w = payment_weight(pk, sig)
        rows.append(dict(scheme=name, family=fam, pk_bytes=pk, sig_bytes=sig, witness_bytes=wit, weight_wu=w,
                         vbytes=w / 4, tx_bytes=NONWITNESS + wit))
    # Bitcoin Taproot key-path spend: marker and flag 2, item count 1, signature 1 + 64.
    rows.append(dict(scheme="Schnorr, Bitcoin Taproot key path (reference)", family="ec", pk_bytes=32, sig_bytes=64,
                     witness_bytes=68, weight_wu=4 * NONWITNESS + 68, vbytes=(4 * NONWITNESS + 68) / 4,
                     tx_bytes=NONWITNESS + 68))
    cap = pd.DataFrame(rows)
    for limit, tag in ((4_000_000, "4M"), (16_000_000, "16M")):
        cap[f"payments_per_{tag}_block"] = (limit // cap["weight_wu"]).astype(int)
    cap["payments_per_s_16M"] = cap["payments_per_16M_block"] / 600
    cap["gb_per_year_full_16M"] = cap["payments_per_16M_block"] * cap["tx_bytes"] * 52560 / 1e9
    cap.to_csv(out / "paper_payment_weight_by_scheme.csv", index=False)
    return cap


def today_vs_limited(cap, summ, out):
    def m(s, op, col):
        return float(summ[(summ.set == s) & (summ.op == op)][col].iloc[0])
    rows = []
    for s, label in (("SLH-DSA-SHA2-128s", "SLH-DSA-SHA2-128s (FIPS 205; Olive today)"),
                     ("SLH-DSA-SHA2-128-24", "SLH-DSA-SHA2-128-24 (SP 800-230 draft)")):
        r = cap[cap.scheme == label].iloc[0]
        n16 = int(r.payments_per_16M_block)
        rows.append(dict(set=s, sig_bytes=int(r.sig_bytes), weight_wu=int(r.weight_wu), vbytes=r.vbytes,
                         payments_per_4M=int(r.payments_per_4M_block), payments_per_16M=n16,
                         verify_ms=m(s, "verify", "median_ms"), verify_compressions=m(s, "verify", "mean_compressions"),
                         block16M_verify_s=n16 * m(s, "verify", "median_ms") / 1e3,
                         sign_s=m(s, "sign", "median_ms") / 1e3, sign_compressions=m(s, "sign", "mean_compressions"),
                         keygen_s=m(s, "keygen", "median_ms") / 1e3, keygen_compressions=m(s, "keygen", "mean_compressions"),
                         fee_sat_at_3sat_vb=3 * r.vbytes))
    pd.DataFrame(rows).to_csv(out / "paper_olive_today_vs_limited_set.csv", index=False)


def fig_payment_weight(cap, out):
    cap = cap.sort_values("weight_wu").reset_index(drop=True)
    colour = {"hash": BLUE, "lattice": ORANGE, "ec": GREY}
    fig, ax = plt.subplots(figsize=(6.2, 2.9))
    fig.subplots_adjust(left=0.37, right=0.985, top=0.9, bottom=0.17)
    for y, (v, fam, sch) in enumerate(zip(cap["weight_wu"] / 1000, cap["family"], cap["scheme"])):
        today = "Olive today" in sch
        ax.plot([0, v], [y, y], color="#B0B0B0", lw=0.8, zorder=1)
        ax.plot([v], [y], "o", color=colour[fam], ms=7 if today else 5, zorder=3,
                markeredgecolor="black" if today else colour[fam], markeredgewidth=0.9 if today else 0)
        ax.text(v + 0.35, y, f"{v:.2f}k" if v < 1 else f"{v:.1f}k" if v < 10 else f"{v:.0f}k", va="center", fontsize=8)
    ax.set_yticks(range(len(cap)))
    ax.set_yticklabels(cap["scheme"])
    ax.set_xlim(0, 20.5)
    ax.set_xticks([0, 5, 10, 15, 20])
    ax.set_ylim(-0.6, len(cap) - 0.4)
    ax.set_xlabel("Weight of a one-input, two-output payment\n(thousand weight units)")
    ax.set_title("Shorter hash-based sets would halve an Olive payment's weight")
    names = {"hash": "hash-based", "lattice": "lattice-based", "ec": "elliptic curve (not quantum-safe)"}
    ax.legend(handles=[plt.Line2D([], [], marker="o", ls="", color=colour[f], ms=5, label=names[f]) for f in names],
              loc="center right")
    fig.savefig(out / "fig_payment_weight.pdf")
    plt.close(fig)


# ------------------------------------------------------------------ emission
COIN = 100_000_000
MAX_MONEY = 21_000_000 * COIN
C_ALL = 20_218_753 * COIN
D, R, H_D, YEAR = 303_311, 4_320, 52_560, 52_560
TEAM_CAP, TEAM_PERCENT = 1_050_000 * COIN, 50


def emission(claimed_pct, years=12):
    """Block subsidy in satoshi for each height, with the release after block H_D."""
    pool = MAX_MONEY - C_ALL
    subs = np.empty(years * YEAR, dtype=np.int64)
    for h in range(1, years * YEAR + 1):
        s = pool // D
        s = s * h // R if h < R else s
        subs[h - 1] = s
        pool -= s
        if h == H_D:
            unclaimed = C_ALL * (100 - claimed_pct) // 100
            team = min(unclaimed * TEAM_PERCENT // 100, TEAM_CAP)
            pool += unclaimed - team
    return subs


def emission_outputs(out):
    em = {p: emission(p) for p in (25, 50, 75)}
    days = np.arange(0, 12 * YEAR, 144)
    series = pd.DataFrame({"year": (days + 1) / YEAR, **{f"subsidy_olv_claimed_{p}pct": em[p][days] / COIN for p in em}})
    series.to_csv(out / "paper_emission_series.csv", index=False)
    rows = []
    for p, s in em.items():
        rows.append(dict(claimed_pct=p, **{f"y{y}": s[(y - 1) * YEAR: y * YEAR].mean() / COIN for y in (1, 2, 3, 4, 8, 12)},
                         first_block_after_release=s[H_D] / COIN))
    pd.DataFrame(rows).to_csv(out / "paper_emission_year_averages.csv", index=False)
    ramp = {25: "#08519C", 50: "#4292C6", 75: "#9ECAE1"}
    fig, ax = plt.subplots(figsize=(5.6, 2.8))
    for p in (25, 50, 75):
        ax.plot(series["year"], series[f"subsidy_olv_claimed_{p}pct"], color=ramp[p], lw=1.5, label=f"{p}%")
    ax.axvline(1.0, color="#9A9A9A", lw=0.7, ls=(0, (3, 2)), zorder=0)
    ax.text(1.25, 58.5, "after year 1, unclaimed balances\nenter the reward pool", fontsize=8, va="top", color="#4D4D4D")
    ax.legend(title="Balances claimed in year 1", loc="upper right", title_fontsize=8, handlelength=1.6, alignment="left")
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 60)
    ax.set_xlabel("Years since launch (52,560 blocks per year)")
    ax.set_ylabel("Block subsidy (OLV)")
    ax.set_title("Rewards stay near 2 OLV for a year, then halve every four years")
    fig.savefig(out / "fig_emission.pdf")
    plt.close(fig)


# -------------------------------------------------------------- weight limit
WINDOW, FLOOR, CEILING, GROWTH_PPM = 4_032, 4_000_000, 16_000_000, 1_054_766


def weight_limits(n_blocks, weight_fn, cap=True):
    """Limit of each block; weight_fn(height, limit) gives the block's weight."""
    window = collections.deque([0] * WINDOW)       # blocks before height 1 count as weight 0
    ordered = [0] * WINDOW
    limits = np.empty(n_blocks, dtype=np.int64)
    for h in range(1, n_blocks + 1):
        limit = min(CEILING, max(FLOOR, 2 * ordered[(WINDOW - 1) // 2]))      # lower median
        if cap:
            earlier = int(limits[h - 1 - WINDOW]) if h - WINDOW >= 1 else FLOOR
            limit = max(FLOOR, min(limit, earlier * GROWTH_PPM // 1_000_000))
        limits[h - 1] = limit
        w = int(weight_fn(h, limit))
        old = window.popleft()
        window.append(w)
        del ordered[bisect.bisect_left(ordered, old)]
        bisect.insort(ordered, w)
    return limits


def weight_limit_outputs(out):
    n = int(3.5 * YEAR)
    runs = {
        "stuffed_no_cap": weight_limits(n, lambda h, lim: lim, cap=False),
        "stuffed_with_cap": weight_limits(n, lambda h, lim: lim, cap=True),
        "demand_doubling_with_cap": weight_limits(n, lambda h, lim: min(lim, 1_000_000 * 2 ** (h / YEAR)), cap=True),
    }
    d = np.arange(0, n, 144)
    series = pd.DataFrame({"year": (d + 1) / YEAR, **{k: v[d] / 1e6 for k, v in runs.items()}})
    series.to_csv(out / "paper_weight_limit_series.csv", index=False)
    fig, ax = plt.subplots(figsize=(5.6, 2.9))
    ax.plot(series["year"], series["stuffed_no_cap"], color=RED, lw=1.2,
            label="every block full, median rule alone: 16M after 28 days")
    ax.plot(series["year"], series["stuffed_with_cap"], color=BLUE, lw=1.9,
            label="every block full, growth cap: 8M after 378 days, 16M after 742")
    ax.plot(series["year"], series["demand_doubling_with_cap"], color="#4D4D4D", lw=1.2,
            label="demand doubling each year (the cap does not bind)")
    ax.legend(loc="lower left", bbox_to_anchor=(0.03, -0.01), handlelength=1.6, labelspacing=0.25)
    ax.set_xlim(0, 3.5)
    ax.set_ylim(0, 17.2)
    ax.set_yticks([0, 4, 8, 12, 16])
    ax.set_xlabel("Years since launch")
    ax.set_ylabel("Block weight limit\n(million weight units)")
    ax.set_title("The growth cap stretches a 28-day block-size attack to two years")
    fig.savefig(out / "fig_weight_limit.pdf")
    plt.close(fig)
    return {k: (int(np.argmax(v >= 8_000_000)) + 1, int(np.argmax(v >= 16_000_000)) + 1) for k, v in runs.items()}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="paper_outputs", help="output directory")
    ap.add_argument("--bench", default=str(HERE.parent / "data" / "slhdsa_param_bench.csv"), help="benchmark CSV")
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    summ = bench_summary(args.bench, out)
    cap = capacity_table(out)
    today_vs_limited(cap, summ, out)
    fig_payment_weight(cap, out)
    emission_outputs(out)
    first = weight_limit_outputs(out)
    print(summ[["set", "op", "n", "median_ms", "mean_compressions"]].to_string(index=False))
    print(cap[["scheme", "witness_bytes", "weight_wu", "payments_per_4M_block", "payments_per_16M_block"]].to_string(index=False))
    print("first block with a limit of 8M and of 16M:", first)


if __name__ == "__main__":
    main()
