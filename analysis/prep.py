"""Shared visit-level preparation for the model and the dashboard.

load_visits() returns the modelling sample: one row per visit with the broad
visit category, age band and era used everywhere in the project.

Input is the Parquet table written by the Spark pipeline (spark/pipeline.py),
so the chain is FHIR NDJSON -> Spark -> Parquet -> model / dashboard. The pandas EDA table
(data/processed/encounters.csv) can be passed instead for comparison; on the
original data the two are identical.
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SPARK_OUT = ROOT / "data/spark_out/x1"   # spark/pipeline.py --output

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
ORDER = ["Check-up", "Chronic follow-up", "Problem / symptom", "Inpatient", "Emergency",
         "Well child", "Pre/postnatal", "Procedure / vaccine"]
AGE_BINS, AGE_LABELS = [-1, 17, 39, 64, 120], ["0-17", "18-39", "40-64", "65+"]
ERA_BINS, ERA_LABELS = [1900, 2000, 2010, 2015, 2020, 2030], ["<=2000", "2001-10", "2011-15", "2016-20", "2021+"]
_LOOKUP = {t: c for c, ts in CATEGORY.items() for t in ts}


def categorize(enc_class, enc_type):
    if enc_class == "EMER":
        return "Emergency"
    if enc_class == "IMP":
        return "Inpatient"
    return _LOOKUP.get(enc_type, "Other")


def load_visits(path=SPARK_OUT / "visits", return_excluded=False):
    path = Path(path)
    e = pd.read_csv(path) if path.suffix == ".csv" else pd.read_parquet(path)
    e["category"] = [categorize(c, t) for c, t in zip(e.enc_class, e.enc_type)]
    n_other = int((e.category == "Other").sum())
    e["age_band"] = pd.cut(e.age_at_visit, AGE_BINS, labels=AGE_LABELS)
    e["era"] = pd.cut(e.year, ERA_BINS, labels=ERA_LABELS)
    d = e[e.category != "Other"].dropna(subset=["age_band", "era", "gender"]).copy()
    d["category"] = pd.Categorical(d.category, categories=ORDER)
    d["pid"] = d.patient_id.astype("category").cat.codes
    return (d, n_other) if return_excluded else d
