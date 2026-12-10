---
title: Troubleshooting
description: Symptoms, causes and fixes for common problems, with the commands to start the backend and frontend.
---

## How to use this page {#how-to-use}

Each section follows **symptom → cause → what to do**. Some fixes need access to the backend machine (opening a terminal, editing `backend/.env`); if you do not have that access, send the link to the relevant section to your administrator.

When reporting a problem, copy the **error message** shown on screen; many messages include an error code (for example `ffmpeg_missing`) that helps find the cause faster.

## Commands to start the backend and frontend {#start-commands}

The app has two parts that must both be running: the **backend** (AI processing, port 8000) and the **frontend** (web interface, port 5173). Open two separate PowerShell windows [ref:readme].

Window 1 — backend:

```powershell
cd backend
.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Window 2 — frontend:

```powershell
cd frontend
npm run dev
```

Then open `http://localhost:5173` in your browser. On a first installation, run `npm install` in the `frontend` folder before `npm run dev`.

To check the backend is alive, open `http://127.0.0.1:8000/api/health`. If the content includes `"status": "ok"`, the backend is running. The `ffmpeg` field tells you whether FFmpeg was found.

On Linux or WSL2, replace `.venv/Scripts/python.exe` with `.venv/bin/python` [ref:readme].

## Backend offline {#backend-offline}

| | |
|---|---|
| **Symptom** | The header says the backend is disconnected; "Start recording" is greyed out; the model list is empty; network errors on every action |
| **Cause** | The backend window was closed or failed at startup; port 8000 is taken by another program; the backend address in Settings is wrong |
| **What to do** | See the steps below |

