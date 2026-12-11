"""Beyond counts: what is prescribed, and does the visit-type gap hold within the same patient?

1. Renewal vs. new. A request is a *renewal* if the same patient was already
   requested the same medication at an earlier visit; otherwise it is *new*.
   Per visit category: renewed and new requests per visit, and the renewal share,
   with 95% CIs from a 500-draw patient bootstrap.
2. Within-patient comparison. Poisson regression with a fixed effect for every
   patient (plus age band and era), SEs clustered by patient. It compares visit
   types inside the same person, so anything constant about a patient (chronic
   conditions, habits) is held fixed, measured or not. Compared with the same
   model without patient effects.
3. Two parts of the count: share of visits with any request, and mean requests
   when there is at least one.
4. How much does "which patient" explain? McFadden pseudo-R² of Poisson models
   with visit type, the measured covariates, and patient identity.

Run after the Spark pipeline:  uv run analysis/beyond.py
Outputs: analysis/results/renewal_by_category.csv, within_patient.csv,
         two_part.csv, variance_explained.csv
"""
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from prep import ORDER, SPARK_OUT, load_visits

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "analysis/results"
rng = np.random.default_rng(6000)
N_BOOT = 500

d = load_visits()
mr = pd.read_parquet(SPARK_OUT / "med_requests")
start = pd.read_parquet(SPARK_OUT / "visits", columns=["encounter_id", "start"])
mr = mr.merge(start, on="encounter_id")

# ---------------------------------------------------------------- 1. renewal vs new
first_seen = mr.groupby(["patient_id", "medication"]).start.transform("min")
mr["renewal"] = mr.start > first_seen          # same drug at an earlier visit of this patient
per_visit = mr.groupby("encounter_id").renewal.agg(renewed="sum", total="size")
per_visit["new"] = per_visit.total - per_visit.renewed
d = d.merge(per_visit[["renewed", "new"]], left_on="encounter_id", right_index=True, how="left")
d[["renewed", "new"]] = d[["renewed", "new"]].fillna(0)
assert (d.renewed + d.new == d.n_medreq).all()


def renewal_table(data):
    g = data.groupby("category", observed=True)[["renewed", "new", "n_medreq"]].sum()
    n = data.groupby("category", observed=True).size()
    return pd.DataFrame({"renewed_per_visit": g.renewed / n, "new_per_visit": g.new / n,
                         "renewal_share": g.renewed / g.n_medreq.where(g.n_medreq > 0)}).reindex(ORDER)


point = renewal_table(d)
by_pid = {p: g for p, g in d.groupby("pid")}
pids = np.array(list(by_pid))
boots = [renewal_table(pd.concat([by_pid[p] for p in rng.choice(pids, len(pids))]))
         for _ in range(N_BOOT)]
stack = pd.concat(boots, keys=range(N_BOOT))
lo = stack.groupby(level=1).quantile(0.025).add_suffix("_lo")
hi = stack.groupby(level=1).quantile(0.975).add_suffix("_hi")
ren = point.join(lo).join(hi)
ren.insert(0, "visits", d.groupby("category", observed=True).size().reindex(ORDER))
ren.insert(1, "requests", d.groupby("category", observed=True).n_medreq.sum().reindex(ORDER))
ren.round(3).to_csv(RES / "renewal_by_category.csv", index_label="category")
print(f"renewal share overall: {mr.renewal.mean():.3f}")
print(ren.round(2).to_string())

# ---------------------------------------------------------------- 2. within-patient comparison
# patients with no requests at all add nothing to a fixed-effects Poisson fit
fe_data = d[d.groupby("pid").n_medreq.transform("sum") > 0].copy()
F_BASE = "n_medreq ~ C(category, Treatment('Check-up')) + C(age_band) + C(era)"
rows = []
for label, formula in [("without patient effects", F_BASE),
                       ("within patient (patient fixed effects)", F_BASE + " + C(pid)")]:
    fit = smf.poisson(formula, fe_data).fit(method="newton", maxiter=100, disp=0,
                                             cov_type="cluster", cov_kwds={"groups": fe_data.pid})
    assert fit.mle_retvals["converged"], label
    ci = fit.conf_int()
    for cat in ORDER[1:]:
        k = f"C(category, Treatment('Check-up'))[T.{cat}]"
        rows.append((label, cat, np.exp(fit.params[k]), np.exp(ci.loc[k, 0]), np.exp(ci.loc[k, 1])))
within = pd.DataFrame(rows, columns=["model", "category_vs_checkup", "rate_ratio", "lo95", "hi95"])
within.round(3).to_csv(RES / "within_patient.csv", index=False)
print(f"\nwithin-patient sample: {len(fe_data):,} visits, {fe_data.pid.nunique()} patients")
print(within.round(2).to_string(index=False))

# ---------------------------------------------------------------- 3. two parts of the count
two = d.groupby("category", observed=True).n_medreq.agg(
    visits="size", share_any=lambda s: (s > 0).mean(), mean_if_any=lambda s: s[s > 0].mean(),
    mean="mean").reindex(ORDER)
two["share_any_new"] = d.groupby("category", observed=True).new.apply(lambda s: (s > 0).mean()).reindex(ORDER)
two.round(3).to_csv(RES / "two_part.csv", index_label="category")
print("\n" + two.round(2).to_string())

# ---------------------------------------------------------------- 4. variance explained
null = smf.poisson("n_medreq ~ 1", d).fit(disp=0)
var_rows = []
for label, rhs in [("visit type", "C(category)"),
                   ("visit type + age, sex, era", "C(category) + C(age_band) + gender + C(era)"),
                   ("patient identity", "C(pid)"),
                   ("patient identity + visit type", "C(pid) + C(category)")]:
    fit = smf.poisson(f"n_medreq ~ {rhs}", d).fit(method="newton", maxiter=100, disp=0)
    var_rows.append((label, 1 - fit.llf / null.llf, len(fit.params)))
var = pd.DataFrame(var_rows, columns=["predictors", "mcfadden_r2", "parameters"])
var.round(3).to_csv(RES / "variance_explained.csv", index=False)
print("\n" + var.round(3).to_string(index=False))
