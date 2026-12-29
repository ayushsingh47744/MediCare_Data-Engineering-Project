# MediCare | Healthcare analytics with AWS Glue and Amazon Athena

[**Open the live dashboard**](https://medicare-dzfw.onrender.com/) · [Architecture](#architecture) · [Pipeline runs](#pipeline-runs) · [AI Assistant](#ai-assistant) · [Run locally](#run-locally) · [Dataset](https://www.kaggle.com/datasets/prasad22/healthcare-dataset)

MediCare turns **55,500 synthetic hospital records** into **54,860 validated admissions**. Two AWS Glue jobs use PySpark to clean the data and build nine reporting tables in Amazon S3. The Streamlit dashboard and Gemini AI Assistant both use Amazon Athena to query those tables.

[![MediCare Analytics showing 54,860 admissions, 39,815 hospitals, an average stay of 15.50 days and monthly trends](docs/images/dashboard.webp)](https://medicare-dzfw.onrender.com/)

## What the dashboard answers

How much of the hospital workload came from emergency admissions? The sample contains **18,070 emergency admissions**, about one in three admissions. Elective admissions had the highest total billing, while emergency admissions had the longest average stay.

| Admission type | Admissions | Total billed | Average stay |
| --- | ---: | ---: | ---: |
| Elective | 18,437 | 473,155,040.34 | 15.51 days |
| Urgent | 18,353 | 469,257,573.03 | 15.41 days |
| Emergency | 18,070 | 461,708,986.60 | 15.58 days |
| **Overall** | **54,860** | **1,404,121,599.97** | **15.50 days** |

Open **Monthly Trends** to compare billing and admissions over time. The other views break down results by hospital, doctor, patient group, medical condition, insurer and lab result. Billing represents amounts recorded in the synthetic dataset. It does not establish payments received or real hospital performance.

## Architecture

```mermaid
flowchart TD
    CSV["Kaggle healthcare CSV"] --> P["Profile with Python and pandas"]
    P -->|Boto3 upload| B["Bronze · Original CSV in S3"]
    subgraph ETL["AWS Step Functions · MediCare-ETL-Pipeline"]
        J1["Glue job 1 · Bronze to Silver"] --> S["Silver · Validated admissions in S3"]
        S --> J2["Glue job 2 · Silver to Gold"]
    end
    B --> J1
    J1 -->|Invalid rows| R["Rejected records in S3"]
    J2 --> G["Gold · Nine Parquet tables in S3"]
    G --> C["AWS Glue Crawler"]
    C --> D["AWS Glue Data Catalog"]
    D -->|Table definitions| A["Amazon Athena"]
    G -->|Parquet data| A
    A -->|PyAthena| UI["Streamlit dashboard on Render"]
    A -->|Query results| AI["AI Assistant · Gemini and SQLGlot"]
```

**How the reports refresh.** Step Functions runs both Glue jobs in order. The second job writes the Gold files directly to S3, so there is no manual export or upload. When the schema and file locations stay the same, Athena can read the updated files using the existing table definitions.

## From raw rows to reporting tables

| Stage | What happens | Why it matters |
| --- | --- | --- |
| Profiling and ingestion | Python and pandas inspect the 15 source columns. A Boto3 script checks the file checksum and uploads the CSV to S3. | An unchanged file can be skipped on a repeat upload. |
| Bronze | The original CSV stays in `bronze/healthcare/`. The first Glue job reads it into a PySpark DataFrame. | The same batch can be processed again if a cleaning rule changes. |
| Silver | PySpark removes duplicates, standardizes dates and text, converts numeric fields and calculates length of stay. | Clean records go to `silver/healthcare/`. Rejected records remain available for review. |
| Quality checks | The first job reconciles the clean, duplicate and rejected counts against the input. | Every input row must be accounted for before the Gold job starts. |
| Dimensional modeling | The second Glue job builds one fact table and six dimensions. | Each admission can be analyzed by hospital, condition or date. |
| Gold | The same job calculates reporting metrics and writes nine compressed Parquet tables under `gold/healthcare/`. | Athena can read just the columns a query needs. |
| Catalog and reporting | The Glue crawler registers the table definitions and S3 locations in the Glue Data Catalog. | The dashboard and chatbot query the same tables through Athena. |

### Data quality results

| Check | Observed result |
| --- | ---: |
| Bronze input | 55,500 |
| Duplicates removed | 534 |
| Rejected after deduplication | 106 |
| Clean Silver records | 54,860 |
| Rows in `fact_admissions` | 54,860 |

**55,500 − 534 − 106 = 54,860.** The pipeline retained 98.85% of the input. Counting every CSV row as an admission would have overstated the validated total by 640.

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

### AWS Glue ETL jobs

| Job | Input | Output |
| --- | --- | --- |
| [MediCare_Bronze_To_Silver](aws/glue/MediCare_Bronze_To_Silver.py) | Original CSV in S3 | Clean admissions, rejected records and quality counts |
| [MediCare_Silver_To_Gold](aws/glue/MediCare_Silver_To_Gold.py) | Validated Silver records | Star schema and nine Gold tables in Parquet format |

### AWS Step Functions

The **MediCare-ETL-Pipeline** state machine generates one run ID and passes it to both Glue jobs as `--RUN_ID`. It waits for Bronze to Silver to succeed before starting Silver to Gold. The green path below shows a successful run.

[![AWS Step Functions execution showing Generate Run ID, Bronze To Silver, Silver To Gold and Pipeline Completed in green, with both failure paths leading to Notify Failure](docs/images/step-functions.webp)](docs/images/step-functions.webp)

If either job fails, Step Functions sends the run ID to Amazon SNS for an email alert and marks the execution as failed. A failure in the first job skips the second job.

- **Start a run.** Use the Step Functions console or the admin-protected **Run ETL Pipeline** button in **Pipeline Monitoring**. A one-time EventBridge Scheduler execution was used for testing.
- **Monitor a run.** Inspect the execution history, duration, status and S3 Gold file timestamps. Opening the dashboard does not start the Glue jobs.
- **Check the published data.** The monitoring page compares the admission count in Athena with the original baseline of 54,860. The duplicate and rejection counts describe the original sample.

### Reproduce the totals in Athena

This query compares the overview with the sum of the three admission categories.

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

## AI Assistant

The Streamlit chatbot uses Gemini to identify the question type. It can explain a general concept such as AWS Glue directly. For a data question, it uses the Gold table names, columns and data types from the Glue Data Catalog to generate SQL. SQLGlot checks the query before Athena runs it.

| Try asking | Result from the sample |
| --- | --- |
| What is the total number of admissions? | **54,860** admissions |
| Which five months have the highest total billing? | October 2019 ranks first at **25,736,375.20**. |
| Show only the top two. | The assistant keeps the previous ranking and returns October 2019 and August 2020. |

The chatbot accepts read-only `SELECT` queries and limits results to 100 rows. The project's Athena `primary` workgroup also has a **100 MiB scan limit per query**. The row limit controls the size of the answer, while the scan limit controls how much data Athena reads.

## Run locally

[Open the hosted dashboard](https://medicare-dzfw.onrender.com/) to explore the sample. A local instance needs AWS access to the populated Glue catalog, S3 Gold files and an Athena results location. Pipeline monitoring uses the Step Functions state machine. The AI Assistant needs a Gemini API key.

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

Use a local AWS profile or deployment secrets for AWS credentials. Start from `.env.example` and configure these values for your environment.

| Variable | Value |
| --- | --- |
| `AWS_REGION` | AWS region for the deployment, such as `ap-southeast-2` |
| `ATHENA_DATABASE` | `medicare_gold_db` |
| `ATHENA_OUTPUT_LOCATION` | Writable S3 location for Athena query results, such as `s3://your-bucket/athena-results/` |
| `ATHENA_WORKGROUP` | `primary` for the current deployment |
| `GOLD_BUCKET` | S3 bucket name without the `s3://` prefix |
| `GOLD_PREFIX` | `gold/healthcare/` |
| `STEP_FUNCTION_ARN` | ARN of the `MediCare-ETL-Pipeline` state machine |
| `ADMIN_PASSWORD` | Optional password for starting ETL runs from the dashboard. Leave unset to disable the control. |
| `GEMINI_API_KEY` | Gemini API key for the AI Assistant |

Keep `.env` and secrets out of Git. On Render, set the environment variables in the web service settings. Grant permission to start Step Functions executions only to deployments that need that control.

### 3. Launch Streamlit

From the repository root, run the dashboard entry point.

```powershell
python -m streamlit run dashboard/app.py
```

## Next improvements

- Save quality counts by run ID so the monitoring page can show changes in rejection rates over time.
- Compare the published Gold totals with the Silver count from the same run when a new dataset arrives.
- Test the chatbot against a set of known Athena results, including follow-up questions about billing and admissions.

---

Built by [Ayush Singh](https://github.com/ayushsingh47744) · [Source dataset](https://www.kaggle.com/datasets/prasad22/healthcare-dataset) · [Live demo](https://medicare-dzfw.onrender.com/)
