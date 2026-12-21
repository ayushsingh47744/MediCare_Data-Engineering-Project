import pandas as pd
from pathlib import Path

# Project root directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Dataset path
file_path = BASE_DIR / "data" / "raw" / "healthcare_dataset.csv"

# Read dataset
df = pd.read_csv(file_path)

# First 5 records
print("\nFIRST 5 RECORDS")
print(df.head())

# Last 5 records
print("\nLAST 5 RECORDS")
print(df.tail())

# Total rows and columns
print("\nDATASET SHAPE")
print(df.shape)

# Column names
print("\nCOLUMN NAMES")
print(df.columns.tolist())

# Data types
print("\nDATA TYPES")
print(df.dtypes)

# Dataset information
print("\nDATASET INFORMATION")
df.info()

# Statistical summary
print("\nSTATISTICAL SUMMARY")
print(df.describe())

# Missing values
print("\nMISSING VALUES")
print(df.isnull().sum())

# Duplicate records
print("\nDUPLICATE RECORDS")
print(df.duplicated().sum())

# Unique values
print("\nUNIQUE VALUES")
print(df.nunique())

# Total distinct hospital names
print("\nTOTAL HOSPITAL NAMES")
print(df["Hospital"].nunique())

# Total distinct doctor names
print("\nTOTAL DOCTOR NAMES")
print(df["Doctor"].nunique())

# Medical conditions
print("\nMEDICAL CONDITIONS")
print(df["Medical Condition"].value_counts())

# Gender distribution
print("\nGENDER DISTRIBUTION")
print(df["Gender"].value_counts())

# Admission types
print("\nADMISSION TYPES")
print(df["Admission Type"].value_counts())

# Insurance providers
print("\nINSURANCE PROVIDERS")
print(df["Insurance Provider"].value_counts())

# Blood groups
print("\nBLOOD GROUPS")
print(df["Blood Type"].value_counts())

# Test results
print("\nTEST RESULTS")
print(df["Test Results"].value_counts())

# Total billing amount
print("\nTOTAL BILLING AMOUNT")
print(df["Billing Amount"].sum())

# Average billing amount
print("\nAVERAGE BILLING AMOUNT")
print(df["Billing Amount"].mean())

# Minimum age
print("\nMINIMUM AGE")
print(df["Age"].min())

# Maximum age
print("\nMAXIMUM AGE")
print(df["Age"].max())