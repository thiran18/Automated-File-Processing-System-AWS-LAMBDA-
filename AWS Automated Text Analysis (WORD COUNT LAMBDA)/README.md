# AWS Automated Text Analysis

An event-driven AWS project that processes uploaded `.txt` files automatically and displays the results in a Flask dashboard hosted on Amazon EC2.

## Project overview

1. A user uploads a `.txt` file to the input S3 bucket under `incoming/`.
2. An S3 `ObjectCreated` event invokes the Lambda function.
3. Lambda reads the text file and calculates word, character, letter, line, and word-frequency statistics.
4. Lambda saves the analysis as a `.json` file in the output S3 bucket under `results/`.
5. The EC2-hosted Flask dashboard reads the JSON results and displays summary cards, processed files, and individual file details.
6. Amazon CloudWatch stores Lambda execution logs and monitors Lambda errors.

## Architecture

```text
User
  |
  | Upload .txt
  v
Amazon S3 - Input bucket
incoming/
  |
  | ObjectCreated event
  v
AWS Lambda - TextAnalysisFunction
  |
  | Read input / analyze text
  | Write JSON result
  v
Amazon S3 - Output bucket
results/
  ^
  | Read JSON results
  |
Amazon EC2 - Flask dashboard
  |
  v
Nginx -> Web browser

CloudWatch <- Lambda logs and error metric
```

## AWS resources

| Resource | Name / configuration |
|---|---|
| Input S3 bucket | `text-analysis-input-180405` |
| Input prefix | `incoming/` |
| Output S3 bucket | `text-analysis-output-180405` |
| Output prefix | `results/` |
| Lambda function | `TextAnalysisFunction` |
| Lambda execution role | `TextAnalysisLambdaRole` |
| EC2 instance role | `TextAnalysisEC2Role` |
| CloudWatch alarm | `TextAnalysisLambdaErrorAlarm` |
| Lambda runtime | Python 3.12 |
| Dashboard host | Ubuntu EC2 + Flask + Nginx |

> Replace the example bucket names and account-specific values if you use different resources. S3 bucket names must be globally unique.

## Repository structure

```text
aws-automated-text-analysis/
│
├── README.md
├── .gitignore
│
├── lambda/
│   ├── lambda_function.py
│   └── sample_input.txt
│
├── dashboard/
│   ├── app.py
│   ├── requirements.txt
│   ├── templates/
│   │   ├── index.html
│   │   └── details.html
│   └── static/
│       └── css/
│           └── style.css
│
├── deployment/
│   └── nginx/
│       └── text-analysis-dashboard
│
└── screenshots/
    └── README.md
```

## 1. Create the S3 buckets

Create two buckets in the same AWS Region:

- `text-analysis-input-180405`
- `text-analysis-output-180405`

Create these prefixes:

- Input bucket: `incoming/`
- Output bucket: `results/`

Keep S3 Block Public Access enabled. The application accesses the buckets through IAM roles, not public bucket access.

## 2. Create the Lambda execution role

Create an IAM role named `TextAnalysisLambdaRole` for the **Lambda** service.

Attach the AWS managed policy:

- `AWSLambdaBasicExecutionRole`

