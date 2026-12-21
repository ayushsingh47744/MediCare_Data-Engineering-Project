# Phase 2 - Data Ingestion

## Objective

To ingest raw healthcare data from local storage
into the Amazon S3 Bronze Layer.

## Data Source

- Source - Kaggle
- Format - CSV
- Ingestion Type - Batch
- Load Type - Initial Full Load

## Technologies

- Python
- AWS S3
- AWS IAM
- Boto3
- Python Dotenv

## Ingestion Workflow

1. Load environment variables.
2. Validate configuration.
3. Validate the source file.
4. Calculate the file checksum.
5. Create the S3 client.
6. Generate the batch-based object key.
7. Upload the file.
8. Verify file size and checksum.
9. Record execution logs.

## Features

- Batch-based ingestion
- Configuration management
- Conditional file upload
- Idempotency
- Data integrity validation
- Exception handling
- Logging

## Storage Structure

bronze/healthcare/batch_id=initial_load/

## Execution

python scripts/upload_to_s3.py