# MediCare | Healthcare analytics with Databricks and AWS

[**Open the live dashboard**](https://medicare-dzfw.onrender.com/) · [Architecture](#architecture) · [Pipeline runs](#pipeline-runs) · [Run locally](#run-locally) · [Dataset](https://www.kaggle.com/datasets/prasad22/healthcare-dataset)

MediCare turns 55,500 synthetic hospital records into **54,860 validated admissions**. It tracks which rows were removed, checks that the data model preserves the admission count, and publishes nine reporting tables for a Streamlit dashboard.

[![MediCare dashboard showing admission counts, billing, average stay and monthly trends](docs/images/dashboard.webp)](https://medicare-dzfw.onrender.com/)

## What the dashboard answers

How much of the hospital workload came from emergency admissions? The sample contains **18,070 emergency admissions** across all hospitals, roughly one in three admissions. Elective admissions had the highest total billing, while emergency admissions had the longest average stay.

| Admission type | Admissions | Total billed | Average stay |
| --- | ---: | ---: | ---: |
| Elective | 18,437 | 473,155,040.34 | 15.51 days |
| Urgent | 18,353 | 469,257,573.03 | 15.41 days |
| Emergency | 18,070 | 461,708,986.60 | 15.58 days |
| **Overall** | **54,860** | **1,404,121,599.97** | **15.50 days** |

The dashboard also shows monthly trends and lets readers explore hospitals, doctors, patient groups, medical conditions, insurers and lab results. Billing represents amounts recorded in the synthetic dataset. It does not establish payments received or real hospital performance.

## Architecture

```mermaid
flowchart TD
    CSV["Kaggle healthcare CSV"] --> P["Profile with Python and pandas"]
    P -->|Boto3 upload| Raw["S3 raw archive"]
    P -->|Manual CSV upload| V["Databricks volume"]
    subgraph Job["Databricks ETL job"]
        V --> B["Bronze · preserve raw rows"]
        B --> S["Silver · clean and deduplicate"]
        S --> R["Rejected rows"]
        S --> Q["Validate clean records"]
        Q --> M["Model admissions and dimensions"]
        M --> G["Build nine Gold summaries"]
        G --> E["Export Snappy Parquet"]
    end
    E -->|Manual download and AWS CLI sync| S3["S3 Gold"]
    S3 --> C["AWS Glue crawler"]
    C --> D["Glue Data Catalog"]
    D -->|Table definitions| A["Amazon Athena"]
    S3 -->|Parquet data| A
    A --> UI["Streamlit on Render"]
    SF["Step Functions validation"] -->|Run SQL and check result| A
    SF -->|Execution history| UI
    S3 -->|File timestamps and sizes| UI
```

**Refresh boundary.** The Databricks job ends at the Parquet export. Publishing the files to S3 is a separate manual step. The AWS validation workflow checks the data already in S3. A successful validation alone cannot confirm that the latest Databricks export was uploaded.

## From raw rows to reporting tables

| Stage | What happens | Why it matters |
| --- | --- | --- |
| Profiling and ingestion | Python and pandas inspect the 15 source columns. Boto3 archives the CSV in S3. | The original batch remains available for comparison. |
| Bronze | PySpark loads the CSV into a Delta table in Databricks. | Cleaning can be repeated from the same input. |
| Silver | The job trims text, converts numeric fields, checks dates and separates rejected records. | Invalid records remain available for investigation. |
| Quality checks | The job reconciles counts before and after cleaning. | Every source row must be accounted for. |
| Dimensional modeling | The job builds one fact table and six dimensions. | A single admission can be analyzed by hospital, condition or date. |
| Gold | PySpark calculates reporting metrics and exports compressed Parquet files. | Athena can read the columns needed for each dashboard query. |
| Catalog and serving | The Glue crawler registers schemas and S3 locations. Athena runs SQL over those files. | Streamlit and Plotly present the same published results to dashboard users. |

### Data quality results

| Check | Observed result |
| --- | ---: |
| Bronze input | 55,500 |
| Duplicates removed | 534 |
| Rejected after deduplication | 106 |
| Clean Silver records | 54,860 |
| Rows in `fact_admissions` | 54,860 |
| Null values across seven checked foreign keys | 0 |

**55,500 − 534 − 106 = 54,860.** The pipeline retained 98.85% of the input. Counting the original CSV rows as admissions would have overstated the validated total by 640.

### Star schema

Each row of `fact_admissions` represents **one admission**. A patient can have multiple admissions. The fact table stores measures such as billing amount and length of stay.

| Dimension | How it connects to an admission |
| --- | --- |
| `dim_patient` | Identifies the patient associated with the stay. |
| `dim_doctor` | Connects the admission to the recorded doctor. |
| `dim_hospital` | Groups admissions by facility. |
| `dim_insurance` | Groups billed amounts by provider. |
| `dim_medical_condition` | Groups stays by recorded condition. |
| `dim_date` | Supports both admission and discharge dates through separate keys. |

### Gold tables in Athena

The Glue database `medicare_gold_db` exposes nine tables under the S3 prefix `gold/healthcare/`.

| Reporting question | Tables |
| --- | --- |
| How do totals change over time? | `overall_kpis`, `monthly_analytics` |
| Where were admissions recorded and who treated them? | `hospital_analytics`, `doctor_analytics` |
| How do patient groups and conditions compare? | `patient_analytics`, `medical_condition_analytics` |
| How does billing vary by insurer or admission type? | `insurance_analytics`, `admission_analytics` |
| How are lab results distributed by condition? | `test_analytics` |

## Pipeline runs

### Databricks ETL

The rightmost run shows all six tasks completing successfully. The job processes the raw batch, validates the clean records, builds the model and exports the reporting tables.

![Databricks run history showing six successful tasks in the latest displayed run](docs/images/databricks.webp)

### AWS Step Functions

The validation workflow runs an Athena query and retrieves its results. A Choice state evaluates the returned value. The highlighted path reached **Pipeline Success**. Query errors and an unmet validation condition lead to **Pipeline Failed**.

![AWS Step Functions execution following the successful Athena validation branch](docs/images/step-functions.webp)

The monitoring page shows recent Step Functions runs, execution durations and S3 file age. It compares the current Athena admission total with the stored baseline of 54,860. The duplicate and rejection counts are fixed values from the original Databricks run.

### Reproduce the totals in Athena

Run this query against the published Gold data. It compares the dashboard overview with the sum of the three admission categories.

```sql
WITH by_type AS (
    SELECT SUM(total_admissions) AS admissions,
           ROUND(SUM(total_billing), 2) AS billed
    FROM medicare_gold_db.admission_analytics
)
SELECT k.total_admissions AS overview_admissions,
       t.admissions AS grouped_admissions,
       ROUND(k.total_billing, 2) AS overview_billing,
       t.billed AS grouped_billing
FROM medicare_gold_db.overall_kpis AS k
CROSS JOIN by_type AS t;
```

For the published sample, both counts should be **54,860** and both billing totals should be **1,404,121,599.97**.

## Run locally

The [hosted dashboard](https://medicare-dzfw.onrender.com/) is the simplest way to explore the project. Running a separate instance requires access to a populated Glue catalog, the underlying S3 files and an Athena query results location. Pipeline monitoring also needs an AWS Step Functions state machine.

### 1. Clone the repository

Run these commands in PowerShell with Python and Git installed.

```powershell
git clone https://github.com/ayushsingh47744/MediCare_Data-Engineering-Project.git
Set-Location MediCare_Data-Engineering-Project
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (Test-Path dashboard/requirements.txt) {
    python -m pip install -r dashboard/requirements.txt
}
```

### 2. Configure the dashboard

Use your own AWS credentials through a local AWS profile or deployment secrets. Start from `.env.example` and check the Athena connection settings in `dashboard/utils/athena_connection.py`. Point the connection at your Glue database and a writable Athena results location.

| Monitoring variable | Value |
| --- | --- |
| `AWS_REGION` | AWS region for the deployment, such as `ap-southeast-2` |
| `GOLD_BUCKET` | S3 bucket name without the `s3://` prefix |
| `GOLD_PREFIX` | `gold/healthcare/` |
| `STEP_FUNCTION_ARN` | ARN of the validation state machine |
| `ADMIN_PASSWORD` | Optional secret for starting validation from the dashboard. Leave unset to disable the control. |

Keep credentials and local environment files out of Git. Grant execution access only when the deployment needs to start the validation workflow.

### 3. Launch Streamlit

From the repository root, run the dashboard entry point.

```powershell
python -m streamlit run dashboard/app.py
```

## Next improvements

- Automate the transfer from Databricks to S3 and verify the published batch before refreshing the dashboard.
- Store quality results for each batch so the monitoring page can show changes in rejection rates over time.
- Check for unmatched dimension keys and duplicate fact rows in addition to the existing count and null checks.

---

Built by [Ayush Singh](https://github.com/ayushsingh47744) · [Source dataset](https://www.kaggle.com/datasets/prasad22/healthcare-dataset) · [Live demo](https://medicare-dzfw.onrender.com/)
