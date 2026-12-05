"""PySpark version of eda/build_tables.py + the visit-level aggregates.

Reads FHIR NDJSON (Encounter, MedicationRequest, Patient) from a local path or
s3a:// prefix, builds one row per encounter with n_medreq (left join keeps zero
-request visits), writes Parquet, and appends timing / shuffle metrics to a CSV.

Examples
  # local, original data
  uv run spark/pipeline.py --input data/raw/FHIR --output data/spark_out/x1 --label x1
  # cluster, replicated data on S3
  spark-submit --master spark://<master-private-ip>:7077 spark/pipeline.py \
      --input s3a://<bucket>/fhir_x100 --output s3a://<bucket>/out/x100 --label x100
  # same, with the optimizations below
  ... --optimized

--optimized (output is identical; see spark/OPTIMIZATION.md):
  1. explicit schema with only the fields we use: no schema-inference pass
     over the JSON, and the reader skips every other field
  2. parse the JSON once: the flattened tables are cached, so the integrity
     checks, the visits table and the request table reuse them instead of
     re-reading the JSON for every action
  3. row counts come from the cached tables / written Parquet, not by
     recomputing the whole join
"""
import argparse
import csv
import json
import os
import time
import urllib.request
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark import StorageLevel
from pyspark.sql import functions as F
from pyspark.sql.types import ArrayType, StringType, StructField, StructType

p = argparse.ArgumentParser()
p.add_argument("--input", required=True, help="folder holding <Resource>-*.ndjson (or replica subfolders)")
p.add_argument("--output", required=True)
p.add_argument("--label", default="run", help="free-text tag for the results row, e.g. x100")
p.add_argument("--results", default="spark/results/benchmarks.csv")
p.add_argument("--master", default=None, help="only for local runs, e.g. local[4]")
p.add_argument("--optimized", action="store_true", help="explicit schema + parse JSON once (cache)")
args = p.parse_args()

# UTC so dates/years do not depend on the machine's timezone (matches the pandas EDA)
builder = (SparkSession.builder.appName(f"medreq-pipeline-{args.label}")
           .config("spark.sql.session.timeZone", "UTC"))
if args.master:
    builder = builder.master(args.master)
spark = builder.getOrCreate()
spark.sparkContext.setLogLevel("ERROR")
sc = spark.sparkContext

timings = {}


def timed(name, fn):
    t0 = time.perf_counter()
    out = fn()
    timings[name] = round(time.perf_counter() - t0, 2)
    return out


def _struct(**fields):
    return StructType([StructField(k, v) for k, v in fields.items()])


S = StringType()
REF = _struct(reference=S)
# only the FHIR fields the pipeline uses (timestamps stay strings, as with inference)
SCHEMA = {
    "Patient": _struct(id=S, gender=S, birthDate=S),
    "MedicationRequest": _struct(id=S, status=S, subject=REF, encounter=REF, authoredOn=S,
                                 medicationCodeableConcept=_struct(text=S)),
    "Encounter": _struct(id=S, subject=REF, **{"class": _struct(code=S)},
                         type=ArrayType(_struct(text=S)), period=_struct(start=S, end=S),
                         serviceProvider=_struct(display=S)),
}


def read(resource):
    # "Encounter*" matches raw files (Encounter-0.ndjson, ...) and the folder
    # layout written by replicate.py (Encounter/part-*.txt)
    reader = spark.read.schema(SCHEMA[resource]) if args.optimized else spark.read
    return reader.json(f"{args.input.rstrip('/')}/{resource}*")


def last_id(col):
    """'Patient/abc' -> 'abc'; 'Organization?identifier=...|abc' -> 'abc'."""
    return F.element_at(F.split(F.element_at(F.split(col, r"\|"), -1), "/"), -1)


t_start = time.perf_counter()

# ---------- read ----------
enc_raw = timed("read_encounter", lambda: read("Encounter"))
mr_raw = timed("read_medreq", lambda: read("MedicationRequest"))
pt_raw = timed("read_patient", lambda: read("Patient"))

# ---------- flatten ----------
patients = pt_raw.select(
    F.col("id").alias("patient_id"),
    "gender",
    F.to_date("birthDate").alias("birth_date"),
)

medreq = mr_raw.select(
    F.col("id").alias("medreq_id"),
    "status",
    last_id(F.col("subject.reference")).alias("patient_id"),
    last_id(F.col("encounter.reference")).alias("encounter_id"),
    F.to_timestamp("authoredOn").alias("authored_on"),
    F.col("medicationCodeableConcept.text").alias("medication"),
)

