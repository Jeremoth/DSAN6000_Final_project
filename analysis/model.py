"""Main model: are differences in medication requests per visit explained by
who the patients are and when the visit happened?

Outcome   n_medreq = distinct medication requests linked to the visit (zeros kept)
Groups    8 broad visit categories (fixed before fitting, see CATEGORY below)
Adjust    age band, sex, era
Model     Poisson vs. negative binomial (NB2), SEs clustered by patient
Compare   raw mean per group vs. model-adjusted mean (g-computation: every visit
          gets the group, everything else stays as observed), 95% CIs from a
          patient-level cluster bootstrap.

Run after eda/build_tables.py:  uv run analysis/model.py
Outputs:  analysis/results/*.csv, analysis/figures/*.png
"""
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "analysis/results"
RES.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(6000)
N_BOOT = 500

# ---------------------------------------------------------------- data
e = pd.read_csv(ROOT / "data/processed/encounters.csv")

CATEGORY = {
    "Check-up": ["General examination of patient (procedure)", "Encounter for check up (procedure)",
                 "Encounter for 'check-up'"],
    "Well child": ["Well child visit (procedure)"],
    "Pre/postnatal": ["Prenatal visit", "Prenatal initial visit", "Postnatal visit"],
    "Problem / symptom": ["Encounter for symptom", "Encounter for symptom (procedure)", "Encounter for problem",
                          "Encounter for problem (procedure)", "Consultation for treatment",
                          "Patient-initiated encounter", "Urgent care clinic (procedure)",
                          "Physician visit with evaluation AND/OR management service (procedure)"],
    "Chronic follow-up": ["Follow-up encounter", "Follow-up encounter (procedure)", "Asthma follow-up",
                          "Hypertension follow-up encounter", "Allergic disorder follow-up assessment",
                          "Allergic disorder initial assessment",
                          "Initial Psychiatric Interview with mental status evaluation"],
    "Procedure / vaccine": ["Patient encounter procedure", "Patient encounter procedure (procedure)",
                            "Administration of vaccine to produce active immunity (procedure)",
                            "Outpatient procedure"],
}
lookup = {t: c for c, ts in CATEGORY.items() for t in ts}


def categorize(row):
    if row.enc_class == "EMER":
        return "Emergency"
    if row.enc_class == "IMP":
        return "Inpatient"
    return lookup.get(row.enc_type, "Other")


e["category"] = e.apply(categorize, axis=1)
n_other = (e.category == "Other").sum()
e["age_band"] = pd.cut(e.age_at_visit, [-1, 17, 39, 64, 120], labels=["0-17", "18-39", "40-64", "65+"])
e["era"] = pd.cut(e.year, [1900, 2000, 2010, 2015, 2020, 2030],
                  labels=["<=2000", "2001-10", "2011-15", "2016-20", "2021+"])
d = e[e.category != "Other"].dropna(subset=["age_band", "era", "gender"]).copy()
ORDER = ["Check-up", "Chronic follow-up", "Problem / symptom", "Inpatient", "Emergency",
         "Well child", "Pre/postnatal", "Procedure / vaccine"]
for col, cats in [("category", ORDER), ("age_band", None), ("era", None)]:
    d[col] = pd.Categorical(d[col], categories=cats or d[col].cat.categories)
d["pid"] = d.patient_id.astype("category").cat.codes
print(f"model sample: {len(d):,} visits, {d.pid.nunique()} patients "
      f"(excluded {n_other} 'Other' visits: death certification, rest-home evaluation)")

F_GROUP = "n_medreq ~ C(category, Treatment('Check-up'))"
F_FULL = F_GROUP + " + C(age_band) + gender + C(era)"


def fit_nb(formula, data, cluster=True):
    kw = dict(cov_type="cluster", cov_kwds={"groups": data.pid}) if cluster else {}
    return smf.negativebinomial(formula, data).fit(disp=0, maxiter=200, **kw)


# ---------------------------------------------------------------- 1. Poisson vs NB
pois = smf.poisson(F_FULL, d).fit(disp=0, cov_type="cluster", cov_kwds={"groups": d.pid})
pearson = (((d.n_medreq - pois.predict(d)) ** 2 / pois.predict(d)).sum()) / pois.df_resid
nb_g = fit_nb(F_GROUP, d)
nb = fit_nb(F_FULL, d)
fit_tab = pd.DataFrame({
    "model": ["Poisson (full)", "NB (group only)", "NB (full)"],
    "AIC": [pois.aic, nb_g.aic, nb.aic],
    "BIC": [pois.bic, nb_g.bic, nb.bic],
    "alpha": [np.nan, nb_g.params["alpha"], nb.params["alpha"]],
}).round(3)
fit_tab["poisson_pearson_dispersion"] = [round(pearson, 3), np.nan, np.nan]
fit_tab.to_csv(RES / "model_fit.csv", index=False)
print(fit_tab.to_string(index=False))

# incidence-rate ratios from the full NB model
ci = nb.conf_int()
irr = pd.DataFrame({"IRR": np.exp(nb.params), "lo95": np.exp(ci[0]), "hi95": np.exp(ci[1]),
                    "p": nb.pvalues}).drop(index="alpha").round(3)
irr.to_csv(RES / "nb_irr.csv")


# ---------------------------------------------------------------- 2. raw vs adjusted means
def adjusted_means(model, data, var, levels):
    """g-computation: set var=level for every visit, average predicted counts."""
    out = {}
    for lv in levels:
        cf = data.copy()
        cf[var] = pd.Categorical([lv] * len(cf), categories=data[var].cat.categories) \
            if hasattr(data[var], "cat") else lv
        out[lv] = model.predict(cf).mean()
    return out


