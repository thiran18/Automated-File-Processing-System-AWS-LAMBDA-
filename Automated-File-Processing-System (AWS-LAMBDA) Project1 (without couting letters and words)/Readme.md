# AWS Automated File Processing System

**AWS | Amazon S3 | IAM | AWS Lambda | Amazon EC2 | Python | Flask | Nginx | CloudWatch**

A serverless CSV-processing workflow that starts when a user uploads a CSV file to Amazon S3. AWS Lambda reads and cleans the file, saves the processed result back to S3, and an EC2-hosted Flask dashboard displays the processed files for download.

---

## 1. Project architecture

```text
                         USER
                           |
                           | Upload .csv
                           v
                 AMAZON S3 BUCKET
                 cloud-file-2026-unique
                           |
                     uploads/*.csv
                           |
                   ObjectCreated event
                           |
                           v
                    AWS LAMBDA
              s3-file-processing-function
                  Read and clean CSV
             Add processing_status = SUCCESS
                           |
                           | Put processed CSV
                           v
                 AMAZON S3 BUCKET
                      processed/
                           |
                EC2 IAM role access
                           |
                           v
                  AMAZON EC2 INSTANCE
                    Ubuntu 24.04
                           |
                     Nginx :80
                           |
                     Flask :5000
                           |
                           v
                 WEB DASHBOARD
              View / download processed CSV
```

## 2. AWS resources

| Resource | Project configuration |
|---|---|
| Region | `ap-south-1` — Mumbai |
| S3 bucket | `cloud-file-2026-unique` |
| Source prefix | `uploads/` |
| Output prefix | `processed/` |
| Lambda function | `s3-file-processing-function` |
| Lambda runtime | Python 3.12 |
| Lambda IAM role | `s3-file-processing-function-role-xzvcm0ju` |
| EC2 IAM role | `ec2-file-processing-web-role` |
| EC2 OS | Ubuntu Server 24.04 |
| Web stack | Flask + Nginx |
| Flask port | `5000` (localhost) |
| HTTP port | `80` (Nginx) |

> Resource names are from the project environment. S3 bucket names must be globally unique if you reproduce this project in another AWS account.

---

## 3. Step-by-step implementation

### Step 1 — Create the S3 bucket

1. Open **AWS Console → S3 → Create bucket**.
2. Select **Asia Pacific (Mumbai) — `ap-south-1`**.
3. Enter `cloud-file-2026-unique` as the bucket name.
4. Keep **Object Ownership: Bucket owner enforced** (ACLs disabled).
5. Keep default encryption enabled with **SSE-S3**.
6. Keep **Block all public access** enabled. This application uses IAM roles and does not need a public bucket.
7. Create the bucket.

### Step 2 — Create the S3 prefixes

Inside the bucket, create these two folders:

```text
cloud-file-2026-unique/
├── uploads/       # Original CSV files
└── processed/     # Lambda output CSV files
```

### Step 3 — Upload sample CSV files

1. Open the `uploads/` folder.
2. Choose **Upload**.
3. Select the source `.csv` files.
4. Upload the files.

The project test used four source CSV files. Upload source files only to `uploads/`; Lambda writes results to `processed/`.

### Step 4 — Create the Lambda IAM role

1. Open **IAM → Roles → Create role**.
2. Choose **AWS service → Lambda**.
3. Create the role `s3-file-processing-function-role` (or use the role name generated in your account).
4. Attach the AWS-managed `AWSLambdaBasicExecutionRole` policy for CloudWatch Logs.
5. Add the two S3 inline policies shown below.

#### 4.1 Lambda — read uploaded CSV files (Role->s3-file-processing-function-role->Add Permission)

Policy name: `LambdaUploadBucketReadPolicy`

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadUploadedFiles",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject"
      ],
      "Resource": "arn:aws:s3:::cloud-file-2026-unique/uploads/*"
    }
  ]
}
```

#### 4.2 Lambda — write processed CSV files (Role->s3-file-processing-function-role->Add Permission)

Policy name: `LambdaProcessedBucketWritePolicy`

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "WriteProcessedFiles",
      "Effect": "Allow",
      "Action": [
        "s3:PutObject"
      ],
      "Resource": "arn:aws:s3:::cloud-file-2026-unique/processed/*"
    }
  ]
}
```

