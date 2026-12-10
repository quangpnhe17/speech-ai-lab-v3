---
title: Setting up AWS (Transcribe, Bedrock, Polly)
description: Short-lived credentials, region choice, a least-privilege IAM policy, the S3 bucket, Amazon Transcribe batch and streaming, Bedrock, Polly, connection checks, cost and cleanup.
---

## Overview {#overview}

The lab can use four AWS services. Each one is optional; without AWS credentials the app still works and these technologies simply show **Not configured (Chưa cấu hình dịch vụ)**.

| Service | Used for in the lab | Model Management id |
|---|---|---|
| Amazon Transcribe — batch | Speech-to-text of files through S3 jobs; also the cloud engine of [Speaker Diarization](/diarization) (speaker labels) | `aws-transcribe-batch` |
| Amazon Transcribe — streaming | True real-time recognition on [Live](/live); simulated real-time replay in benchmarks | `aws-transcribe-streaming` |
| Amazon Bedrock (Converse API) | [Summarization](/summary) with `BEDROCK_MODEL_ID` (default `apac.amazon.nova-lite-v1:0`) | `summary-bedrock` |
| Amazon Polly | [Text to Speech](/tts) only — never part of the speech-to-text benchmark | `polly` |
| Amazon S3 | Temporary storage for Transcribe batch input and output | (used by batch) |

::: warning Not yet tested in this project
All AWS integrations are implemented but have **never been run against a real AWS account** in this project, because no credentials were available. There are no AWS accuracy, latency or cost measurements in `docs/BENCHMARK_REPORT.md` [ref:bench-report]. The IAM policy below is derived from the exact API calls in the code and from the AWS documentation, but it has not been exercised. Expect to adjust it once, and run your first tests with short, non-sensitive audio.
:::

The setup in order:

1. Get **short-lived credentials** for a dedicated, least-privilege identity (not root, not AdministratorAccess).
2. Choose the **region** (`AWS_REGION`, default `ap-southeast-1`).
3. Create a private **S3 bucket** for the lab.
4. Attach the **IAM policy** from this page.
5. Fill in `backend/.env` and restart the backend.
6. Run the **connection checks**, then one short real test per service.
7. Know the **costs** and how to **clean up**.

## How the lab talks to AWS {#architecture}

```mermaid
flowchart LR
    UI["Browser"] -->|"no AWS keys ever"| BE["Lab backend (boto3)"]
    BE -->|"credential chain: AWS_PROFILE / SSO / env / files"| STS["STS GetCallerIdentity"]
    BE -->|"PutObject input.wav"| S3["S3 bucket / AWS_S3_PREFIX / uuid /"]
    BE -->|"StartTranscriptionJob sabl-uuid"| TB["Transcribe batch"]
    TB -->|"reads input.wav, writes output.json"| S3
    BE -->|"HTTP/2 audio stream"| TS["Transcribe streaming"]
    BE -->|"Converse"| BR["Bedrock: apac.amazon.nova-lite-v1:0"]
    BE -->|"DescribeVoices, SynthesizeSpeech"| PO["Polly"]
```

- Credentials are resolved **only by the backend**, through the standard AWS credential provider chain, optionally narrowed to one profile with `AWS_PROFILE`. Access keys are never accepted from the frontend and never hardcoded [ref:aws-common].
- Every AWS client uses the region in `AWS_REGION`, a 10 s connect timeout, a 120 s read timeout and up to 3 attempts in standard retry mode [ref:aws-common].
- Every cloud action needs an explicit click and a confirmation that data leaves the computer.

## Step 1 — Credentials {#credentials}

### Never use root or AdministratorAccess {#never-root}

AWS recommends that people use **temporary credentials** through federation (IAM Identity Center), that the root user is protected and not used for daily work, and that permissions follow **least privilege** [ref:iam-best-practices]. For this lab that means:

