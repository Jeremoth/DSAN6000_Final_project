# Spark pipeline optimization: before vs after (cluster run 2026-12-05)

`spark/pipeline.py --optimized` makes three changes. The output does not change.

1. **Explicit schema with only the fields we use.** The baseline calls `spark.read.json` without a schema, so Spark first scans all the JSON to infer one. At x1000 that scan alone took 84 s. With a schema, no inference pass runs, and the parser keeps 3–7 fields instead of the full FHIR resource.
2. **Parse the JSON once and cache it.** In the baseline, every action goes back to the raw JSON: the duplicate check, the orphan check, the visits write, the request write, and two counts. Now the flattened Encounter, MedicationRequest and Patient tables are persisted (`MEMORY_AND_DISK`) after one parse, and every later step reuses them.
3. **Cheap counts.** Row counts come from the cached tables or from the written Parquet metadata, instead of recomputing the joins.

Run with `spark/run_optimized.sh`. Same cluster as the Spark report: 1 master and 3 × t3.large workers (6 cores), Spark 4.3.0, input in S3. Raw results are in `spark/results/optimized.csv`, and the figure is `spark/figures/optimized.png`.

## Results

| Data | Visits | Baseline (s) | Optimized (s) | Speed-up |
|---|---|---|---|---|
| x1 | 4.5 K | 53.7 | 52.5 | 1.0× |
| x10 | 45 K | 61.4 | 59.2 | 1.0× |
| x100 | 451 K | 92.8 | 72.8 | 1.3× |
| x1000 | 4.5 M | 309.0 | 185.9 | **1.7×** |

The x1–x100 baselines come from the UTC pipeline run earlier the same day (`pipeline_utc.csv`). The x1000 baseline was rerun right before the optimized runs.

- **Data read from S3/disk across all stages at x1000:** 50.7 GB → 13.3 GB (3.8× less). The input is about 11 GB, so the baseline read it roughly 4–5 times, and the optimized pipeline reads it once.
- **Shuffle** is unchanged (1.4 GB). The joins and the count by visit are the same, so the gain is all in reading.
- **Small data:** no gain. At x1 and x10, about 50 s is fixed cost (starting the job, executors, S3 listing). Optimization matters once the data is large.

**Strong scaling at x1000 (cores):**

| Cores | Baseline (s) | Optimized (s) |
|---|---|---|
| 2 | 381.4 | 264.9 |
| 4 | 278.6 | 202.7 |
| 6 | 267.4* / 309.0 | 185.9 |

\* from the Nov 20 Spark-report run. The optimized pipeline on 2 cores (265 s) is already faster than the baseline on 6 cores. Going from 2 to 6 cores gives 1.4× for both versions. The remaining time is mostly parsing JSON and writing Parquet to S3.

## Correctness
- Locally (x10): the visits, med_requests and by_type tables from both modes are identical, including values and dtypes.
- On the cluster (x1000): for all three tables, `exceptAll` in both directions returns 0 rows (4,513,000 visits; 3,570,000 requests; 46 aggregate rows).

## What we did not do
- **Repartitioning or broadcast hints:** Adaptive Query Execution (on by default) already coalesces shuffle partitions, and the 109 K-row patient table is broadcast automatically.
- **Keeping the JSON → Parquet conversion as a separate step:** all later analysis (`analysis/`, `spark/mllib_model.py`, dashboard) already reads the Parquet output and never touches the JSON again.
