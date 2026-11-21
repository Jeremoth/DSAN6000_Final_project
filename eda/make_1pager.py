"""Build the one-page EDA progress report (docx). Run after plots.py."""
from pathlib import Path

from docx import Document
from docx.shared import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "deliverables" / "DSAN6000_EDA_Progress_Report.docx"
OUT.parent.mkdir(exist_ok=True)

doc = Document()
for s in doc.sections:
    s.top_margin = s.bottom_margin = Inches(0.5)
    s.left_margin = s.right_margin = Inches(0.75)
style = doc.styles["Normal"]
style.font.name = "Calibri"
style.font.size = Pt(9)
style.paragraph_format.space_after = Pt(3)


def para(text, bold_lead=None):
    p = doc.add_paragraph()
    if bold_lead:
        p.add_run(bold_lead).bold = True
    p.add_run(text)
    return p


def heading(text):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(11)
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(2)


t = doc.add_paragraph()
r = t.add_run("Making Sense of Differences in Medication Requests — EDA Progress Report")
r.bold = True
r.font.size = Pt(13)
para("DSAN 6000 Final Project   |   November 22, 2026   |   Team: Jeremy Han, [Partner name]")

heading("Data")
para("We read the course's Synthetic FHIR extract (s3://dsan6000-final/healthcare/FHIR/, 22 NDJSON files, "
     "~27.5 MB) and flattened three resources into tidy tables: 109 patients, 4,513 encounters (1950–2022), "
     "and 3,570 medication requests. Our unit of analysis is one row per encounter, with the outcome "
     "n_medreq = number of distinct requests linked to it (left join, so zero-request visits are kept).")
para("Every integrity check passed: no duplicate IDs; no requests pointing to a missing encounter or patient; "
     "no requests whose patient differs from the encounter's patient (no guardian cases); no end-before-start "
     "visits, negative ages, missing providers, or name + birth-date duplicate patients. 95% of requests are "
     "authored on the encounter's start date. Request status is either stopped (3,366) or active (204).",
     "Data quality. ")

heading("Key findings")
para("60% of visits have no requests; mean 0.79, variance 1.50 (variance/mean ≈ 1.9). The counts are "
     "over-dispersed, so we expect negative binomial to fit better than Poisson (Fig. A).",
     "1. Many zeros, over-dispersion. ")
para("Visits per patient range from 3 to 152 (median 34); 9 patients never receive a request and the top 5 "
     "account for 28% of all requests. Patient-clustered standard errors are essential. Prescriptions are "
     "dominated by hypertension drugs (lisinopril, amlodipine, HCTZ ≈ 54%).",
     "2. Strong patient clustering. ")
para("There are 144 providers, but only 3 serve ≥10 distinct patients, and a single patient makes up 22–30% "
     "of visits at the largest hospitals (Fig. C). Hospitals and primary-care clinics also see different visit "
     "types (general exams happen only at clinics). With 109 patients, a hospital effect cannot be separated "
     "from a patient effect, so, as planned in our proposal, we switch the comparison to visit type. Visit types "
     "differ widely, from 0.00 requests (vaccination) to 1.53 (general examination) (Fig. B).",
     "3. Hospital comparison is not feasible; we compare visit types. ")
para("The raw mean drops from ~1.2 requests per visit before 2010 to ~0.55 afterwards, yet within general "
     "exams it is flat at ~1.53 in every era: the drop comes entirely from general exams falling from ~55% to "
     "~20% of visits (Fig. D). Sex shows the same pattern: the raw male/female gap of 1.01 vs 0.64 narrows to "
     "1.67 vs 1.37 within general exams. Raw gaps mix up who the patients are and what visits they have, which "
     "is the core motivation for our adjusted model.",
     "4. Composition already explains large raw gaps. ")

heading("Next steps")
para("Fit a negative binomial model of n_medreq on visit type + age + sex + era with patient-clustered SEs, and "
     "report raw vs. adjusted means with 95% CIs. Port the flattening and join pipeline to PySpark on a "
     "multi-node EC2 cluster. Because the extract is small, we will build a replicated version (patients copied "
     "with new IDs, simulating a growing OLTP stream) for the scaling and runtime tests, while all substantive "
     "estimates stay on the original data.")

doc.add_picture(str(ROOT / "eda/figures/eda_overview.png"), width=Inches(5.3))
cap = doc.add_paragraph("Figure. (A) requests per visit; (B) mean requests by visit type; "
                        "(C) visits vs. distinct patients per provider; (D) raw era trend vs. general exams only.")
cap.runs[0].italic = True
cap.runs[0].font.size = Pt(8)

doc.save(OUT)
print(OUT)
