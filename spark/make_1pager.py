"""Build the one-page Spark cluster report (docx). Run after plot_benchmarks.py."""
from pathlib import Path

import pandas as pd
from docx import Document
from docx.shared import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "deliverables" / "DSAN6000_Spark_Cluster_Report.docx"
b = pd.read_csv(ROOT / "spark/results/benchmarks.csv").set_index("label")

doc = Document()
for s in doc.sections:
    s.top_margin = s.bottom_margin = Inches(0.5)
    s.left_margin = s.right_margin = Inches(0.75)
st = doc.styles["Normal"]
st.font.name = "Calibri"
st.font.size = Pt(9)
st.paragraph_format.space_after = Pt(3)


def para(text, lead=None):
    p = doc.add_paragraph()
    if lead:
        p.add_run(lead).bold = True
    p.add_run(text)


def heading(text):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(11)
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(2)


t = doc.add_paragraph().add_run("Making Sense of Differences in Medication Requests — Spark Cluster Report")
t.bold = True
t.font.size = Pt(13)
para("DSAN 6000 Final Project   |   November 29, 2026   |   Team: Jeremy Han, [Partner name]")

heading("Cluster and pipeline")
para("Standalone Spark 4.3.0 on AWS Learner Lab: one t3.large master/driver plus three t3.large workers "
     "(2 vCPU, 8 GB each; 6 executor cores, 19.9 GB executor memory in total), Ubuntu 24.04, OpenJDK 21, "
     "data read from and written to S3 through s3a (hadoop-aws 3.5.0, EC2 instance role). Our PySpark job "
     "(spark/pipeline.py) reads FHIR NDJSON (Encounter, MedicationRequest, Patient), flattens nested JSON, "
     "runs integrity checks (duplicate encounter IDs, requests pointing to missing visits), counts distinct "
     "requests per visit, left-joins them onto visits so zero-request visits are kept, adds patient age/sex, "
     "writes Parquet, and builds a visit-type aggregate for the dashboard. On the original extract its "
     "output matches our pandas EDA table exactly (4,513/4,513 visits, 0 mismatched counts).")

heading("Scaling up the data")
para("The course extract is only ~11 MB for these three resources (109 patients), so we built replicated "
     "copies on S3 (spark/replicate.py): replica k prefixes every UUID with \"r<k>-\", making each replica an "
     "independent population whose joins only match inside it, which mimics new patients arriving in the "
     "hospital's OLTP stream. x10, x100 and x1000 produce exactly 10/100/1000x the rows with 0 orphan "
     "requests. x1000 is ~11 GB of raw JSON (4.5M visits, 3.6M requests), larger than any single node's "
     "8 GB RAM. All substantive analysis still uses the original x1 data; replicas only measure performance.")

heading("Results")
w = b.loc[["weak_x1", "weak_x10", "weak_x100", "weak_x1000"]]
para(f"With all 6 cores, runtime grows from {w.total_s.iloc[0]:.0f}s (x1) to {w.total_s.iloc[2]:.0f}s (x100) "
     f"and {w.total_s.iloc[3]:.0f}s (x1000). Up to x100 fixed costs (JVM/executor start-up, S3 listing, JSON "
     f"schema inference) dominate, so 100x the data costs only ~1.2x the time; throughput rises from "
     f"{w.visits_per_s.iloc[0]:.0f} to {w.visits_per_s.iloc[3]:,.0f} visits/s. Shuffle volume scales with "
     f"the data ({w.shuffle_write_mb.iloc[3]:,.0f} MB at x1000), coming from the two joins and the "
     f"distinct-count group-by.", "Fixed cluster, growing data. ")
s = b.loc[["strong_x1000_w1", "strong_x1000_w2", "strong_x1000_w3"]]
para(f"On x1000, 2 → 4 → 6 executor cores take {s.total_s.iloc[0]:.0f}s → {s.total_s.iloc[1]:.0f}s → "
     f"{s.total_s.iloc[2]:.0f}s, a {s.total_s.iloc[0] / s.total_s.iloc[2]:.2f}x speed-up for 3x the cores. "
     f"Going from 4 to 6 cores helps little: reading ~11 GB of JSON from S3 and writing Parquet back are "
     f"I/O-bound, and Spark's stage metrics show {s.input_mb_all_stages.iloc[2] / 1000:.0f} GB of input read "
     f"across stages, i.e. the raw JSON is scanned about four times (schema inference, the integrity-check "
     f"counts, and the final write).", "Fixed data, more cores. ")
para("Supplying an explicit JSON schema (skipping inference), converting the raw NDJSON to Parquet once, and "
     "caching the flattened tables before the integrity checks should remove most repeated scans; we will "
     "test these next. Cost: four t3.large nodes for ~50 minutes ≈ $0.28 (at $0.0832/hr), plus ~12 GB of S3 "
     "storage (~$0.28/month), which we will delete after the project.", "Next steps and cost. ")

# combine scaling chart + master UI screenshot into one figure
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
fig, axes = plt.subplots(1, 2, figsize=(12, 3.3), gridspec_kw={"width_ratios": [2.05, 1]}, dpi=200)
for ax, img in zip(axes, ["spark/figures/scaling.png", "spark/figures/master-ui.jpg"]):
    ax.imshow(plt.imread(ROOT / img))
    ax.axis("off")
fig.subplots_adjust(left=0, right=1, top=1, bottom=0, wspace=0.02)
combo = ROOT / "spark/figures/report_figure.png"
fig.savefig(combo)
doc.add_picture(str(combo), width=Inches(7.0))
cap = doc.add_paragraph("Left: runtime vs. data size (log-log) and speed-up vs. cores on x1000. "
                        "Right: Spark master UI with 3 alive workers (6 cores) and our completed benchmark runs.")
cap.runs[0].italic = True
cap.runs[0].font.size = Pt(8)

OUT.parent.mkdir(exist_ok=True)
doc.save(OUT)
print(OUT)
