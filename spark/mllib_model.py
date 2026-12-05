"""Distributed version of the count model: Spark MLlib Poisson GLM.

Reads the visits table written by spark/pipeline.py (local folder or s3a://),
builds the same features as analysis/prep.py (8 visit categories, age band,
sex, era; same reference levels), fits GeneralizedLinearRegression(poisson,
log), and computes adjusted mean requests per visit category by g-computation
(every visit gets the category, predictions averaged), all inside Spark.

MLlib has no negative binomial family, so this is the Poisson model. Its point
estimates (rate ratios, adjusted means) are directly comparable to the
statsmodels Poisson fit; the NB model and the patient-bootstrap uncertainty
stay in analysis/model.py.

Examples
  uv run spark/mllib_model.py --input data/spark_out/x1/visits --label x1 --master 'local[4]'
  spark-submit --master spark://<master>:7077 spark/mllib_model.py \
      --input s3a://<bucket>/final-project/out/x1000/visits --label x1000
"""
import argparse
import csv
import json
import math
import sys
import time
from pathlib import Path

from pyspark.ml.feature import VectorAssembler
from pyspark.ml.regression import GeneralizedLinearRegression
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

# category definitions shared with the pandas model (analysis/prep.py)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from prep import AGE_BINS, AGE_LABELS, CATEGORY, ERA_BINS, ERA_LABELS, ORDER  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--input", required=True, help="visits Parquet folder from spark/pipeline.py")
p.add_argument("--label", default="run")
p.add_argument("--results", default="spark/results/mllib_runs.csv")
p.add_argument("--coef-out", default=None, help="write rate ratios + adjusted means as JSON here")
p.add_argument("--master", default=None)
args = p.parse_args()

b = (SparkSession.builder.appName(f"medreq-mllib-{args.label}")
     .config("spark.sql.session.timeZone", "UTC"))
if args.master:
    b = b.master(args.master)
spark = b.getOrCreate()
spark.sparkContext.setLogLevel("ERROR")
sc = spark.sparkContext
t0 = time.perf_counter()

v = spark.read.parquet(args.input)

# ---------- features (same definitions and reference levels as analysis/prep.py) ----------
type_to_cat = F.create_map(*[x for c, ts in CATEGORY.items() for t in ts for x in (F.lit(t), F.lit(c))])
cat = (F.when(F.col("enc_class") == "EMER", "Emergency")
       .when(F.col("enc_class") == "IMP", "Inpatient")
       .otherwise(F.coalesce(type_to_cat[F.col("enc_type")], F.lit("Other"))))


def band(col, bins, labels):
    """pd.cut(col, bins, labels) with right-closed intervals."""
    expr = F.lit(None).cast("string")
    for lo, hi, lab in reversed(list(zip(bins[:-1], bins[1:], labels))):
        expr = F.when((F.col(col) > lo) & (F.col(col) <= hi), lab).otherwise(expr)
    return expr


d = (v.withColumn("category", cat)
     .withColumn("age_band", band("age_at_visit", AGE_BINS, AGE_LABELS))
     .withColumn("era", band("year", ERA_BINS, ERA_LABELS))
     .filter((F.col("category") != "Other") & F.col("age_band").isNotNull()
             & F.col("era").isNotNull() & F.col("gender").isNotNull()))

# explicit dummies so the reference levels match statsmodels:
# Check-up, 0-17, female, <=2000
DUMMIES = ([("category", c) for c in ORDER[1:]] + [("age_band", a) for a in AGE_LABELS[1:]]
           + [("gender", "male")] + [("era", e) for e in ERA_LABELS[1:]])
names = [f"{var}={lev}" for var, lev in DUMMIES]


def add_dummies(df):
    for (var, lev), n in zip(DUMMIES, names):
        df = df.withColumn(n, (F.col(var) == lev).cast("double"))
    return df


assembler = VectorAssembler(inputCols=names, outputCol="features")
data = assembler.transform(add_dummies(d)).select("features", F.col("n_medreq").cast("double").alias("label"),
                                                  "category", "age_band", "gender", "era").cache()
n_rows = data.count()
t_prep = time.perf_counter() - t0

# ---------- fit ----------
t1 = time.perf_counter()
glm = GeneralizedLinearRegression(family="poisson", link="log", maxIter=50, regParam=0.0)
model = glm.fit(data)
t_fit = time.perf_counter() - t1
summ = model.summary

# ---------- adjusted means by g-computation, in Spark ----------
t2 = time.perf_counter()
base = d.select("age_band", "gender", "era").cache()
adjusted = {}
for c in ORDER:
    cf = assembler.transform(add_dummies(base.withColumn("category", F.lit(c))))
    adjusted[c] = model.transform(cf).agg(F.avg("prediction")).first()[0]
raw = {r["category"]: r["m"] for r in d.groupBy("category").agg(F.avg("n_medreq").alias("m")).collect()}
t_adj = time.perf_counter() - t2
total = time.perf_counter() - t0

irr = {"Intercept": math.exp(model.intercept), **{n: math.exp(c) for n, c in zip(names, model.coefficients)}}
out = {"label": args.label, "rows": n_rows, "irr": irr,
       "adjusted_mean": adjusted, "raw_mean": raw, "aic": summ.aic,
       "deviance": summ.deviance, "iterations": summ.numIterations}
print(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in out.items()
                  if k not in ("irr", "adjusted_mean", "raw_mean")}, indent=2))
print("adjusted means:", {k: round(x, 3) for k, x in adjusted.items()})
if args.coef_out:
    Path(args.coef_out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.coef_out).write_text(json.dumps(out, indent=2))

row = {"label": args.label, "master": sc.master, "default_parallelism": sc.defaultParallelism,
       "rows": n_rows, "t_prep_s": round(t_prep, 2), "t_fit_s": round(t_fit, 2),
       "t_adjusted_s": round(t_adj, 2), "total_s": round(total, 2), "iterations": summ.numIterations}
res = Path(args.results)
res.parent.mkdir(parents=True, exist_ok=True)
new = not res.exists()
with open(res, "a", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(row))
    if new:
        w.writeheader()
    w.writerow(row)
print(json.dumps(row))
spark.stop()
