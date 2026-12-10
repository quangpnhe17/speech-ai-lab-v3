---
title: Real-time Speech Processing
description: Batch, streaming, buffered streaming and chunk-based inference; frames, chunking, VAD, endpointing, partial/final results, transcript merging, WebSocket, queues, backpressure, audio persistence, speakers — and why fixed 10-second chunks raised WER in this project.
---

## Overview {#overview}

"Real time" in speech recognition means text appears **while** people are speaking, not after a complete recording exists. To get there, a system must solve several problems at once: capture audio continuously, cut the stream into processable pieces, send it over the network without losing data, queue work when the AI is slower than speech, stitch partial results into one coherent transcript, and know who is speaking.

This chapter explains those concepts and maps them to **exactly what the project implements**:

| Mode | Example in the project | When results appear |
|---|---|---|
| Batch (whole file) | File Transcription, "full file" chunking | After the whole file is processed |
| Chunk-based | Live Transcription with Parakeet, PhoWhisper, Gemini | At the end of each chunk, about 10 seconds by default |
| Buffered streaming | Partial results while a chunk is still open, local models only | About every 2 seconds if the worker is idle |
| Native streaming | Amazon Transcribe streaming | Continuously, partial and final results sent by the service |

::: project What was measured and what was not
Measured: the effect of chunking on WER (B5, run `833a2770`), live session latency with Parakeet on CPU (B6, session `8ee99e68`), diarization (B7) and concurrency (B8) [ref:project-report]. Not measured: Amazon Transcribe streaming (no credentials), Silero VAD (not installed), several parallel live sessions.
:::

## What problem does it solve? {#problem}

Most strong ASR models today, including the Parakeet CTC 0.6B Vietnamese model used here, are **offline models**: they take a complete piece of audio and return text. To use them for live recording you must cut the audio stream into chunks yourself. How you cut decides three things:

1. **Latency**: the longer the chunk, the later the text appears.
2. **Accuracy**: cutting through a word makes the model drop it or guess wrong.
3. **Stability**: if the AI is slower than speech, the queue grows; if the network is flaky, audio can be lost.

A good real-time system balances all three and **never** loses the user's audio just because the AI is slow or the network dropped.

## Simple explanation {#simple}

::: basic
Imagine a secretary taking minutes of a meeting:

- **Batch**: the secretary listens to the whole recording after the meeting and then writes. Best quality, because whole sentences are heard, but you have to wait.
- **Chunk-based**: every 10 seconds the secretary stops to write down what was just heard. You see text about 10–11 seconds later. If the secretary stops right in the middle of the word "teacher", that word is easily missed or garbled.
- **Silence-based cutting**: the secretary still stops roughly every 10 seconds, but picks a moment when the speaker **pauses for breath**. Far fewer words are cut in half.
- **Native streaming**: the secretary writes continuously, drafting in pencil (a provisional *partial* result) and inking it once sure (a *final* result).

A few terms:

- **VAD** (Voice Activity Detection): a tool that guesses where there is speech and where there is silence. VAD does not know who speaks or what is said.
- **Partial / Final**: provisional text that may still change / settled text that will not change.
- **Queue**: audio chunks waiting in line for the AI, like customers at a counter.
- **Backpressure**: a "slow down, the counter is overloaded" signal.

The most important property of the Live Transcription screen: audio is always **written to disk first** and processed afterwards. If the AI is slow, text appears later, but the recording is not lost. If the network drops briefly, the browser keeps unconfirmed audio and resends it.
:::

## Architecture {#architecture}

The path of audio in chunk-based mode (Parakeet, PhoWhisper, Gemini) — each box maps to real code [ref:project-worklet] [ref:project-recorder] [ref:project-session]:

```mermaid
flowchart LR
  MIC["Microphone"] --> WK["AudioWorklet: mono, resample to 16 kHz, 100 ms frames"]
  WK --> UB["Browser unacked buffer, up to 1200 frames"]
  UB -->|"Binary WebSocket: uint32 seq + PCM16"| RX["on_audio: check seq, drop duplicates, report gaps"]
  RX --> DISK[("audio.pcm on disk, flushed per frame")]
  RX --> CUT["Chunk cutter: after 10 s, cut at the quietest point of the last 2 s"]
  CUT --> Q["asyncio queue, LIVE_QUEUE_MAX = 4"]
  CUT -->|"queue full"| OV["Overflow list + backpressure event"]
  OV --> Q
  Q --> WRK["Inference worker"]
  DISK --> WRK
  WRK --> ASR["ASR provider in a thread pool"]
  ASR -->|"final, stats"| RX2["Sent back to the browser"]
```

