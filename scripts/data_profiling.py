import pandas as pd
from pathlib import Path

# Project directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Input file
file_path = BASE_DIR / "data" / "raw" / "healthcare_dataset.csv"

# Reports directory
report_path = BASE_DIR / "reports"
report_path.mkdir(exist_ok=True)

# Read dataset
df = pd.read_csv(file_path)

print("DATA QUALITY REPORT")

# Total records
total_records = len(df)

# Total columns
total_columns = len(df.columns)

# Missing values
missing_values = df.isnull().sum().sum()

# Duplicate records
duplicate_records = df.duplicated().sum()

# Negative billing amount
negative_billing = (df["Billing Amount"] < 0).sum()

# Zero billing amount
zero_billing = (df["Billing Amount"] == 0).sum()

# Invalid age
invalid_age = (
    (df["Age"] < 0) |
    (df["Age"] > 120)
).sum()

# Convert dates temporarily for validation
admission_date = pd.to_datetime(
    df["Date of Admission"],
    errors="coerce"
)

discharge_date = pd.to_datetime(
    df["Discharge Date"],
    errors="coerce"
)

# Invalid date formats
invalid_admission_dates = (
    admission_date.isna() &
    df["Date of Admission"].notna()
).sum()

invalid_discharge_dates = (
    discharge_date.isna() &
    df["Discharge Date"].notna()
).sum()

# Discharge before admission
invalid_date_order = (
    discharge_date < admission_date
).sum()

# Invalid room numbers
invalid_rooms = (
    df["Room Number"] <= 0
).sum()

# Print results
print("Total Records:", total_records)
print("Total Columns:", total_columns)
print("Missing Values:", missing_values)
print("Duplicate Records:", duplicate_records)
print("Negative Billing:", negative_billing)
print("Zero Billing:", zero_billing)
print("Invalid Age:", invalid_age)
print("Invalid Admission Dates:", invalid_admission_dates)
print("Invalid Discharge Dates:", invalid_discharge_dates)
print("Invalid Date Order:", invalid_date_order)
print("Invalid Rooms:", invalid_rooms)

# Create data quality report
quality_report = {
    "Metric": [
        "Total Records",
        "Total Columns",
        "Missing Values",
        "Duplicate Records",
        "Negative Billing",
        "Zero Billing",
        "Invalid Age",
        "Invalid Admission Dates",
        "Invalid Discharge Dates",
        "Invalid Date Order",
        "Invalid Rooms"
    ],

    "Count": [
        total_records,
        total_columns,
        missing_values,
        duplicate_records,
        negative_billing,
        zero_billing,
        invalid_age,
        invalid_admission_dates,
        invalid_discharge_dates,
        invalid_date_order,
        invalid_rooms
    ]
}

# Convert dictionary into DataFrame
quality_df = pd.DataFrame(quality_report)

# Save report
quality_df.to_csv(
    report_path / "data_quality_report.csv",
    index=False
)

print("\nData Quality Report Generated Successfully")

# Column-level profiling
profiling_report = pd.DataFrame({
    "Column_Name": df.columns,

    "Data_Type": df.dtypes.astype(str).values,

    "Total_Records": len(df),

    "Null_Count": df.isnull().sum().values,

    "Non_Null_Count": df.notnull().sum().values,

    "Unique_Count": df.nunique().values,

    "Null_Percentage": (
        df.isnull().mean() * 100
    ).round(2).values
})

# Save profiling report
profiling_report.to_csv(
    report_path / "column_profiling_report.csv",
    index=False
)

print("\nColumn Profiling Report Generated Successfully")