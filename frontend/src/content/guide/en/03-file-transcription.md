---
title: File transcription
description: Upload an audio file, choose a technology and device, read the results, export TXT/SRT/JSON, then summarize or diarize.
---

## What is this screen for? {#overview}

[File Transcription](/file) turns an existing recording (a meeting, a lecture, a phone call…) into timestamped text. You can also reuse a file you uploaded earlier or a recording made in [Live Transcription](/live).

## Supported formats and limits {#formats}

| Item | Value |
|---|---|
| File formats | **MP3, WAV, M4A, FLAC, OGG, WEBM, OPUS** |
| Maximum size per file | **500 MB** (setting `MAX_UPLOAD_MB`) |
| Maximum duration | **120 minutes** (setting `MAX_AUDIO_MINUTES`) |
| Total storage used by the app | 20 GB by default (setting `STORAGE_LIMIT_GB`) |

These are the defaults in the source code [ref:config]; an administrator can change them in `backend/.env`. The values in use are shown in the **Advanced** group of [Settings](/settings).

When you upload, the app uses FFmpeg (an audio processing tool) to check that the file really contains readable audio, then creates a 16 kHz mono copy for the models. **Your original file is kept unchanged** [ref:media-api].

## Step by step {#steps}

### 1. Choose the audio file {#step-upload}

1. Open [File Transcription](/file).
2. In step **1) Choose audio file**, use one of three options:
   - **Upload**: drag and drop a file onto the box, or click the box to pick a file from your computer (for example an MP3 or WAV file).
   - **Previous upload**: pick one from the list, no need to upload again.
   - **Recording**: pick a completed recording from Live Transcription.
3. Wait for the upload progress bar to finish. On success the app shows the file details: name, duration, size, sample rate, number of channels and codec.

If the file is rejected, see [Upload rejected](/guide/troubleshooting#upload-rejected).

### 2. Choose the technology (model) {#step-model}

1. In step **2) Choose technology**, open **Recognition technology**.
2. Pick a technology. Suggestions:
   - **NVIDIA Parakeet**: the default; runs on your machine and does not send audio outside.
   - **PhoWhisper**: another local model for cross-checking (the model must be downloaded).
   - **Gemini / Amazon Transcribe**: cloud services, available only once configured; the app asks for confirmation before sending audio.

Technologies that are not configured are greyed out. How to configure them: [Gemini](/guide/setup-gemini), [AWS](/guide/setup-aws).

### 3. Choose the inference device {#step-device}

For a local technology, choose the **Inference device**:

- **GPU**: much faster if the machine has a usable NVIDIA GPU. On the development machine, Parakeet finished a 30-minute recording in about 15 seconds on the GPU [ref:bench-report].
- **CPU**: works on any machine, but slower. The same 30-minute recording took about 2 minutes on an 8-core CPU [ref:bench-report].