**Native streaming** mode (Amazon Transcribe streaming) skips the chunk cutter and the queue: every frame written to disk is forwarded immediately into the service's HTTP/2 stream, and partial/final results come back from the service [ref:project-session].

```mermaid
flowchart LR
  RX["on_audio"] --> DISK[("audio.pcm")]
  RX --> ST["AwsStreamingSession.send: 100 ms PCM"]
  ST -->|"HTTP/2 event stream"| TR["Amazon Transcribe streaming"]
  TR -->|"IsPartial true"| P["partial"]
  TR -->|"IsPartial false"| F["final + word timestamps"]
  P --> UI["Browser"]
  F --> UI
```

When the WebSocket connection drops, browser and server cooperate like this:

```mermaid
sequenceDiagram
  participant C as Browser
  participant S as Server
  C->>S: frames seq 0..49
  S-->>C: ack seq 45
  Note over C: drop frames with seq ≤ 45 from the buffer
  C--xS: connection lost
  Note over C: frames 50..62 keep accumulating in the unacked buffer
  Note over S: keep the session up to 60 s waiting for a reconnect
  C->>S: reconnect after 0.5 s × attempt, at most 5 s
  S-->>C: resumed, resume_from_seq = 50, list of finals
  C->>S: resend unacked frames with seq ≥ 50, i.e. 50..62
```

## How it works {#how-it-works}

### Batch, streaming, buffered streaming and chunk-based inference {#inference-modes}

| Mode | What the model sees | Strengths | Weaknesses |
|---|---|---|---|
| **Batch inference** | The whole file (or large parts split by the provider) | Full context, fastest per audio hour | You wait for the complete file |
| **Chunk-based inference** | Independent pieces from a few seconds to tens of seconds | Lets offline models serve live use | Context lost at boundaries; latency equals chunk length |
| **Buffered streaming** | A buffered audio window, usually overlapping, decoded repeatedly | Offline models produce text earlier | Repeated compute; an accuracy gap remains |
| **Native streaming** | Small blocks; the model keeps state between blocks | Low latency; each frame processed once | Needs a model trained for streaming or a streaming service |

::: vendor Buffered vs cache-aware streaming per the NeMo documentation
NeMo describes two kinds of streaming pipelines: *buffered* — "overlapping chunks with any offline model" — and *cache-aware* — "processes each frame once using cached activations" [ref:nemo-inference]. Buffered streaming makes an offline model usable for streaming "with reasonable accuracy", but "there is an accuracy gap between the offline model and the streaming one" because training and inference differ; cache-aware models are trained with limited right context and cache intermediate activations to avoid recomputation [ref:nemo-models].
:::

The project uses Parakeet CTC 0.6B Vietnamese as an **offline model** run on chunks; it does not use any cache-aware model.

### Audio frames {#frames}

A **frame** is the smallest unit of audio processed or sent at once. The project has two different kinds of frames — do not confuse them:

- **Transport frames**: the AudioWorklet groups 1,600 samples = **100 ms** at 16 kHz into one PCM16 block (3,200 bytes) and sends it with a 4-byte sequence number (`uint32` little-endian) [ref:project-worklet] [ref:project-recorder]. That is 10 frames ≈ 32 KB per second, about 115 MB per hour.
- **Analysis frames**: the project's energy VAD splits audio into **30 ms** frames to compute energy [ref:project-chunking]. The ASR model has its own frames again (mel spectrogram windows); see [Digital Audio](/knowledge/digital-audio).

100 ms falls inside the 50–200 ms range AWS recommends for Transcribe streaming [ref:aws-tr-streaming], so the same frame works for both chunk-based and native streaming. The AudioWorklet only does cheap DSP (mono mix, resampling, int16 conversion); no networking or inference ever happens in the audio callback.

### Chunking: fixed, silence-based, overlapping {#chunking}

The project offers four chunking strategies for files (in Advanced settings of File Transcription) [ref:project-chunking]:

