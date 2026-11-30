
from flask import Flask, render_template, send_file
import boto3
import os
import io
from botocore.exceptions import ClientError

app = Flask(__name__)

S3_BUCKET = "cloud-file-2026-unique"
S3_PREFIX = "processed/"

# Uses EC2 IAM role automatically
s3 = boto3.client("s3")


@app.route("/")
def home():

    try:
        response = s3.list_objects_v2(
            Bucket=S3_BUCKET,
            Prefix=S3_PREFIX
        )

        files = response.get("Contents", [])

        processed_files = []

        for file in files:
            key = file["Key"]

            if key.endswith("/"):
                continue

            processed_files.append({
                "name": key.split("/")[-1],
                "key": key,
                "size": round(file["Size"] / 1024, 2),
                "modified": file["LastModified"].strftime(
                    "%d-%m-%Y %H:%M"
                )
            })

        return render_template(
            "index.html",
            files=processed_files,
            error=None
        )

    except ClientError as e:
        app.logger.exception("S3 access failed")

        return render_template(
            "index.html",
            files=[],
            error="Unable to retrieve files from S3."
        ), 500


@app.route("/download/<path:key>")
def download_file(key):

    try:
        response = s3.get_object(
            Bucket=S3_BUCKET,
            Key=key
        )

        return send_file(
            io.BytesIO(response["Body"].read()),
            as_attachment=True,
            download_name=key.split("/")[-1]
        )

    except ClientError:
        return "Unable to download file", 404


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000
    )
