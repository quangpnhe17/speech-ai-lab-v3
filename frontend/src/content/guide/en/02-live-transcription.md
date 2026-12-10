---
title: Live transcription
description: Record from your microphone, watch the transcript appear chunk by chunk, save the recording and fix microphone, delay and connection problems.
---

## How text appears (V3) {#speech-driven}

By default the app **does not cut audio every 10 seconds**. Whenever you pause for about 0.6 s, what you just said is recognized and **appended** to the text; only speech longer than 20 s without a pause is force-cut. The text is shown as running prose; a new paragraph starts only when a sentence ends and you pause for a while (≥ 1.5 s). Light italic text is an interim result and may change. To see each audio chunk sent to the AI, enable **Show recognition chunks**. The old mode (cut every ~N seconds) remains in *Advanced settings* for comparison. After stopping, click **Save recording to a dataset** to reuse it in [Quality Benchmark](/benchmark).

## What is this screen for? {#overview}

[Live Transcription](/live) lets you speak into a microphone and see text appear while you are recording. When you stop, the recording and its transcript are saved so you can play them back, download them, summarize them, find out who spoke when, or compare them with another technology.

::: note How it works: chunk by chunk, not word by word
With Parakeet, the app collects audio into **chunks**, **10 seconds** by default, and only then recognizes each chunk. So the text of a sentence usually appears about **chunk length + roughly 1 second** later. In the project's measurement (Parakeet on CPU, 10-second chunks), processing one chunk took about 0.95 seconds on average [ref:bench-report]. The detailed reasons are in [Real-time speech](/knowledge/realtime-speech).
:::

## Before you start {#before-you-start}

- A computer with a microphone (built-in, headset or USB microphone).
- The browser must open the app at `http://localhost:5173` or an HTTPS address. Browsers only let a page use the microphone in a "secure context" (HTTPS or `localhost`) [ref:mdn-gum].
- The backend is running (the header status shows it is up).

## Step by step {#steps}

### 1. Open Live Transcription {#step-open}

In the left sidebar, under **WORKSPACE**, choose [Live Transcription](/live).

### 2. Choose a microphone {#step-choose-mic}

In the microphone selector, keep the default microphone or pick a specific device. If the list only shows cryptic names or is empty, do step 3 first: browsers only show full device names after you have granted permission.

### 3. Grant microphone permission {#step-permission}

1. Click **"Check microphone permission"**.
2. The browser asks whether the page may use the microphone. Choose **Allow**.
3. The microphone permission status changes to "granted".

