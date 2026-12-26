# Import Required Libraries

import os
import pandas as pd
import streamlit as st

from pathlib import Path
from dotenv import load_dotenv
from pyathena import connect


# Load Environment Variables

BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")


# AWS Athena Configuration

AWS_REGION = os.getenv("AWS_REGION")

DATABASE = os.getenv("ATHENA_DATABASE")

OUTPUT_LOCATION = os.getenv("ATHENA_OUTPUT_LOCATION")

WORKGROUP = os.getenv("ATHENA_WORKGROUP", "primary")


# Create Athena Connection

def get_connection():

    return connect(
        s3_staging_dir=OUTPUT_LOCATION,
        region_name=AWS_REGION,
        schema_name=DATABASE,
        work_group=WORKGROUP
    )


# Execute Athena Query and Cache Results

@st.cache_data(ttl=600)
def run_query(query):

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute(query)

        columns = [
            column[0] for column in cursor.description
        ]

        data = cursor.fetchall()

        df = pd.DataFrame(data, columns=columns)

        numeric_types = {
            "tinyint", "smallint", "integer", "int",
            "bigint", "float", "real", "double", "decimal"
        }

        for column in cursor.description:
            name = column[0]
            dtype = str(column[1]).lower().split("(")[0]

            if dtype in numeric_types:
                df[name] = pd.to_numeric(df[name], errors="raise")

        return df

    finally:

        connection.close()
