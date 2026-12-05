"""Check the Spark MLlib Poisson fit against statsmodels on the same data.

  uv run spark/compare_mllib.py spark/results/mllib_x1.json [more JSON files ...]

Fits the same Poisson model with statsmodels on the Spark visits table
(data/spark_out/x1/visits), computes the same g-computation adjusted means,
and writes spark/results/mllib_vs_statsmodels.csv with one column per JSON.
Replicated data (x10, x1000) has the same maximum-likelihood solution, so its
rate ratios should match x1 exactly too.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from prep import AGE_LABELS, ERA_LABELS, ORDER, load_visits  # noqa: E402

d = load_visits()
for col, cats in [("age_band", AGE_LABELS), ("era", ERA_LABELS)]:
    d[col] = pd.Categorical(d[col].astype(str), categories=cats)
f = "n_medreq ~ C(category, Treatment('Check-up')) + C(age_band) + gender + C(era)"
m = smf.poisson(f, d).fit(disp=0)


def sm_name(n):
    var, lev = n.split("=", 1)
    return {"category": f"C(category, Treatment('Check-up'))[T.{lev}]", "age_band": f"C(age_band)[T.{lev}]",
            "gender": f"gender[T.{lev}]", "era": f"C(era)[T.{lev}]"}[var]


rows = {"Intercept": np.exp(m.params["Intercept"])}
runs = [json.loads(Path(p).read_text()) for p in sys.argv[1:]]
for n in runs[0]["irr"]:
    if n != "Intercept":
        rows[f"IRR {n}"] = np.exp(m.params[sm_name(n)])
for c in ORDER:
    cf = d.copy()
    cf["category"] = pd.Categorical([c] * len(cf), categories=ORDER)
    rows[f"adjusted {c}"] = m.predict(cf).mean()

out = pd.DataFrame({"statsmodels (x1)": rows})
for r in runs:
    col = {("IRR " + k if k != "Intercept" else k): v for k, v in r["irr"].items()}
    col.update({f"adjusted {k}": v for k, v in r["adjusted_mean"].items()})
    out[f"MLlib ({r['label']}, {r['rows']:,} rows)"] = pd.Series(col)
diff = out.drop(columns="statsmodels (x1)").sub(out["statsmodels (x1)"], axis=0).abs().max(axis=1)
out["max abs diff"] = diff
out.round(4).to_csv(ROOT / "spark/results/mllib_vs_statsmodels.csv")
print(out.round(4).to_string())
print(f"\nlargest difference anywhere: {diff.max():.2e}")
