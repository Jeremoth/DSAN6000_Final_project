#!/usr/bin/env bash
# Run on the Spark MASTER (see spark/CLUSTER_SETUP.md). Same env vars as run_benchmarks.sh:
#   export MASTER_URL=spark://<master-private-ip>:7077
#   export BUCKET=s3a://<your-bucket>/final-project
#   bash spark/run_mllib.sh
#
# 1) rebuild the visits tables with the current (UTC) pipeline for x1..x1000
# 2) fit the MLlib Poisson model on each with all cores, then on x1000 with 2/4/6 cores
# Rows go to spark/results/mllib_runs.csv, coefficients to spark/results/mllib_<label>.json.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${MASTER_URL:?set MASTER_URL}"; : "${BUCKET:?set BUCKET}"
CORES_PER_WORKER=${CORES_PER_WORKER:-2}
N_WORKERS=${N_WORKERS:-3}
ALL=$((CORES_PER_WORKER * N_WORKERS))
SRC=s3a://dsan6000-final/healthcare/FHIR
PKG="org.apache.hadoop:hadoop-aws:3.5.0"

submit() {  # submit <total cores> <script> <args...>
  local cores=$1; shift
  spark-submit --master "$MASTER_URL" --packages "$PKG" \
    --conf spark.cores.max="$cores" --conf spark.executor.memory=5g "$@"
}

for f in 1 10 100 1000; do
  inp="$BUCKET/fhir_x$f"; [ "$f" = 1 ] && inp="$SRC"
  submit "$ALL" spark/pipeline.py --input "$inp" --output "$BUCKET/out_utc/x$f" \
    --label "utc_x$f" --results spark/results/pipeline_utc.csv
  submit "$ALL" spark/mllib_model.py --input "$BUCKET/out_utc/x$f/visits" --label "x$f" \
    --coef-out "spark/results/mllib_x$f.json"
done
for c in $CORES_PER_WORKER $((CORES_PER_WORKER * 2)); do
  submit "$c" spark/mllib_model.py --input "$BUCKET/out_utc/x1000/visits" --label "x1000_c$c"
done