**Why these permissions?**

- `s3:GetObject` lets Lambda read the source CSV from `uploads/`.
- `s3:PutObject` lets Lambda save the processed CSV under `processed/`.
- `AWSLambdaBasicExecutionRole` allows Lambda to write execution logs to CloudWatch Logs.

The S3 permissions are restricted to the required prefixes rather than the entire bucket.

### Step 5 — Create the Lambda function

1. Open **AWS Lambda → Functions → Create function**.
2. Choose **Author from scratch**.
3. Function name: `s3-file-processing-function`.
4. Runtime: **Python 3.12**.
5. Select the Lambda execution role created in Step 4.
6. Create the function.
7. Paste the code from [`lambda_function.py`](lambda_function.py) into the Lambda code editor.
8. Choose **Deploy**.

The function:
- Reads the uploaded CSV from S3.
- Trims whitespace from string values.
- Adds a `processing_status` column with `SUCCESS`.
- Writes the output to `processed/<filename>_processed.csv`.
- Writes processing details and errors to CloudWatch Logs.

Optional environment variables supported by the code:

| Variable | Default |
|---|---|
| `OUTPUT_BUCKET` | Source bucket |
| `OUTPUT_PREFIX` | `processed/` |

### Step 6 — Add the S3 trigger to Lambda

1. Open the Lambda function.
2. Select **Add trigger → Source = S3**.
3. Select bucket `cloud-file-2026-unique`.
4. Event type: **All object create events**.
5. Prefix: `uploads/`.
6. Suffix: `.csv`.
7. Acknowledge the recursive invocation warning and add the trigger.

The prefix and suffix filters ensure that Lambda is triggered only for CSV uploads in `uploads/`, not for the output files in `processed/`.

### Step 7 — Launch the EC2 instance

1. Open **EC2 → Instances → Launch instances**.
2. Choose **Ubuntu Server 24.04 LTS**.
3. Select an instance type available to your account.
4. Create or select a key pair and keep the private key safe.
5. Configure the VPC and subnet.
6. Configure the security group:
   - SSH `22`: only from your trusted IP.
   - HTTP `80`: from the users who need to access the dashboard.
7. Launch the instance.

### Step 8 — Create the EC2 IAM role

1. Open **IAM → Roles → Create role**.
2. Choose **AWS service → EC2**.
3. Create the role `ec2-file-processing-web-role`.
4. Add the inline S3 policy below.
5. Attach the role to the EC2 instance using **EC2 → Instance → Actions → Security → Modify IAM role**.

#### 8.1 EC2 — list processed files and read processed objects