| Strategy | How it cuts | Risk |
|---|---|---|
| `full` | Sends the whole file; the provider may split internally (Parakeet splits about every 30 s at silences) | Memory use on very long files |
| `fixed` | Consecutive N-second windows, no overlap | Words cut at boundaries |
| `overlap` | N-second windows with step N − overlap; duplicates merged | Repeated or missing words if merged badly |
| `vad` | Cuts near the target length at the lowest-energy point | Depends on clear pauses existing |

For `vad`, `plan_vad` searches for the cut within the last 3 seconds before the target length, keeps each chunk at least 2 seconds long, and lets the last chunk grow by up to 2 seconds instead of leaving a tiny fragment.

**In a live session**, the cutter does not cut hard at exactly 10 seconds: once `chunk_seconds` of audio is buffered, it looks for **the quietest point in the last 2 seconds** and cuts there [ref:project-session]:

```python
# backend/app/recording/session.py — RecordingSession._maybe_cut
if not force:
    # cut at the quietest point of the last 2 s so words are not split mid-way
    win = min(2 * self.sr, pending // 2)
    tail = read_pcm16_range(self.pcm_path, self.sr, end - win, end)
    cut = chunking.find_silence_cut(tail, self.sr, 0, win / self.sr)
    end = end - win + int(cut * self.sr)
await self._enqueue(ChunkTask(self.next_index, self.chunk_start, end))
```

A live chunk is therefore roughly 8–10 seconds long. On Pause or Stop, the remaining audio is cut immediately (`force=True`) so the tail is never dropped.

### VAD: voice activity detection {#vad}

The project uses a home-made **energy VAD** with no extra dependency [ref:project-chunking]:

1. Split audio into 30 ms frames and compute RMS energy in dB: $E = 20 \log_{10}(\text{RMS})$.
2. Smooth with a 5-frame (150 ms) moving average so that longer pauses win over a single quiet frame.
3. The cut point is the frame with the lowest energy in the search window.

`is_silence` uses a −50 dB threshold: if fewer than 2% of frames exceed it, the chunk is treated as silence and **not sent to the model** — an empty final with `silence: true` is emitted. That saves compute and, for cloud providers, money.

Energy VAD is simple but easily mistakes steady background noise (fans, air conditioning) for speech and quiet speech for silence. **Silero VAD** is a popular neural-network VAD.

::: vendor Silero VAD (per its README, checked 2026-12-09)
One audio chunk of 30 ms or more is processed in under 1 ms on a single CPU thread; 8 kHz and 16 kHz are supported; the JIT model is about 2 MB; it was trained on corpora covering over 6,000 languages; install with `pip install silero-vad` and use `get_speech_timestamps` to get speech segments [ref:silero-vad].
:::

::: unverified Silero VAD in this project
The `chunking.py` docstring mentions using Silero when `silero-vad` is installed, but the chunk planners and the live session currently use the energy VAD; `BENCHMARK_REPORT.md` lists Silero VAD as NOT VERIFIED (not installed) [ref:project-report]. There is no data showing Silero would beat the energy VAD on this project's data.
:::

### Endpointing {#endpointing}

**Endpointing** is deciding that "the speaker has finished an utterance" so the result can be finalized. VAD answers "is there speech?"; endpointing uses that (plus a minimum silence duration, sometimes semantics) to close a segment.

- Amazon Transcribe streaming does its own endpointing: it splits the stream into "natural speech segments" — a pause or a change of speaker — and sends a final for each [ref:aws-tr-partial].
- The project's chunk-based mode has **no** real endpointing: a chunk is closed by **length** (about 10 seconds), only moving the cut to the quietest nearby point. A 15-second sentence still ends up in two chunks.

### Partial and final transcripts {#partial-final}

- **Final**: the settled result for a segment. In chunk-based mode each chunk yields exactly one final.
- **Partial**: a provisional result that may be replaced.

For local models, the project creates partials by **buffered re-decoding**: about every 2 seconds (`live_partial_interval_seconds = 2.0`), if the worker is idle and the queue is empty, it re-decodes the entire open chunk (at least 1 second, with at least 0.5 seconds of new audio) and sends a `partial` event [ref:project-session]. Partials are only enabled for local providers, because for cloud providers every re-decode costs money. In the browser, a partial is cleared once a final covers its end time [ref:project-recorder].