If you clicked "Block" by mistake, see [Browser permission denied](#browser-permission-denied).

### 4. Choose the recognition technology {#step-technology}

1. In **Recognition technology**, choose a technology. The list only shows technologies that support live transcription; technologies that are not configured cannot be selected.
2. For a local technology such as Parakeet, choose the **Inference device**: CPU or GPU (if the machine has a usable NVIDIA GPU). See [Choosing CPU or GPU](/guide/models-settings#cpu-or-gpu).
3. Open **Advanced settings** if you want to change the chunk length (2 to 30 seconds) or turn **partial results** on or off (provisional text shown before a chunk ends; local models only). Most users should keep the defaults.

### 5. Start recording {#step-start}

1. Click **"Start recording"**.
2. If you chose a cloud technology, the app asks for confirmation because the audio will be sent outside and may cost money. Confirm to continue, or cancel to go back.
3. The status goes through **Connecting**, **Loading model** (only if the model is not yet in memory) and then **Recording**.

### 6. Speak {#step-speak}

Speak clearly at a normal pace, about a hand's width from the microphone. The level meter moves while you speak; if it stays flat, the microphone is not picking anything up (see [Microphone not working](#mic-not-working)).

Tips for better results:

- Reduce background noise; turn off fans or air conditioning near the microphone.
- One person speaking at a time.
- Short pauses between sentences.

### 7. Follow the transcript {#step-follow}

Text appears chunk by chunk with timestamps. If partial results are on, you may see a provisional line for the chunk you are speaking; it is replaced by the final text when the chunk is complete. After the recording has stopped, click a timestamped line to replay exactly that part.

The **Technical details** section shows the latency of the last chunk, how much audio is waiting to be processed, the connection state and CPU/RAM/GPU usage. You do not need it for normal use.

### 8. Pause or resume {#step-pause}

- Click **"Pause"** when you need a break. The status becomes **Paused**; during this time audio is **not** sent and not saved.
- Click **"Resume"** to continue recording into the same recording.

### 9. Stop recording {#step-stop}

1. Click **"Stop"**.
2. The status changes to **Processing the last audio**: the app recognizes the remaining audio, even when it is shorter than one chunk. Do not close the page now.
3. When you see **Completed**, the recording has been saved in the `data/recordings/` folder on the machine running the backend.

### 10. Play the audio back {#step-playback}

An audio player appears below. Press play to hear the whole recording, or click a transcript line to jump to its timestamp.

### 11. Download the transcript {#step-download}

- **Download transcript**: a text file where each line has a start and end time.
- **Download audio**: the WAV file of the recording.
- **Copy**: copies the whole text so you can paste it into another document.

### 12. Compare the recording with other technologies {#step-benchmark}

After stopping, the "next actions" area offers:

| Button | What it does |
|---|---|
| **Compare with another technology** | Opens [Benchmark](/benchmark) with this recording already selected as the input audio |
| **Re-transcribe with another technology** | Opens [File Transcription](/file) with this recording |
| **Summarize** | Opens [Summarization](/summary) with the recording's transcript |
| **Speaker diarization** | Opens [Speaker Diarization](/diarization) with this recording |

To get accuracy figures in a comparison you need a **reference transcript** (an exact, human-written record of what was said). See [Benchmark](/guide/benchmark#reference-transcript).

## Troubleshooting {#troubleshooting}

### Microphone not working {#mic-not-working}

| Symptom | Common cause | What to do |
|---|---|---|
| The level meter stays flat | Wrong microphone selected, or it is muted in Windows | Pick the right device in the microphone selector; check the input device in Windows Settings → System → Sound |
| Error saying no device was found | No microphone is connected | Plug in a microphone or headset, then click "Check microphone permission" again |
| Error saying the device cannot be read | Another app (Zoom, Teams…) is holding the microphone, or a hardware error [ref:mdn-gum] | Close the other app, unplug and replug the device |
| Message that the browser has no microphone API | The page is not opened via `localhost` or HTTPS | Reopen the app at `http://localhost:5173` |

### Browser permission denied {#browser-permission-denied}

Once microphone access has been denied, the browser will not ask again until you change the setting. In Chrome [ref:chrome-mic]:

1. Click the icon to the left of the address bar (next to `localhost:5173`) and set **Microphone** to **Allow**; or
2. Open **Settings → Privacy and security → Site settings → Microphone**, find `localhost:5173` in the blocked list and change it to **Allow**.
3. Reload [Live Transcription](/live) and click "Check microphone permission".

Also check Windows Settings → Privacy & security → Microphone to make sure the browser is allowed to use the microphone.

### The transcript updates slowly {#slow-transcript}

- **A delay of a few seconds is normal.** With 10-second chunks, the first sentence appears after about 11 seconds. A shorter chunk length in **Advanced settings** makes text appear sooner, but very short chunks cut words in half more often and increase errors (on long audio, fixed 5-second chunks gave a higher error rate than 10-second chunks) [ref:bench-report].
- If the delay **keeps growing**, the machine cannot keep up: the amount of waiting audio in Technical details increases. Switch to the GPU if you have one, close other heavy tasks, or avoid running a benchmark at the same time. No audio is lost; the app just processes it later and finishes everything when you click Stop.

### The model is not loaded {#model-not-loaded}

The first recording after the backend starts may stay in **Loading model** for **a few seconds to several tens of seconds**: the app has to load the model from disk into memory. On the development machine, Parakeet's first load took about 11–51 seconds depending on CPU/GPU, and later loads about 6–9 seconds [ref:bench-report]. Please wait and do not click again.

To avoid waiting while someone is already talking, open [Model Management](/models) and click **Load** before the session. If it fails, see [Model load failed](/guide/troubleshooting#model-load-failed).

### WebSocket disconnected {#websocket-disconnected}

Audio travels to the backend over a continuous connection (a WebSocket). If that connection drops (unstable network, backend briefly busy):

- The app **reconnects automatically** several times and **resends the audio the backend has not yet confirmed**. The browser keeps up to **120 seconds** of audio for resending [ref:recorder].
- You can keep talking; the microphone keeps recording while the app reconnects.
- If the connection is lost for more than 120 seconds, the app shows a warning that some older audio could not be delivered.
- The backend waits about 60 seconds (default setting) for the browser to reconnect; after that the recording is stopped automatically and what was received is saved [ref:session].

If the connection keeps dropping, check that the backend is still running (see [Backend offline](/guide/troubleshooting#backend-offline)).

::: tip Want to know more?
Why chunk-based recognition causes delay, and how it differs from true streaming: see [Real-time speech](/knowledge/realtime-speech).
:::