COMPARISONS = {"category": ORDER, "gender": ["female", "male"],
               "era": list(d.era.cat.categories)}


def estimates(data, cluster=False):
    m = fit_nb(F_FULL, data, cluster=cluster)
    rows = []
    for var, levels in COMPARISONS.items():
        raw = data.groupby(var, observed=True).n_medreq.mean()
        adj = adjusted_means(m, data, var, levels)
        rows += [(var, lv, raw.get(lv, np.nan), adj[lv]) for lv in levels]
    return pd.DataFrame(rows, columns=["variable", "level", "raw", "adjusted"])


point = estimates(d)
pids = d.pid.unique()
by_pid = {p: g for p, g in d.groupby("pid")}
boots = []
for b in range(N_BOOT):
    sample = rng.choice(pids, size=len(pids), replace=True)
    bd = pd.concat([by_pid[p].assign(pid=i) for i, p in enumerate(sample)], ignore_index=True)
    try:
        boots.append(estimates(bd).assign(b=b))
    except Exception:  # rare non-convergence in a resample
        continue
boots = pd.concat(boots)
q = boots.groupby(["variable", "level"])[["raw", "adjusted"]].quantile([0.025, 0.975]).unstack()
q.columns = [f"{c}_{'lo' if p == 0.025 else 'hi'}" for c, p in q.columns]
means = point.merge(q.reset_index(), on=["variable", "level"])
n = pd.concat([d.groupby(v, observed=True).size().rename("visits").reset_index()
               .rename(columns={v: "level"}).assign(variable=v) for v in COMPARISONS])
means = means.merge(n, on=["variable", "level"])
means["n_boot"] = boots.b.nunique()
means = means[["variable", "level", "visits", "raw", "raw_lo", "raw_hi",
               "adjusted", "adjusted_lo", "adjusted_hi", "n_boot"]]
means.round(3).to_csv(RES / "raw_vs_adjusted.csv", index=False)
print(means.round(2).to_string(index=False))


# gap summaries (adjusted gap as share of raw gap)
def gap(var, a, b_):
    r = means.set_index(["variable", "level"])
    raw_gap = r.loc[(var, a), "raw"] - r.loc[(var, b_), "raw"]
    adj_gap = r.loc[(var, a), "adjusted"] - r.loc[(var, b_), "adjusted"]
    bg = boots.pivot_table(index="b", columns=["variable", "level"], values="adjusted")
    bgap = bg[(var, a)] - bg[(var, b_)]
    return dict(comparison=f"{var}: {a} - {b_}", raw_gap=raw_gap, adjusted_gap=adj_gap,
                adj_gap_lo=bgap.quantile(.025), adj_gap_hi=bgap.quantile(.975),
                share_remaining=adj_gap / raw_gap if raw_gap else np.nan)


gaps = pd.DataFrame([gap("gender", "male", "female"), gap("era", "2001-10", "2016-20"),
                     gap("category", "Check-up", "Problem / symptom"),
                     gap("category", "Inpatient", "Emergency")]).round(3)
gaps.to_csv(RES / "gaps.csv", index=False)
print(gaps.to_string(index=False))

# ---------------------------------------------------------------- 3. robustness
# (a) conclusions within broad setting: ambulatory visits only
amb = d[~d.category.isin(["Emergency", "Inpatient"])].copy()
amb["category"] = amb.category.cat.remove_unused_categories()
COMPARISONS_AMB = {"gender": ["female", "male"], "era": ["2001-10", "2016-20"]}
m_amb = fit_nb(F_FULL, amb)
rob = []
for var, lv in COMPARISONS_AMB.items():
    raw = amb.groupby(var, observed=True).n_medreq.mean()
    adj = adjusted_means(m_amb, amb, var, lv)
    rob += [("ambulatory only", var, l, raw[l], adj[l]) for l in lv]
pd.DataFrame(rob, columns=["subset", "variable", "level", "raw", "adjusted"]).round(3) \
    .to_csv(RES / "robustness_ambulatory.csv", index=False)

# (b) patient-level hold-out: fit on 80% of patients, check calibration on the rest
test_p = rng.choice(pids, size=int(0.2 * len(pids)), replace=False)
tr, te = d[~d.pid.isin(test_p)], d[d.pid.isin(test_p)]
m_tr = fit_nb(F_FULL, tr, cluster=False)
te = te.assign(pred=m_tr.predict(te))
mu, a = te.pred, m_tr.params["alpha"]
p0 = (1 / (1 + a * mu)) ** (1 / a)          # NB2 probability of zero
cal = (te.groupby("category", observed=True)
       .agg(visits=("n_medreq", "size"), observed=("n_medreq", "mean"), predicted=("pred", "mean"))
       .round(3))
cal.loc["ALL (test patients)"] = [len(te), te.n_medreq.mean().round(3), te.pred.mean().round(3)]
cal["obs_share_zero"] = te.groupby("category", observed=True).n_medreq.apply(lambda s: (s == 0).mean()).round(3)
cal.loc["ALL (test patients)", "obs_share_zero"] = round((te.n_medreq == 0).mean(), 3)
cal["pred_share_zero"] = (te.assign(p0=p0).groupby("category", observed=True).p0.mean()).round(3)
cal.loc["ALL (test patients)", "pred_share_zero"] = round(p0.mean(), 3)
cal.to_csv(RES / "holdout_calibration.csv")
print(f"hold-out: {len(test_p)} patients, {len(te)} visits")
print(cal.to_string())
