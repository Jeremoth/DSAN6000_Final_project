# Spark Cluster Report — draft (due Sun 2026-11-29)

**Superseded:** the final version with cluster numbers is `deliverables/DSAN6000_Spark_Cluster_Report.docx` (built by `spark/make_1pager.py` from `spark/results/benchmarks.csv`).

## 1. What runs on Spark
`spark/pipeline.py` is the distributed version of our EDA data prep:
read FHIR NDJSON (Encounter, MedicationRequest, Patient) → flatten nested JSON → integrity checks (duplicate encounter IDs, requests pointing to missing visits) → count distinct requests per encounter → **left join** onto visits (zero-request visits kept) → join patient age/sex → write Parquet → OLAP-style aggregate by visit type for the dashboard.

Correctness: on the original data the Spark output matches the pandas EDA table exactly (4,513 / 4,513 visits, 0 mismatched request counts; age differs by ≤ 0.1 yr from timezone rounding).

## 2. Getting to "doesn't fit in RAM"
The course extract is 27.5 MB (109 patients). `spark/replicate.py` builds N-times larger copies on S3: every UUID in replica k gets the prefix `r<k>-`, so each replica is an independent population whose joins only match within itself (verified: x10 and x50 give exactly 10x / 50x rows and 0 orphan requests). This mimics new patients arriving in the hospital's OLTP stream. **All analysis results use the original x1 data; replicas only measure performance.**

| Copy | Encounter+MedReq+Patient raw size | Visits |
|---|---|---|
| x1 | ~10.9 MB | 4,513 |
| x10 | ~105 MB | 45,130 |
| x100 | ~1.1 GB | 451,300 |
| x1000 | ~11 GB (> 8 GB RAM of one t3.large) | 4,513,000 |

## 3. Cluster
TBD: 1 master + 3 workers, instance type TBD (t3.large: 2 vCPU, 8 GB), Spark 4.3.0, hadoop-aws 3.5.0, data in `s3a://TBD`. Screenshot of Spark master UI showing 3 workers.

## 4. Scaling experiments (`spark/run_benchmarks.sh`)
- **Weak / data scaling:** all 3 workers, x1 → x10 → x100 → x1000. Runtime TBD; throughput (visits/s) TBD.
- **Strong scaling:** x1000 fixed, 1 → 2 → 3 workers (via `spark.cores.max`). Speed-up TBD vs. ideal.
- Per run we log: runtime per stage, visits/s, shuffle read/write MB, input MB (from the Spark REST API).

## 5. Cost
TBD: (#instances × hourly price × hours). Learner Lab t3.large ≈ $0.083/hr → 4 nodes × ~2 hr ≈ $0.67.

## 6. What we learned (fill in)
- At x1 Spark overhead dominates (local test: x1 → x50 is 50x data but only ~1.9x runtime).
- Where the shuffle happens: the two joins and the `countDistinct` group-by (local x50: 68 MB shuffle write).
- TBD from cluster: does adding workers help once data > RAM? Is S3 read the bottleneck?
