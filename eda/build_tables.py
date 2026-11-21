"""Flatten FHIR ndjson (Encounter, MedicationRequest, Patient) into tidy CSVs.

Output (data/processed/):
  encounters.csv      one row per visit, with patient info and med-request count
  med_requests.csv    one row per medication request
  patients.csv        one row per patient
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "FHIR"
OUT = ROOT / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)


def read(resource):
    rows = []
    for f in sorted(RAW.glob(f"{resource}-*.ndjson")):
        with open(f) as fh:
            rows += [json.loads(line) for line in fh if line.strip()]
    return rows


def ref_id(ref):
    """'Patient/abc' -> 'abc'; 'Organization?identifier=...|abc' -> 'abc'."""
    if not ref:
        return None
    return ref.split("|")[-1].split("/")[-1]


# ---------- Patients ----------
pats = []
for p in read("Patient"):
    ext = {e["url"].split("/")[-1]: e for e in p.get("extension", [])}

    def ext_text(key):
        e = ext.get(key)
        if not e:
            return None
        for sub in e.get("extension", []):
            if sub["url"] == "text":
                return sub["valueString"]
        return None

    addr = (p.get("address") or [{}])[0]
    pats.append({
        "patient_id": p["id"],
        "gender": p.get("gender"),
        "birth_date": p.get("birthDate"),
        "deceased": p.get("deceasedDateTime"),
        "race": ext_text("us-core-race"),
        "ethnicity": ext_text("us-core-ethnicity"),
        "city": addr.get("city"),
        "state": addr.get("state"),
        "marital": (p.get("maritalStatus") or {}).get("text"),
        "family_name": (p.get("name") or [{}])[0].get("family"),
        "given_name": " ".join((p.get("name") or [{}])[0].get("given", [])),
    })
patients = pd.DataFrame(pats)

# ---------- Medication requests ----------
mrs = []
for m in read("MedicationRequest"):
    med = m.get("medicationCodeableConcept") or {}
    coding = (med.get("coding") or [{}])[0]
    mrs.append({
        "medreq_id": m["id"],
        "status": m.get("status"),
        "intent": m.get("intent"),
        "patient_id": ref_id((m.get("subject") or {}).get("reference")),
        "encounter_id": ref_id((m.get("encounter") or {}).get("reference")),
        "authored_on": m.get("authoredOn"),
        "requester": (m.get("requester") or {}).get("display"),
        "rxnorm": coding.get("code"),
        "medication": med.get("text") or coding.get("display")
        or (m.get("medicationReference") or {}).get("reference"),
        "has_reason": bool(m.get("reasonReference")),
        "has_dosage": bool(m.get("dosageInstruction")),
    })
medreq = pd.DataFrame(mrs)

# ---------- Encounters ----------
encs = []
for e in read("Encounter"):
    typ = (e.get("type") or [{}])[0]
    sp = e.get("serviceProvider") or {}
    part = (e.get("participant") or [{}])[0].get("individual") or {}
    encs.append({
        "encounter_id": e["id"],
        "patient_id": ref_id((e.get("subject") or {}).get("reference")),
        "status": e.get("status"),
        "enc_class": (e.get("class") or {}).get("code"),
        "enc_type": typ.get("text"),
        "start": (e.get("period") or {}).get("start"),
        "end": (e.get("period") or {}).get("end"),
        "provider_org_id": ref_id(sp.get("reference")),
        "provider_name": sp.get("display"),
        "practitioner": part.get("display"),
        "has_reason": bool(e.get("reasonCode")),
        "reason": ((e.get("reasonCode") or [{}])[0]).get("text") if e.get("reasonCode") else None,
    })
enc = pd.DataFrame(encs)

# Dates: strip timezone offsets to a common UTC clock
enc["start"] = pd.to_datetime(enc["start"], utc=True)
enc["end"] = pd.to_datetime(enc["end"], utc=True)
medreq["authored_on"] = pd.to_datetime(medreq["authored_on"], utc=True)
patients["birth_date"] = pd.to_datetime(patients["birth_date"])

# Visit-level outcome: distinct med requests per encounter (left join keeps zeros)
counts = medreq.groupby("encounter_id")["medreq_id"].nunique().rename("n_medreq")
enc = enc.merge(counts, on="encounter_id", how="left")
enc["n_medreq"] = enc["n_medreq"].fillna(0).astype(int)

enc = enc.merge(patients[["patient_id", "gender", "birth_date", "race", "ethnicity"]],
                on="patient_id", how="left")
enc["age_at_visit"] = ((enc["start"].dt.tz_localize(None) - enc["birth_date"]).dt.days / 365.25).round(1)
enc["year"] = enc["start"].dt.year
enc["duration_min"] = (enc["end"] - enc["start"]).dt.total_seconds() / 60

enc.to_csv(OUT / "encounters.csv", index=False)
medreq.to_csv(OUT / "med_requests.csv", index=False)
patients.to_csv(OUT / "patients.csv", index=False)
print("encounters", enc.shape, "med_requests", medreq.shape, "patients", patients.shape)
