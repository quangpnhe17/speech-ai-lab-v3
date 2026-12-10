---
title: AWS Speech & Generative AI
description: Amazon Transcribe (speech to text), Amazon Polly (text to speech) and Amazon Bedrock (foundation models): how they work, languages, limits, pricing, IAM, Regions and how this project calls them (not yet tested because no credentials were available).
---

## Overview {#overview}

AWS (Amazon Web Services) offers three services that the Speech AI Benchmark Lab integrates. They are often lumped together as "AWS AI", but they do three completely different jobs:

| Service | Direction | Input → output | Role in this project |
|---|---|---|---|
| **Amazon Transcribe** | Speech to Text (STT, speech recognition) | Audio → text with timestamps | A "Recognition technology" compared with Parakeet, PhoWhisper and Gemini; speaker labels for the Speaker Diarization screen |
| **Amazon Polly** | Text to Speech (TTS, speech synthesis) | Text → audio | The Text to Speech screen; **not** part of the ASR benchmark |
| **Amazon Bedrock** | Service for using Foundation Models (FMs) | Text (and other data, depending on the model) → text | Transcript summarization (default model `apac.amazon.nova-lite-v1:0`) |

All three are **managed services**: you send a request to an API, AWS runs the model on its infrastructure and bills you for usage. You **cannot** download a checkpoint (model weights file) of Transcribe or Polly the way you download Parakeet, you do not know the architecture or version running behind the API, and results can change when AWS updates the service. The Transcribe provider says so explicitly: `model_version = "managed service (version not exposed)"` [ref:project-transcribe].

::: warning Not tested against real AWS
Every AWS integration in this project (Transcribe batch, Transcribe streaming, Transcribe speaker labels, Bedrock, Polly) **has been written but never run against a real AWS account** because no credentials were available. `docs/BENCHMARK_REPORT.md` lists them as BLOCKED [ref:project-report]. This chapter therefore contains **no** measured WER, latency or cost for AWS; every AWS number below is vendor-published information or arithmetic on unit prices.
:::

## What problem does it solve? {#problem}

Running a speech AI system yourself means GPUs, model management, library upgrades, monitoring and scaling when load grows. These three services solve that by renting capability instead:

- **Transcribe** turns audio into text without downloading or operating an ASR model, with word timestamps, punctuation, speaker partitioning, custom vocabularies and a real-time streaming mode.
- **Polly** reads text aloud in many voices and audio formats, for announcements, audio learning content and voice assistants.
- **Bedrock** lets you call many foundation models (Amazon's and other providers') through one API, without hosting an LLM. The project uses it to summarize discussion transcripts.

In exchange you accept that data (audio, text) leaves your machine, that you depend on the network, that cost scales with usage, that account quotas apply, and that AWS decides which languages and features are supported.

## Simple explanation {#simple}

::: basic
Picture a service office with three counters:

