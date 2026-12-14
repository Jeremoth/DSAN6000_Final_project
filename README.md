# Making Sense of Differences in Medication Requests

DSAN 6000 Final Project · Fall 2026

## 1. Project Overview

This project examines why medication-request counts differ across healthcare visits and how much of those differences remains after accounting for patient and encounter characteristics. It combines a distributed Apache Spark pipeline on AWS, statistical modeling, and an interactive Streamlit dashboard.

**All records are synthetic Synthea FHIR data, not real patient records.** The findings demonstrate an analytical approach and describe simulated care; they do not establish real-world prescribing behavior or quality of care.

## 2. Research Objectives

- Compare medication requests across visit categories, sex, and time periods before and after adjustment for patient and encounter characteristics.
- Investigate medication renewals and within-patient differences, with uncertainty estimates and validation.
- Evaluate distributed processing and modeling at larger data volumes, including pipeline optimization and scaling across worker cores.

## 3. Dataset

The course's public **Synthetic FHIR Healthcare Records** dataset is available at `s3://dsan6000-final/healthcare/FHIR/`: 22 NDJSON files totaling approximately 27.5 MB. The analysis uses three resources spanning 1950–2022:

| Resource | Records |
|---|---:|
| Patient | 109 |
| Encounter | 4,513 |
| MedicationRequest | 3,570 |

The outcome is the number of distinct medication requests per encounter, including visits with zero requests (approximately 60%). Excluding 19 visits classified as “Other” leaves **4,494 visits from 109 patients** for modeling.

Performance experiments scale the data to 1,000×: **4,513,000 encounters and 3,570,000 requests**, approximately 11 GB. Replicas receive unique ID prefixes while retaining relationships. Replication adds no independent patient information; statistical inference uses only the original dataset.

## 4. System Architecture and Data Processing Pipeline

```text
FHIR NDJSON (local files or S3)
  → PySpark: flatten resources, normalize IDs, count distinct requests,
    left-join encounters, fill zero counts, join patient demographics (UTC)
  → Parquet: visits / med_requests / by_type
  → Statsmodels analysis + Spark MLlib Poisson model + Streamlit dashboard
```

The AWS standalone Spark cluster used one master and three `t3.large` workers (six worker cores), Spark 4.3.0, OpenJDK 21, and S3 storage. The optimized pipeline uses explicit schemas, caches flattened tables with `MEMORY_AND_DISK`, and avoids recomputing joins for counts. Recorded correctness checks found identical baseline and optimized outputs, including all three tables at 1,000× scale.

The main analysis uses negative binomial regression with patient-clustered standard errors, adjustment for visit category, age band, sex, and era, and adjusted means through g-computation. Confidence intervals use 500 patient-level bootstrap replicates. Additional checks cover ambulatory visits, patient holdout validation, renewals, and patient fixed-effects Poisson regression. Spark MLlib provides distributed Poisson estimation; negative binomial inference and bootstrap intervals remain in Statsmodels.

The dashboard reads Spark Parquet and saved model results. Its five tabs cover overview statistics, raw versus adjusted means, group composition, visit filtering, and model checks.

## 5. Key Findings

**Distributed performance.** On six worker cores at 1,000× scale, optimization reduced runtime from **308.99 to 185.92 seconds** (**39.8%**, or **1.66× faster**). Total input read across Spark stages fell from **50.7 to 13.3 GB**, with shuffle remaining near 1.4 GB. The distributed Poisson workflow processed 4,494,000 modeled visits in **101.13 seconds**, including **15.47 seconds** for fitting. MLlib rate ratios and adjusted means matched Statsmodels Poisson estimates across scales within approximately **1.2 × 10⁻¹¹**.

**Statistical results.** Full negative binomial regression had lower AIC than full Poisson regression (**9,636.6 vs. 9,834.7**). Differences below are medication requests per visit:

| Comparison | Raw gap | Adjusted gap (95% CI) | Original gap remaining |
|---|---:|---:|---:|
| Male − female | 0.379 | 0.023 (−0.257, 0.327) | 6.0% |
| 2001–2010 − 2016–2020 | 0.636 | 0.364 (0.180, 0.561) | 57.3% |
| Check-up − problem/symptom | 0.916 | 0.737 (0.494, 0.973) | 80.4% |

