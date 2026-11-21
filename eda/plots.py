"""EDA figures for the progress report. Run after build_tables.py."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
enc = pd.read_csv(ROOT / "data/processed/encounters.csv")
FIG = ROOT / "eda" / "figures"
FIG.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"figure.dpi": 150, "axes.spines.top": False, "axes.spines.right": False,
                     "font.size": 9})
BLUE, GREY = "#3b6ea8", "#9aa5b1"

fig, axes = plt.subplots(2, 2, figsize=(10, 7))

# 1. Outcome distribution
ax = axes[0, 0]
vc = enc["n_medreq"].value_counts().sort_index()
ax.bar(vc.index, vc.values, color=BLUE)
ax.set(title=f"Med requests per visit (n={len(enc):,} visits)",
       xlabel="distinct medication requests", ylabel="visits")
m, v = enc["n_medreq"].mean(), enc["n_medreq"].var()
ax.text(0.97, 0.95, f"zeros = {(enc.n_medreq == 0).mean():.0%}\nmean = {m:.2f}\nvar = {v:.2f}\nvar/mean = {v / m:.1f}",
        transform=ax.transAxes, ha="right", va="top")

# 2. Mean by visit type (top 10 by volume)
ax = axes[0, 1]
t = (enc.groupby("enc_type")["n_medreq"].agg(["size", "mean"])
     .sort_values("size", ascending=False).head(10).sort_values("mean"))
labels = [s.replace(" (procedure)", " (proc.)")[:40] for s in t.index]
ax.barh(range(len(t)), t["mean"], color=BLUE)
ax.set_yticks(range(len(t)), labels)
ax.set_xlim(0, t["mean"].max() * 1.25)
for i, (n, mu) in enumerate(zip(t["size"], t["mean"])):
    ax.text(mu + 0.02, i, f"n={n}", va="center", fontsize=7, color="#555")
ax.set(title="Mean requests per visit, top-10 visit types", xlabel="mean requests")

# 3. Provider: visits vs distinct patients (comparability problem)
ax = axes[1, 0]
g = enc.groupby("provider_name").agg(visits=("encounter_id", "size"),
                                     patients=("patient_id", "nunique"))
ax.scatter(g["patients"], g["visits"], s=14, color=BLUE, alpha=0.7)
ax.axvline(10, color=GREY, ls="--", lw=1)
ax.text(10.5, g["visits"].max() * 0.95, "10 patients", color="#555", fontsize=7)
ax.set(title=f"{len(g)} providers: few see many patients", xlabel="distinct patients",
       ylabel="visits")

# 4. Composition: era drop explained by visit mix
ax = axes[1, 1]
enc["era"] = pd.cut(enc["year"], [1900, 2000, 2010, 2015, 2020, 2030],
                    labels=["<=2000", "2001-10", "2011-15", "2016-20", "2021+"])
GE = "General examination of patient (procedure)"
e = enc.groupby("era", observed=True).agg(
    all_visits=("n_medreq", "mean"),
    gen_share=("enc_type", lambda s: (s == GE).mean()))
e["gen_exam_only"] = enc[enc.enc_type == GE].groupby("era", observed=True)["n_medreq"].mean()
x = range(len(e))
ax.plot(x, e["all_visits"], "o-", color=BLUE, label="all visits")
ax.plot(x, e["gen_exam_only"], "s--", color=GREY, label="general exams only")
ax.set_xticks(list(x), e.index)
ax.set(title="Raw drop after 2010 vs. within one visit type", ylabel="mean requests per visit")
ax2 = ax.twinx()
ax2.bar(x, e["gen_share"], alpha=0.15, color=BLUE, width=0.5)
ax2.set_ylabel("share of visits that are general exams", color="#555")
ax2.set_ylim(0, 1)
ax.set_ylim(0.3, 1.75)
ax.legend(loc="center right", frameon=False, fontsize=7)

fig.tight_layout()
fig.savefig(FIG / "eda_overview.png")
print(e.round(2))