- **The Transcribe counter** takes a recording and returns a written transcript. You can hand it over in two ways: **drop off the whole file** (batch) — you put the file in a "mailbox", Amazon S3 (AWS's file storage service), and the counter puts the transcript back into the mailbox when done; or **read it over the phone** (streaming) — the counter writes as you speak and reads the text back almost immediately.
- **The Polly counter** does the opposite: you give it text, it reads it aloud and returns an audio file. This counter **has no Vietnamese voice** (checked on 2026-12-09).
- **The Bedrock counter** hosts several "language experts" (foundation models — large AI models pre-trained for many tasks). You hand over a transcript and ask "please summarize", and an expert returns a summary.

What matters for app users:

1. The three counters do different jobs. Polly does not recognize speech, so it **never** appears in the recognition accuracy comparison (ASR benchmark).
2. Every use **costs money**: per minute of audio (Transcribe), per character (Polly) or per token (Bedrock). That is why the app always asks for confirmation before sending data to the cloud.
3. Data is sent to AWS servers. For classroom or meeting recordings you need the consent of the people recorded.
4. In this project, the AWS features **have not been tried for real** yet, because no AWS account was configured.
:::

## Architecture {#architecture}

The diagram shows how the project's backend (FastAPI) talks to each AWS service. All calls originate in the backend; the browser never receives access keys [ref:project-aws-common].

```mermaid
flowchart LR
  UI["Browser - Vue 3"] -->|"REST / WebSocket"| BE["FastAPI backend"]
  BE --> CRED["Standard credential chain: env, ~/.aws, SSO, role"]
  BE -->|"PutObject / GetObject / DeleteObject"| S3[("Amazon S3 - AWS_S3_BUCKET")]
  BE -->|"StartTranscriptionJob, GetTranscriptionJob"| TRB["Transcribe batch"]
  TRB -->|"reads input.wav, writes output.json"| S3
  BE -->|"HTTP/2 event stream, PCM 16 kHz"| TRS["Transcribe streaming"]
  BE -->|"Converse"| BR["Bedrock runtime - apac.amazon.nova-lite-v1:0"]
  BE -->|"DescribeVoices, SynthesizeSpeech"| PO["Amazon Polly"]
```

The lifecycle of one Transcribe batch job, in the exact order used by `AwsTranscribeBatchProvider._run` [ref:project-transcribe]:

```mermaid
sequenceDiagram
  participant B as Backend
  participant S as Amazon S3
  participant T as Transcribe
  B->>S: PutObject prefix/run_id/input.wav
  B->>T: StartTranscriptionJob sabl-run_id, vi-VN
  loop Poll, wait 1 s growing to 5 s
    B->>T: GetTranscriptionJob
    T-->>B: QUEUED / IN_PROGRESS / COMPLETED / FAILED
  end
  T->>S: write prefix/run_id/output.json
  B->>S: GetObject output.json
  B->>S: DeleteObject input.wav, output.json when AWS_CLEANUP=true
  B->>T: DeleteTranscriptionJob
```

## How it works {#how-it-works}

### Amazon Transcribe: a managed ASR service {#transcribe}

Transcribe is an ASR (Automatic Speech Recognition) service operated by AWS. It has two main modes that differ in protocol, latency, price and features:

| Aspect | Batch | Streaming |
|---|---|---|
| Input | A file stored in Amazon S3 | An audio stream sent in real time |
| Protocol | REST API (`StartTranscriptionJob`, `GetTranscriptionJob`) | Bidirectional HTTP/2 or WebSocket [ref:aws-tr-stream-api] |
| Audio formats | `mp3, mp4, wav, flac, ogg, amr, webm, m4a` [ref:aws-tr-job] | FLAC, Opus in Ogg, 16-bit little-endian PCM (not WAV) [ref:aws-tr-streaming] |
| Result | One JSON file when the job finishes | A sequence of partial/final events |
| Standard price (US East, as of 2026-12-09) | USD 0.006 per minute | USD 0.01 per minute |

::: vendor Vietnamese support (verified on 2026-12-09)
The Transcribe language table lists `vi-VN` with **Data input = batch, streaming**, so Vietnamese is supported in both modes. In the same table, for `vi-VN`: transcribing numbers is batch only; custom language models, redaction and Call Analytics are "no" [ref:aws-tr-languages]. Speaker diarization and custom vocabularies are not flagged as language-specific features and are available in both batch and streaming [ref:aws-tr-features]. The streaming API's `LanguageCode` values also include `vi-VN` [ref:aws-tr-stream-api].
:::

**Region.** According to the AWS endpoint page (checked 2026-12-09), `ap-southeast-1` (Singapore) — the project's default `AWS_REGION` — has both the batch endpoint `transcribe.ap-southeast-1.amazonaws.com` and the streaming endpoint `transcribestreaming.ap-southeast-1.amazonaws.com` [ref:aws-tr-quotas]. An asterisk in the language table marks languages whose streaming is unavailable in some Regions (for example Tokyo, Malaysia, Thailand); `vi-VN` carries **no** asterisk [ref:aws-tr-languages].

### Transcribe batch: S3 and the job lifecycle {#transcribe-batch}

Batch is asynchronous:

1. Put the audio file in an S3 bucket you own.
2. Call `StartTranscriptionJob` with a unique job name, the language, the file URI and the output location.
3. The job moves through `QUEUED | IN_PROGRESS | FAILED | COMPLETED` [ref:aws-tr-job]. On `FAILED`, `FailureReason` explains why (wrong format, wrong sample rate, file too large…).
4. Read the JSON result: `results.transcripts` (full text), `results.items` (each word or punctuation mark with `start_time`, `end_time`, `confidence`) and, if speaker partitioning is on, `speaker_label`.

The project's real code that creates the job [ref:project-transcribe]:

```python
# backend/app/providers/stt/aws_transcribe.py — AwsTranscribeBatchProvider._run
settings = {}
if options.diarization:
    settings = {"ShowSpeakerLabels": True, "MaxSpeakerLabels": int(options.max_speakers or 4)}
vocab = options.extra.get("vocabulary_name")
if vocab:
    settings["VocabularyName"] = vocab
kwargs = dict(TranscriptionJobName=job_name, LanguageCode=LANGUAGE_CODE,
              Media={"MediaFileUri": f"s3://{s.aws_s3_bucket}/{in_key}"}, MediaFormat="wav",
              MediaSampleRateHertz=sr, OutputBucketName=s.aws_s3_bucket, OutputKey=out_key,
              Tags=[{"Key": "created-by", "Value": "speech-ai-benchmark-lab"}])
if settings:
    kwargs["Settings"] = settings
tr.start_transcription_job(**kwargs)
```

The backend then polls with backoff: wait 1 second, multiply by 1.5 each time, cap at 5 seconds, and allow cancellation. When done and `AWS_CLEANUP=true` (default), the backend deletes **only** the two objects under that run's own prefix (`input.wav`, `output.json`) and the job itself — it never touches other data in the bucket [ref:project-transcribe].

::: vendor Batch limits (service quotas, as of 2026-12-09)
Maximum file length 28,800 seconds (8 hours), maximum file size 2 GB, minimum duration 500 ms — these three are not adjustable. Default concurrent jobs 250 and `StartTranscriptionJob` 25 per second — adjustable through Service Quotas. Job records are kept for 90 days [ref:aws-tr-quotas].
:::

### Transcribe streaming: HTTP/2 or WebSocket {#transcribe-streaming}

`StartStreamTranscription` opens **a bidirectional HTTP/2 or WebSocket stream**: audio flows up while results flow down continuously [ref:aws-tr-stream-api]. AWS recommends the SDKs; for Python that is the `amazon-transcribe` library (Python Streaming SDK) — the AWS CLI and the PHP SDK do not support streaming [ref:aws-tr-languages].

Results come as **partial results**: Transcribe splits the stream into "natural speech segments" (a pause or a change of speaker), keeps sending provisional results with `IsPartial = true`, then one final result with `IsPartial = false` per segment [ref:aws-tr-partial]. The optional *partial-result stabilization* (`low | medium | high`) locks earlier words to reduce display latency, at a possible small cost in accuracy.

::: vendor Streaming recommendations and limits (as of 2026-12-09)
- Audio chunks should be 50–200 ms long and uniform in size; for PCM: `chunk_size_in_bytes = chunk_ms / 1000 × sample_rate × 2`. Prefer 16,000 Hz; when nobody speaks, keep sending silence (zero bytes) rather than stopping [ref:aws-tr-streaming].
- Valid sample rates are 8,000–48,000 Hz [ref:aws-tr-stream-api].
- Default 25 concurrent streams (HTTP/2 + WebSocket) per Region, adjustable [ref:aws-tr-quotas].
- There is a hard limit on session duration; exceeding it returns `LimitExceededException` and you must open a new session [ref:aws-tr-streaming]. If the connection drops, you can reconnect with the same `SessionId` for up to 35 seconds, or longer with `SessionResumeWindow` (1–300 minutes) [ref:aws-tr-stream-api].
:::

::: unverified Maximum duration of one streaming session
The documentation pages opened on 2026-12-09 only say it is a hard limit that cannot be raised; none states the number. This chapter does not quote a value to avoid being wrong.
:::

The project wraps the SDK in `AwsStreamingSession` [ref:project-transcribe]:

```python
# backend/app/providers/stt/aws_transcribe.py — AwsStreamingSession.start
client = TranscribeStreamingClient(region=get_settings().aws_region,
                                   credential_resolver=_BotoCredentialResolver())
self._stream = await client.start_stream_transcription(
    language_code=LANGUAGE_CODE, media_sample_rate_hz=self.sr, media_encoding="pcm")
self._reader = asyncio.create_task(self._read())
```

`_read()` iterates over `TranscriptEvent`s, classifies each result as `partial` or `final` from `res.is_partial`, and takes word timestamps only from final results. `_BotoCredentialResolver` bridges credentials from boto3's standard chain (including `AWS_PROFILE` and SSO) into the streaming SDK.

### Diarization, custom vocabulary and timestamps {#transcribe-features}

**Speaker diarization** (AWS calls it *speaker partitioning*): in batch it is enabled with `ShowSpeakerLabels=true` and **requires** `MaxSpeakerLabels` in the range 2–30 [ref:aws-tr-settings]. Up to 30 speakers, labelled `spk_0` … `spk_29` [ref:aws-tr-diarization]. If the audio has more speakers than `MaxSpeakerLabels`, several people are merged into one label. In streaming it is enabled with `ShowSpeakerLabel`. Labels are **anonymous**: `spk_0` is not "Ms. Lan" — Transcribe does not identify people.

The project uses `MaxSpeakerLabels = max_speakers or 4` and, when the JSON has no `audio_segments`, groups consecutive words of the same speaker into turns (gap ≤ 1.5 s) [ref:project-transcribe].

**Custom vocabularies** help with proper names, jargon and acronyms. Up to 100 vocabularies per account, 50 KB per file, 256 characters per entry; a vocabulary must be created **in the same Region** as the job; the list format is being deprecated in favour of the table format [ref:aws-tr-vocab]. The project only passes `VocabularyName` when `options.extra["vocabulary_name"]` is set; there is no UI for creating vocabularies.

**Timestamps**: batch returns `start_time`/`end_time` per word; streaming returns `StartTime`/`EndTime` per segment and per item. Punctuation marks are separate items of type `punctuation`; the project's parser attaches them to the preceding word [ref:project-transcribe].

### IAM, Region and cost of Transcribe {#transcribe-iam-region}

**IAM** (Identity and Access Management) decides who may call which API. AWS states that a role calling Transcribe must be able to access the S3 bucket — the official examples grant `s3:GetObject` and `s3:ListBucket` on the input bucket and `s3:PutObject` on the output bucket [ref:aws-tr-iam].

From the calls in the code, the minimum permissions the project needs can be derived as follows. This is **derived from the code, not tested against a real account**:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    { "Effect": "Allow",
      "Action": ["transcribe:StartTranscriptionJob", "transcribe:GetTranscriptionJob",
                 "transcribe:DeleteTranscriptionJob", "transcribe:ListTranscriptionJobs",
                 "transcribe:StartStreamTranscription"],
      "Resource": "*" },
    { "Effect": "Allow",
      "Action": ["s3:PutObject", "s3:GetObject", "s3:DeleteObject"],
      "Resource": "arn:aws:s3:::amzn-s3-demo-bucket/speech-ai-benchmark-lab/*" },
    { "Effect": "Allow", "Action": ["s3:ListBucket"],
      "Resource": "arn:aws:s3:::amzn-s3-demo-bucket" },
    { "Effect": "Allow", "Action": ["bedrock:InvokeModel"], "Resource": "*" },
    { "Effect": "Allow", "Action": ["polly:DescribeVoices", "polly:SynthesizeSpeech"], "Resource": "*" }
  ]
}
```

`s3:ListBucket` is there because the project's health check calls `HeadBucket`; `ListTranscriptionJobs` is used by the health check; `bedrock:InvokeModel` is the permission AWS requires for the `Converse` operation [ref:aws-br-converse]. Replace `amzn-s3-demo-bucket` with your bucket and narrow `Resource` where possible.

::: vendor Transcribe pricing (as of 2026-12-09)
The pricing page lists the standard rates in US East: batch **USD 0.006 per minute**, streaming **USD 0.01 per minute**; billed per second, **no minimum**. Free tier: 60 minutes per month for the first 12 months [ref:aws-tr-pricing]. `backend/configs/pricing.json` records per-second prices for `ap-southeast-1`: batch USD 0.0001 per second, streaming USD 0.0001667 per second (from the AWS Price List API on the same day) [ref:project-pricing]. The price list has volume tiers; this chapter uses only the first tier.
:::

### Amazon Polly: speech synthesis {#polly}

Polly takes text (or SSML) and returns an audio stream (MP3, OGG Vorbis or PCM). The key concepts:

- **Voice**: each voice has an `Id`, a language, a gender and the list of engines it supports. `DescribeVoices` lists the available voices.
- **Engine**: Polly has four engines — **Standard, Neural, Long-form, Generative** [ref:aws-polly-engines]. Generative is Polly's largest TTS model: a transformer of about a billion parameters produces "speech codes", and a convolution-based decoder turns them into waveforms in a streamable way [ref:aws-polly-generative].
- **SSML** (Speech Synthesis Markup Language): tags that control delivery such as `<break>`, `<prosody>`, `<say-as>`, `<phoneme>`. Support differs by engine — for example `<emphasis>` and `<amazon:effect name="whispered">` are not available for Neural, Long-form or Generative [ref:aws-polly-ssml]; a `<break>` can last at most 10 seconds [ref:aws-polly-limits].

::: vendor Polly does not support Vietnamese (verified on 2026-12-09)
Polly's language page lists 41 language codes/variants (from `arb`, `cmn-CN`, `en-US` to `cy-GB`); **there is no `vi-VN`** or any Vietnamese variant [ref:aws-polly-languages]. The project's Text to Speech screen therefore only makes sense for English or the listed languages; reading Vietnamese text with an English voice produces wrong pronunciation.
:::

::: vendor Polly limits and pricing (as of 2026-12-09)
- `SynthesizeSpeech`: at most 3,000 billed characters (6,000 total; SSML tags are not billed); output audio is capped at 10 minutes. Longer text uses the asynchronous `StartSpeechSynthesisTask` (up to 100,000 billed characters) [ref:aws-polly-limits].
- Default `SynthesizeSpeech` rates: Standard 80 TPS; Neural, Long-form and Generative 8 TPS [ref:aws-polly-endpoints].
- Price per 1 million characters: Standard USD 4, Neural USD 16, Generative USD 30, Long-Form USD 100 [ref:aws-polly-pricing].
- `ap-southeast-1` has a Polly endpoint [ref:aws-polly-endpoints] and is among the Regions with Generative voices [ref:aws-polly-generative].
:::

The project calls Polly like this [ref:project-polly]:

```python
# backend/app/providers/tts/polly.py — synthesize
MAX_CHARS = 3000  # SynthesizeSpeech limit for plain text (billed characters)
...
r = aws_common.client("polly").synthesize_speech(Text=text, VoiceId=voice_id, Engine=engine,
                                                 OutputFormat=output_format)
