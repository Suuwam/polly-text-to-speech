# AWS Text-to-Speech Pipeline (Amazon Polly + S3 + Lambda)

A serverless pipeline that automatically converts `.txt` files to `.mp3` audio
using **Amazon Polly**, triggered by **S3 uploads** and orchestrated by **AWS Lambda**.

---
<img width="1076" height="528" alt="Screenshot From 2026-05-15 14-09-18" src="https://github.com/user-attachments/assets/071fd24d-0b17-43a2-987c-f770642d7628" />
---

## AWS Services Used

| Service | Purpose |
|---|---|
| **Amazon S3** | Source bucket (text) + Destination bucket (audio) |
| **AWS Lambda** | Serverless function to process and convert |
| **Amazon Polly** | Text-to-Speech engine |
| **AWS IAM** | Permissions and role management |
| **Amazon CloudWatch** | Logging and monitoring |

---

## How It Works

1. Upload a `.txt` file to `sourcepollyproject26` S3 bucket
2. S3 triggers the Lambda function automatically
3. Lambda reads the text file
4. Sends text to Amazon Polly (`standard` engine, `Joanna` voice)
5. Saves the returned `.mp3` to `destinationpollyproject26` S3 bucket

---

## Setup Instructions

### 1. Create S3 Buckets
- `sourcepollyproject26` — for input `.txt` files
- `destinationpollyproject26` — for output `.mp3` files
- Region: `ap-south-1` (Mumbai)

### 2. Create Lambda Function
- Runtime: **Python 3.12**
- Region: **ap-south-1**
- Timeout: **1 minute**
- Memory: **256 MB**

### 3. Set Environment Variables
In Lambda → Configuration → Environment Variables:

| Key | Value |
|---|---|
| `SOURCE_BUCKET` | `sourcepollyproject26` |
| `DESTINATION_BUCKET` | `destinationpollyproject26` |
| `VOICE_ID` | `Joanna` |

### 4. Attach IAM Policy
Attach the following policy to your Lambda execution role:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": "arn:aws:s3:::sourcepollyproject26/*"
    },
    {
      "Effect": "Allow",
      "Action": ["s3:PutObject"],
      "Resource": "arn:aws:s3:::destinationpollyproject26/*"
    },
    {
      "Effect": "Allow",
      "Action": ["polly:SynthesizeSpeech"],
      "Resource": "*"
    }
  ]
}
```

### 5. Add S3 Trigger
- Go to Lambda → Configuration → Triggers
- Add Trigger → S3
- Bucket: `sourcepollyproject26`
- Event type: `PUT`
- Suffix: `.txt`

---

## Key Notes

- Handles texts over 3,000 characters by splitting into chunks
- Cleans up `/tmp` space after each Lambda invocation
- URL-decodes S3 keys to handle spaces/special characters in filenames

---

## Common Issues & Fixes

| Problem | Fix |
|---|---|
| File appears in `aws/lambda/async/` path | Remove `start_speech_synthesis_task` — use `synthesize_speech` |
| File is 1.6 KB (not real audio) | Async task output — redeploy with standard sync code |
| `KeyError` on env variables | Set `SOURCE_BUCKET` and `DESTINATION_BUCKET` in Lambda config |
| Lambda times out | Increase timeout to 60 seconds in Lambda settings |
| `AccessDenied` error | Add S3 + Polly permissions to Lambda IAM role |

---

## Lessons Learned

- `neural` engine is not available in all AWS regions — use `standard` for `ap-south-1`
- Always set environment variable **keys** (not bucket names) in `os.environ.get()`
- Async Polly tasks save files with UUID names — hard to manage; sync is better for small texts
- Always check **CloudWatch Logs** first when debugging Lambda issues

---

## Appendix

<img width="1060" height="379" alt="Screenshot From 2026-05-15 14-31-01" src="https://github.com/user-attachments/assets/8e32cd4e-2af5-4f01-a016-18f7c5331e33" />
<img width="1746" height="435" alt="Screenshot From 2026-05-15 15-20-24" src="https://github.com/user-attachments/assets/134f769c-866c-45b6-9da4-bca6f0f6a3bc" />
<img width="1746" height="435" alt="Screenshot From 2026-05-15 15-20-32" src="https://github.com/user-attachments/assets/498cc516-61a0-4089-9ebd-d405eb46d8f7" />
<img width="1632" height="741" alt="Screenshot From 2026-05-15 15-21-02" src="https://github.com/user-attachments/assets/6dccbe22-a9ab-49f8-a426-b7f0763b92c5" />

---

## Author

Shuvam Khanal 
[GitHub Profile](https://github.com/suuwam)
