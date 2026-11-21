"""Make an N-times larger copy of the FHIR extract for Spark scaling tests.

Each replica k is an independent copy of the population: every UUID in the raw
JSON text (patient, encounter, request, organization ids and the references to
them) gets the prefix "r<k>-", so joins stay correct within a replica and
never match across replicas. This mimics new patients arriving in the OLTP
stream with the same structure. Analysis results are always computed on the
original (x1) data; replicas are only for runtime / throughput measurements.

Examples
  uv run spark/replicate.py --input data/raw/FHIR --output data/replicated/x10 --factor 10 --master 'local[4]'
  spark-submit spark/replicate.py --input s3a://dsan6000-final/healthcare/FHIR \
      --output s3a://<your-bucket>/fhir_x1000 --factor 1000
"""
import argparse

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

RESOURCES = ["Encounter", "MedicationRequest", "Patient"]
UUID = r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})"

p = argparse.ArgumentParser()
p.add_argument("--input", required=True)
p.add_argument("--output", required=True)
p.add_argument("--factor", type=int, required=True)
p.add_argument("--files-per-resource", type=int, default=None,
               help="output files per resource (default: ~1 per 128 MB)")
p.add_argument("--master", default=None)
args = p.parse_args()

b = SparkSession.builder.appName(f"replicate-x{args.factor}")
if args.master:
    b = b.master(args.master)
spark = b.getOrCreate()
spark.sparkContext.setLogLevel("ERROR")

reps = spark.range(args.factor).withColumnRenamed("id", "k")

for res in RESOURCES:
    lines = (spark.read.option("pathGlobFilter", f"{res}-*.ndjson").text(args.input))
    n_lines = lines.count()
    out = (lines.crossJoin(F.broadcast(reps))
           .select(F.regexp_replace("value", UUID,
                                    F.concat(F.lit("r"), F.col("k").cast("string"), F.lit("-$1")))
                   .alias("value")))
    # rough sizing: ~2 KB per FHIR line on average -> aim for ~128 MB files
    n_files = args.files_per_resource or max(1, int(n_lines * args.factor * 2_000 / 128e6))
    (out.repartition(n_files).write.mode("overwrite")
     .option("compression", "none").text(f"{args.output.rstrip('/')}/{res}"))
    print(f"{res}: {n_lines:,} lines x {args.factor} -> {n_lines * args.factor:,} lines in {n_files} files")

spark.stop()
