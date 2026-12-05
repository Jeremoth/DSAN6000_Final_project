"""Before/after figure for spark/pipeline.py --optimized.

  uv run spark/plot_optimized.py
Reads spark/results/optimized.csv (and pipeline_utc.csv for the baseline at
x1-x100) and writes spark/figures/optimized.png.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

R = Path(__file__).resolve().parent / "results"
opt = pd.read_csv(R / "optimized.csv").set_index("label")
utc = pd.read_csv(R / "pipeline_utc.csv").set_index("label")

scales = ["x1", "x10", "x100", "x1000"]
base = [utc.loc[f"utc_{s}", "total_s"] for s in scales[:3]] + [opt.loc["base_x1000", "total_s"]]
new = [opt.loc[f"opt_{s}", "total_s"] for s in scales]

fig, (a, b) = plt.subplots(1, 2, figsize=(10, 3.8))
x = range(len(scales))
w = 0.38
a.bar([i - w / 2 for i in x], base, w, label="baseline", color="#9AA5B1")
a.bar([i + w / 2 for i in x], new, w, label="optimized", color="#3B6EA8")
for i, (o, n) in enumerate(zip(base, new)):
    a.text(i + w / 2, n, f"{o / n:.1f}×", ha="center", va="bottom", fontsize=9)
a.set_xticks(list(x), [f"{s}\n{v} visits" for s, v in zip(scales, ["4.5K", "45K", "451K", "4.5M"])], fontsize=8)
a.set_ylabel("pipeline time (s), 6 cores")
a.set_title("Weak scaling: before vs after")
a.legend(frameon=False)

steps = ["t_read_encounter", "t_read_medreq", "t_read_patient", "t_parse_and_cache",
         "t_write_visits", "t_write_aggregates", "t_write_medreqs"]
names = ["read / infer schema\n(Encounter)", "read / infer schema\n(MedReq)", "read / infer schema\n(Patient)",
         "parse + cache", "write visits", "write aggregates", "write requests"]
rows = {"baseline": opt.loc["base_x1000"], "optimized": opt.loc["opt_x1000"]}
left = {k: 0.0 for k in rows}
colors = ["#C9CFD6", "#AEB7C1", "#939FAC", "#3B6EA8", "#14213D", "#6C8EBF", "#B8C9E1"]
for st, nm, c in zip(steps, names, colors):
    vals = [0.0 if pd.isna(rows[k].get(st)) else float(rows[k][st]) for k in rows]
    b.barh(list(rows), vals, left=[left[k] for k in rows], color=c, label=nm.replace("\n", " "))
    for k, v in zip(rows, vals):
        left[k] += v
for k in rows:  # remaining time = integrity checks + counts + job overhead
    rest = rows[k]["total_s"] - left[k]
    b.barh(k, rest, left=left[k], color="white", edgecolor="#9AA5B1", hatch="//",
           label="checks + counts + overhead" if k == "baseline" else None)
    b.text(rows[k]["total_s"] + 3, k, f"{rows[k]['total_s']:.0f} s", va="center", fontsize=9)
b.set_xlim(0, 340)
b.set_xlabel("seconds at x1000 (4.5 M visits, 11 GB JSON)")
b.set_title("Where the time goes (x1000)")
b.invert_yaxis()
b.legend(fontsize=7, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=3)
fig.tight_layout()
out = Path(__file__).resolve().parent / "figures/optimized.png"
fig.savefig(out, dpi=200, bbox_inches="tight")
print("wrote", out)