With Amazon Transcribe streaming, partial/final come from the service's `IsPartial` field; AWS also offers partial-result stabilization so earlier words settle sooner [ref:aws-tr-partial]. The project does not enable it.

### Timestamp alignment {#timestamps}

Each chunk is processed independently, so word timestamps are **relative** to the chunk start. The project adds the chunk's start time to obtain absolute timestamps:

$$
t_{\text{absolute}} = t_{\text{in chunk}} + \frac{\text{start\_sample}}{16000}
$$

With Transcribe streaming, the stream is closed when the user pauses; on resume, the new stream starts again at 0, so the project adds `_stream_offset` (seconds of audio received before). Note that paused time is not written to `audio.pcm`, so timestamps are **recording time**, not wall-clock time.

CTC word timestamps jitter by about 0.1–0.3 seconds near chunk edges — which is why timestamp-only merging caused errors (see next section) [ref:project-report].

### Transcript merging {#merging}

With non-overlapping chunks, merging just concatenates text in time order. With **overlapping** chunks, the same audio is recognized twice and duplicates must be removed. The project does this in `_splice_overlap` [ref:project-chunking]:

1. Take the last words of the merged result and the first words of the new chunk that lie inside the overlap (widened by 0.6 seconds on each side).
2. Normalize words (lowercase, strip punctuation at both ends).
3. Find the **longest common contiguous run of words** between the two sides.
4. Cut in the **middle** of that run: keep the first half from the previous chunk and the second half from the new one.
5. If no word is shared, fall back to the old rule: each chunk "owns" the words whose midpoint lies in its region (the boundary is the middle of the overlap).

Providers without word timestamps use `dedupe_text_overlap`: drop from the start of the new chunk the longest prefix (at most 12 words) that equals a suffix of the previous chunk.

::: project Improvement from text alignment (BENCHMARK_REPORT section 6)
Overlap 10 s / 2 s merged by timestamps only: WER 12.27%, 157 insertions. After switching to text alignment inside the overlap: WER **9.96%**, **46** insertions [ref:project-report].
:::

### WebSocket {#websocket}

**WebSocket** is a long-lived, two-way connection between browser and server that carries both text and binary frames. The project uses one WebSocket per recording session (`/ws/recordings/{id}`) with this protocol [ref:project-session]:

- Browser → server: JSON `start` (provider, device, precision, chunk_seconds, partials, sample_rate), binary audio frames, JSON `pause`, `resume`, `stop`, `ping`.
- Server → browser: `ready`, `ack`, `partial`, `final`, `stats`, `backpressure`, `gap`, `error`, `stopped`, `resumed`.

The server rejects sample rates other than 16,000 Hz — the browser must resample.

::: vendor The WebSocket API has no backpressure
MDN states: "The WebSocket API has no way to apply backpressure"; when messages arrive faster than the application can process them, it fills memory or pins the CPU; `WebSocketStream` is the alternative that provides backpressure [ref:mdn-websocket].
:::

That is why the project implements an **application-level acknowledgement** scheme (ACK by sequence number) instead of relying on WebSocket itself.

### Queues and backpressure {#queue-backpressure}

The **queue** decouples receiving audio from running the AI: the WebSocket receive loop never waits for the model. Each chunk is just a `ChunkTask(index, start_sample, end_sample)` — a few bytes, no audio — because the audio is already on disk.

- The `asyncio.Queue` is bounded by `LIVE_QUEUE_MAX = 4` [ref:project-config].
- When it is full, the task goes to an **overflow** list and the server sends a `backpressure` event with `backlog_s` (seconds of unprocessed audio). No audio is dropped; the worker drains the overflow as it catches up.
- A `stats` event after each chunk reports `queue_size`, `overflow_chunks`, `backlog_s`, `last_latency_s`, `worker_busy`.

Backpressure here is "soft": the server does not stop the browser from sending audio (the audio must be saved), it informs the user that text will arrive late. This is deliberate: for a recording, losing data is far worse than being late.

### Audio persistence {#persistence}

The principle: **write to disk first, process later**.