audio = r["AudioStream"].read()
```

The module sends plain text only (it does not set `TextType="ssml"`), limits input to 3,000 characters to match the quota, and lists voices live from `DescribeVoices` (following `NextToken`), so the UI only offers voices that really exist in the configured Region. Billed characters come from the response field `RequestCharacters`.

### Amazon Bedrock: foundation models as a service {#bedrock}

Bedrock is a **managed inference** service for foundation models: you choose a model by `modelId`, send a request to the `bedrock-runtime` endpoint, and AWS runs the model and returns the result with token usage. You do not manage GPUs or download weights.

**Model access.** According to the current documentation, most serverless models are enabled by default in commercial Regions when the account has the right AWS Marketplace permissions; the first call to a third-party model starts the subscription automatically. Amazon's own models (such as Nova) are not sold through AWS Marketplace. Some Anthropic models (earlier than Claude Opus 4.7) still require a "First Time Use" form [ref:aws-br-access].

### Converse vs InvokeModel {#converse-vs-invoke}

| | `InvokeModel` | `Converse` |
|---|---|---|
| Request body | Model-specific format (hand-built JSON body) | Common structure: `messages`, `system`, `inferenceConfig`, `toolConfig` |
| Switching models | Usually requires changing the body-building code | Changing `modelId` is enough if the model supports messages |
| Tool use, guardrails | Model-dependent | Supported through the same API |
| Streaming | `InvokeModelWithResponseStream` | `ConverseStream` |
| IAM permission | `bedrock:InvokeModel` | `bedrock:InvokeModel` (Converse), `bedrock:InvokeModelWithResponseStream` (ConverseStream) |

AWS describes Converse as a consistent API for every model that supports messages — "write code once and use it with different models" [ref:aws-br-converse]. The project uses Converse so that `BEDROCK_MODEL_ID` can change without code changes.

### `apac.*` inference profiles and Regions {#inference-profiles}

Some models do not run "in-Region" everywhere and must be called through a **cross-Region inference profile**. A profile with a geographic prefix (`us.`, `eu.`, `apac.`) routes requests to a Region within that geography; a `global.` profile may route to any commercial Region [ref:aws-br-profiles].

::: vendor Nova Lite from ap-southeast-1 (verified on 2026-12-09)
The Nova Lite model card shows that `ap-southeast-1` does **not** support In-Region but does support Geo. The APAC profile ID is `apac.amazon.nova-lite-v1:0`; called from `ap-southeast-1` it may route to Tokyo, Seoul, Osaka, Mumbai, Singapore and Sydney. Nova Lite has no Global profile. The model takes text, images and video; outputs text; has a 300K-token context window and up to 10K output tokens; supports Converse, Invoke, client-side tool calling and Guardrails, but does **not** support the Structured outputs feature [ref:aws-br-nova-lite].
:::

On cost and data: cross-Region inference has no extra routing charge; the price is that of the **Region you call from** (the source Region); data stays on the AWS network and is encrypted in transit between Regions; CloudTrail logs the request in the source Region, with `additionalEventData.inferenceRegion` showing where it was processed [ref:aws-br-cris]. For data-residency requirements, understand that audio-derived transcripts may be processed in another APAC Region, not only in Singapore.

### Structured output, summarization and Guardrails {#structured-output}

Bedrock has a **Structured outputs** feature that constrains responses to a JSON schema (`outputConfig.textFormat` in Converse) or to tools declared with `strict: true` [ref:aws-br-structured]. Nova Lite, however, does **not** support it [ref:aws-br-nova-lite]. The project therefore takes another route: it declares a tool named `save_summary` whose `inputSchema` is the summary's JSON schema and **forces the model to call that tool** with `toolChoice: {"tool": ...}`. This specific-tool choice is only supported by Anthropic Claude 3 and Amazon Nova models [ref:aws-br-toolchoice].

```python
# backend/app/providers/summarization/summarizers.py — BedrockSummarizer._converse
kw = dict(modelId=model, messages=messages, system=[{"text": SYSTEM_PROMPT}],
          inferenceConfig={"temperature": 0.2, "maxTokens": 4096})
