"""Medication-request dashboard (DSAN 6000 final project).

Run:  uv run streamlit run app/dashboard.py
Needs: the Spark pipeline output in data/spark_out/x1 (spark/pipeline.py) and analysis/results/*.csv (analysis/model.py).
"""
import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from prep import AGE_LABELS, ERA_LABELS, ORDER, SPARK_OUT, load_visits  # noqa: E402

RAW, ADJ = "#9aa5b1", "#3b6ea8"
st.set_page_config(page_title="Medication Requests Dashboard", layout="wide")


@st.cache_data
def load():
    v = load_visits()
    mr = pd.read_parquet(SPARK_OUT / "med_requests")
    res = ROOT / "analysis/results"
    tables = {n: pd.read_csv(res / f"{n}.csv") for n in
              ["raw_vs_adjusted", "gaps", "model_fit", "holdout_calibration", "nb_irr"]}
    return v, mr, tables


try:
    visits, medreq, T = load()
except FileNotFoundError as e:
    st.error(f"Missing input: {e.filename}. Run spark/pipeline.py (output data/spark_out/x1) and analysis/model.py first.")
    st.stop()

GROUPINGS = {"Visit category": ("category", ORDER), "Sex": ("gender", ["female", "male"]),
             "Era": ("era", ERA_LABELS), "Age band": ("age_band", AGE_LABELS)}

st.title("Medication requests per visit")
st.caption("Data: Spark pipeline output (Parquet) from synthetic Synthea FHIR records (109 patients). Figures show how the method works, "
           "not how real hospitals perform. A gap is not evidence of better or worse care.")

tab_over, tab_adj, tab_mix, tab_explore, tab_checks = st.tabs(
    ["Overview", "Raw vs. adjusted", "Who is in each group", "Explore visits", "Model checks"])

# ------------------------------------------------------------------ overview
with tab_over:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Visits", f"{len(visits):,}")
    c2.metric("Patients", visits.patient_id.nunique())
    c3.metric("Medication requests", f"{int(visits.n_medreq.sum()):,}")
    c4.metric("Visits with no request", f"{(visits.n_medreq == 0).mean():.0%}")

    left, right = st.columns(2)
    dist = visits.n_medreq.clip(upper=6).value_counts().sort_index().reset_index()
    dist.columns = ["requests", "visits"]
    dist["requests"] = dist.requests.astype(str).replace({"6": "6+"})
    left.subheader("Requests per visit")
    left.altair_chart(alt.Chart(dist).mark_bar(color=ADJ).encode(
        x=alt.X("requests:N", sort=None, title="distinct medication requests"),
        y=alt.Y("visits:Q", title="visits"), tooltip=["requests", "visits"]), use_container_width=True)

    by_year = visits.groupby("year").agg(visits=("n_medreq", "size"), mean=("n_medreq", "mean")).reset_index()
    by_year = by_year[by_year.year >= 1990]
    right.subheader("Average requests per visit by year")
    right.altair_chart(alt.Chart(by_year).mark_line(point=True, color=ADJ).encode(
        x=alt.X("year:O", title=None, axis=alt.Axis(labelAngle=-45, values=list(range(1990, 2023, 4)))),
        y=alt.Y("mean:Q", title="mean requests per visit"),
        tooltip=["year", "visits", alt.Tooltip("mean:Q", format=".2f")]), use_container_width=True)
    st.caption("Years with few visits move a lot; see the Raw vs. adjusted tab for the era comparison "
               "with confidence intervals.")

# ------------------------------------------------------------------ raw vs adjusted
with tab_adj:
    st.markdown("**Adjusted** = what each group would average if every group had the same age, sex and "
                "era mix (negative binomial model, g-computation). Bars are 95% intervals from a "
                "500-draw patient bootstrap.")
    choice = st.radio("Compare", ["Visit category", "Sex", "Era"], horizontal=True)
    var = {"Visit category": "category", "Sex": "gender", "Era": "era"}[choice]
    m = T["raw_vs_adjusted"].query("variable == @var")
    long = pd.concat([
        m.assign(kind="raw", mean=m.raw, lo=m.raw_lo, hi=m.raw_hi),
        m.assign(kind="adjusted", mean=m.adjusted, lo=m.adjusted_lo, hi=m.adjusted_hi)])
    order = list(m.level)
    base = alt.Chart(long).encode(
        y=alt.Y("level:N", sort=order, title=None),
        yOffset=alt.YOffset("kind:N", sort=["raw", "adjusted"]),
        color=alt.Color("kind:N", scale=alt.Scale(domain=["raw", "adjusted"], range=[RAW, ADJ]), title=None))
    chart = (base.mark_rule(strokeWidth=2).encode(x=alt.X("lo:Q", title="requests per visit"), x2="hi:Q")
             + base.mark_point(filled=True, size=70).encode(
                 x="mean:Q", tooltip=["level", "kind", alt.Tooltip("mean:Q", format=".2f"),
                                      alt.Tooltip("lo:Q", format=".2f"), alt.Tooltip("hi:Q", format=".2f"),
                                      "visits"]))
    st.altair_chart(chart.properties(height=60 * len(order) + 40), use_container_width=True)

    st.subheader("How much of each gap remains")
    g = T["gaps"].copy()
    g["remaining"] = (g.share_remaining * 100).round().astype(int).astype(str) + "%"
    g["adjusted gap (95% CI)"] = [f"{a:.2f} ({lo:.2f} to {hi:.2f})"
                                  for a, lo, hi in zip(g.adjusted_gap, g.adj_gap_lo, g.adj_gap_hi)]
    st.dataframe(g[["comparison", "raw_gap", "adjusted gap (95% CI)", "remaining"]]
                 .rename(columns={"raw_gap": "raw gap"}).round(2), hide_index=True, use_container_width=True)