- Server: every valid frame is appended to `audio.pcm` and `flush()`ed immediately; on Stop the file becomes `original.wav` [ref:project-session].
- Browser: every frame stays in an `unacked` buffer until the server ACKs it. The server sends `ack` every 5 frames (0.5 seconds); the browser drops every frame with `seq ≤` the acknowledged number [ref:project-recorder].
- Disconnects: the browser retries up to 20 times, waiting `min(5 s, 0.5 s × attempt)`. The server keeps the session for `live_reconnect_grace_seconds = 60` seconds; on reconnect it sends `resumed` with `resume_from_seq` and the finals so far; the browser resends unacked frames with `seq ≥ resume_from_seq`; the server still ignores any frame whose `seq` is below the expected number (duplicate) and reports a `gap` if numbers jump.
- Limit: the browser buffer holds at most 1,200 frames = **120 seconds**. If the server is unreachable for longer, the oldest frames are dropped and the UI **shows a warning** — never a silent loss.

::: project Verification (B6)
Session `8ee99e68` (19.6 s of audio, with pause/resume): 0 sequence gaps, 0 lost audio; a pytest confirms that the stored duration matches the sent duration within 10 ms [ref:project-report].
:::

### Speakers: change detection, diarization, identification, overlapping speech {#speakers}

Four concepts are often confused; the project's `align.py` keeps them apart [ref:project-align]:

| Concept | Question answered | In the project |
|---|---|---|
| VAD | Where is there speech? | Energy VAD |
| Speaker change detection | When does the speaker change? | Implicit in diarization output |
| Speaker diarization | Who spoke when (anonymous labels)? | Sortformer (≤ 4 speakers), pyannote (optional, not verified), Amazon Transcribe speaker labels (not tested) |
| Speaker identification | Which real person is that label? | **Not done** |

**Overlapping speech** (two people talking at once) is the hardest part. When aligning with ASR, the project assigns each word to the turn with the **largest time overlap** (or the nearest turn if none overlaps), so a word belongs to one speaker even when two people actually talk together. With pyannote, the code prefers the "exclusive" output (one speaker at a time) when available.

Diarization in the project runs **after recording** (the "Speaker diarization" action after Stop), not inside the live session. Sortformer has streaming presets (`very_high_latency`, `low_latency`, expressed in 80 ms frames); the B7 measurement used the `very_high_latency` preset on a file [ref:project-sortformer].

::: project Two-speaker conversation diarization (B7)
Sortformer 4spk v2 + Parakeet on a 5-minute phone call: DER 8.9% (collar 0.25 s) against an approximate RTTM derived from per-channel VAD; 4 speakers detected while there were really 2 (the two extra labels cover very little time) [ref:project-report].
:::

## Worked example {#example}

### Why fixed 10-second chunks raise WER {#fixed-10s}

B5 ran the same model (Parakeet, GPU) on VIVOS-long — 1,000 VIVOS test sentences concatenated with 0.4 seconds of silence between them, 1,804.9 seconds in total (about 30 minutes) — changing only the chunking [ref:project-report]:

| Chunking | WER | CER | S / D / I | RTF |
|---|---|---|---|---|
| Fixed 5 s | 12.88% | 7.29% | 345 / 176 / 92 | 0.026 |
| **Fixed 10 s** | **11.58%** | 6.88% | 307 / **188** / 56 | 0.013 |
| Fixed 20 s | 10.38% | 5.47% | 306 / 126 / 62 | 0.009 |
| Fixed 30 s | 9.88% | 5.31% | 295 / 121 / 54 | 0.008 |
| Overlap 10 s / 2 s (merged by word alignment) | 9.96% | 5.54% | 282 / 146 / 46 | 0.017 |
| **VAD 10 s (cut at silences)** | **7.84%** | **4.06%** | 249 / **80** / 44 | 0.016 |
| VAD 20 s | 8.43% | 4.41% | 265 / 84 / 52 | 0.010 |
| Full file (provider splits ~30 s at silences) | 9.18% | 4.61% | 292 / 85 / 60 | 0.008 |

Reading the table:

- Same 10-second length, switching only from hard cuts to silence cuts: WER **11.58% → 7.84%**, i.e. hard cuts make WER about **48% higher in relative terms** ($(11.58 - 7.84)/7.84 \approx 0.477$).
- Most of the gain is in **deletions: 188 → 80** — the signature of words cut at boundaries: each half of a word lacks acoustic evidence, so the model drops it.
- With hard cuts, shorter is worse (5 s: 12.88%; 30 s: 9.88%) because there are more boundaries.
- Overlap 10 s / 2 s helps relative to hard cuts (9.96%) but costs more compute (RTF 0.017) and still trails silence-based cutting.

