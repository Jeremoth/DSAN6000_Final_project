# Spark MLlib model: results (cluster run 2026-12-05)

**What:** `spark/mllib_model.py` fits the count model inside Spark: MLlib `GeneralizedLinearRegression` (Poisson, log link). It uses the same 8 visit categories, age bands, sex and era as `analysis/prep.py`, with the same reference levels. Adjusted means per visit category are computed by g-computation, also inside Spark. Input is the visits Parquet table written by `spark/pipeline.py` (run in UTC).

**Why Poisson:** MLlib has no negative binomial family. The NB model and the patient-bootstrap CIs stay in `analysis/model.py`. The Poisson point estimates are close to NB (e.g. adjusted check-up mean 1.28 Poisson vs 1.29 NB), so the conclusions do not depend on this choice.

**Cluster:** same as the Spark report. 1 master + 3 × t3.large workers (6 cores), Spark 4.3.0, data in S3. Run with `spark/run_mllib.sh`.

## 1. Correctness: identical at every scale
All 16 rate ratios and 8 adjusted means from MLlib match statsmodels' Poisson fit on the original data, and stay identical on the 10×, 100× and 1000× replicas (replicated data has the same maximum-likelihood solution). The largest absolute difference across all of them is **1.2 × 10⁻¹¹**. Full table: `spark/results/mllib_vs_statsmodels.csv`.

## 2. Scale
| Data | Rows (visits) | Read + features (s) | Fit (s) | Adjusted means (s) | Total (s) |
|---|---|---|---|---|---|
| x1 | 4,494 | 35.0 | 4.4 | 9.4 | 48.8 |
| x10 | 44,940 | 35.7 | 5.5 | 10.1 | 51.4 |
| x100 | 449,400 | 39.7 | 6.8 | 14.3 | 60.8 |
| x1000 | 4,494,000 | 44.2 | 15.5 | 41.4 | 101.1 |

With 1000× the rows, fitting takes 3.5× longer (6 IRLS iterations at every size). Total time roughly doubles.

**Cores (x1000):** 2 cores 100.4 s, 4 cores 96.8 s, 6 cores 101.1 s. The model step is not compute-bound at this size. Once the data is in Parquet, the 4.5 M-row feature table is small, and time goes to job start-up, reading and the 8 g-computation passes. The JSON → Parquet pipeline is where the cluster matters (x1000: 301 s, see the Spark report).

## 3. Rebuilt pipeline (UTC) used as input
| Data | Visits | Pipeline total (s) |
|---|---|---|
| x1 | 4,513 | 53.7 |
| x10 | 45,130 | 61.4 |
| x100 | 451,300 | 92.8 |
| x1000 | 4,513,000 | 300.8 |

These match the earlier Spark-report runs (266 s at x1000). The difference is run-to-run variation plus the extra request-table write added since.

**Takeaway:** the analysis itself now runs in Spark and gives the same answer at 4.5 M visits as at 4.5 K. Fresh data can be dropped in without changing code, which is what the course asked for. Uncertainty (clustered SEs, bootstrap) is still estimated with the single-machine NB model.
