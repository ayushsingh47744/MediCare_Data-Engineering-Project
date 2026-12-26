"""Clean and validate Bronze data and store it in the Silver layer."""
import sys
import json
import re
from pyspark.sql import functions as F
from pyspark.sql.window import Window

BUCKET = "medicare-datalake"
ROOT = f"s3://{BUCKET}"


FIELDS = ("name age gender blood_type medical_condition date_of_admission doctor "
          "hospital insurance_provider billing_amount room_number admission_type "
          "discharge_date medication test_results").split()


def rules():
    c = F.col
    return {
        "Missing Patient Name": c("name").isNull(),
        "Invalid Age": c("age").isNull() | ~c("age").between(0, 120),
        "Missing Hospital": c("hospital").isNull(),
        "Invalid Billing": c("billing_amount").isNull() | (c("billing_amount") < 0),
        "Invalid Admission Date": c("date_of_admission").isNull(),
        "Invalid Discharge Date": c("discharge_date").isNull(),
        "Invalid Date Order": c("discharge_date") < c("date_of_admission"),
        "Invalid Room Number": c("room_number").isNull() | (c("room_number") <= 0),
    }


def clean(raw):
    # Match notebook 02: deduplicate before trimming, casting or changing case.
    order = Window.partitionBy(*FIELDS).orderBy("_source_file")
    df = raw.withColumn("_rn", F.row_number().over(order)).filter("_rn = 1")
    
    df = df.select(*[F.when(F.trim(F.col(k)) != "", F.trim(F.col(k))).alias(k)
                     for k in FIELDS], "_source_file")
    for k in "name doctor gender medical_condition admission_type medication test_results".split():
        df = df.withColumn(k, F.initcap(k))
    df = df.withColumn("blood_type", F.upper("blood_type"))
    for k, dtype in dict(age="int", room_number="int", billing_amount="decimal(18,2)",
                         date_of_admission="date", discharge_date="date").items():
        df = df.withColumn(k, F.expr(f"try_cast({k} as {dtype})"))
    df = df.fillna("Unknown", subset=[
        "gender", "blood_type", "medical_condition", "doctor", "insurance_provider",
        "admission_type", "medication", "test_results"])
    return (df.withColumn("_ingestion_timestamp", F.current_timestamp())
            .withColumn("_source_system", F.lit("S3"))
            .withColumn("_batch_id", F.regexp_extract("_source_file", r"/batch_id=([^/]+)/", 1))
            .withColumn("rejection_reason", F.concat_ws(" | ", *[
                F.when(condition, label) for label, condition in rules().items()])))


def enrich(df):
    age = F.col("age")
    return (df.where(F.col("rejection_reason") == "").drop("rejection_reason")
            .withColumn("length_of_stay", F.datediff("discharge_date", "date_of_admission"))
            .withColumn("admission_year", F.year("date_of_admission"))
            .withColumn("admission_month", F.month("date_of_admission"))
            .withColumn("admission_quarter", F.quarter("date_of_admission"))
            .withColumn("age_group", F.when(age < 18, "0-17").when(age <= 30, "18-30")
                        .when(age <= 45, "31-45").when(age <= 60, "46-60").otherwise("61+"))
            .withColumn("_processed_at", F.current_timestamp()))


def quality(df, total):
    checks = rules()
    stay = F.col("length_of_stay")
    checks["Invalid Length of Stay"] = stay.isNull() | (stay < 0)
    results = df.agg(*[F.count(F.when(cond, 1)).alias(label)
                       for label, cond in checks.items()]).first().asDict()
    business = [k for k in df.columns if not k.startswith("_")]
    results["Duplicate Records"] = total - df.dropDuplicates(business).count()
    results["Empty Table"] = int(total == 0)
    return results