**Side calculation (derived from the table, not a separate measurement):** WER = (S + D + I) / N, so the number of reference words N ≈ 551 / 0.1158 ≈ 373 / 0.0784 ≈ 4,758. Hard 10-second cuts of 1,804.9 seconds create about 180 boundaries; silence cutting removes 178 errors, roughly one error per boundary.

::: warning Limits of the B5 result
- VIVOS-long was **artificially concatenated** with 0.4 seconds of silence between every sentence, so the VAD always finds a clean cut exactly at a sentence boundary. Natural conversation and classrooms — overlapping speakers, noise, few clear pauses — may gain much less.
- VIVOS is clean **read** speech from one speaker; absolute WER is optimistic compared with real classrooms.
- This is a **Parakeet CTC** result. Do not assume the same gain for Gemini, Amazon Transcribe or any other model — measure again.
:::

### Live session latency (B6) {#live-latency}

::: project Live transcription — Parakeet CPU, 10 s chunks (B6, session `8ee99e68`)
A fake microphone played VIVOS at 48 kHz → AudioWorklet → 16 kHz; 19.6 seconds of audio with pause/resume. Chunk latency (n = 3): mean 0.95 s, p50 0.95 s (p95 not available with fewer than 20 samples). Final transcript after pressing Stop: 0.96 s. Gaps/lost audio: 0/0. This is **chunk-based**, not native streaming: the text of each chunk appears about `chunk_seconds` + about 1 second after it was spoken [ref:project-report].
:::

The display latency of a word in chunk-based mode:

$$
L_{\text{word}} = (t_{\text{chunk closes}} - t_{\text{spoken}}) + W_{\text{queue}} + T_{\text{inference}}
$$

A word spoken at the start of a chunk waits almost the whole chunk length; a word at the end waits almost nothing. With 10-second chunks and $T_{\text{inference}} \approx 0.95$ s, the worst case is about 11 seconds and the average (derived, assuming speech is spread evenly) about 6 seconds. Partials make the wait feel shorter but do not change when the final arrives.

### How many live sessions can run at once? {#capacity}

With **one** inference worker (default `MAX_INFERENCE_WORKERS = 1`, and only one local model on the GPU), each session produces one chunk every $T_{\text{chunk}}$ seconds, and each chunk takes $T_{\text{inf}}$ seconds. Worker utilization:

$$
\rho = \frac{N \cdot T_{\text{inf}}}{T_{\text{chunk}}}
$$

The system is only stable when $\rho < 1$. When $\rho > 1$, the backlog grows at $N - T_{\text{chunk}} / T_{\text{inf}}$ seconds of audio per second.

Example with the B6 numbers ($T_{\text{inf}} = 0.95$ s, $T_{\text{chunk}} = 10$ s): theoretical capacity ≈ 10.5 sessions. With 12 sessions the backlog grows by ≈ 1.47 seconds of audio per second; after 10 minutes about 14.7 minutes of audio are waiting.

::: unverified Limits of this capacity estimate
- $T_{\text{inf}}$ comes from only 3 samples of a single session.
- On CPU, Parakeet already used about 7.6 cores (B1); with several sessions competing for the CPU, $T_{\text{inf}}$ will grow. Several parallel live sessions is a **NOT VERIFIED** item in the report.
- B8 shows that one model instance processes requests sequentially: concurrency only adds latency, not throughput (sequential ≈ 6.6 s of audio per second on short sentences) [ref:project-report].
:::

Try it with the concurrency calculator (enter chunk duration, inference time per chunk, number of workers and number of sessions):

```calculator
concurrency
```

## Deep dive {#deep-dive}

::: technical
**How does native streaming differ from buffered inference?**

| Aspect | Native streaming (cache-aware / streaming service) | Buffered / chunk-based with an offline model |
|---|---|---|
| Training | Trained with limited right context, matching inference | Trained on full utterances; inference on fragments → distribution mismatch |
| Compute | Each encoder frame processed once, activations cached | Overlap regions or partials decoded repeatedly |
| Latency | Close to the model's lookahead (hundreds of ms to 1–2 s) | ≥ chunk length for finals |
| Boundaries | No hard boundaries; segments closed by endpointing | An artificial boundary every chunk; needs careful cutting and merging |
| Accuracy | Usually below an offline model of the same size, due to missing right context | Close to offline with long, silence-aligned chunks; poor with hard cuts |

