import os
import sys
import logging
import hashlib
import base64

from pathlib import Path

import boto3

from dotenv import load_dotenv

from botocore.exceptions import (
    ClientError,
    NoCredentialsError,
    BotoCoreError
)


# ==========================================
# 1. PROJECT CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

AWS_REGION = os.getenv("AWS_REGION")

BUCKET_NAME = os.getenv("S3_BUCKET_NAME")

BRONZE_PREFIX = os.getenv("S3_BRONZE_PREFIX")

RAW_FILE_PATH = os.getenv("RAW_FILE_PATH")

BATCH_ID = os.getenv("BATCH_ID")


# ==========================================
# 2. LOGGING CONFIGURATION
# ==========================================

LOG_DIR = BASE_DIR / "logs"

LOG_DIR.mkdir(parents=True, exist_ok=True)

LOG_FILE = LOG_DIR / "ingestion.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(
            LOG_FILE,
            encoding="utf-8"
        ),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


# ==========================================
# 3. VALIDATE CONFIGURATION
# ==========================================

def validate_configuration():

    required_variables = {
        "AWS_REGION": AWS_REGION,
        "S3_BUCKET_NAME": BUCKET_NAME,
        "S3_BRONZE_PREFIX": BRONZE_PREFIX,
        "RAW_FILE_PATH": RAW_FILE_PATH,
        "BATCH_ID": BATCH_ID
    }

    for key, value in required_variables.items():

        if not value or not value.strip():

            raise ValueError(
                f"Missing environment variable: {key}"
            )

    logger.info("Configuration validated successfully")


# ==========================================
# 4. CREATE S3 CLIENT
# ==========================================

def create_s3_client():

    s3_client = boto3.client(
        "s3",
        region_name=AWS_REGION
    )

    logger.info("S3 client created successfully")

    return s3_client


# ==========================================
# 5. VALIDATE LOCAL FILE
# ==========================================

def validate_file(file_path):

    if not file_path.is_file():

        raise FileNotFoundError(
            f"File not found: {file_path}"
        )

    if file_path.stat().st_size == 0:

        raise ValueError("Dataset is empty")

    if file_path.suffix.lower() != ".csv":

        raise ValueError("Expected a CSV file")

    file_size = file_path.stat().st_size

    logger.info(
        "File validation successful: %s",
        file_path.name
    )

    logger.info(
        "Local file size: %.2f MB",
        file_size / (1024 * 1024)
    )

    return file_size


# ==========================================
# 6. CALCULATE FILE CHECKSUM
# ==========================================

def calculate_checksum(file_path):

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:

        for chunk in iter(
            lambda: file.read(1024 * 1024),
            b""
        ):
            sha256.update(chunk)

    checksum = base64.b64encode(
        sha256.digest()
    ).decode("utf-8")

    logger.info("File checksum calculated")

    return checksum


# ==========================================
# 7. GENERATE S3 OBJECT KEY
# ==========================================

def generate_s3_key(file_path):

    prefix = BRONZE_PREFIX.strip("/")

    s3_key = (
        f"{prefix}/"
        f"batch_id={BATCH_ID}/"
        f"{file_path.name}"
    )

    return s3_key


# ==========================================
# 8. UPLOAD FILE TO S3
# ==========================================

def upload_file(
    s3_client,
    file_path,
    s3_key,
    checksum
):

    logger.info("Starting file upload")

    try:

        with open(file_path, "rb") as file:

            s3_client.put_object(
                Bucket=BUCKET_NAME,
                Key=s3_key,
                Body=file,
                ContentType="text/csv",
                ChecksumSHA256=checksum,
                IfNoneMatch="*",
                Metadata={
                    "source": "kaggle",
                    "batch-id": BATCH_ID
                }
            )

        logger.info("File uploaded successfully")

        return True

    except ClientError as error:

        error_code = error.response[
            "Error"
        ]["Code"]

        if error_code == "PreconditionFailed":

            logger.warning(
                "Object already exists. "
                "Skipping duplicate upload."
            )

            return False

        raise


# ==========================================
# 9. VERIFY UPLOADED FILE
# ==========================================

def verify_upload(
    s3_client,
    s3_key,
    local_size,
    local_checksum
):

    response = s3_client.head_object(
        Bucket=BUCKET_NAME,
        Key=s3_key,
        ChecksumMode="ENABLED"
    )

    s3_size = response["ContentLength"]

    s3_checksum = response.get(
        "ChecksumSHA256"
    )

    if local_size != s3_size:

        raise ValueError(
            "File size mismatch"
        )

    if local_checksum != s3_checksum:

        raise ValueError(
            "Checksum mismatch. "
            "The existing S3 object may contain "
            "different data."
        )

    logger.info("File size verified successfully")

    logger.info("Checksum verified successfully")

    logger.info("Data integrity validation passed")


# ==========================================
# 10. MAIN INGESTION PIPELINE
# ==========================================

def main():

    try:

        logger.info("=" * 50)

        logger.info("MediCare ingestion started")

        validate_configuration()

        file_path = BASE_DIR / RAW_FILE_PATH

        file_size = validate_file(file_path)

        checksum = calculate_checksum(file_path)

        s3_client = create_s3_client()

        s3_key = generate_s3_key(file_path)

        logger.info(
            "Target: s3://%s/%s",
            BUCKET_NAME,
            s3_key
        )

        uploaded = upload_file(
            s3_client,
            file_path,
            s3_key,
            checksum
        )

        verify_upload(
            s3_client,
            s3_key,
            file_size,
            checksum
        )

        if uploaded:

            logger.info(
                "Ingestion completed successfully"
            )

        else:

            logger.info(
                "Existing file verified. "
                "No new upload required."
            )

        logger.info("=" * 50)

        return 0

    except NoCredentialsError:

        logger.error(
            "AWS credentials not found"
        )

    except FileNotFoundError as error:

        logger.error(
            "File error: %s",
            error
        )

    except ClientError as error:

        logger.error(
            "AWS error: %s",
            error
        )

    except BotoCoreError as error:

        logger.error(
            "AWS SDK error: %s",
            error
        )

    except ValueError as error:

        logger.error(
            "Validation error: %s",
            error
        )

    except Exception:

        logger.exception(
            "Unexpected ingestion error"
        )

    logger.error("Ingestion failed")

    return 1


# ==========================================
# 11. EXECUTE PIPELINE
# ==========================================

if __name__ == "__main__":

    sys.exit(main())