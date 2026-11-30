import json
import os
from datetime import datetime
from flask import Flask, abort, render_template
import boto3
from botocore.exceptions import BotoCoreError, ClientError

app = Flask(__name__)

OUTPUT_BUCKET = os.environ.get(
    "OUTPUT_BUCKET",
    "text-analysis-output-180405"
)
OUTPUT_PREFIX = "results/"

s3 = boto3.client("s3")


def load_results():
    """Return processed JSON result objects from the output bucket."""
    results = []

    paginator = s3.get_paginator("list_objects_v2")
    for page in paginator.paginate(
        Bucket=OUTPUT_BUCKET,
        Prefix=OUTPUT_PREFIX
    ):
        for item in page.get("Contents", []):
            key = item["Key"]
            if not key.lower().endswith(".json"):
                continue

            try:
                response = s3.get_object(Bucket=OUTPUT_BUCKET, Key=key)
                payload = json.loads(response["Body"].read().decode("utf-8"))
                analysis = payload.get("analysis", {})

                results.append({
                    "key": key,
                    "filename": key.rsplit("/", 1)[-1],
                    "source_file": payload.get("source_file", ""),
                    "processed_at": payload.get("processed_at", ""),
                    "total_words": int(analysis.get("total_words", 0)),
                    "total_characters": int(analysis.get("total_characters", 0)),
                    "total_letters": int(analysis.get("total_letters", 0)),
                    "total_lines": int(analysis.get("total_lines", 0)),
                    "word_frequency": analysis.get("word_frequency", {})
                })
            except (ClientError, BotoCoreError, UnicodeDecodeError, json.JSONDecodeError) as error:
                app.logger.exception("Could not read result object %s: %s", key, error)

    results.sort(key=lambda row: row["processed_at"], reverse=True)
    return results


@app.route("/")
def dashboard():
    try:
        results = load_results()
    except (ClientError, BotoCoreError) as error:
        app.logger.exception("Unable to read the output bucket: %s", error)
        return render_template(
            "index.html",
            results=[],
            totals={
                "files": 0,
                "words": 0,
                "characters": 0,
                "letters": 0
            },
            error_message="Unable to read S3 results. Check the EC2 IAM role and bucket configuration."
        ), 500

    totals = {
        "files": len(results),
        "words": sum(row["total_words"] for row in results),
        "characters": sum(row["total_characters"] for row in results),
        "letters": sum(row["total_letters"] for row in results)
    }

    return render_template(
        "index.html",
        results=results,
        totals=totals,
        error_message=None
    )


@app.route("/file/<path:key>")
def file_details(key):
    if not key.startswith(OUTPUT_PREFIX) or not key.endswith(".json"):
        abort(404)

    try:
        response = s3.get_object(Bucket=OUTPUT_BUCKET, Key=key)
        payload = json.loads(response["Body"].read().decode("utf-8"))
    except s3.exceptions.NoSuchKey:
        abort(404)
    except (ClientError, BotoCoreError, UnicodeDecodeError, json.JSONDecodeError):
        app.logger.exception("Unable to load detail object %s", key)
        abort(404)

    return render_template("details.html", item=payload, filename=key.rsplit("/", 1)[-1])


@app.errorhandler(404)
def not_found(_error):
    return "Result file not found.", 404


if __name__ == "__main__":
    # Nginx proxies public HTTP requests to this local Flask listener.
    app.run(host="127.0.0.1", port=5000, debug=False)