Policy name: `EC2S3ProcessedFilesReadPolicy`

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListProcessedFiles",
      "Effect": "Allow",
      "Action": [
        "s3:ListBucket"
      ],
      "Resource": "arn:aws:s3:::cloud-file-2026-unique",
      "Condition": {
        "StringLike": {
          "s3:prefix": [
            "processed/",
            "processed/*"
          ]
        }
      }
    },
    {
      "Sid": "ReadProcessedFiles",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject"
      ],
      "Resource": "arn:aws:s3:::cloud-file-2026-unique/processed/*"
    }
  ]
}
```

**Why these permissions?**

- `s3:ListBucket` lets the dashboard list objects in the `processed/` prefix.
- `s3:GetObject` lets the dashboard download processed CSV files.
- The role does not grant access to read the source files in `uploads/`.

The screenshot also shows the AWS-managed `CloudWatchAgentServerPolicy` attached to the EC2 role. This is separate from the S3 permissions above; attach it only if you are using the CloudWatch Agent on that instance.

### Step 9 — Install Python, Flask and Nginx on EC2

Connect to the Ubuntu instance through SSH and run:

```bash
sudo apt update
sudo apt install -y python3 python3-pip python3-venv nginx
```

Create the application directory and virtual environment:

```bash
mkdir -p ~/file-processing
cd ~/file-processing
python3 -m venv venv
source venv/bin/activate
```

Install the application dependencies:

```bash
pip install Flask boto3
```

Place the Flask dashboard application files in the project directory. The Flask application uses the EC2 instance role to access S3; do not hardcode AWS access keys in the application.

Run the Flask application using its entry-point file:

```bash
python3 app.py
```

The application should listen on `127.0.0.1:5000`. If your entry-point filename is different, run that filename instead.

### Step 10 — Configure Nginx

Nginx accepts browser traffic on port `80` and forwards it to Flask on `127.0.0.1:5000`.

Check and start Nginx:

```bash
sudo nginx -t
sudo systemctl enable nginx
sudo systemctl start nginx
sudo systemctl status nginx
```

Configure the Nginx site to proxy requests to:

```text
http://Ec2-Public-Ip:5000
```

After editing the Nginx configuration, validate and reload it:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

Open the EC2 public IPv4 address in a browser. Ensure inbound HTTP port `80` is allowed in the EC2 security group.

### Step 11 — Test the complete workflow

1. Upload a CSV file to `uploads/`.
2. Open **Lambda → Monitor → View CloudWatch logs**.
3. Confirm that Lambda started and processed the file successfully.
4. Open the S3 `processed/` folder.
5. Confirm that the output CSV exists.
6. Open the EC2 public IP in a browser.
7. Confirm that the dashboard lists the processed file and its download link works.

The project test produced these four output files:

```text
customers_processed.csv
employees_processed.csv
newemployees_processed.csv
oldemployee_processed.csv
```

### Step 12 — Configure CloudWatch monitoring

**Lambda log group**

```text
/aws/lambda/s3-file-processing-function
```

Review Lambda metrics:
- Invocations
- Errors
- Duration
- Throttles

Review EC2 metrics:
- CPUUtilization
- Instance status checks

The project includes:
- `Lambda-File-Processing-Error-Alarm`
- `EC2-High-CPU-Alarm`

The captured alarm screenshots showed the alarms in the `OK` state at the time they were taken.

---

## 4. Verification commands

Run these commands on EC2 or on a machine with the AWS CLI configured and authorized.

**List source and processed S3 files:**

```bash
aws s3 ls s3://cloud-file-2026-unique/uploads/
aws s3 ls s3://cloud-file-2026-unique/processed/
```

**Check Nginx:**

```bash
sudo systemctl status nginx
sudo nginx -t
```

**Check whether Flask is listening on port 5000:**

```bash
sudo ss -ltnp | grep :5000
```

**Test Flask locally:**

```bash
curl http://localhost:5000
```

---

## 5. Expected output

For example, when `customers.csv` is uploaded to `uploads/`, Lambda creates:

```text
processed/customers_processed.csv
```

The output retains the source CSV columns, trims whitespace from string values and adds:

```text
processing_status
SUCCESS
```

---

## 6. Repository structure

```text
Automated-File-Processing-System (AWS-LAMBDA) Project1 (without couting letters and words)/
├── README.md
├── lambda_function.py
├── src/
│   ├── template/
│   │     └──index.html
│   └── app.py
└── evidence/
    └── AWS console and dashboard screenshots
```

The Flask dashboard was configured on the EC2 instance during the project. The repository contains the Lambda source, README, documentation and evidence screenshots; it does not currently include a standalone Flask application source file.

---

## 7. Security checklist

- Keep the S3 bucket private.
- Enable all S3 Block Public Access settings.
- Use IAM roles for Lambda and EC2; do not hardcode AWS access keys.
- Limit Lambda access to `uploads/*` read and `processed/*` write.
- Limit EC2 access to listing and reading the `processed/` prefix.
- Restrict SSH access to a trusted IP address.
- Do not upload `.pem`, `.ppk`, credentials or `.env` secrets to GitHub.
- Allow only the required inbound ports in the EC2 security group.

---

## 8. Final result

**Completed workflow:**

`CSV Upload → S3 Event → Lambda Processing → S3 Processed Output → EC2 Flask Dashboard → Download`

**Services and tools practiced:** Amazon S3, IAM, AWS Lambda, Amazon EC2, CloudWatch, Ubuntu, Python, Flask and Nginx.