if tool:
    kw["toolConfig"] = {"tools": [{"toolSpec": {"name": "save_summary", "description": "Lưu bản tóm tắt",
                                                "inputSchema": {"json": _schema()}}}],
                        "toolChoice": {"tool": {"name": "save_summary"}}}
return aws_common.client("bedrock-runtime").converse(**kw)
```

The `toolUse.input` result is validated again with Pydantic (`MeetingSummary`: topic, overview, key points, differing opinions, agreements, conclusion, next actions, open issues). If the model does not call the tool, the code looks for a JSON block in the returned text; on a schema mismatch it raises `invalid_model_output` instead of storing a broken result [ref:project-summarizers]. Note that tool use generally does **not** guarantee schema compliance the way constrained decoding does, so the Pydantic check is necessary.

Transcripts longer than 60,000 characters are summarized **hierarchically** (map-reduce): split into parts of about 20,000 characters at sentence boundaries, summarize each part into notes, then summarize the notes [ref:project-summarizers]. The system prompt requires using only information present in the transcript and leaving absent sections empty.

**Guardrails** are configurable filters on FM inputs and outputs: content filters, denied topics, word filters, sensitive information filters (block or mask PII), contextual grounding checks and Automated Reasoning checks; they are applied inside an inference call or through the `ApplyGuardrail` API [ref:aws-br-guardrails]. For Vietnamese: content filters, denied topics and contextual grounding in the Standard tier, plus sensitive information filters, are "Optimized and supported"; the Classic tier only covers English, French and Spanish; word filters only support English, French and Spanish [ref:aws-br-guardrails-lang]. **The project does not use Guardrails today** (there is no `guardrailConfig` in the code); for classroom transcripts containing pupils' names or phone numbers, a sensitive information filter is a candidate worth considering.

## Worked example {#example}

Suppose a school wants to transcribe **a 45-minute lesson** and summarize it. The figures below use unit prices verified on 2026-12-09; they are **calculations**, not measured costs.

**1. Transcribe batch.** 45 minutes = 2,700 seconds. Cost = 2,700 × 0.0001 = **USD 0.27**. A 16 kHz mono 16-bit WAV is 32,000 bytes per second → about 86.4 MB uploaded to S3, far below the 2 GB limit.

**2. Transcribe streaming** (if the lesson is transcribed live): 2,700 × 0.0001667 ≈ **USD 0.45**.

**3. Monthly scale.** 100 audio hours per month: batch 100 × 0.36 = **USD 36**, streaming 100 × 0.60 = **USD 60** — matching the cost table in section 4 of `BENCHMARK_REPORT.md` [ref:project-report].

**4. Summarizing with Nova Lite via `apac.*` from ap-southeast-1.** Unit prices: USD 0.081 per 1 million input tokens, USD 0.324 per 1 million output tokens [ref:aws-br-pricelist].

::: unverified Token count of a Vietnamese transcript
The project has not measured Nova Lite token counts for a 45-minute Vietnamese transcript. Illustrative assumption: 20,000 input tokens and 1,000 output tokens. Then cost ≈ 20,000 × 0.081 / 10⁶ + 1,000 × 0.324 / 10⁶ ≈ 0.0016 + 0.0003 ≈ **USD 0.002**. The real figure depends on the tokenizer and transcript length; the Summarization screen shows actual token usage when run.
:::

**5. Polly.** Reading a 3,000-character English announcement: Standard 3,000 × 4 / 10⁶ = **USD 0.012**; Neural USD 0.048; Generative USD 0.09.

The general formula for audio-based API cost:

$$
C_{\text{month}} = H_{\text{audio}} \times 3600 \times p_{\text{second}}
$$

where $H_{\text{audio}}$ is audio hours per month and $p_{\text{second}}$ is the per-second unit price. Try it with the cost calculator (it has no built-in prices; enter the price per audio hour, for example 0.36 for Transcribe batch):

```calculator
cost
```

::: tip API fees are not the whole cost
With AWS there is also S3 storage (the project deletes its files after each job when `AWS_CLEANUP=true`), data transfer and the engineering time to set up IAM. Conversely, "self-hosting has no API fee" does not mean free either — see [Benchmark & Evaluation](/knowledge/benchmark-evaluation).
:::

## Deep dive {#deep-dive}

::: technical
**Batch latency has several components.** With Transcribe batch, the time you wait is:

$$
T_{\text{batch}} = T_{\text{S3 upload}} + T_{\text{queue}} + T_{\text{processing}} + T_{\text{poll}} + T_{\text{download}}
$$

The project records `upload_s` and `job_s` separately in the result's `usage`, so a real run can separate upload time from job time. The poll loop starts at 1 second and grows by 1.5× up to a 5-second ceiling, so the result can arrive a few seconds after the job completes; for short files this fixed overhead dominates. That is why the batch provider notes "not suitable for live use", and why its RTF is not directly comparable with a local model running in the same process. The quota table also mentions *job queueing* — jobs can sit in `QUEUED` when the concurrency limit is exceeded [ref:aws-tr-quotas].

**Streaming in a benchmark is a "simulated real-time replay".** When a file is benchmarked with `aws-transcribe-streaming`, the provider slices the PCM audio into 100 ms packets (inside AWS's recommended 50–200 ms range) and sleeps `0.1 / realtime_factor` between packets. With `realtime_factor = 1`, processing time is always ≥ audio duration, so RTF ≈ 1 is **by design**, not a sign of a slow service. The meaningful metrics in this mode are `time_to_first_partial_s` and the latency of final results. Billing follows the streamed audio duration, so the project records `billed_seconds = ceil(duration)`.

**Live sessions with real streaming.** On the Live Transcription screen, choosing Transcribe streaming runs the recording session in `native_streaming` mode: every PCM frame received from the browser is forwarded straight to `AwsStreamingSession.send`. When the user pauses, the code **closes** the stream (the code comment says: avoid billing and stream timeout while paused), and on resume it opens a new stream and adds `_stream_offset` to timestamps to keep absolute times. This deviates from AWS's "send silence when nobody speaks" recommendation on purpose: the goal is not to pay for paused time. The full pipeline is described in [Real-time Speech Processing](/knowledge/realtime-speech#architecture).

**Parsing batch JSON.** `parse_transcribe_json` reads `results.items`: `punctuation` items are attached to the previous word; each word gets `start`, `end`, `confidence` and `speaker` if a `speaker_label` exists. If the JSON contains `audio_segments`, they become segments; otherwise `group_words_into_turns` merges words of the same speaker separated by ≤ 1.5 s. This output feeds the Speaker Diarization screen when the Amazon Transcribe engine is selected.

**Retries and timeouts.** Every boto3 client created by `aws_common.client()` uses `retries={"max_attempts": 3, "mode": "standard"}`, `connect_timeout=10`, `read_timeout=120`. Credentials only come from the standard chain (environment variables, `~/.aws`, SSO, role), optionally narrowed by `AWS_PROFILE`; the frontend never sends or receives keys [ref:project-aws-common]. A streaming `LimitExceededException` should be handled with exponential backoff [ref:aws-tr-streaming]; the current code reports the error to the recording session instead of reopening the stream automatically.

**Health checks cost no inference.** The batch `health_check()` calls `GetCallerIdentity` (STS), `ListTranscriptionJobs(MaxResults=1)` and `HeadBucket`; streaming only checks credentials. The "Check" button in Model Management therefore validates configuration without sending audio.

**Choosing a Bedrock model: trade-offs.** Nova Lite is cheap (USD 0.081 / 0.324 per million tokens in ap-southeast-1) and its 300K-token context fits long transcripts; but it lacks Structured outputs, so the project relies on a forced tool plus Pydantic validation. `pricing.json` also lists Claude Haiku 4.5 through a `global.` profile at USD 1 / 5 per million tokens — roughly 12–15 times more expensive, and a `global.` profile may route requests to any commercial Region, i.e. outside APAC [ref:project-pricing] [ref:aws-br-profiles]. That model has not been tried in the project. With classroom data, decide on data policy first and price second.

**Managed services and reproducibility.** Because the model version is not exposed, a Transcribe benchmark run today and three months later can give different WER without any change on your side. The project stores `model = "amazon-transcribe/vi-VN"` together with the run time; when comparing history, treat differences between two dates as possibly caused by service changes.
:::

## Advantages {#advantages}

- **No GPU or model management**: no checkpoints to download, no CUDA, VRAM or library upgrades to worry about.
- **Vietnamese in both batch and streaming** on Transcribe, with word timestamps, punctuation, diarization up to 30 speakers and custom vocabularies.
- **Real streaming** with partial/final results handled by the service, unlike the chunk-based mode of local models.
- **One Bedrock API for many models**: change `BEDROCK_MODEL_ID` to try another model; Guardrails, prompt caching and cross-Region inference are available.
- **Quotas and scaling handled by AWS**: 250 concurrent batch jobs and 25 streams by default (both adjustable).
- **Pay per use**: no fixed cost when idle; Transcribe is billed per second with no minimum.

## Limitations {#limitations}

- **Not tested in this project**: no measured WER, latency or cost for any AWS service [ref:project-report].
- **Data leaves the machine**: classroom audio is uploaded to S3 and processed in an AWS Region (with an `apac.*` profile, possibly another APAC Region).
- **Batch is unusable for live**: it needs S3 and involves queueing and polling.
- **Polly has no Vietnamese**; Generative/Long-form have low TPS (8) and much higher prices.
- **Nova Lite has no Structured outputs**; tool use can still violate the schema, so validation is required.
- **Some Transcribe features are missing for `vi-VN`**: custom language models, PII redaction, Call Analytics; number transcription is batch only [ref:aws-tr-languages].
- **Opaque model versions**: benchmarks are hard to reproduce over time.
- **Cost grows linearly with volume**, unlike self-hosting where cost is roughly fixed by hardware.

## Common misconceptions {#misconceptions}

| Misconception | Reality |
|---|---|
| "Polly also recognizes speech, so it belongs in the ASR benchmark." | Polly is TTS (text → speech). The ASR benchmark only contains STT; Polly never appears in it. |
| "Bedrock is a model." | Bedrock is a service offering many foundation models; the concrete model is chosen by `modelId` or an inference profile. |
| "With AWS I can download the model and run it offline." | Transcribe and Polly are managed services; there is no checkpoint to download. Some Bedrock models have open-weight releases elsewhere, but what you call on Bedrock is still a service. |
| "If `vi-VN` is listed, every Transcribe feature works for Vietnamese." | Check each column of the language table; redaction and custom language models are "no" for `vi-VN`, for example. |
| "Diarization tells you who is speaking." | It only gives anonymous labels `spk_0`, `spk_1`…; attaching real names is a different task (speaker identification). |
| "An `apac.*` profile means the data stays in Singapore." | The request may be processed in any destination Region of the profile; the prefix alone is not enough to know where [ref:aws-br-profiles]. |
| "Streaming has RTF ≈ 1 in the benchmark, so Transcribe is slow." | The benchmark deliberately replays audio in real time; RTF ≈ 1 is by design. |
| "With no minimum charge, 10-second chunks and a 30-minute file cost the same." | True for the per-second price, but call count, latency and quality at chunk boundaries differ. |

## In this lab {#in-this-lab}

**Where it appears in the app:**

| Screen | Service | Notes |
|---|---|---|
| [File Transcription](/file), [Benchmark](/benchmark) | Amazon Transcribe (batch), Amazon Transcribe (streaming) | Chosen under "Recognition technology"; the app asks to confirm cost before sending |
| [Live Transcription](/live) | Amazon Transcribe (streaming) | The app's only native streaming mode |
| [Speaker Diarization](/diarization) | Amazon Transcribe batch with speaker labels | Anonymous labels; up to 4 speakers by default |
| [Summarization](/summary) | Amazon Bedrock (Converse) | Default `apac.amazon.nova-lite-v1:0` |
| [Text to Speech](/tts) | Amazon Polly | No Vietnamese voice |
| [Model Management](/models) | All | "Not configured" status without credentials; "Check" never runs paid inference |

**Real configuration keys** (`backend/.env`): `AWS_REGION` (default `ap-southeast-1`), `AWS_PROFILE`, `AWS_S3_BUCKET` (required for Transcribe batch), `AWS_S3_PREFIX` (default `speech-ai-benchmark-lab/`), `AWS_CLEANUP` (default `true`), `BEDROCK_MODEL_ID` (default `apac.amazon.nova-lite-v1:0`), `ALLOW_CLOUD`. Step-by-step setup is in the [AWS setup guide](/guide/setup-aws).

::: project Measurement status in this project
`docs/BENCHMARK_REPORT.md` section 5: "Amazon Transcribe batch / streaming / speaker labels — BLOCKED — needs AWS credentials + S3 bucket"; "Gemini / Bedrock summarization — BLOCKED"; "Polly TTS — BLOCKED (and Polly does not support Vietnamese)". The cost table in section 4 is arithmetic on unit prices only: Transcribe batch USD 0.36 per audio hour, streaming USD 0.60 per audio hour [ref:project-report].
:::

**Test plan once credentials exist** (a proposal, ordered from low to high risk):

1. Press "Check" for each service in Model Management — validates credentials, IAM permissions and the bucket without paid inference.
2. Run Transcribe batch on VIVOS-50 (213.7 seconds of audio ≈ USD 0.02) to get a WER comparable with Parakeet (5.76%) under the same conditions; remember VIVOS is clean read speech.
3. Repeat B5 with Transcribe to see how chunking affects the cloud service — Parakeet's result does not automatically carry over to Transcribe.
4. Try Bedrock on a short transcript and record the real token counts to replace the assumption in the worked example.
5. With real classroom data: only send to the cloud with consent and a clear data-retention policy.

See also: [Speech Recognition](/knowledge/speech-recognition) for ASR fundamentals, [Gemini Multimodal](/knowledge/gemini-multimodal) for the other cloud option, and [System Design](/knowledge/system-design) for the local/cloud architecture.
