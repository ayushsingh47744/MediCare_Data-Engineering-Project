# Import required libraries
import os
import boto3
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure AWS Glue client
glue = boto3.client(
    "glue",
    region_name="ap-southeast-2"
)

# Configure database
DATABASE = "medicare_gold_db"

# Allowed analytical tables
ALLOWED_TABLES = {
    "admission_analytics",
    "doctor_analytics",
    "hospital_analytics",
    "insurance_analytics",
    "medical_condition_analytics",
    "monthly_analytics",
    "overall_kpis",
    "patient_analytics",
    "test_analytics"
}

# Extract table schemas from Glue Data Catalog
def get_schema_context():
    schemas = []
    paginator = glue.get_paginator("get_tables")

    for page in paginator.paginate(DatabaseName=DATABASE):
        for table in page["TableList"]:
            table_name = table["Name"]

            if table_name not in ALLOWED_TABLES:
                continue

            columns = table["StorageDescriptor"]["Columns"]

            column_details = [
                f"{col['Name']} ({col['Type']})"
                for col in columns
            ]

            schemas.append(
                f"Table: {DATABASE}.{table_name}\n"
                + "\n".join(column_details)
            )

    return "\n\n".join(schemas)
