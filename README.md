# Making Sense of Differences in Medication Requests

DSAN 6000 Final Project (Fall 2026). Why do medication-request counts per visit differ across groups of visits, and how much of the gap remains after adjusting for who the patients are and what kinds of visits they have?

Data: course Synthetic FHIR Healthcare Records, `s3://dsan6000-final/healthcare/FHIR/` (public).

## Reproduce the EDA

```bash
bash eda/download_data.sh        # ~28 MB into data/raw/FHIR (not tracked by git)
python3 eda/build_tables.py      # flatten -> data/processed/*.csv
python3 eda/plots.py             # -> eda/figures/eda_overview.png
python3 eda/make_1pager.py       # -> deliverables/DSAN6000_EDA_Progress_Report.docx
```

Environment: `uv sync` (pandas, matplotlib, python-docx, pyspark 4.3.0). Spark also needs Java 17/21 (`brew install openjdk@21`, then `export JAVA_HOME=/opt/homebrew/opt/openjdk@21`).

## Model and dashboard

The model and dashboard read the **Spark pipeline's Parquet output**, so the whole chain is
FHIR NDJSON → Spark → Parquet → model / dashboard:

```bash
export JAVA_HOME=/opt/homebrew/opt/openjdk@21
uv run spark/pipeline.py --input data/raw/FHIR --output data/spark_out/x1 --label x1 \
    --master 'local[4]' --results spark/results/local_test.csv
uv run analysis/model.py         # NB model, raw vs adjusted means, checks -> analysis/results/
uv run analysis/figures.py       # -> analysis/figures/*.png
uv run streamlit run app/dashboard.py   # dashboard at http://localhost:8501
```

The Spark session runs in UTC, and on the original data its output is identical to the pandas EDA table
(`eda/build_tables.py`). Results summary: `analysis/RESULTS.md`. Visit categories, age bands and eras
are defined once in `analysis/prep.py`.

## Spark pipeline

```bash
uv run spark/pipeline.py --input data/raw/FHIR --output data/spark_out/x1 --label x1 --master 'local[4]'
uv run spark/replicate.py --input data/raw/FHIR --output data/replicated/x10 --factor 10 --master 'local[4]'
```

On the EC2 cluster use `spark/run_benchmarks.sh` (see header comments); plot with `uv run spark/plot_benchmarks.py`.

The count model also runs in Spark MLlib (Poisson GLM, same features, adjusted means by g-computation):

```bash
uv run spark/mllib_model.py --input data/spark_out/x1/visits --label x1 --master 'local[4]' \
    --results spark/results/local_test_mllib.csv --coef-out /tmp/mllib_x1.json
uv run spark/compare_mllib.py spark/results/mllib_x1.json   # vs statsmodels
```

Cluster run at x1–x1000: `spark/run_mllib.sh`; results in `spark/MLLIB_RESULTS.md`.

### Optimized pipeline
`spark/pipeline.py --optimized` adds an explicit schema and parses the JSON once (cached). The output is identical, and it runs 1.7× faster at x1000 (309 s → 186 s on 6 cores), reading 3.8× less data. Cluster run: `spark/run_optimized.sh`; figure: `uv run spark/plot_optimized.py`; write-up: `spark/OPTIMIZATION.md`.

## Layout

```
eda/            data download, flattening, plots, EDA notes
spark/          PySpark pipeline, data replication, cluster benchmarks
analysis/       negative binomial model, results tables and figures
app/            Streamlit dashboard
deliverables/   submitted reports (EDA 1-pager, ...)
data/           local only (gitignored)
```

## Schedule

| Date | Deliverable |
|---|---|
| Sun 11/22 | EDA 1-pager |
| Sun 11/29 | Spark cluster 1-pager |
| Mon 11/30 | Informal technical presentation |
| Sun 12/6 | Formal slides on Canvas |
| 12/7, 12/10 | Formal presentations |
| Sun 12/13 | Final report (Quarto Manuscript on GitHub Pages + PDF) |

## Presentation
The slides (PDF, speaker notes, source) are in `presentation/`. See `presentation/README.md`.
