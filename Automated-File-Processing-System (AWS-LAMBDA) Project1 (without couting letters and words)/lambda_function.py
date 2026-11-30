#OUTPUT_BUCKET = YOURS S3 BUCKET NAME
#OUTPUT_PREFIX = An Addition Word Added After Processed File While Store IT


import boto3
import csv
import io
import os
import logging
from urllib.parse import unquote_plus
from datetime import datetime, timezone

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Initialize S3 client
s3 = boto3.client("s3")

OUTPUT_BUCKET = os.environ["OUTPUT_BUCKET"]
OUTPUT_PREFIX = os.environ.get("OUTPUT_PREFIX", "processed/")


def lambda_handler(event, context):

    logger.info("File processing started")

    try:
        for record in event["Records"]:

            # Get uploaded file details
            source_bucket = record["s3"]["bucket"]["name"]
            source_key = unquote_plus(
                record["s3"]["object"]["key"]
            )

            logger.info(f"Source bucket: {source_bucket}")
            logger.info(f"Source file: {source_key}")

            # Read uploaded file
            response = s3.get_object(
                Bucket=source_bucket,
                Key=source_key
            )

            file_content = response["Body"].read().decode("utf-8")

            # Read CSV
            reader = csv.DictReader(
                io.StringIO(file_content)
            )

            if not reader.fieldnames:
                raise ValueError("CSV file has no headers")

            rows = list(reader)

            # Process employee records
            for row in rows:
                for key in row:
                    if row[key] is not None:
                        row[key] = row[key].strip()

                row["processing_status"] = "SUCCESS"

            # Generate processed CSV
            output = io.StringIO()

            fieldnames = list(reader.fieldnames)
            fieldnames.append("processing_status")

            writer = csv.DictWriter(
                output,
                fieldnames=fieldnames
            )

            writer.writeheader()
            writer.writerows(rows)

            # Generate output filename
            filename = source_key.split("/")[-1]
            output_key = (
                OUTPUT_PREFIX
                + filename.rsplit(".", 1)[0]
                + "_processed.csv"
            )

            # Upload processed file
            s3.put_object(
                Bucket=OUTPUT_BUCKET,
                Key=output_key,
                Body=output.getvalue().encode("utf-8"),
                ContentType="text/csv"
            )

            logger.info(
                f"Processed file saved: {output_key}"
            )

        return {
            "statusCode": 200,
            "body": "File processed successfully"
        }

    except Exception:
        logger.exception("File processing failed")
        raise