The re-decoding cost of the project's partials: an open chunk of length $\ell$ seconds is re-decoded about every 2 seconds, so the total audio decoded for a chunk of $T$ seconds is roughly $\sum_{k} 2k \approx T^2/4$ seconds (for $T = 10$: about 2+4+6+8 = 20 seconds of audio for partials, plus 10 seconds for the final). That is why partials only run when the worker is idle and the queue empty, and are disabled for cloud providers.

**Why do hard cuts cause deletions with CTC?** A CTC model assigns character probabilities to each encoder frame and then collapses them. A word cut in two leaves only part of its spectrum in each chunk; frames at the chunk edge also have less context in FastConformer's self-attention. The model then often emits nothing for that part (deletion) or a fragment of another word (substitution). The B5 numbers match this reasoning: deletions fall the most (188 → 80), substitutions moderately (307 → 249), insertions barely change (56 → 44).

**Finding the quietest cut point — real code:**

```python
# backend/app/audio/chunking.py
def frame_energy_db(samples, sr, frame_ms=30):
    hop = max(1, int(sr * frame_ms / 1000))
    n = len(samples) // hop
    x = samples[: n * hop].astype(np.float32).reshape(n, hop)
    rms = np.sqrt(np.mean(x * x, axis=1) + 1e-12)
    return 20 * np.log10(rms + 1e-12)

def find_silence_cut(samples, sr, search_from_s, search_to_s, frame_ms=30):
    a = max(0, int(search_from_s * sr)); b = min(len(samples), int(search_to_s * sr))
    if b - a < sr * frame_ms / 1000 * 2:
        return search_to_s
    e = frame_energy_db(samples[a:b], sr, frame_ms)
    if len(e) >= 5:  # smooth to prefer longer pauses over single quiet frames
        e = np.convolve(e, np.ones(5) / 5, mode="same")
    k = int(np.argmin(e))
    return (a / sr) + (k + 0.5) * frame_ms / 1000
```

(A few empty-input checks are omitted.) The cost is O(n) in the samples of the search window; 2 seconds at 16 kHz is only 32,000 samples, negligible next to inference. The weakness: `argmin` always returns a point, even when the window contains **no** pause at all (continuous speech) — the cut can still land mid-word. A stronger VAD (Silero) or endpointing with a minimum silence duration could report "no good cut here" and wait longer.

**Decoupling capture from inference.** The WebSocket receive loop only does O(1) work: check the sequence number, write to disk, maybe create a `ChunkTask`. Inference runs in a thread pool (`local_pool` or `cloud_pool`) via `run_in_executor`, so the event loop is never blocked. A `ChunkTask` holds only sample indices; the worker re-reads audio from `audio.pcm` when its turn comes (`read_pcm16_range`). Consequence: memory does not grow with the backlog, only disk does (32 KB/s per session).

**Ordering and consistency.** Finals are sent in the order the worker processes them, which is chunk order because there is one worker and a FIFO queue (the overflow list is FIFO too). At Stop the transcript is still sorted by `start` before writing `transcript.txt`, to be safe. A provider error on one chunk (timeout, network) is reported with an `error` event for that chunk but does **not** stop the session.

**Native streaming and pausing.** AWS recommends sending silence when nobody speaks to keep the stream going [ref:aws-tr-streaming]. The project chooses to close the stream on Pause so paused time is not billed, at the price of opening a new stream and offsetting timestamps. AWS also allows reconnecting to the same `SessionId` within 35 seconds after a dropped connection [ref:aws-tr-stream-api]; the project does not use this — if the connection to AWS drops mid-session, the session reports an error.

**Measuring latency correctly.** RTF is not live latency: B4 gives an RTF of 0.0083 on GPU for a 30-minute file, yet live text still arrives about 10 seconds late because the chunk has to close. The right live metrics are: each chunk's `latency_s` (inference time), `queue_wait_s`, `time_to_first_final_s`, `time_to_final_after_stop_s` (in the session summary) and `backlog_s` (in `stats` events).
:::