Add an inline policy with the following permissions. Replace the bucket names if needed.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadInputFiles",
      "Effect": "Allow",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::text-analysis-input-180405/incoming/*"
    },
    {
      "Sid": "WriteOutputFiles",
      "Effect": "Allow",
      "Action": "s3:PutObject",
      "Resource": "arn:aws:s3:::text-analysis-output-180405/results/*"
    }
  ]
}
```

## 3. Create the Lambda function

1. Open **AWS Lambda → Create function**.
2. Choose **Author from scratch**.
3. Function name: `TextAnalysisFunction`.
4. Runtime: **Python 3.12**.
5. Choose the existing role `TextAnalysisLambdaRole`.
6. Upload or paste `lambda/lambda_function.py`.
7. Update `INPUT_BUCKET` and `OUTPUT_BUCKET` in the code to match your bucket names.
8. Deploy the function.

The function uses the Lambda runtime's available `boto3` library; no third-party package is required for this code.

## 4. Add the S3 trigger

In the Lambda function, add an S3 trigger:

- Bucket: `text-analysis-input-180405`
- Event type: **All object create events**
- Prefix: `incoming/`
- Suffix: `.txt`

The output bucket must be different from the input bucket. This prevents the Lambda function from triggering itself when it writes JSON output.

## 5. Test the file-processing workflow

1. Upload a new `.txt` file to `incoming/`.
2. Open **Lambda → Monitor → View CloudWatch logs**.
3. Confirm the logs show `Processing file`.
4. Confirm the logs show `Output saved`.
5. Open the output bucket and check for the matching `.json` file in `results/`.

Example:

```text
Input:  incoming/example.txt
Output: results/example.json
```

Example result structure:

```json
{
  "source_file": "incoming/example.txt",
  "processed_at": "2026-11-30T14:57:34.592248+00:00",
  "analysis": {
    "total_words": 17,
    "total_characters": 133,
    "total_letters": 109,
    "total_lines": 4,
    "word_frequency": {
      "aws": 1,
      "lambda": 1
    }
  }
}
```

The timestamp and counts above are illustrative; actual values depend on the uploaded file.

## 6. Configure the EC2 IAM role

Create an IAM role named `TextAnalysisEC2Role` for the **EC2** service.

Attach an inline policy that allows the dashboard to list the output bucket and read JSON results:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListProcessedResults",
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::text-analysis-output-180405",
      "Condition": {
        "StringLike": {
          "s3:prefix": [
            "results",
            "results/",
            "results/*"
          ]
        }
      }
    },
    {
      "Sid": "ReadProcessedResults",
      "Effect": "Allow",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::text-analysis-output-180405/results/*"
    }
  ]
}
```

Attach `TextAnalysisEC2Role` to the EC2 instance through **EC2 → Instances → Actions → Security → Modify IAM role**.

Do not place AWS access keys or secret keys in the application.

## 7. Deploy the Flask dashboard on EC2

Use Ubuntu on the EC2 instance. Connect through SSH, then run:

```bash
sudo apt update
sudo apt install python3 python3-venv python3-pip nginx git -y
```

Clone the GitHub repository:

```bash
git clone https://github.com/YOUR_GITHUB_USERNAME/aws-automated-text-analysis.git
cd aws-automated-text-analysis/dashboard
```

Create and activate a virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```

Install dashboard dependencies:

```bash
pip install -r requirements.txt
```

Set the output bucket name:

```bash
export OUTPUT_BUCKET="text-analysis-output-180405"
```

Run the dashboard locally on the EC2 instance:

```bash
python3 app.py
```

Test from another SSH terminal:

```bash
curl http://127.0.0.1:5000/
```

Stop the foreground test with `CTRL+C` after verifying it.

### Keep the learning-project dashboard running

For this learning setup, start the Flask process in the background:

```bash
nohup python3 app.py > app.log 2>&1 &
```

Check it:

```bash
ps aux | grep '[p]ython3 app.py'
curl -I http://127.0.0.1:5000/
```

View application output:

```bash
tail -f app.log
```

This simple background process is suitable for a learning/demo setup, not a hardened production deployment.

## 8. Configure Nginx

Copy the supplied Nginx configuration:

```bash
sudo cp ../deployment/nginx/text-analysis-dashboard \
  /etc/nginx/sites-available/text-analysis-dashboard
```

Enable the configuration:

```bash
sudo ln -s /etc/nginx/sites-available/text-analysis-dashboard \
  /etc/nginx/sites-enabled/text-analysis-dashboard
```

Remove the default site link if it conflicts:

```bash
sudo rm -f /etc/nginx/sites-enabled/default
```

Test and reload Nginx:

```bash
sudo nginx -t
sudo systemctl restart nginx
sudo systemctl enable nginx
```

Open the EC2 public IPv4 address in a browser. The EC2 security group must allow inbound HTTP on port `80` from the intended client network.

## 9. CloudWatch monitoring

Open the Lambda log group:

```text
/aws/lambda/TextAnalysisFunction
```

Check for messages such as:

```text
Processing file: incoming/example.txt
Output saved: results/example.json
```

Create or verify the alarm:

- Alarm name: `TextAnalysisLambdaErrorAlarm`
- Namespace: `AWS/Lambda`
- Metric: `Errors`
- Function dimension: `TextAnalysisFunction`

Optionally configure an SNS topic for alarm notifications.

## 10. Verify the complete project

- [ ] Upload a `.txt` file into the input bucket's `incoming/` prefix.
- [ ] Confirm the S3 event invokes `TextAnalysisFunction`.
- [ ] Confirm Lambda logs show the file being processed.
- [ ] Confirm a matching `.json` file appears in the output bucket's `results/` prefix.
- [ ] Open the EC2 dashboard.
- [ ] Confirm the processed-file table and summary values are displayed.
- [ ] Open **View Details** and verify the word-frequency list.
- [ ] Confirm the CloudWatch alarm is in the expected state.

## Useful commands

```bash
# Check Nginx
sudo systemctl status nginx

# Validate Nginx configuration
sudo nginx -t

# Check whether Flask is listening
sudo ss -ltnp | grep :5000

# Test Flask locally
curl http://127.0.0.1:5000/

# Check Nginx errors
sudo tail -f /var/log/nginx/error.log

/*Check dashboard output
tail -f ~/aws-automated-text-analysis/dashboard/app.log*/
```

## Security notes

- Keep S3 buckets private and Block Public Access enabled.
- Use IAM roles for Lambda and EC2.
- Never commit AWS credentials, private keys, `.env` files, or SSH keys.
- Restrict EC2 SSH access to your own IP address.
- Allow only the network access required by the dashboard.
- Review AWS Billing and Cost Explorer for EC2, S3, Lambda, CloudWatch, and optional SNS charges.

## Technologies

`Amazon S3` · `AWS Lambda` · `IAM` · `Amazon EC2` · `Flask` · `Nginx` · `Amazon CloudWatch` · `Python` · `Boto3`

---

**Project:** AWS Automated Text Analysis  
**Purpose:** Event-driven file processing with a cloud-hosted results dashboard.