def inputs(s3):
    objects = {}
    pages = s3.get_paginator("list_objects_v2").paginate(
        Bucket=BUCKET, Prefix="bronze/healthcare/")
    for page in pages:
        for item in page.get("Contents", []):
            key = item["Key"]
            if not key.lower().endswith(".csv"):
                continue
            if not re.fullmatch(r"bronze/healthcare/batch_id=[A-Za-z0-9_-]+/[A-Za-z0-9][A-Za-z0-9_.-]*[.]csv", key) or not item["Size"]:
                raise ValueError("Expected nonempty batch_id=<id>/file.csv under Bronze")
            objects[key] = item["ETag"]
    if "bronze/healthcare/batch_id=initial_load/healthcare_dataset.csv" not in objects:
        raise ValueError("Missing initial snapshot")
    return objects


def run(spark, sources, root, uid):
    spark.conf.set("spark.sql.session.timeZone", "UTC")
    spark.conf.set("spark.sql.shuffle.partitions", "8")
    paths = {k: f"{root}/{folder}/" for k, folder in [
        ("silver", "silver/healthcare"), ("rejected", "rejected/healthcare"),
        ("quality", "quality")]}
    frames = []
    for source in sources:
        data = (spark.read.option("header", True).option("mode", "FAILFAST")
                .option("escape", '"').option("multiLine", True).csv(source))
        names = [k.strip().lower().replace(" ", "_") for k in data.columns]
        if sorted(names) != sorted(FIELDS):
            raise ValueError("Unexpected CSV header in " + source)
        frames.append(data.toDF(*names).select(*FIELDS).withColumn("_source_file", F.lit(source)))
    raw = frames[0]
    for other in frames[1:]:
        raw = raw.unionByName(other)
    raw = raw.cache()
    if raw.select("_source_file").distinct().count() != len(sources):
        raise ValueError("Empty input batch")
    n = raw.count()
    classified = clean(raw).cache()
    unique = classified.count()
    raw.unpersist()
    rejected = classified.where(F.col("rejection_reason") != "").withColumn(
        "_rejected_at", F.current_timestamp())
    silver = enrich(classified).cache()
    good, bad = silver.count(), rejected.count()
    counts = dict(raw=n, duplicates=n-unique, rejected=bad, silver=good)
    results = quality(silver, good)
    print("COUNTS", json.dumps(counts), flush=True)
    print("CHECKS", json.dumps(results), flush=True)
    report = spark.createDataFrame(
        [(k, v, "FAIL" if v else "PASS") for k, v in results.items()],
        ["rule_name", "failed_records", "status"]).withColumn("checked_at", F.current_timestamp())
    for k, v in counts.items():
        report = report.withColumn(k + "_count", F.lit(v))
    report.coalesce(1).write.mode("overwrite").parquet(
        paths["quality"], compression="snappy")
    if good + bad != unique or any(results.values()):
        raise ValueError("Quality gate failed. See COUNTS and CHECKS.")
    for key, frame, size in [("rejected", rejected, bad), ("silver", silver, good)]:
        frame.coalesce(1).write.mode("overwrite").parquet(paths[key], compression="snappy")
        if spark.read.parquet(paths[key]).count() != size:
            raise ValueError(f"Read-back count mismatch for {key}")
    silver.unpersist()
    classified.unpersist()
    return counts


if __name__ == "__main__":
    from awsglue.context import GlueContext
    from awsglue.job import Job
    from awsglue.utils import getResolvedOptions
    from pyspark.context import SparkContext

    args = getResolvedOptions(sys.argv, ["JOB_NAME", "RUN_ID"])
    context = GlueContext(SparkContext.getOrCreate())
    job = Job(context)
    job.init(args["JOB_NAME"], args)
    import boto3
    uid = args["RUN_ID"]
    if not re.fullmatch("[0-9a-f]{32}", uid):
        raise ValueError("Use a new 32-character lowercase hex UUID without hyphens")
    s3 = boto3.client("s3")
    snapshot = inputs(s3)
    counts = run(context.spark_session, [f"s3://{BUCKET}/{k}" for k in sorted(snapshot)], ROOT, uid)
    if inputs(s3) != snapshot:
        raise ValueError("Bronze changed during run. Retry with a fresh ID.")
    print("SILVER COMPLETED", counts, flush=True)
    job.commit()



