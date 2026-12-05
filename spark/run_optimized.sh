#!/usr/bin/env bash
# Run on the Spark MASTER (see spark/CLUSTER_SETUP.md). Same env vars as run_benchmarks.sh:
#   export MASTER_URL=spark://<master-private-ip>:7077
#   export BUCKET=s3a://<your-bucket>/final-project
#   bash spark/run_optimized.sh
#
# Before/after for spark/pipeline.py --optimized. Rows go to spark/results/optimized.csv.
# 1) baseline x1000 again (same day, same cluster) for a fair comparison
# 2) optimized pipeline at x1..x1000 with all cores (weak scaling)
# 3) optimized x1000 with 2 and 4 cores (strong scaling)
set -euo pipefail
cd "$(dirname "$0")/.."
: "${MASTER_URL:?set MASTER_URL}"; : "${BUCKET:?set BUCKET}"
CORES_PER_WORKER=${CORES_PER_WORKER:-2}
N_WORKERS=${N_WORKERS:-3}
ALL=$((CORES_PER_WORKER * N_WORKERS))
SRC=s3a://dsan6000-final/healthcare/FHIR
RES=spark/results/optimized.csv

submit() {  # submit <total cores> <label> <input> <output> [--optimized]
  local cores=$1 label=$2 inp=$3 out=$4; shift 4
  spark-submit --master "$MASTER_URL" --packages org.apache.hadoop:hadoop-aws:3.5.0 \
    --conf spark.cores.max="$cores" --conf spark.executor.memory=5g \
    spark/pipeline.py --input "$inp" --output "$out" --label "$label" --results "$RES" "$@"
}
src() { [ "$1" = 1 ] && echo "$SRC" || echo "$BUCKET/fhir_x$1"; }

submit "$ALL" base_x1000 "$(src 1000)" "$BUCKET/out_base/x1000"
for f in 1 10 100 1000; do
  submit "$ALL" opt_x$f "$(src $f)" "$BUCKET/out_opt/x$f" --optimized
done
for c in $CORES_PER_WORKER $((CORES_PER_WORKER * 2)); do
  submit "$c" "opt_x1000_c$c" "$(src 1000)" "$BUCKET/out_opt/x1000_c$c" --optimized
done