# ------------------------------------------------------------------ composition
with tab_mix:
    st.markdown("Raw gaps can come from groups having different patients. This shows the mix behind each group.")
    a, b = st.columns(2)
    group_name = a.selectbox("Group visits by", list(GROUPINGS), index=1)
    mix_name = b.selectbox("Show the mix of", [k for k in GROUPINGS if k != group_name], index=0)
    gvar, gorder = GROUPINGS[group_name]
    mvar, morder = GROUPINGS[mix_name]
    mix = (visits.groupby([gvar, mvar], observed=True).size().rename("visits").reset_index())
    mix["share"] = mix.visits / mix.groupby(gvar, observed=True).visits.transform("sum")
    st.altair_chart(alt.Chart(mix).mark_bar().encode(
        y=alt.Y(f"{gvar}:N", sort=gorder, title=None),
        x=alt.X("share:Q", stack="normalize", axis=alt.Axis(format="%"), title="share of visits"),
        color=alt.Color(f"{mvar}:N", sort=morder, title=mix_name, legend=alt.Legend(symbolLimit=0)),
        order=alt.Order(f"{mvar}:N"),
        tooltip=[gvar, mvar, "visits", alt.Tooltip("share:Q", format=".0%")])
        .properties(height=max(200, 50 * len(gorder) + 40)), use_container_width=True)

    size = (visits.groupby(gvar, observed=True)
            .agg(visits=("n_medreq", "size"), patients=("patient_id", "nunique"),
                 mean_requests=("n_medreq", "mean")).reindex(gorder).reset_index())
    size["note"] = ["few patients: interpret with care" if p < 10 else "" for p in size.patients]
    st.dataframe(size.round(2), hide_index=True, use_container_width=True)

# ------------------------------------------------------------------ explore
with tab_explore:
    f1, f2, f3, f4 = st.columns(4)
    cats = f1.multiselect("Visit category", ORDER, default=ORDER)
    sexes = f2.multiselect("Sex", ["female", "male"], default=["female", "male"])
    eras = f3.multiselect("Era", ERA_LABELS, default=ERA_LABELS)
    ages = f4.multiselect("Age band", AGE_LABELS, default=AGE_LABELS)
    sel = visits[visits.category.isin(cats) & visits.gender.isin(sexes)
                 & visits.era.isin(eras) & visits.age_band.isin(ages)]
    if sel.empty:
        st.warning("No visits match these filters.")
    else:
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Visits", f"{len(sel):,}")
        k2.metric("Patients", sel.patient_id.nunique())
        k3.metric("Mean requests per visit", f"{sel.n_medreq.mean():.2f}")
        k4.metric("Visits with no request", f"{(sel.n_medreq == 0).mean():.0%}")
        if sel.patient_id.nunique() < 10:
            st.info("Fewer than 10 patients selected: averages are driven by individual patients.")
        left, right = st.columns(2)
        bycat = sel.groupby("category", observed=True).agg(
            visits=("n_medreq", "size"), mean=("n_medreq", "mean")).reset_index()
        left.subheader("Raw mean by visit category")
        left.altair_chart(alt.Chart(bycat).mark_bar(color=ADJ).encode(
            y=alt.Y("category:N", sort=ORDER, title=None), x=alt.X("mean:Q", title="mean requests per visit"),
            tooltip=["category", "visits", alt.Tooltip("mean:Q", format=".2f")]), use_container_width=True)
        meds = (medreq[medreq.encounter_id.isin(sel.encounter_id)].medication.value_counts()
                .head(10).rename_axis("medication").reset_index(name="requests"))
        right.subheader("Most requested medications")
        right.dataframe(meds, hide_index=True, use_container_width=True)

# ------------------------------------------------------------------ checks
with tab_checks:
    st.subheader("Model choice")
    st.dataframe(T["model_fit"], hide_index=True, use_container_width=True)
    st.caption("Poisson's Pearson dispersion of 1.51 means the counts are more spread out than Poisson allows; "
               "the full negative binomial model has the lowest AIC and BIC.")
    st.subheader("Patient hold-out (fit on 88 patients, predict 21 unseen ones)")
    st.dataframe(T["holdout_calibration"], hide_index=True, use_container_width=True)
    st.subheader("Rate ratios from the full model")
    irr = T["nb_irr"].rename(columns={"Unnamed: 0": "term"})
    st.dataframe(irr, hide_index=True, use_container_width=True)