- do **not** create access keys for the root user;
- do **not** attach `AdministratorAccess` (or `PowerUserAccess`) to the identity the backend uses;
- give the backend identity only the [policy below](#iam-policy). Creating the bucket and the policy is a one-time admin task done with a different, more privileged identity.

### Where the backend looks for credentials {#credential-chain}

boto3 searches a list of sources and stops at the first one that provides credentials. The relevant ones on a developer PC, in order, are [ref:boto3-credentials]:

1. Environment variables `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` and `AWS_SESSION_TOKEN` (the last one for temporary credentials).
2. Assume-role settings in `~/.aws/config`.
3. **IAM Identity Center (SSO)** settings in `~/.aws/config`.
4. The shared credentials file `~/.aws/credentials`.
5. The config file `~/.aws/config`.

The lab passes `AWS_PROFILE` from `backend/.env` to boto3 as the profile name, so with a profile set the backend uses exactly that profile [ref:aws-common]. On Windows, `~` is your user folder, for example `C:\Users\you\.aws\`.

### Option A (recommended): IAM Identity Center with the AWS CLI {#cred-sso}

This gives short-lived credentials that the CLI and boto3 refresh from a cached sign-in [ref:cli-sso].

1. Ask your AWS administrator for an IAM Identity Center **permission set** that contains only the [lab policy](#iam-policy), and for the **SSO start URL** and **SSO region**.
2. Install AWS CLI v2, then run:

```powershell
aws configure sso
```

3. Answer the prompts: a session name (for example `lab-sso`), the start URL, the SSO region, and the registration scope `sso:account:access`. A browser opens to approve the sign-in; then choose the account and the role, set the default region to `ap-southeast-1` and name the profile, for example `speech-lab` [ref:cli-sso].
4. Sign in (repeat whenever the session expires) and confirm who you are:

```powershell
aws sso login --profile speech-lab
aws sts get-caller-identity --profile speech-lab
```

5. In `backend/.env` set `AWS_PROFILE=speech-lab`.

`sts get-caller-identity` needs no IAM permission at all, so it always works with valid credentials [ref:sts-gci]. When you are done for the day, `aws sso logout` deletes the cached credentials [ref:cli-sso].

### Option B: an existing role or profile {#cred-profile}

If your organisation gives you a role to assume (configured with `role_arn` and `source_profile` in `~/.aws/config`), put that profile name in `AWS_PROFILE`. boto3 obtains temporary credentials for the role automatically [ref:boto3-credentials].

### Option C: environment variables (temporary credentials only) {#cred-env}

If you received temporary credentials (key id, secret and **session token**), you can set them for one PowerShell session before starting the backend:

```powershell
$env:AWS_ACCESS_KEY_ID = "<temporary key id>"
$env:AWS_SECRET_ACCESS_KEY = "<temporary secret>"
$env:AWS_SESSION_TOKEN = "<session token>"
cd backend
.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Leave `AWS_PROFILE` empty in this case. Do not write secret keys into `backend/.env`, into code or into any file that could be committed. Long-term IAM user access keys are a last resort; if you must use them, keep them in `~/.aws/credentials`, scope them to the lab policy and rotate them [ref:iam-best-practices].

::: note What the app shows
The [Settings](/settings) screen never shows AWS secrets; the backend does not even read access keys from its own configuration. The provider status only says how credentials were found (for example `credentials found via 'sso'`). That status checks that credentials **exist**; an expired SSO session is only detected by **Check (Kiểm tra)** or a real call [ref:aws-common].
:::

## Step 2 — Choose the region {#region}

`AWS_REGION` (default `ap-southeast-1`, Asia Pacific Singapore) is used for **every** AWS client of the lab: S3, Transcribe, Bedrock Runtime, Polly and STS [ref:config].

::: vendor Availability as published by AWS (opened 2026-12-09)
Vietnamese (`vi-VN`) is supported by Amazon Transcribe for **batch and streaming** [ref:transcribe-languages]. `ap-southeast-1` has both a batch endpoint (`transcribe.ap-southeast-1.amazonaws.com`) and a streaming endpoint (`transcribestreaming.ap-southeast-1.amazonaws.com`) [ref:transcribe-endpoints]. Nova Lite is **not** available in-region in `ap-southeast-1`; it is reached through the **APAC geo inference profile** `apac.amazon.nova-lite-v1:0`, whose destination regions for requests from Singapore are ap-northeast-1 (Tokyo), ap-northeast-2 (Seoul), ap-northeast-3 (Osaka), ap-south-1 (Mumbai), ap-southeast-1 (Singapore) and ap-southeast-2 (Sydney) [ref:bedrock-nova-lite].
:::

If you pick another region, check all three things again: `vi-VN` streaming is not offered in some regions (the language table lists exceptions) [ref:transcribe-languages], the bucket must be created there, and `BEDROCK_MODEL_ID` must be a model or inference profile that can be called from that region [ref:bedrock-ip-support].

::: warning Data location with cross-region inference
With `apac.amazon.nova-lite-v1:0`, the transcript you summarise may be processed in any of the destination regions listed above, not only in Singapore [ref:bedrock-nova-lite]. If you have data-residency requirements, check the destinations with `GetInferenceProfile` from your source region, as AWS recommends [ref:bedrock-ip-support].
:::

## Step 3 — Create the S3 bucket {#s3-bucket}

Transcribe **batch** reads its input from S3 and writes its JSON result to S3, so it needs a bucket you own. Streaming, Bedrock and Polly do not use S3.

### Create a private bucket {#bucket-create}

Use an admin identity for this one-time step. Bucket names are global, so choose a unique name.

```powershell
$Bucket = "your-unique-lab-bucket-name"
$Region = "ap-southeast-1"
aws s3api create-bucket --bucket $Bucket --region $Region --create-bucket-configuration LocationConstraint=$Region --profile your-admin-profile
aws s3api put-public-access-block --bucket $Bucket --public-access-block-configuration "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true" --profile your-admin-profile
aws s3api get-public-access-block --bucket $Bucket --profile your-admin-profile
```

- Outside `us-east-1` the `LocationConstraint` must be given, otherwise the bucket is created in `us-east-1` [ref:s3-create-bucket].
- New buckets do not allow public access by default; AWS still recommends turning on all four Block Public Access settings for every bucket [ref:s3-bpa]. The lab never needs public access.
- Create the bucket in the same region as `AWS_REGION`: the backend uses a single region for all clients.
- Keep the default encryption. If you choose a customer-managed KMS key instead, the identity also needs KMS permissions on that key, which the policy below does not include [ref:transcribe-iam-examples].

### Optional: a lifecycle rule as a safety net {#bucket-lifecycle}

The lab deletes its own objects after each job (see [Cleanup](#cleanup)). A lifecycle rule removes anything left behind if the backend is stopped in the middle of a job. Save this as `lifecycle.json`:

```json
{
  "Rules": [
    {
      "ID": "expire-speech-lab-temp",
      "Filter": { "Prefix": "speech-ai-benchmark-lab/" },
      "Status": "Enabled",
      "Expiration": { "Days": 1 },
      "AbortIncompleteMultipartUpload": { "DaysAfterInitiation": 1 }
    }
  ]
}
```

```powershell
aws s3api put-bucket-lifecycle-configuration --bucket $Bucket --lifecycle-configuration file://lifecycle.json --profile your-admin-profile
```

The rule applies only to keys under the prefix, like the prefix filters in the AWS examples [ref:s3-lifecycle]. If you change `AWS_S3_PREFIX`, change the rule too. Lifecycle expiration is not instantaneous, so the app's own cleanup stays the primary mechanism.

## Step 4 — Attach the least-privilege IAM policy {#iam-policy}

### What the code actually calls {#api-calls}

The policy was built from every AWS call in the backend [ref:transcribe-code] [ref:polly-code] [ref:summarizers-code] [ref:aws-common]:

| Feature | API calls made by the lab | IAM action(s) |
|---|---|---|
| Transcribe batch | S3 `PutObject` (input.wav), `GetObject` (output.json), `DeleteObject` (both, cleanup) | `s3:PutObject`, `s3:GetObject`, `s3:DeleteObject` |
| | `StartTranscriptionJob` with `Tags` | `transcribe:StartTranscriptionJob` + `transcribe:TagResource` (required when tags are sent) [ref:transcribe-iam-actions] |
| | `GetTranscriptionJob` (polling), `DeleteTranscriptionJob` (cleanup) | `transcribe:GetTranscriptionJob`, `transcribe:DeleteTranscriptionJob` |
| | Transcribe reads the input and writes the output in your bucket | `s3:GetObject`, `s3:ListBucket`, `s3:PutObject` on the bucket, as in the AWS input/output bucket examples [ref:transcribe-iam-examples] |
| Batch health check | STS `GetCallerIdentity`, `ListTranscriptionJobs(MaxResults=1)`, S3 `HeadBucket` | none for STS [ref:sts-gci]; `transcribe:ListTranscriptionJobs`; `s3:ListBucket` for HeadBucket [ref:s3-headbucket] |
| Transcribe streaming | `StartStreamTranscription` over HTTP/2 (amazon-transcribe SDK) | `transcribe:StartStreamTranscription` |
| Bedrock summary | `bedrock-runtime` `Converse` (no streaming) | `bedrock:InvokeModel` on the inference profile, the underlying model, and the project [ref:bedrock-converse] |
| Polly | `DescribeVoices`, `SynthesizeSpeech` | `polly:DescribeVoices`, `polly:SynthesizeSpeech` [ref:polly-iam-actions] |

### The policy {#policy-json}

Replace `YOUR-LAB-BUCKET` with your bucket name and `111122223333` with your 12-digit account id. If you changed `AWS_REGION`, `AWS_S3_PREFIX` or `BEDROCK_MODEL_ID`, change the matching ARNs.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "LabS3ObjectsUnderPrefix",
      "Effect": "Allow",
      "Action": ["s3:PutObject", "s3:GetObject", "s3:DeleteObject"],
      "Resource": "arn:aws:s3:::YOUR-LAB-BUCKET/speech-ai-benchmark-lab/*"
    },
    {
      "Sid": "LabS3BucketLevel",
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::YOUR-LAB-BUCKET"
    },
    {
      "Sid": "TranscribeStartListStream",
      "Effect": "Allow",
      "Action": [
        "transcribe:StartTranscriptionJob",
        "transcribe:TagResource",
        "transcribe:ListTranscriptionJobs",
        "transcribe:StartStreamTranscription"
      ],
      "Resource": "*"
    },
    {
      "Sid": "TranscribeOwnJobsOnly",
      "Effect": "Allow",
      "Action": ["transcribe:GetTranscriptionJob", "transcribe:DeleteTranscriptionJob"],
      "Resource": "arn:aws:transcribe:ap-southeast-1:111122223333:transcription-job/sabl-*"
    },
    {
      "Sid": "PollyVoicesAndSynthesis",
      "Effect": "Allow",
      "Action": ["polly:DescribeVoices", "polly:SynthesizeSpeech"],
      "Resource": "*"
    },
    {
      "Sid": "BedrockNovaLiteProfile",
      "Effect": "Allow",
      "Action": "bedrock:InvokeModel",
      "Resource": [
        "arn:aws:bedrock:ap-southeast-1:111122223333:inference-profile/apac.amazon.nova-lite-v1:0",
        "arn:aws:bedrock:ap-southeast-1:111122223333:project/*"
      ]
    },
    {
      "Sid": "BedrockNovaLiteOnlyThroughProfile",
      "Effect": "Allow",
      "Action": "bedrock:InvokeModel",
      "Resource": "arn:aws:bedrock:*::foundation-model/amazon.nova-lite-v1:0",
      "Condition": {
        "StringLike": {
          "bedrock:InferenceProfileArn": "arn:aws:bedrock:ap-southeast-1:111122223333:inference-profile/apac.amazon.nova-lite-v1:0"
        }
      }
    }
  ]
}
```

Create it as a customer managed policy (IAM console → Policies → Create policy → JSON) and attach it to the role or permission set that the backend uses. IAM Access Analyzer's policy validation in the editor is a useful extra check [ref:iam-best-practices].

### Why each statement looks like this {#policy-explained}

- **S3 objects** are limited to the lab prefix. The backend writes keys of the form `speech-ai-benchmark-lab/<uuid>/input.wav` and `.../output.json` [ref:transcribe-code].
- **s3:ListBucket** on the bucket is needed because the batch check calls `HeadBucket`, which requires `s3:ListBucket` [ref:s3-headbucket], and because AWS's own example for a Transcribe input bucket grants it [ref:transcribe-iam-examples]. It allows listing key names in this bucket — one more reason to use a bucket dedicated to the lab.
- **StartTranscriptionJob, TagResource, ListTranscriptionJobs, StartStreamTranscription** have no resource type in the Service Authorization Reference, so they need `"Resource": "*"` [ref:transcribe-iam-actions]. `TagResource` is listed as an additional action authorised by `StartTranscriptionJob`; the lab tags every job `created-by=speech-ai-benchmark-lab`, so without it job creation would be denied.
- **Get / DeleteTranscriptionJob** support the `transcriptionjob` resource, so they are restricted to jobs named `sabl-*` — the names the lab generates [ref:transcribe-iam-actions] [ref:transcribe-code].
- **Polly** actions are allowed on `*`; the lab does not use lexicons or custom voices [ref:polly-iam-actions].
- **Bedrock**: with an inference profile, AWS requires permission on the profile **and** on the foundation model in each destination region; the `bedrock:InferenceProfileArn` condition ensures the model can only be invoked through this profile [ref:bedrock-ip-prereq]. Converse "requires permission for the `bedrock:InvokeModel` action on both the inference target and the project", including the account's default project when no project is given [ref:bedrock-converse]; the `project/*` ARN follows the `project` resource format of the Service Authorization Reference [ref:bedrock-authz].
- **No STS statement** is needed: `GetCallerIdentity` works without permissions [ref:sts-gci].
- Not included on purpose: `iam:PassRole` (the lab does not pass a data-access role), `bedrock:InvokeModelWithResponseStream` (the lab does not stream Bedrock), S3 bucket creation or deletion, and any `*:*` wildcard.

::: unverified To confirm on the first real run
(1) Whether the `project/*` resource is required for accounts that never created a Bedrock project — it is included because the Converse reference says so, but it was not exercised. (2) Whether Transcribe also needs `s3:GetObject` / `s3:PutObject` permissions from your identity beyond what the policy already grants (it grants both under the prefix). (3) Custom vocabularies: the code can pass a `vocabulary_name`; using one would need extra Transcribe permissions that are not in this policy.
:::

### Optional hardening {#policy-hardening}

Once the policy works, you can tighten it further and test again:

- add `"Condition": {"StringEquals": {"transcribe:OutputBucketName": "YOUR-LAB-BUCKET"}}` to `StartTranscriptionJob` (the condition key is supported by that action) [ref:transcribe-iam-actions];
- remove the Polly or Bedrock statements if you do not use those screens;
- remove `transcribe:StartStreamTranscription` if you only use batch.

## Step 5 — Configure the backend {#app-config}

Only these AWS keys exist in `backend/app/core/config.py` [ref:config]:

| Key | Default | Meaning |
|---|---|---|
| `AWS_REGION` | `ap-southeast-1` | Region of every AWS client |
| `AWS_PROFILE` | not set | Profile name from `~/.aws/config` (SSO, role or keys). Empty means the default chain |
| `AWS_S3_BUCKET` | not set | Bucket for Transcribe batch. **Required for batch**; without it the batch row stays **Not configured** |
| `AWS_S3_PREFIX` | `speech-ai-benchmark-lab/` | Key prefix for everything the lab writes. Keep it non-empty and keep it in sync with the IAM policy and lifecycle rule |
| `AWS_CLEANUP` | `true` | Delete the lab's S3 objects and the Transcribe job after each batch run |
| `BEDROCK_MODEL_ID` | `apac.amazon.nova-lite-v1:0` | Model or inference profile for Bedrock summaries |
| `ALLOW_CLOUD` | `true` | Master switch: `false` refuses every cloud call |

Example `backend/.env` section (no secrets in it):

```text
AWS_REGION=ap-southeast-1
AWS_PROFILE=speech-lab
AWS_S3_BUCKET=your-unique-lab-bucket-name
AWS_S3_PREFIX=speech-ai-benchmark-lab/
AWS_CLEANUP=true
BEDROCK_MODEL_ID=apac.amazon.nova-lite-v1:0
```

Install the cloud extras if you have not yet (`boto3` and `amazon-transcribe`), then restart the backend — settings and the AWS session are created once per process:

```powershell
cd backend
py -m uv pip install --python .venv/Scripts/python.exe -e ".[cloud]"
.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Bedrock model access {#bedrock-access}

::: vendor Model access as published by AWS (Bedrock User Guide, opened 2026-12-09)
Access to many Bedrock foundation models is enabled by default; in commercial regions most models are enabled on first use and there is no access request to submit on the **Model access** page. Models sold through AWS Marketplace need `aws-marketplace` permissions for the first, automatic subscription. **Amazon** models are not sold through AWS Marketplace and have no product key [ref:bedrock-model-access]. Nova Lite supports the Converse API and client-side tool calling, but not structured outputs [ref:bedrock-nova-lite].
:::

For the default `apac.amazon.nova-lite-v1:0` this means no Marketplace permission and no access form should be needed — but this has not been tried in the project. The lab's summarizer uses Converse with a forced tool call whose input schema is the summary schema, precisely because Nova has no native structured output [ref:summarizers-code].

To confirm the profile and its destination regions before the first call, an admin identity can run (this needs `bedrock:GetInferenceProfile`, which the lab policy deliberately does not grant) [ref:bedrock-ip-support]:

```powershell
aws bedrock get-inference-profile --region ap-southeast-1 --inference-profile-identifier apac.amazon.nova-lite-v1:0 --query "models[].modelArn" --profile your-admin-profile
```

If you change `BEDROCK_MODEL_ID` to another model, update the two Bedrock statements of the policy, and check whether that model needs Marketplace permissions or a use-case form (some Anthropic models do) [ref:bedrock-model-access].

## Amazon Transcribe: batch or streaming? {#transcribe-modes}

| | Batch (`aws-transcribe-batch`) | Streaming (`aws-transcribe-streaming`) |
|---|---|---|
| How | Upload WAV to S3 → start job → poll → read JSON from S3 | HTTP/2 event stream, 16-bit PCM sent in 100 ms pieces |
| Needs S3 | Yes (`AWS_S3_BUCKET`) | No |
| Speaker labels | Yes (Diarization screen, up to `max_speakers`, default 4) | Not used by the lab |
| Where in the app | File, Benchmark, Diarization | Live (true streaming); Benchmark (simulated real-time replay) |
| Latency | Includes S3 transfer and job queueing — not for live use | Partial results while you speak |
| Price (ap-southeast-1) | 0.0001 USD per second | 0.0001667 USD per second |

### Batch details {#transcribe-batch}

For each run the backend [ref:transcribe-code]:

1. uploads `s3://AWS_S3_BUCKET/AWS_S3_PREFIX<uuid>/input.wav`;
2. starts the job `sabl-<uuid>` with `LanguageCode=vi-VN`, the WAV sample rate, output to `.../output.json` in the same bucket, and the tag `created-by=speech-ai-benchmark-lab`;
3. polls `GetTranscriptionJob`, waiting 1 s and then up to 5 s between polls;
4. reads `output.json`, parses words, timestamps, confidences and speaker labels;
5. if `AWS_CLEANUP=true`, deletes both objects and the job — also when the job failed or was cancelled.

A batch audio file can be up to 4 hours (28,800 s) and 2 GB; the minimum is 500 ms [ref:transcribe-endpoints].

### Streaming details {#transcribe-streaming}

The streaming client is the official Python streaming SDK, fed with the same boto3 credentials (including SSO) through a small resolver [ref:transcribe-code]. Audio is sent as 16-bit little-endian PCM in 100 ms chunks, which matches AWS's advice to prefer PCM and to use 50–200 ms chunks [ref:transcribe-streaming]. In a benchmark the file is replayed at real-time speed, so **processing time is at least the audio duration by design** — compare streaming on latency, not on RTF.

## Amazon Polly (no Vietnamese) {#polly}

::: vendor Published by AWS (Languages in Amazon Polly, opened 2026-12-09)
The list of Polly languages does **not** include Vietnamese [ref:polly-languages].
:::

Polly is therefore an experimental Text-to-Speech module for other languages (for example English voices). The voice list in the app comes live from `DescribeVoices` in your region, so it only offers voices that exist there. Each request is limited by the app to 3,000 characters; the default engine is `standard` and the output MP3 [ref:polly-code]. Polly is never used in the speech-to-text benchmark.

## Step 6 — Connection checks in the app {#connection-checks}

Open [Model Management](/models) and click **Check (Kiểm tra)** on each AWS row. The checks never run paid inference, but they are real API calls [ref:models-api]:

| Row | What the backend does | What a success proves |
|---|---|---|
| `aws-transcribe-batch` | credentials present + `AWS_S3_BUCKET` set → STS `GetCallerIdentity` → `ListTranscriptionJobs(MaxResults=1)` → S3 `HeadBucket` | Credentials valid, Transcribe reachable and permitted in the region, bucket exists and is visible. Returns your account and ARN |
| `aws-transcribe-streaming` | `amazon-transcribe` installed + credentials → STS `GetCallerIdentity` | Credentials valid. It does **not** open a stream, so `StartStreamTranscription` permission is only tested by a real Live session |
| `summary-bedrock` | credentials present (local check, no network call) | Only that credentials exist. Model access and the policy are tested by the first real summary |
| `polly` | `DescribeVoices` (all pages) | Credentials, permission and region work; returns the number of voices |

The same checks from PowerShell, while the backend runs:

```powershell
"aws-transcribe-batch","aws-transcribe-streaming","summary-bedrock","polly" | ForEach-Object {
  Invoke-RestMethod -Method Post "http://127.0.0.1:8000/api/models/$_/health-check"
}
```

Then run one short real test per service you need, with 10–30 s of non-sensitive audio:

1. **Batch**: [File Transcription](/file) → Amazon Transcribe (batch) → confirm. Afterwards, check that nothing is left in the bucket (see [Cleanup](#cleanup-check)).
2. **Streaming**: [Live](/live) → Amazon Transcribe (streaming) → speak for 15 s → Stop.
3. **Bedrock**: [Summarization](/summary) → paste a short text → Amazon Bedrock → confirm.
4. **Polly**: [Text to Speech](/tts) → pick an English voice → a short sentence.

## Costs {#costs}

::: vendor Prices published by AWS (opened 2026-12-09)
**Transcribe, ap-southeast-1** (AWS Price List API, publication 2026-11-21): standard batch 0.0001 USD per second; standard streaming 0.0001667 USD per second [ref:pricelist-transcribe]. The pricing page states that standard usage is billed in one-second increments with no minimum, and lists a free tier of 60 minutes per month for 12 months from the first request [ref:transcribe-pricing]. **Bedrock Nova Lite, ap-southeast-1** (Price List API, publication 2026-12-04): input 0.000081 USD and output 0.000324 USD per 1,000 tokens, i.e. 0.081 / 0.324 USD per million [ref:pricelist-bedrock]. **Polly**, per million characters: Standard 4.00 USD, Neural 16.00 USD, Long-Form 100.00 USD, Generative 30.00 USD; the free tier includes 5 million Standard characters per month [ref:polly-pricing].
:::

The same figures are stored in `backend/configs/pricing.json` (`verified_at` 2026-12-09) and drive the **API cost** field and the [Cost estimate](/benchmark) tab [ref:pricing-json].

### Worked example {#cost-example}

| Scenario | Calculation | Cost |
|---|---|---|
| 1 hour, Transcribe batch | 3,600 s × 0.0001 | 0.36 USD |
| 1 hour, Transcribe streaming | 3,600 s × 0.0001667 | about 0.60 USD |
| Benchmark: 10-minute file, 3 repeats + 1 warm-up, batch | 4 runs × 600 s × 0.0001 | 0.24 USD |
| Bedrock summary, **assuming** 20,000 input and 1,000 output tokens | 0.02 × 0.081 + 0.001 × 0.324 | about 0.0019 USD |
| Polly, one 3,000-character request, Standard | 0.003 × 4.00 | 0.012 USD |

Note the benchmark row: **warm-up runs on cloud targets are billed too**. The Bedrock token counts are an assumption for illustration, not a measurement.

::: unverified Not verified
S3 storage and request charges were not checked; with cleanup on, objects live only for the duration of a job, so they are expected to be small. How geo cross-region inference requests are priced (by source region or otherwise) was not confirmed on the Bedrock pricing page, which did not render its Nova tables when opened. Free-tier eligibility depends on your account.
:::

```calculator
cost
```

## Cleanup {#cleanup}

### What the app deletes by itself {#cleanup-app}

With `AWS_CLEANUP=true` (default), after **every** batch run — successful, failed or cancelled — the backend deletes exactly two objects, `<prefix>/<uuid>/input.wav` and `<prefix>/<uuid>/output.json`, and the job `sabl-<uuid>` [ref:transcribe-code]. It never deletes anything else in the bucket and never deletes the bucket. Failures to delete are only logged as warnings.

Leftovers are possible when:

- `AWS_CLEANUP=false` (useful for debugging, but objects and job records stay);
- the backend process is killed while a job is running;
- a delete call fails (for example a missing permission).

Transcription job records that are not deleted are retained by Transcribe for 90 days [ref:transcribe-endpoints]. Streaming, Bedrock and Polly create no AWS resources. Results stored locally under `data/` are not affected by AWS cleanup.

### Check for leftovers {#cleanup-check}

```powershell
aws s3 ls "s3://$Bucket/speech-ai-benchmark-lab/" --recursive --profile speech-lab
aws transcribe list-transcription-jobs --region ap-southeast-1 --job-name-contains sabl- --profile speech-lab
```

### Remove leftovers {#cleanup-manual}

```powershell
aws s3 rm "s3://$Bucket/speech-ai-benchmark-lab/" --recursive --profile speech-lab
aws transcribe delete-transcription-job --region ap-southeast-1 --transcription-job-name sabl-REPLACE-WITH-JOB-ID --profile speech-lab
```

Both commands work with the lab policy (listing and deleting under the prefix, deleting `sabl-*` jobs).

### Remove everything you created for the lab {#cleanup-full}

When you stop using AWS with the lab, with an admin identity:

1. Empty and delete the bucket — only if it was created for the lab:

```powershell
aws s3 rb "s3://$Bucket" --force --profile your-admin-profile
```

2. Detach and delete the lab IAM policy, and delete the permission set or role created for it.
3. Remove `AWS_PROFILE` and `AWS_S3_BUCKET` from `backend/.env`, and run `aws sso logout`.
4. Check the billing console a day later to confirm no further charges.

## Troubleshooting {#troubleshooting}

| What you see | Likely cause | What to do |
|---|---|---|
| **Not configured**: `No AWS credentials found in provider chain` | No profile, no SSO login, no env vars | Set `AWS_PROFILE` and run `aws sso login`, then restart the backend |
| `AWS credentials error: ... profile ... could not be found` | `AWS_PROFILE` name does not exist in `~/.aws/config` | Fix the name; `aws configure list-profiles` shows the existing ones |
| `boto3 not installed` / `amazon-transcribe SDK not installed` | Cloud extras missing | `py -m uv pip install --python .venv/Scripts/python.exe -e ".[cloud]"` |
| Check fails with token expired / `UnauthorizedSSOToken` | SSO session ended | `aws sso login --profile speech-lab`; restart the backend if it persists |
| Batch row **Not configured**: `AWS_S3_BUCKET not set` | Bucket missing in `.env` | Set it and restart |
| Batch check: `AccessDenied` on `ListTranscriptionJobs` or 403 on `HeadBucket` | Policy not attached, wrong bucket name in the policy, or bucket in another account | Compare the policy ARNs with `.env`; check the identity returned by STS |
| Batch check: 404 on `HeadBucket` | Bucket name wrong or bucket deleted | Fix `AWS_S3_BUCKET` |
| Job `FAILED` with a reason mentioning S3 | Transcribe cannot read the input or write the output | Check the bucket region and the S3 statements; avoid customer-managed KMS keys or add KMS permissions |
| Bedrock `AccessDeniedException` | Policy missing a resource (profile, model, project) or model access not active | Compare with the [policy](#policy-json); see [Bedrock model access](#bedrock-access) |
| Bedrock `ValidationException` about the model id | Model id not callable in this region (for example in-region id in Singapore) | Use the inference profile id `apac.amazon.nova-lite-v1:0` |
| Streaming `LimitExceededException` | Concurrent stream quota (25 by default) or session duration reached | Retry later, reduce parallel sessions [ref:transcribe-streaming] |
| Polly shows no Vietnamese voice | Polly has no Vietnamese | Expected; use another language [ref:polly-languages] |

## Checklist {#checklist}

- [ ] The backend identity uses short-lived credentials (SSO or role), not root and not AdministratorAccess
- [ ] `aws sts get-caller-identity --profile ...` shows the expected role
- [ ] `AWS_REGION=ap-southeast-1` (or another region checked for `vi-VN` batch/streaming and Bedrock)
- [ ] Private bucket in the same region, Block Public Access on, optional lifecycle rule on the prefix
- [ ] Lab IAM policy attached, with your bucket, account id and region filled in
- [ ] `backend/.env` contains `AWS_PROFILE`, `AWS_S3_BUCKET` and no secrets; backend restarted
- [ ] **Check** succeeds for batch, streaming and Polly; first real Bedrock summary succeeds
- [ ] After the first batch test, no objects remain under the prefix and no `sabl-*` job remains
- [ ] Billing alert set in the AWS account
