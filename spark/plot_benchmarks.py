"""Plot spark/results/benchmarks.csv -> spark/figures/scaling.png.

Rows labelled strong_* (fixed data, more cores) and weak_* (fixed cluster, more
data) are drawn in two panels. Any other labels are shown as a data-size panel.
"""
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
csv = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "spark/results/benchmarks.csv"
df = pd.read_csv(csv)
df["factor"] = df["label"].str.extract(r"x(\d+)").astype(float)
FIG = ROOT / "spark/figures"
FIG.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"figure.dpi": 150, "axes.spines.top": False, "axes.spines.right": False, "font.size": 9})
BLUE = "#3b6ea8"

strong = df[df.label.str.startswith("strong")].copy()
weak = df[~df.label.str.startswith("strong")].sort_values("factor")

fig, axes = plt.subplots(1, 2 if len(strong) else 1, figsize=(9 if len(strong) else 4.5, 3.2), squeeze=False)
ax = axes[0, 0]
ax.plot(weak["visits"], weak["total_s"], "o-", color=BLUE)
for _, r in weak.iterrows():
    ax.annotate(f"x{int(r.factor)}", (r.visits, r.total_s), textcoords="offset points", xytext=(4, 4), fontsize=7)
ax.set(xscale="log", yscale="log", xlabel="visits processed (log)", ylabel="pipeline runtime, s (log)",
       title="Fixed cluster, growing data")

if len(strong):
    # spark.cores.max = 2 * w; standalone spreads those cores across workers
    strong["cores"] = 2 * strong["label"].str.extract(r"w(\d+)").astype(int)[0]
    strong = strong.sort_values("cores")
    base, c0 = strong["total_s"].iloc[0], strong["cores"].iloc[0]
    ax = axes[0, 1]
    ax.plot(strong["cores"], base / strong["total_s"], "o-", color=BLUE, label="observed speed-up")
    ax.plot(strong["cores"], strong["cores"] / c0, "--", color="#9aa5b1", label="ideal (linear)")
    for _, r in strong.iterrows():
        ax.annotate(f"{r.total_s:.0f}s", (r.cores, base / r.total_s), textcoords="offset points",
                    xytext=(4, -10), fontsize=7)
    ax.set(xlabel="executor cores (spark.cores.max)", ylabel=f"speed-up vs {c0} cores",
           title="Fixed data (x1000, 4.5M visits), more cores", xticks=list(strong["cores"]))
    ax.legend(frameon=False, fontsize=7)

fig.tight_layout()
fig.savefig(FIG / "scaling.png")
print(df[["label", "visits", "total_s", "visits_per_s", "shuffle_write_mb"]].to_string(index=False))
