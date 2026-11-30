import boto3
import json
import urllib.parse
from collections import Counter
from datetime import datetime, timezone

s3 = boto3.client("s3")

# Update these values to match your S3 bucket names.
INPUT_BUCKET = "text-analysis-input-180405"
OUTPUT_BUCKET = "text-analysis-output-180405"


def analyze_text(text):
    words = text.split()
    letters = [char for char in text if char.isalpha()]
    lines = text.splitlines()

    word_frequency = Counter(
        word.strip(".,!?;:\"'()[]{}").lower()
        for word in words
    )

    # Ignore empty tokens created by punctuation-only input.
    word_frequency = {
        word: count for word, count in word_frequency.items() if word
    }

    return {
        "total_words": len(words),
        "total_characters": len(text),
        "total_letters": len(letters),
        "total_lines": len(lines),
        "word_frequency": dict(word_frequency)
    }


def lambda_handler(event, context):
    try:
        for record in event["Records"]:
            bucket = record["s3"]["bucket"]["name"]
            file_key = urllib.parse.unquote_plus(
                record["s3"]["object"]["key"]
            )

            # Ignore non-text files or objects outside the incoming prefix.
            if bucket != INPUT_BUCKET:
                print(f"Skipping unexpected bucket: {bucket}")
                continue

            if not file_key.startswith("incoming/") or not file_key.lower().endswith(".txt"):
                print(f"Skipping unsupported object: {file_key}")
                continue

            print(f"Processing file: {file_key}")

            response = s3.get_object(Bucket=bucket, Key=file_key)
            text = response["Body"].read().decode("utf-8")

            result = analyze_text(text)

            output = {
                "source_file": file_key,
                "processed_at": datetime.now(timezone.utc).isoformat(),
                "analysis": result
            }

            output_filename = file_key.rsplit("/", 1)[-1].rsplit(".", 1)[0]
            output_key = f"results/{output_filename}.json"

            s3.put_object(
                Bucket=OUTPUT_BUCKET,
                Key=output_key,
                Body=json.dumps(output, indent=4, ensure_ascii=False).encode("utf-8"),
                ContentType="application/json"
            )

            print(f"Output saved: {output_key}")

        return {
            "statusCode": 200,
            "body": json.dumps("Text analysis completed successfully")
        }

    except Exception as error:
        print(f"ERROR: {str(error)}")
        raise
