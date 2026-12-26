# Import Required Libraries

import os
import hmac
import boto3
import pandas as pd
import streamlit as st

from pathlib import Path
from dotenv import load_dotenv


# Load Environment Variables

BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

AWS_REGION = os.getenv(
    "AWS_REGION",
    "ap-southeast-2"
)

STATE_MACHINE_ARN = os.getenv(
    "STEP_FUNCTION_ARN"
)

GOLD_BUCKET = os.getenv("GOLD_BUCKET")

GOLD_PREFIX = os.getenv(
    "GOLD_PREFIX",
    "gold/healthcare/"
)


# Initialize AWS Clients

sfn = boto3.client(
    "stepfunctions",
    region_name=AWS_REGION
)

s3 = boto3.client(
    "s3",
    region_name=AWS_REGION
)


# Fetch Recent Pipeline Executions

@st.cache_data(ttl=30)
def get_executions():

    response = sfn.list_executions(
        stateMachineArn=STATE_MACHINE_ARN,
        maxResults=20
    )

    records = []

    for execution in response["executions"]:

        start = execution["startDate"]

        end = execution.get("stopDate")

        duration = (
            round((end - start).total_seconds(), 2)
            if end else None
        )

        records.append({
            "Execution": execution["name"],
            "Status": execution["status"],
            "Started At": start,
            "Completed At": end,
            "Duration (Seconds)": duration,
            "ARN": execution["executionArn"]
        })

    return pd.DataFrame(records)


# Fetch Execution Details

@st.cache_data(ttl=30)
def get_execution_details(execution_arn):

    return sfn.describe_execution(
        executionArn=execution_arn
    )


# Fetch Pipeline Execution History

@st.cache_data(ttl=30)
def get_execution_history(execution_arn):

    paginator = sfn.get_paginator(
        "get_execution_history"
    )

    records = []

    for page in paginator.paginate(
        executionArn=execution_arn,
        includeExecutionData=False
    ):

        for event in page["events"]:

            details = event.get(
                "stateEnteredEventDetails",
                event.get(
                    "stateExitedEventDetails",
                    {}
                )
            )

            records.append({
                "Event": event["type"],
                "State": details.get("name", "-"),
                "Timestamp": event["timestamp"]
            })

    return pd.DataFrame(records)


# Monitor S3 Gold Layer Files

@st.cache_data(ttl=60)
def get_gold_files():

    paginator = s3.get_paginator(
        "list_objects_v2"
    )

    records = []

    for page in paginator.paginate(
        Bucket=GOLD_BUCKET,
        Prefix=GOLD_PREFIX
    ):

        for obj in page.get("Contents", []):

            if obj["Key"].endswith(".parquet"):

                records.append({
                    "File": obj["Key"].split("/")[-1],
                    "S3 Key": obj["Key"],
                    "Size (KB)": round(
                        obj["Size"] / 1024, 2
                    ),
                    "Last Modified": obj["LastModified"]
                })

    return pd.DataFrame(records)


# Trigger AWS ETL Pipeline with Admin Authentication

def start_pipeline(password=""):

    admin_password = os.getenv(
        "ADMIN_PASSWORD", ""
    )


    # Backend Admin Password Verification

    if not admin_password or not hmac.compare_digest(
        password.encode("utf-8"),
        admin_password.encode("utf-8")
    ):

        raise PermissionError(
            "Unauthorized pipeline execution."
        )


    # Check for Existing Running Execution

    running = sfn.list_executions(
        stateMachineArn=STATE_MACHINE_ARN,
        statusFilter="RUNNING",
        maxResults=1
    )

    if running.get("executions"):
        raise RuntimeError(
            "An ETL pipeline is already running."
        )

    # Start AWS Step Functions Execution

    response = sfn.start_execution(
        stateMachineArn=STATE_MACHINE_ARN,
        input="{}"
    )


    # Clear Execution Cache

    get_executions.clear()

    return response["executionArn"]

