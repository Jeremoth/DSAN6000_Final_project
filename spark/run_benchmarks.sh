#!/usr/bin/env bash
# Run on the Spark MASTER EC2 node (standalone cluster, e.g. 1 master + 3 workers).
#
#   export MASTER_URL=spark://<master-private-ip>:7077
#   export BUCKET=s3a://<your-bucket>          # your own Learner Lab bucket
#   export CORES_PER_WORKER=2                  # vCPUs of each worker (t3.large = 2)
#   bash spark/run_benchmarks.sh replicate     # 1) build x10/x100/x1000 on S3 (once)
#   bash spark/run_benchmarks.sh strong        # 2) same data (x1000), 1/2/3 workers' worth of cores
#   bash spark/run_benchmarks.sh weak          # 3) all workers, growing data x1..x1000
#
# Every run appends one row to spark/results/benchmarks.csv.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${MASTER_URL:?set MASTER_URL}"; : "${BUCKET:?set BUCKET}"
CORES_PER_WORKER=${CORES_PER_WORKER:-2}
N_WORKERS=${N_WORKERS:-3}
SRC=s3a://dsan6000-final/healthcare/FHIR
PKG="org.apache.hadoop:hadoop-aws:3.5.0"   # must match hadoop-client-api-*.jar in $SPARK_HOME/jars (3.5.0 for Spark 4.3.0)
# S3 auth: Hadoop's default s3a credential chain picks up the EC2 instance role (LabRole)

submit() {  # submit <total cores> <script> <args...>
  local cores=$1; shift
  spark-submit --master "$MASTER_URL" --packages "$PKG" \
    --conf spark.cores.max="$cores" --conf spark.executor.memory=5g "$@"
}

case "${1:-}" in
  replicate)
    for f in 10 100 1000; do
      submit $((CORES_PER_WORKER * N_WORKERS)) spark/replicate.py --input "$SRC" --output "$BUCKET/fhir_x$f" --factor "$f"
    done ;;
  strong)
    for w in 1 2 3; do
      submit $((CORES_PER_WORKER * w)) spark/pipeline.py --input "$BUCKET/fhir_x1000" \
        --output "$BUCKET/out/strong_w$w" --label "strong_x1000_w$w"
    done ;;
  weak)
    submit $((CORES_PER_WORKER * N_WORKERS)) spark/pipeline.py --input "$SRC" --output "$BUCKET/out/x1" --label "weak_x1"
    for f in 10 100 1000; do
      submit $((CORES_PER_WORKER * N_WORKERS)) spark/pipeline.py --input "$BUCKET/fhir_x$f" \
        --output "$BUCKET/out/x$f" --label "weak_x$f"
    done ;;
  *) echo "usage: $0 replicate|strong|weak"; exit 1 ;;
esac
