"""Figures for slides / report from analysis/results. Run after model.py."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RES, FIG = ROOT / "analysis/results", ROOT / "analysis/figures"
FIG.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"figure.dpi": 200, "axes.spines.top": False, "axes.spines.right": False, "font.size": 9})
RAW, ADJ = "#9aa5b1", "#3b6ea8"

m = pd.read_csv(RES / "raw_vs_adjusted.csv")
gaps = pd.read_csv(RES / "gaps.csv")

# ---- Fig 1: raw vs adjusted mean by visit category
c = m[m.variable == "category"].iloc[::-1].reset_index(drop=True)
fig, ax = plt.subplots(figsize=(6.4, 3.6))
for i, r in c.iterrows():
    ax.plot([r.raw_lo, r.raw_hi], [i + 0.15] * 2, color=RAW, lw=1.5)
    ax.plot([r.adjusted_lo, r.adjusted_hi], [i - 0.15] * 2, color=ADJ, lw=1.5)
ax.scatter(c.raw, c.index + 0.15, color=RAW, s=22, label="raw mean", zorder=3)
ax.scatter(c.adjusted, c.index - 0.15, color=ADJ, s=22, label="adjusted (same age/sex/era mix)", zorder=3)
ax.set_yticks(c.index, [f"{l}  (n={n:,})" for l, n in zip(c.level, c.visits)])
ax.set_xlabel("medication requests per visit (95% CI, patient bootstrap)")
ax.set_title("Visit-type differences mostly survive adjustment", loc="left", fontsize=10)
ax.legend(frameon=False, fontsize=7, loc="lower right")
fig.tight_layout()
fig.savefig(FIG / "category_raw_vs_adjusted.png")

# ---- Fig 2: sex and era, raw vs adjusted
fig, axes = plt.subplots(1, 2, figsize=(7.6, 2.9), gridspec_kw={"width_ratios": [1, 2.2]})
for ax, var, title in [(axes[0], "gender", "Sex"), (axes[1], "era", "Era of visit")]:
    s = m[m.variable == var].reset_index(drop=True)
    x = range(len(s))
    ax.errorbar([i - 0.12 for i in x], s.raw, yerr=[s.raw - s.raw_lo, s.raw_hi - s.raw],
                fmt="o", color=RAW, ms=4, capsize=2, label="raw")
    ax.errorbar([i + 0.12 for i in x], s.adjusted, yerr=[s.adjusted - s.adjusted_lo, s.adjusted_hi - s.adjusted],
                fmt="o", color=ADJ, ms=4, capsize=2, label="adjusted")
    ax.set_xticks(list(x), s.level)
    ax.set_title(title, loc="left", fontsize=10)
    ax.set_ylim(0, 1.8)
axes[0].set_ylabel("requests per visit")
axes[1].legend(frameon=False, fontsize=7)
fig.tight_layout()
fig.savefig(FIG / "sex_era_raw_vs_adjusted.png")

# ---- Fig 3: how much of each gap remains
g = gaps.iloc[::-1].reset_index(drop=True)
labels = {"gender: male - female": "Male − female",
          "era: 2001-10 - 2016-20": "2001–10 − 2016–20",
          "category: Check-up - Problem / symptom": "Check-up − problem/symptom",
          "category: Inpatient - Emergency": "Inpatient − emergency"}
fig, ax = plt.subplots(figsize=(6.4, 2.6))
y = range(len(g))
ax.barh([i + 0.18 for i in y], g.raw_gap, height=0.34, color=RAW, label="raw gap")
ax.barh([i - 0.18 for i in y], g.adjusted_gap, height=0.34, color=ADJ, label="adjusted gap",
        xerr=[g.adjusted_gap - g.adj_gap_lo, g.adj_gap_hi - g.adjusted_gap], error_kw=dict(lw=1, capsize=2))
for i, r in g.iterrows():
    ax.text(max(r.raw_gap, r.adj_gap_hi) + 0.03, i, f"{r.share_remaining:.0%} remains", va="center", fontsize=7)
ax.axvline(0, color="black", lw=0.6)
ax.set_yticks(list(y), [labels[c] for c in g.comparison])
ax.set_xlabel("difference in requests per visit")
ax.set_xlim(-0.45, 1.25)
ax.legend(frameon=False, fontsize=7, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2)
fig.tight_layout()
fig.savefig(FIG / "gap_shrinkage.png")
print("saved", *sorted(p.name for p in FIG.glob("*.png")))

# ---- Fig 4: renewed vs new requests per visit, by visit category
r = pd.read_csv(RES / "renewal_by_category.csv").iloc[::-1].reset_index(drop=True)
NEW = "#E07B39"
fig, ax = plt.subplots(figsize=(6.4, 3.6))
ax.barh(r.index, r.renewed_per_visit, color=ADJ, height=0.6, label="renewal (same drug as an earlier visit)")
ax.barh(r.index, r.new_per_visit, left=r.renewed_per_visit, color=NEW, height=0.6, label="new drug for this patient")
for i, row in r.iterrows():
    if row.requests >= 40:
        ax.text(row.renewed_per_visit + row.new_per_visit + 0.03, i, f"{row.renewal_share:.0%} renewed",
                va="center", fontsize=7, color="#4A5568")
ax.set_yticks(r.index, [f"{c}  (n={n:,})" for c, n in zip(r.category, r.visits)])
ax.set_xlabel("medication requests per visit")
ax.set_xlim(0, 1.75)
ax.legend(frameon=False, fontsize=7, loc="lower right")
fig.tight_layout()
fig.savefig(FIG / "renewal_by_category.png")
