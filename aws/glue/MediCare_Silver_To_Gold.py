"""Create dimensional models and analytical tables from validated Silver data."""
import sys
import re
import json
from pyspark.sql import functions as F
from pyspark.sql.window import Window

BUCKET = "medicare-datalake"
ROOT = f"s3://{BUCKET}"


TABLES = {'medical_condition_analytics', 'patient_analytics', 'hospital_analytics', 'admission_analytics', 'overall_kpis', 'test_analytics', 'insurance_analytics', 'monthly_analytics', 'doctor_analytics'}

def require(ok, message):
    if not ok:
        raise ValueError(message)


def publish_gold(spark, root, uid, tables):
    import boto3

    s3 = boto3.client("s3")
    plan = []

    def parquet_files(prefix):
        return [
            obj for page in s3.get_paginator("list_objects_v2").paginate(
                Bucket=BUCKET, Prefix=prefix
            )
            for obj in page.get("Contents", [])
            if obj["Key"].endswith(".parquet")
        ]

    # Prepare all validated tables before publishing
    for name in sorted(tables):
        source = parquet_files(
            f"glue-temp/medicare/{uid}/{name}/"
        )
        target = parquet_files(
            f"gold/healthcare/{name}/"
        )

        require(len(source) == 1, f"Invalid source: {name}")
        require(len(target) == 1, f"Invalid target: {name}")
        require(0 < source[0]["Size"] <= 8 * 1024 * 1024,
                f"Unexpected file size: {name}")

        obj = s3.get_object(
            Bucket=BUCKET, Key=source[0]["Key"]
        )
        with obj["Body"] as stream:
            body = stream.read()

        require(body[:4] == body[-4:] == b"PAR1",
                f"Invalid Parquet: {name}")

        plan.append((target[0]["Key"], target[0]["ETag"], body))

    # Replace existing files without deleting them first
    for key, etag, body in plan:
        s3.put_object(
            Bucket=BUCKET,
            Key=key,
            Body=body,
            IfMatch=etag
        )
        print("PUBLISHED", key, flush=True)

    print("ALL GOLD TABLES PUBLISHED", flush=True)