## Advantages {#advantages}

- **Strong offline models work live** (Parakeet reaches 5.76% WER on VIVOS-50) without a dedicated streaming model.
- **No audio loss**: disk first, ACK and resend after network drops, an unbounded on-disk overflow; verified 0 gaps / 0 loss (B6).
- **Silence-based cutting** is nearly free computationally yet reduced WER substantially on the test data (B5).
- **Simple, transparent protocol**: `stats`, `backpressure` and `gap` events let users and testers see what the system is doing.
- **The same 100 ms frame** serves both chunk-based mode and Amazon Transcribe streaming.

## Limitations {#limitations}

- **Final latency ≈ chunk length + ~1 s**; not instant captions.
- **No real endpointing** in chunk-based mode; long sentences are still split.
- **Energy VAD** is sensitive to background noise; Silero has not been integrated or measured.
- **Partials cost compute** because of re-decoding, and exist only for local models.
- **One worker**: parallel sessions grow the queue; not measured in practice.
- **Diarization does not run live**, Sortformer handles at most 4 speakers, and overlapping speech is not resolved (one speaker per word).
- **120-second browser buffer**: a longer outage loses the oldest audio (with a warning).
- **B5/B6 numbers come from VIVOS**: optimistic compared with real classrooms.

## Common misconceptions {#misconceptions}

| Misconception | Reality |
|---|---|
| "Text appearing while I speak means native streaming." | Live mode with Parakeet is chunk-based; partials are buffer re-decoding, not true streaming. |
| "An RTF of 0.01 means text appears after 0.1 seconds." | RTF measures processing speed; live latency is dominated by chunk length. |
| "Shorter chunks are more accurate because they are faster." | The opposite with hard cuts: 5 s gives 12.88% WER, 30 s gives 9.88% (B5). Shorter chunks only reduce latency. |
| "Silence-based cutting always cuts WER by 48%." | That was measured on VIVOS-long with artificial pauses, with Parakeet. Measure again on your data and provider. |
| "VAD tells you who is speaking." | VAD only says whether there is speech. Who speaks is diarization; who that person is, is identification. |
| "More overlap is always better." | Overlap adds compute and needs correct merging; timestamp-only merging once gave 12.27% WER (worse than no overlap). |
| "WebSocket guarantees no data loss." | WebSocket runs over TCP, but when the connection breaks, unsent or unprocessed data can be lost; application-level ACK and resend are needed. MDN also notes the WebSocket API has no backpressure. |
| "Backpressure means dropping audio under load." | In the project, backpressure is only a notification; the audio is still stored and processed later. |

## In this lab {#in-this-lab}

**[Live Transcription](/live) screen:** pick a technology and microphone, press "Start recording". The statuses Connecting → Loading model → Recording → Paused → Processing the last audio → Completed correspond to the `ready`, `paused`, `stopping` and `stopped` protocol events. **Advanced settings** holds the chunk length and the partial-results toggle; **Technical details** shows per-chunk latency, queue, backlog and the event log (`backpressure`, `gap`, reconnect warnings). Step-by-step guide: [Live Transcription](/guide/live-transcription).

**[File Transcription](/file) screen:** Advanced settings → chunking `full`, `fixed`, `overlap`, `silence-aligned` (vad) — reproduce experiment B5 on your own file, with a reference transcript to compute WER.

**Real configuration:** `LIVE_CHUNK_SECONDS` (default 10), `LIVE_QUEUE_MAX` (default 4), `MAX_INFERENCE_WORKERS` (1), `MAX_CLOUD_WORKERS` (4), `LOCAL_GPU_EXCLUSIVE` (true) [ref:project-config].

**Recommendation** (from `BENCHMARK_REPORT.md` section 7): replace hard chunks with silence-aligned chunks — the largest measured improvement at almost zero cost. Before deciding for classrooms, collect 1–2 hours of real classroom audio with transcripts (with consent) and rerun B5 and B6 on it.

See also: [NVIDIA Parakeet](/knowledge/nvidia-parakeet) for the model used live, [AWS services](/knowledge/aws-speech-genai#transcribe-streaming) for Transcribe streaming, [Benchmark & Evaluation](/knowledge/benchmark-evaluation) for reading WER and latency, and [System Design](/knowledge/system-design) for deploying many sessions.