enc = enc_raw.select(
    F.col("id").alias("encounter_id"),
    last_id(F.col("subject.reference")).alias("patient_id"),
    F.col("class.code").alias("enc_class"),
    F.col("type")[0]["text"].alias("enc_type"),
    F.to_timestamp("period.start").alias("start"),
    F.to_timestamp("period.end").alias("end"),
    F.col("serviceProvider.display").alias("provider_name"),
)

if args.optimized:  # parse each JSON source once; everything below reuses these
    patients, medreq, enc = (df.persist(StorageLevel.MEMORY_AND_DISK) for df in (patients, medreq, enc))
    cached_n = timed("parse_and_cache", lambda: [df.count() for df in (patients, medreq, enc)])
else:
    timings["parse_and_cache"] = None  # keep the same CSV columns in both modes

# ---------- integrity checks ----------
n_dup_enc = enc.groupBy("encounter_id").count().filter("count > 1").count()
n_orphan_mr = medreq.join(enc.select("encounter_id"), "encounter_id", "left_anti").count()

# ---------- visit-level table: left join keeps zero-request visits ----------
counts = medreq.groupBy("encounter_id").agg(F.countDistinct("medreq_id").alias("n_medreq"))
visits = (enc.join(counts, "encounter_id", "left")
          .fillna({"n_medreq": 0})
          .join(patients, "patient_id", "left")
          .withColumn("age_at_visit",
                      F.round(F.datediff(F.to_date("start"), "birth_date") / 365.25, 1))
          .withColumn("year", F.year("start")))

if args.optimized:  # count the written Parquet (metadata) instead of recomputing the join
    timed("write_visits", lambda: visits.write.mode("overwrite").parquet(f"{args.output}/visits"))
    n_visits = spark.read.parquet(f"{args.output}/visits").count()
else:
    n_visits = timed("write_visits", lambda: (visits.write.mode("overwrite")
                                              .parquet(f"{args.output}/visits"), visits.count())[1])

# ---------- OLAP-style aggregates for the dashboard ----------
by_type = (spark.read.parquet(f"{args.output}/visits")
           .groupBy("enc_class", "enc_type")
           .agg(F.count("*").alias("visits"),
                F.avg("n_medreq").alias("mean_medreq"),
                F.avg((F.col("n_medreq") == 0).cast("int")).alias("share_zero"))
           .orderBy(F.desc("visits")))
timed("write_aggregates", lambda: by_type.write.mode("overwrite").parquet(f"{args.output}/by_type"))
# request-level table, used by the dashboard's "most requested medications"
timed("write_medreqs", lambda: medreq.write.mode("overwrite").parquet(f"{args.output}/med_requests"))

total_s = round(time.perf_counter() - t_start, 2)


# ---------- metrics from the Spark REST API (driver UI) ----------
def shuffle_bytes():
    try:
        url = f"{sc.uiWebUrl}/api/v1/applications/{sc.applicationId}/stages"
        stages = json.load(urllib.request.urlopen(url, timeout=5))
        return (sum(s.get("shuffleReadBytes", 0) for s in stages),
                sum(s.get("shuffleWriteBytes", 0) for s in stages),
                sum(s.get("inputBytes", 0) for s in stages))
    except Exception as e:  # UI disabled or unreachable
        print("could not read stage metrics:", e)
        return (None, None, None)


sh_read, sh_write, in_bytes = shuffle_bytes()
n_medreq_rows = cached_n[1] if args.optimized else medreq.count()
row = {
    "label": args.label,
    "optimized": args.optimized,
    "master": sc.master,
    "default_parallelism": sc.defaultParallelism,
    "executors": sc._jsc.sc().getExecutorMemoryStatus().size() - (0 if sc.master.startswith("local") else 1),
    "visits": n_visits,
    "medreqs": n_medreq_rows,
    "dup_encounter_ids": n_dup_enc,
    "orphan_medreqs": n_orphan_mr,
    "total_s": total_s,
    "visits_per_s": round(n_visits / total_s, 1),
    "shuffle_read_mb": round(sh_read / 1e6, 1) if sh_read is not None else None,
    "shuffle_write_mb": round(sh_write / 1e6, 1) if sh_write is not None else None,
    "input_mb_all_stages": round(in_bytes / 1e6, 1) if in_bytes is not None else None,
    **{f"t_{k}": v for k, v in timings.items()},
}
print(json.dumps(row, indent=2))

res = Path(args.results)
res.parent.mkdir(parents=True, exist_ok=True)
new = not res.exists()
with open(res, "a", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(row))
    if new:
        w.writeheader()
    w.writerow(row)

if os.environ.get("KEEP_UI"):
    input("Spark UI is up at %s — press Enter to stop" % sc.uiWebUrl)
spark.stop()
