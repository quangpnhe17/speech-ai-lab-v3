---
title: Model management and settings
description: What model statuses mean, download/load/unload, choosing CPU or GPU, settings groups, interface language and data cleanup.
---

## Local models and cloud services {#local-model-vs-cloud}

In [Model Management](/models), each row is a model or a service:

- A **local model** (for example Parakeet, PhoWhisper, Sortformer) is a large file stored on the disk of the backend machine. To use it, the app must **download the file** once, then **load it into memory** (RAM or GPU memory) whenever the backend starts and needs it. Once downloaded, the model runs without Internet access.
- A **cloud service** (Gemini, Amazon Transcribe, Bedrock, Polly) has nothing to download or load. It only needs its credentials **configured**; the processing happens on the provider's servers.

For example, the Parakeet model file is about 2.44 GB [ref:bench-report].

## What the statuses mean {#model-statuses}

| Status | What it means | What to do |
|---|---|---|
| **Ready** | The model is on the machine (or the service is configured) and can be used now | Nothing; the model loads itself when you use it |
| **Needs download** | The model file is not on the machine yet | Click **Download**, or just use it: the first load downloads it (Internet required) |
| **Downloading** | The app is downloading the model file | Wait; large files can take several minutes depending on your connection |
| **Loaded** | The model is in RAM or on the GPU and responds fastest | Nothing. Click **Unload** if you need the memory back |
| **Not configured** | The cloud service has no API key or AWS credentials | See [Set up Gemini](/guide/setup-gemini) or [Set up AWS](/guide/setup-aws) |
| **Unavailable** | A library is missing, loading failed, or the device is not supported | Expand the row to read the reason; see [Troubleshooting](/guide/troubleshooting#model-load-failed) |

Click the arrow at the start of a row to see details: model name, licence, configuration reason, capabilities (for example whether it supports GPU), file path, last load time and any error message.

## Download, load, unload {#download-load-unload}

### Models load on demand {#load-on-demand}

You **do not have to** visit this screen before using the app. When you choose a local model on a transcription screen and press start, the app loads the model if it is not already in memory. The app never loads all models at once.

Loading manually in advance is useful before a live recording session, so the speakers do not have to wait.

### Action buttons {#model-actions}

| Button | What it does |
|---|---|
| **Download** | Downloads the model file to disk. Only needed once |
| **Load** | Loads the model into memory on the selected device (CPU or GPU) |
| **Reload** | Unloads and loads again, for example to move from CPU to GPU or after an error |
| **Unload** | Removes the model from memory to free RAM/GPU. The file on disk stays |
| **Check** | Checks configuration and connectivity. For cloud services the check **never** runs paid recognition |

To load Parakeet on the GPU:

1. Open [Model Management](/models).
2. On the NVIDIA Parakeet row, choose **GPU** in the device selector.
3. Click **Load**.
4. Wait for the success message; the status changes to **Loaded** with the device in use.

The first load after the backend starts is slower than later ones. On the development machine the first load took about 11–51 seconds and later loads 6–9 seconds [ref:bench-report].

### One local model on the GPU at a time {#one-model-on-gpu}

To avoid running out of GPU memory, the app keeps only **one local model on the GPU** at a time. When you load another model on the GPU (for example switching from Parakeet to PhoWhisper), the previous one is unloaded from the GPU automatically [ref:registry]. Using the previous model again will require loading it again.

This behaviour is controlled by the `LOCAL_GPU_EXCLUSIVE` setting (on by default). In this project, with three models on a 4 GB GPU at once, PhoWhisper slowed down to about 40 seconds per sentence; the one-model-on-the-GPU policy fixed it [ref:bench-report].

## Choosing CPU or GPU {#cpu-or-gpu}

| | CPU | GPU |
|---|---|---|
| Available on | Every machine | Machines with a supported NVIDIA GPU |
| Speed (Parakeet, measured in this project) | About 7 times faster than real time on short sentences | About 4.4 times faster than the CPU on short sentences |
| 30-minute audio | About 123 seconds | About 15 seconds |
| Accuracy | The same (WER 5.76% on VIVOS-50 at fp32) | The same |
| When to use it | No GPU; the GPU is busy with something else | Long files, benchmarks, several live sessions |

These figures come from the benchmark report (runs `984090bf` and `200595e8`) [ref:bench-report]. Your machine will give different numbers.

The GPU option is greyed out when the machine has no usable NVIDIA GPU, when PyTorch was installed as a CPU-only build, or when the model does not support the GPU. See [GPU option disabled](/guide/troubleshooting#gpu-disabled). A deeper explanation of CPU, GPU and VRAM: [Hardware and infrastructure](/knowledge/hardware-infrastructure).

## Settings {#settings}

[Settings](/settings) stores the default values used across screens. Click **Save** after making changes. The groups are:

| Group | What you can change |
|---|---|
| **Language** | Interface language, Vietnamese or English |
| **Recording** | Default chunk length for live transcription, partial results on/off |
| **AI technologies** | Default recognition technology and default inference device (CPU/GPU) |
| **Benchmark** | Default repeats and warm-up runs |
| **Cost** | Audio hours per month, monthly server and operations cost (USD), AWS region used for price display |
| **Storage** | Space in use and cleanup of old data |
| **Advanced settings** | Backend API address (leave empty when frontend and backend run on the same machine with the standard setup; stored in the browser), maximum concurrent tasks, read-only backend configuration |

Settings values are stored in `data/settings.json` on the backend machine (the interface language and the backend API address are stored in the browser).

### Interface language {#interface-language}

Switch the language with the **VI / EN** button in the header or in the Language group.

::: note The interface language does not change the recognition language
Switching to English only changes the text of the interface and the guide. The recognition language depends on the model: Parakeet CTC 0.6B Vietnamese and PhoWhisper are Vietnamese models, whatever the interface language.
:::

### Secrets {#secrets}

API keys and cloud credentials are **never shown** in the interface. The Advanced group only tells you whether they are **set** or **unset**. To change them, an administrator edits `backend/.env` and restarts the backend. See [Set up Gemini](/guide/setup-gemini) and [Set up AWS](/guide/setup-aws).

### Storage and cleanup {#storage-cleanup}

The **Storage** group shows:

- Space used per kind of data: recordings, uploads, transcriptions, benchmarks, summaries, diarizations, TTS audio and internal job data.
- Total space against the limit (20 GB by default, setting `STORAGE_LIMIT_GB`).
- Free disk space.

When the limit is reached, the app refuses new uploads and recordings until you free some space.

To clean up old data:

1. Open [Settings](/settings), **Storage** group.
2. Enter a number of days, for example 30.
3. Click the clean-up button.
4. Read the confirmation dialog: the app will delete recordings, uploads, transcriptions, benchmark runs, summaries, diarization results and TTS audio **older than the number of days entered**.
5. Confirm to delete, or cancel to keep everything.

::: warning Deleted data cannot be recovered
Export the benchmark reports and transcripts you want to keep before cleaning up. Cleanup only runs when you click and confirm; the app never deletes data on a schedule. Downloaded models are not affected.
:::

To delete individual benchmark runs, use [Benchmark history](/guide/benchmark-history#delete).