The sex gap shrank by approximately **94%**, while visit-category differences persisted. Renewals accounted for **96.8%** of check-up requests versus **39.3%** of problem/symptom requests, supporting a renewal-based explanation. Here, a renewal means the same medication was requested for the same patient at an earlier visit. Within-patient analysis also retained the category contrast (problem/symptom versus check-up rate ratio **0.463**, 95% CI **0.359–0.599**).

For 21 held-out patients (800 visits), observed and predicted mean counts were **0.680 and 0.616**. Small categories remained less reliable. These are associations in a small synthetic patient population, not causal or clinical conclusions.

See [statistical results](analysis/RESULTS.md), [optimization results](spark/OPTIMIZATION.md), and [MLlib results](spark/MLLIB_RESULTS.md), with recorded tables in `analysis/results/` and `spark/results/`.

## 6. Repository Structure

```text
eda/            Data download, pandas reference tables, exploratory figures
spark/          Distributed ETL, replication, MLlib, benchmarks and results
analysis/       Shared preparation, statistical models, results and figures
app/            Streamlit dashboard
report/         Quarto manuscript source, references and report assets
docs/           Published HTML/PDF and website assets (repository root)
presentation/   Slides, speaker notes and presentation source
deliverables/   Earlier submitted EDA and Spark reports
data/           Downloaded/generated data (local only, gitignored)
pyproject.toml  Python dependencies
uv.lock         Locked dependency versions
```

## 7. Installation and Reproduction Instructions

Run commands from the repository root in **Bash** (Linux, macOS, or WSL). Install **Python 3.11+**, **uv**, and **Java 17 or 21**, and set `JAVA_HOME` to your JDK. The download script also uses `curl`, `grep`, and `sed`. On Apple Silicon macOS with Homebrew, the existing Java setup is:

```bash
brew install openjdk@21
export JAVA_HOME=/opt/homebrew/opt/openjdk@21
```

Install dependencies, download the public data, and reproduce the EDA:

```bash
uv sync
bash eda/download_data.sh
uv run eda/build_tables.py
uv run eda/plots.py
```

Build the Spark Parquet tables, run the complete statistical analysis, and launch the dashboard:

```bash
uv run spark/pipeline.py --input data/raw/FHIR --output data/spark_out/x1 --label x1 \
    --master 'local[4]' --results spark/results/local_test.csv
uv run analysis/model.py
uv run analysis/beyond.py
uv run analysis/figures.py
uv run streamlit run app/dashboard.py
```

Open the dashboard at `http://localhost:8501`. The model and dashboard expect `data/spark_out/x1`; the pandas EDA tables alone do not satisfy that dependency. Analysis scripts regenerate saved result tables and figures. Add `--optimized` to the pipeline command to use the optimized implementation.

Optional local replication and distributed-model verification:

```bash
uv run spark/replicate.py --input data/raw/FHIR --output data/replicated/x10 \
    --factor 10 --master 'local[4]'
uv run spark/mllib_model.py --input data/spark_out/x1/visits --label x1 --master 'local[4]' \
    --results spark/results/local_test_mllib.csv --coef-out /tmp/mllib_x1.json
uv run spark/compare_mllib.py /tmp/mllib_x1.json
```

To compare the recorded cluster coefficients instead, use `uv run spark/compare_mllib.py spark/results/mllib_x1.json` after building the local Parquet tables.

For AWS reproduction, follow [the recorded cluster setup](spark/CLUSTER_SETUP.md) and configure `MASTER_URL`, your writable S3 `BUCKET`, and AWS credentials or an instance role. On the configured master, run:

```bash
bash spark/run_benchmarks.sh replicate
bash spark/run_benchmarks.sh weak
bash spark/run_benchmarks.sh strong
bash spark/run_optimized.sh
bash spark/run_mllib.sh
```

The scripts record new benchmark rows. Recreate performance figures from saved CSVs with `uv run spark/plot_benchmarks.py` and `uv run spark/plot_optimized.py`. Timings depend on the environment and may differ from the recorded runs.

## 8. Final Report

- [Published Quarto Manuscript](https://jeremoth.github.io/DSAN6000_Final_project/)
- [Download the final report (PDF)](https://jeremoth.github.io/DSAN6000_Final_project/index.pdf)
- [Manuscript source](report/index.qmd)

With Quarto and a LaTeX distribution installed, render both formats locally:

```bash
cd report
quarto render -M latex-auto-install:false
```

The configured output directory is `report/docs/`. Rendering uses existing report assets and does not rerun Spark or the analysis.

## 9. Contributors

- Juncheng (Jeremy) Han
- Tianyu Zhao