1. Check that the backend window is still open. If it was closed, run the [backend start command](#start-commands) again.
2. If the window shows an error, read the last error line. "address already in use" means port 8000 is in use: stop that program or the old backend session.
3. Open `http://127.0.0.1:8000/api/health` to check.
4. In [Settings](/settings), General group, leave the backend address **empty** if you use the standard setup (the frontend forwards requests to the backend itself).
5. Reload the page.

At startup the backend prints some NeMo library warnings such as "Megatron/Apex not found"; they are harmless for speech recognition [ref:readme].

## FFmpeg missing {#ffmpeg-missing}

| | |
|---|---|
| **Symptom** | Upload fails with "FFmpeg not found" or "ffprobe not found" (code `ffmpeg_missing`) |
| **Cause** | FFmpeg — the tool that reads and converts audio — is not installed, or the backend cannot find it |
| **What to do** | Install FFmpeg and restart the backend |

1. Install FFmpeg on Windows:

```powershell
winget install --id Gyan.FFmpeg -e
```

2. If FFmpeg is installed somewhere else, set its location in `backend/.env` with `FFMPEG_PATH` and `FFPROBE_PATH`. The backend looks in this order: those two settings → `PATH` → the WinGet packages folder [ref:readme].
3. Restart the backend and check that `http://127.0.0.1:8000/api/health` shows `"ffmpeg": true`.

## Upload rejected {#upload-rejected}

| Message / code | Cause | What to do |
|---|---|---|
| Unsupported file type (`unsupported_format`) | The format is not MP3, WAV, M4A, FLAC, OGG, WEBM or OPUS | Convert the file to MP3 or WAV with an audio converter and upload again |
| File larger than MAX_UPLOAD_MB (`file_too_large`) | The file is bigger than 500 MB (default) | Split the file, or compress it to MP3. An administrator can raise `MAX_UPLOAD_MB` [ref:config] |
| Audio longer than MAX_AUDIO_MINUTES (`audio_too_long`) | The audio is longer than 120 minutes (default) | Split it into shorter files. An administrator can raise `MAX_AUDIO_MINUTES` |
| Empty file, Cannot read audio file, File contains no audio stream (`invalid_audio`) | The file is empty, damaged, has the wrong extension, or is a video without sound | Open the file in a media player to check; export it again from the recording software |
| Storage limit reached (`storage_limit`) | The app's data has reached its limit (20 GB by default) | Delete old data: [Storage and cleanup](/guide/models-settings#storage-cleanup) |

## Model load failed {#model-load-failed}

| | |
|---|---|
| **Symptom** | The model status is "Unavailable"; a message with code `model_load_failed` or `download_failed`; transcription stops at "Loading model" and then fails |
| **Common causes** | The model file could not be downloaded (no Internet, Hugging Face refused); disk full; not enough RAM; a damaged model file; a missing library |
| **What to do** | See the steps below |

1. Open [Model Management](/models), click the arrow on the model row and read the **error** line.
2. If the error is about downloading: check the Internet connection, then click **Download** again. The Parakeet file is about 2.44 GB, so you need enough free disk space [ref:bench-report].
3. If the error is about memory: close other applications, click **Unload** on other models, try loading on the CPU. In the project's measurements the backend running Parakeet on CPU used about 4.4 GB of RAM [ref:bench-report].
4. Click **Reload**.
5. If it still fails, send the error message and the backend window output to your administrator. Model installation guide: [Set up NVIDIA Parakeet](/guide/setup-parakeet).

## GPU out of memory {#gpu-out-of-memory}

| | |
|---|---|
| **Symptom** | An error containing "CUDA out of memory"; or GPU runs are unusually slow, even slower than the CPU |
| **Cause** | Not enough GPU memory (VRAM): a small GPU, other applications using the GPU, a large batch size. On Windows, when VRAM is full, data can spill into shared system memory and make the GPU much slower instead of failing [ref:bench-report] |
| **What to do** | See the steps below |

1. Close other applications that use the GPU (games, graphics software, video).
2. In [Model Management](/models), click **Unload** on models you are not using. The app already keeps only one local model on the GPU, but the diarization model or an outside program can still take space.
3. Set **batch size** back to 1 in Advanced settings.
4. Reload the model (**Reload**) to release fragmented memory.
5. If it is still not enough, switch the **Inference device** to CPU.

## GPU option disabled {#gpu-disabled}

| | |
|---|---|
| **Symptom** | The GPU option is greyed out; a benchmark reports "GPU not available/supported" (code `device_unavailable`) |
| **Cause** | No NVIDIA GPU in the machine; an outdated NVIDIA driver; a CPU-only PyTorch build is installed; or the chosen technology does not support the GPU (cloud technologies have no device choice) |
| **What to do** | See the steps below |

1. Check whether PyTorch sees the GPU, in the `backend` folder:

```powershell
.venv/Scripts/python.exe -c "import torch;print(torch.__version__, torch.cuda.is_available())"
```

2. If the result is `False` after installing NeMo: NeMo pulled in a CPU-only PyTorch. Reinstall the CUDA build of PyTorch as described in the README [ref:readme]:

```powershell
py -m uv pip install --python .venv/Scripts/python.exe torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu126
```

3. Update the NVIDIA driver if needed (the README lists driver 528 or newer for CUDA 12.x).
4. Restart the backend and reload the page.

## Provider not configured {#provider-not-configured}

| | |
|---|---|
| **Symptom** | A technology shows "Not configured" and cannot be selected; a message with code `provider_not_configured` |
| **Cause** | `GEMINI_API_KEY` is missing for Gemini; AWS credentials or `AWS_S3_BUCKET` are missing for file-based Amazon Transcribe [ref:readme] |
| **What to do** | An administrator configures it following [Set up Gemini](/guide/setup-gemini) or [Set up AWS](/guide/setup-aws), then restarts the backend. Use the **Check** button in [Model Management](/models) to confirm (the check does not run paid recognition) |

While you wait for configuration, every feature still works with local technologies.

## Cloud confirmation {#cloud-confirmation}

| | |
|---|---|
| **Symptom** | A warning dialog appears when you start; or a message with code `cloud_confirmation_required` or `cloud_disabled` |
| **Cause** | You chose a cloud technology. The app always asks for confirmation before sending data outside. `cloud_disabled` means an administrator switched cloud off with `ALLOW_CLOUD=false` [ref:config] |
| **What to do** | Read the dialog carefully. Confirm if you are allowed to send this data outside and accept the cost; otherwise cancel and choose a local technology. For `cloud_disabled`, contact your administrator |

This is a safeguard, not a bug. The `cloud_confirmation_required` code usually only appears when the API is called directly without confirmation; in the interface the app asks you itself.

## Slow live transcript {#slow-live-transcript}

| | |
|---|---|
| **Symptom** | Text appears a few seconds after you speak; or the delay keeps growing |
| **Cause** | Recognition is chunk-based (10 seconds by default), so a delay of about one chunk plus roughly 1 second is normal. A growing delay means the machine cannot keep up and audio is queuing |
| **What to do** | Lower the chunk length if you need text sooner (at the price of more errors at chunk boundaries); switch to the GPU; do not run a benchmark or heavy file transcription at the same time |

Details: [The transcript updates slowly](/guide/live-transcription#slow-transcript).

## WebSocket reconnecting {#websocket-reconnecting}

| | |
|---|---|
| **Symptom** | The connection state shows reconnecting; the event log says "WebSocket closed, reconnecting"; or the warning "Server unreachable for a long time" |
| **Cause** | The connection between the browser and the backend dropped: unstable network, backend stopped or overloaded |
| **What to do** | Usually nothing: the app reconnects by itself and resends audio that was not yet confirmed, up to 120 seconds of audio [ref:recorder]. If you see the long-disconnection warning, check [the backend is still running](#backend-offline). The backend stops and saves the recording itself if the browser does not reconnect within about 60 seconds |

## Benchmark failed or cancelled {#benchmark-failed}

| Status | Common cause | What to do |
|---|---|---|
| **Failed** | A technology failed (not configured, model load error, GPU out of memory, cloud service error); the original audio was deleted; the recording was not finished | Open the run in [Benchmark History](/history) and read the error message for each technology. Fix it using the matching section on this page, then **Re-run** |
| **Cancelled** | You (or someone else) clicked Cancel | Results obtained so far are saved. Re-run if you need complete results |
| **Interrupted** | The backend was stopped or restarted during the run | Start the backend, then **Re-run** |

Also note:

- **Parallel** mode makes technologies compete for resources; the results page may show a contention warning and the speed figures are not comparable. Use **sequential** mode for clean measurements.
- A running run cannot be deleted; cancel it first.
- If the benchmark uses a live recording, make sure the recording is "Completed" (the message `Recording not finalized` means it has not ended yet).

## Report not ready {#report-not-ready}

| | |
|---|---|
| **Symptom** | Exporting JSON/CSV/MD/TXT gives "Report not ready" (code `not_ready`); the export buttons are greyed out |
| **Cause** | The run has not finished, so the report has not been created yet; or the run failed before writing it |
| **What to do** | Wait for the run to complete (the results page refreshes its progress) and export again. If the run failed or was interrupted, **Re-run** it |

The `not_ready` message can also appear when summarizing a recording that has no transcript yet or when fetching a transcription that is still running; the fix is the same: wait for the previous task to finish.

## Microphone and browser permission {#microphone}

Microphone problems, denied permission and the "no microphone API" error are covered in detail in [Live transcription — Troubleshooting](/guide/live-transcription#troubleshooting). In short: the page must be opened via `localhost` or HTTPS, and microphone permission for `localhost:5173` must be allowed [ref:mdn-gum].

## Still stuck? {#still-stuck}

1. Note the time of the error, the screen you were on, and the technology and device you chose.
2. Copy the error message on screen and the last lines of the backend window.
3. Send them to your administrator together with the link to the relevant section of this page.

See also the [Frequently asked questions](/guide/faq).