If the GPU option is greyed out, see [GPU option disabled](/guide/troubleshooting#gpu-disabled).

**Advanced settings** (collapsed by default) contain options for detailed measurements:

| Option | In plain words | What to use |
|---|---|---|
| Precision | How numbers are stored while computing on the GPU | Keep **fp32**. In the project's measurements fp16 was not faster and increased errors [ref:bench-report] |
| Chunking | Whole file, fixed chunks, overlapping chunks, or cuts at silences | Keep **full file** for everyday use. The others are for experiments |
| Batch size | How many chunks are processed together | Keep 1 unless you are measuring performance |

### 4. Enter a reference transcript (optional) {#step-reference}

If you have a **reference transcript** — an exact, human-written record of what is said in the file — paste it into **Reference transcript**. With a reference, the app can compute the **error rate** (WER, CER). Without one, you still get the transcript, just no error rate.

::: warning The reference must be checked by a person
Do not use another AI model's output as the reference. That only measures how similar two models are, not which one is right.
:::

### 5. Start and follow the progress {#step-progress}

1. Click **"Start transcription"**.
2. For a cloud technology, confirm that the audio may be sent outside.
3. Watch the progress area:
   - The status goes from **queued** to **running** to **completed** (or **failed**).
   - When chunking is used, the percentage bar grows with the number of processed chunks.
   - In **full file** mode there is no intermediate progress: you see "running" until it is done.
4. To stop part-way, click **Cancel**.

The first time you use a local model, the wait includes loading it into memory (a few seconds to several tens of seconds). That load time is recorded separately and is **not** counted in the processing speed.

## Reading the results {#reading-results}

The result summary shows these figures:

| Figure | In plain words | Example |
|---|---|---|
| **Audio length** | How long the file is | 30 minutes |
| **Processing time** | How long the model took to turn the audio into text (model loading excluded) | 15 seconds |
| **Speed vs real time** | How many times faster than listening to the audio. Technically RTF = processing time ÷ audio length; the smaller the RTF, the faster, and below 1 means faster than real time | RTF 0.0083 ≈ about 120 times faster |
| **Error rate** | Only when you entered a reference. WER is the share of words that are wrong, missing or extra compared with the reference; CER is the same per character. Lower is better | WER 5.76% ≈ about 6 wrong words per 100 |
| **API cost** | Estimated fee paid to the cloud provider. Local technologies show 0 because there is no API fee | USD 0 |
| **Local / Cloud** | Whether the audio was processed on this machine or sent to an outside service | Local |

The examples come from the project's measurements (30-minute audio on GPU; VIVOS-50 for WER) [ref:bench-report]. Your audio will give different numbers.

::: note WER is not "100% minus accuracy"
WER can exceed 100% when a model produces many extra words. The app shows both **normalized** WER (ignores capitals and punctuation; use it for comparisons) and **strict** WER. Formulas and interpretation: [Benchmark evaluation](/knowledge/benchmark-evaluation). You can try the WER/CER calculator in [Calculators](/knowledge/tools).
:::

Below is the **transcript**, split into timestamped segments. Click a segment to hear exactly that part of the audio.

**Technical details** (collapsed by default) contain: audio decoding time, time to the first text, number of chunks and skipped silent chunks, per-chunk latency, CPU/RAM/GPU usage, number of API calls, tokens (for Gemini), and counts of substituted/missing/extra words.

## Copying and exporting the transcript {#export}

| Button | What you get | Use it when |
|---|---|---|
| **Copy** | The whole text on the clipboard | Quickly pasting into an email or document |
| **TXT** | A plain text file | Archiving, reading later |
| **SRT** | A subtitle file with timestamps | Adding subtitles to a video |
| **JSON** | Complete data: segments, timestamps, processing information | Handing over to a technical team or another tool |

The result is also stored on the backend machine in the `data/transcriptions/` folder.

## Summarize the content {#summarize}

1. In the next actions area, click **"Summarize"**.
2. [Summarization](/summary) opens with the new transcript already selected.
3. Choose Gemini or Amazon Bedrock and confirm sending the text to the cloud.

Summaries always use a cloud service. Details: [Summarization](/guide/ai-tools#summarization).

## Speaker diarization {#diarize}

1. Click **"Speaker diarization"**.
2. [Speaker Diarization](/diarization) opens with the audio file and the new transcript, so nothing has to be transcribed again.
3. Choose an engine (Sortformer, running locally, is the default) and run it.

The result labels each turn with an anonymous label such as SPEAKER_1, SPEAKER_2. Details: [Speaker diarization](/guide/ai-tools#diarization).

## Tips for better results {#tips}

- Clear audio with little noise gives much better results. Telephone audio (narrow-band) gave noticeably worse quality in the project's tests [ref:bench-report].
- For long files, choose the GPU if you have one.
- To compare several technologies on the same file, use [Benchmark](/guide/benchmark) instead of running them one by one here.