def run(spark, root, uid, expected_rows):
    require(expected_rows > 0, "Empty snapshot")
    spark.conf.set("spark.sql.shuffle.partitions", "8")
    version = f"run_id={uid}"
    report = spark.read.parquet(f"{root}/quality/").collect()
    require(len(report) == 11 and len({r.rule_name for r in report}) == 11 and
            all(r.status == "PASS" and r.failed_records == 0
                and r.silver_count == expected_rows for r in report), "Quality gate failed")
    df = spark.read.parquet(f"{root}/silver/healthcare/").cache()
    require(df.count() == expected_rows, "Unexpected Silver count")

    def export(frame, area, name):
        path = f"{root}/glue-temp/medicare/{uid}/{name}/" if area == "gold/healthcare" else f"{root}/{area}/{name}/"
        frame.coalesce(1).write.mode("errorifexists" if area == "gold/healthcare" else "overwrite").parquet(path, compression="snappy")
        saved = spark.read.parquet(path)
        require(saved.dtypes == frame.dtypes, f"Schema mismatch for {name}")
        return saved

    def create_dimension(df, columns, key, table_name):
        dimension = (df.select(*columns).distinct()
                     .withColumn(key, F.row_number().over(Window.orderBy(*columns)))
                     .select(key, *columns))
        return export(dimension, "gold/dimensions", table_name)

    #Create Patient Dimension
    dim_patient = create_dimension(
        df,
        ["name", "age", "gender", "blood_type"],
        "patient_key",
        "dim_patient"
    )

    #Create Doctor Dimension
    dim_doctor = create_dimension(
        df,
        ["doctor"],
        "doctor_key",
        "dim_doctor"
    )

    #Create Hospital Dimension
    dim_hospital = create_dimension(
        df,
        ["hospital"],
        "hospital_key",
        "dim_hospital"
    )

    #Create Insurance Dimension
    dim_insurance = create_dimension(
        df,
        ["insurance_provider"],
        "insurance_key",
        "dim_insurance"
    )

    #Create Medical Condition Dimension
    dim_medical_condition = create_dimension(
        df,
        ["medical_condition"],
        "condition_key",
        "dim_medical_condition"
    )

    #Create Date Dimension
    dates = df.select(
        F.col("date_of_admission").alias("full_date")
    ).union(
        df.select(
            F.col("discharge_date").alias("full_date")
        )
    ).distinct()

    dim_date = (
        dates
        .withColumn(
            "date_key",
            F.date_format("full_date", "yyyyMMdd").cast("int")
        )
        .withColumn("year", F.year("full_date"))
        .withColumn("month", F.month("full_date"))
        .withColumn("day", F.dayofmonth("full_date"))
        .withColumn("quarter", F.quarter("full_date"))
        .withColumn("month_name", F.date_format("full_date", "MMMM"))
        .withColumn("day_name", F.date_format("full_date", "EEEE"))
    )

    dim_date = export(dim_date, "gold/dimensions", "dim_date")

    #Create Fact Table
    #Ab saari dimension tables ko join karke unki surrogate keys Fact Table mein store karenge.
    fact_admissions = (
        df

        .join(
            dim_patient,
            ["name", "age", "gender", "blood_type"],
            "left"
        )

        .join(dim_doctor, ["doctor"], "left")

        .join(dim_hospital, ["hospital"], "left")

        .join(dim_insurance, ["insurance_provider"], "left")

        .join(
            dim_medical_condition,
            ["medical_condition"],
            "left"
        )

        .withColumn(
            "admission_date_key",
            F.date_format(
                "date_of_admission", "yyyyMMdd"
            ).cast("int")
        )

        .withColumn(
            "discharge_date_key",
            F.date_format(
                "discharge_date", "yyyyMMdd"
            ).cast("int")
        )

        .withColumn(
            "admission_key",
            F.monotonically_increasing_id()
        )

        .select(
            "admission_key",
            "patient_key",
            "doctor_key",
            "hospital_key",
            "insurance_key",
            "condition_key",
            "admission_date_key",
            "discharge_date_key",
            "billing_amount",
            "length_of_stay",
            "room_number",
            "admission_type",
            "medication",
            "test_results"
        )
    )

    fact = export(fact_admissions, "gold/facts", "fact_admissions").cache()
    keys = ["patient_key", "doctor_key", "hospital_key", "insurance_key",
            "condition_key", "admission_date_key", "discharge_date_key"]
    require(fact.count() == expected_rows, "Fact count mismatch")
    require(fact.dropna(subset=keys).count() == expected_rows, "Missing fact keys")
    df.unpersist()
    patient, doctor, hospital = dim_patient, dim_doctor, dim_hospital
    insurance, condition, date = dim_insurance, dim_medical_condition, dim_date

    # Join Fact and Dimension Tables

    df = (
        fact
        .join(patient, "patient_key", "left")
        .join(doctor, "doctor_key", "left")
        .join(hospital, "hospital_key", "left")
        .join(insurance, "insurance_key", "left")
        .join(condition, "condition_key", "left")
        .join(
            date,
            fact.admission_date_key == date.date_key,
            "left"
        )
    ).cache()

    require(df.count() == expected_rows, "Join count mismatch")
    require(df.where(F.col("full_date").isNull()).limit(1).count() == 0, "Date join failed")
    totals = {}
    billing = fact.agg(F.sum("billing_amount")).first()[0]

    def save_gold(frame, table_name):
        metric = {"medical_condition_analytics": "total_cases",
                  "test_analytics": "total_records"}.get(table_name, "total_admissions")
        frame = frame.cache()
        rows = frame.count()
        saved = export(frame, "gold/healthcare", table_name)
        checks = [F.count("*"), F.sum(metric)]
        if "total_billing" in saved.columns:
            checks.append(F.sum("total_billing"))
        stats = saved.agg(*checks).first()
        require(stats[0] == rows and stats[1] == expected_rows, f"{table_name}: count mismatch")
        if len(stats) == 3:
            require(stats[2] == billing, f"{table_name}: billing mismatch")
        if table_name == "overall_kpis":
            kpi = saved.first()
            print("KPIS", kpi.asDict(), flush=True)
        totals[table_name] = rows
        print("PASS", table_name, rows, flush=True)
        frame.unpersist()

    # Hospital Wise Analytics

    hospital_analytics = (
        df.groupBy("hospital")
        .agg(
            F.count("*").alias("total_admissions"),

            F.round(F.sum("billing_amount"), 2)
            .alias("total_billing"),

            F.round(F.avg("billing_amount"), 2)
            .alias("average_billing"),

            F.round(F.avg("length_of_stay"), 2)
            .alias("average_stay")
        )
    )

    save_gold(hospital_analytics, "hospital_analytics")

    # Doctor Wise Workload Analytics

    doctor_analytics = (
        df.groupBy("doctor")
        .agg(
            F.count("*").alias("total_admissions"),

            F.round(F.sum("billing_amount"), 2)
            .alias("total_billing"),

            F.round(F.avg("length_of_stay"), 2)
            .alias("average_stay")
        )
    )

    save_gold(doctor_analytics, "doctor_analytics")

    # Medical Condition Wise Analytics

    medical_condition_analytics = (
        df.groupBy("medical_condition")
        .agg(
            F.count("*").alias("total_cases"),

            F.round(F.avg("age"), 2)
            .alias("average_age"),

            F.round(F.avg("billing_amount"), 2)
            .alias("average_billing"),

            F.round(F.avg("length_of_stay"), 2)
            .alias("average_stay")
        )
    )

    save_gold(
        medical_condition_analytics,
        "medical_condition_analytics"
    )

    # Insurance Provider Wise Analytics

    insurance_analytics = (
        df.groupBy("insurance_provider")
        .agg(
            F.count("*").alias("total_admissions"),

            F.round(F.sum("billing_amount"), 2)
            .alias("total_billing"),

            F.round(F.avg("billing_amount"), 2)
            .alias("average_billing")
        )
    )

    save_gold(insurance_analytics, "insurance_analytics")

    # Monthly Billing and Admission Trends

    monthly_analytics = (
        df.groupBy("year", "month", "month_name")
        .agg(
            F.count("*").alias("total_admissions"),

            F.round(F.sum("billing_amount"), 2)
            .alias("total_billing"),

            F.round(F.avg("billing_amount"), 2)
            .alias("average_billing"),

            F.round(F.avg("length_of_stay"), 2)
            .alias("average_stay")
        )
    )

    save_gold(monthly_analytics, "monthly_analytics")

    # Patient Age Group and Gender Analytics

    patient_analytics = (
        df.withColumn(
            "age_group",
            F.when(F.col("age") < 18, "0-17")
            .when(F.col("age") <= 30, "18-30")
            .when(F.col("age") <= 45, "31-45")
            .when(F.col("age") <= 60, "46-60")
            .otherwise("61+")
        )
        .groupBy("age_group", "gender")
        .agg(
            F.count("*").alias("total_admissions"),

            F.round(F.avg("billing_amount"), 2)
            .alias("average_billing"),

            F.round(F.avg("length_of_stay"), 2)
            .alias("average_stay")
        )
    )

    save_gold(patient_analytics, "patient_analytics")

    # Admission Type Analytics

    admission_analytics = (
        df.groupBy("admission_type")
        .agg(
            F.count("*").alias("total_admissions"),

            F.round(F.sum("billing_amount"), 2)
            .alias("total_billing"),

            F.round(F.avg("length_of_stay"), 2)
            .alias("average_stay")
        )
    )

    save_gold(admission_analytics, "admission_analytics")

    # Laboratory Test Results Analytics

    test_analytics = (
        df.groupBy("medical_condition", "test_results")
        .agg(
            F.count("*").alias("total_records")
        )
    )

    save_gold(test_analytics, "test_analytics")

    # Overall Business KPIs for Dashboard

    overall_kpis = df.agg(

        F.count("*").alias("total_admissions"),

        F.countDistinct("hospital_key")
        .alias("total_hospitals"),

        F.countDistinct("doctor_key")
        .alias("total_doctor_entries"),

        F.countDistinct("condition_key")
        .alias("total_medical_conditions"),

        F.round(F.sum("billing_amount"), 2)
        .alias("total_billing"),

        F.round(F.avg("billing_amount"), 2)
        .alias("average_billing"),

        F.round(F.avg("length_of_stay"), 2)
        .alias("average_stay"),

        F.round(F.avg("age"), 2)
        .alias("average_age"),

        F.sum(
            F.when(F.col("admission_type") == "Emergency", 1)
            .otherwise(0)
        ).alias("emergency_admissions")
    )

    save_gold(overall_kpis, "overall_kpis")

    require(set(totals) == TABLES, "Missing Gold exports")
    publish_gold(spark, root, uid, totals)
    df.unpersist()
    fact.unpersist()
    print("GOLD VALIDATED", version, totals, flush=True)
    return totals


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
    require(re.fullmatch("[0-9a-f]{32}", uid), "Invalid RUN_ID")
    s3 = boto3.client("s3")
    report = context.spark_session.read.parquet(f"{ROOT}/quality/").first()
    counts = {k: report[k + "_count"] for k in ["raw", "silver", "duplicates", "rejected"]}
    require(counts["raw"] == counts["silver"] + counts["duplicates"] + counts["rejected"], "Counts mismatch")
    totals = run(context.spark_session, ROOT, uid, counts["silver"])
    print("GOLD COMPLETED", totals, flush=True)
    job.commit()





