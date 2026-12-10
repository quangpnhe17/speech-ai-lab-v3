---
title: Frequently asked questions
description: Short, direct answers to common questions about models, cost, data and benchmarks.
---

## Models and devices {#models-devices}

### Why does Parakeet not need an API key? {#why-no-api-key}

Because Parakeet **runs on your own machine** and does not call anyone's service. An API key is only needed when you use another company's service over the Internet (such as Gemini or AWS) so they know who is using it and can charge for it. The Parakeet model file is downloaded once from Hugging Face; after that, recognition runs fully offline [ref:readme].

See also: [Model management and settings](/guide/models-settings#local-model-vs-cloud), [NVIDIA Parakeet](/knowledge/nvidia-parakeet).

### Why is the first run slower? {#why-first-run-slow}

The first time, the app has to **load the model from disk into memory** (and initialize the AI libraries and the GPU). This happens only once until the backend restarts or the model is unloaded. On the development machine, Parakeet's first load took about 11–51 seconds depending on CPU/GPU, and later loads 6–9 seconds [ref:bench-report]. Load time is recorded separately and is not counted in the processing speed.

Tip: click **Load** in [Model Management](/models) before you need it. Details: [The model is not loaded](/guide/live-transcription#model-not-loaded).

### CPU or GPU — which is better? {#cpu-or-gpu}

- If you have a usable NVIDIA GPU → **choose the GPU** for long files, benchmarks and busy live sessions. In this project the GPU was about 4.4 times faster than the CPU with the same accuracy [ref:bench-report].
- No GPU, or the GPU is busy → the **CPU** still works well: the development machine's 8-core CPU processed audio about 7 times faster than real time.

Full comparison: [Choosing CPU or GPU](/guide/models-settings#cpu-or-gpu).

### Why does the GPU run out of memory? {#gpu-out-of-memory}

GPU memory (VRAM) is usually much smaller than RAM. Parakeet at fp32 uses about 2.4 GB of VRAM while running [ref:bench-report]; on a 4 GB GPU, one more model or another application using the GPU (games, graphics software, a browser with hardware acceleration) can be enough to fill it.

The app already limits itself to **one local model on the GPU at a time**. If memory still runs out: close other applications using the GPU, click **Unload** on models you do not need, set batch size back to 1, or switch to the CPU. See [GPU out of memory](/guide/troubleshooting#gpu-out-of-memory).

## Recognition quality {#quality}

### Why is the transcript wrong? {#why-wrong-transcript}

Common causes:

- **Audio quality**: noise, echo, a distant microphone, narrow-band telephone audio. In this project, call audio gave noticeably worse results than clean read speech [ref:bench-report].
- **The way people speak**: overlapping speakers, fast speech, strong regional accents, English words mixed in, proper names or rare terms.
- **Chunking**: cutting in the middle of a word loses or garbles words at the boundary. On a 30-minute recording, 10-second chunks cut at silences gave 7.84% WER versus 11.58% with hard 10-second cuts [ref:bench-report].
- **Model limits**: no model is perfect.

How to improve: record close to the microphone, reduce noise, one speaker at a time; for long files use full-file mode or silence-aligned chunks. To find out which technology suits your audio, run a [Benchmark](/guide/benchmark).

### Why is there no WER? {#why-no-wer}

Because WER (word error rate) **can only be computed with a reference transcript** — an exact transcript checked by a person. Without an "answer key" there is nothing to score against, so the app shows N/A instead of guessing. The app never uses another model's output as the answer key.

To get WER: paste a reference before you press start in [File Transcription](/file) or [Benchmark](/benchmark), or choose a dataset that already includes references. See [What is a reference transcript?](/guide/benchmark#reference-transcript).

### Why is the live transcript slow? {#why-live-slow}

Live transcription works **chunk by chunk** (10 seconds by default): the app waits for a full chunk before recognizing it. So text appears roughly one chunk length plus about 1 second of processing later [ref:bench-report]. If the delay keeps growing, the machine cannot keep up: switch to the GPU or close other heavy tasks. Details: [The transcript updates slowly](/guide/live-transcription#slow-transcript).

## Cloud, data and cost {#cloud-data-cost}

### Why can't I use Gemini or AWS yet? {#why-cloud-unavailable}

Because they are not **configured**. Gemini needs an API key (`GEMINI_API_KEY`); AWS needs AWS credentials, a region (`AWS_REGION`) and, for file-based Transcribe, an S3 bucket (`AWS_S3_BUCKET`) [ref:readme]. Without them these technologies show "Not configured" and cannot be selected, while the app keeps working normally with local technologies.

An administrator can configure them by following [Set up Gemini](/guide/setup-gemini) and [Set up AWS](/guide/setup-aws). Note: in this project Gemini and AWS have not been tested for real because no credentials were available [ref:bench-report].

### Where are my recordings stored? {#where-is-data-stored}

On **the machine running the backend**, in the project's `data/` folder [ref:readme]:

| Folder | Content |
|---|---|
| `data/recordings/` | Recordings from Live Transcription (WAV file and transcript) |
| `data/uploads/` | Files you uploaded (original file and 16 kHz converted copy) |
| `data/transcriptions/` | File transcription results |
| `data/benchmarks/` | Benchmark runs and reports |
| `data/summaries/`, `data/diarizations/`, `data/tts/` | Results of the AI tools |
| `data/datasets/` | Prepared benchmark datasets |

An administrator can move it with the `DATA_DIR` setting [ref:config]. Space in use is shown in [Settings](/settings).

### Is audio sent to the cloud? {#is-audio-sent-to-cloud}

**No, unless you choose a cloud technology and confirm.** With Parakeet, PhoWhisper and Sortformer, everything stays on the machine. When you choose Gemini or an AWS service, the app always shows a warning dialog; if you cancel, nothing is sent. The backend also rejects any cloud request without that confirmation [ref:transcriptions-api]. An administrator can switch cloud off completely with `ALLOW_CLOUD=false` [ref:config].

See [Is my audio sent outside?](/guide/getting-started#is-audio-sent-outside).

### Does using the app cost money? {#does-it-cost-money}

- **Local technologies**: no API fee. You still pay for electricity and hardware wear, and for servers and operations in a real deployment.
- **Cloud technologies**: **yes**, each time you confirm sending data. A benchmark with several repeats sends the same audio several times, so the cost multiplies; the app tells you how many times before you confirm.

Reference prices (verified 2026-12-09): Amazon Transcribe batch about USD 0.36 per audio hour, streaming about USD 0.60; Gemini 3.5 Flash-Lite estimated at about USD 0.09 per audio hour [ref:bench-report]. Prices can change; always check the provider's official pricing page. Use the **Cost estimate** tab in [Benchmark](/benchmark) to calculate for your own needs.

## Benchmarks and reports {#benchmark-reports}

### How do I re-run a benchmark? {#how-to-rerun}

1. Open [Benchmark History](/history).
2. On the row you want, click **"Re-run"**.
3. The app creates a new run with exactly the old configuration; the old run is kept.

The original audio must still exist. If the run includes a cloud technology, re-running incurs fees again. Details: [Re-running a run](/guide/benchmark-history#rerun).

### How do I read and export a report? {#how-to-read-export-report}

**Read**: open the run in [Benchmark History](/history). Start with the overview table: lower WER/CER means more accurate, lower RTF means faster. Then look at the transcript comparison to understand the type of errors. Column by column: [Reading the results](/guide/benchmark#reading-results).

**Export**: use the **JSON, CSV, MD, TXT** buttons at the top of the results page or the **Export** action in the history list. CSV opens in Excel; MD is handy for pasting into project documents. Details: [Exporting reports](/guide/benchmark#export).

### Can I fully trust benchmark results? {#can-i-trust-results}

Only within the data and machine that were measured. One run is one sample; results on clean read speech are more optimistic than real audio; and some results may be affected by a model having "seen" the test data (as with PhoWhisper on VIVOS) [ref:bench-report]. See [Limits of benchmark results](/guide/benchmark#limitations).

## Interface {#interface}

### Does changing the interface language change the recognition language? {#interface-language}

No. The VI / EN button only changes the interface text. The recognition models in the app are Vietnamese models. See [Interface language](/guide/models-settings#interface-language).
