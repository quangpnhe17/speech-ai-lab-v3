---
title: NVIDIA Parakeet Deep Dive
description: Parakeet CTC 0.6B Vietnamese inside out: FastConformer, CTC, the model card, NeMo/PyTorch, the model loading lifecycle, CPU/GPU inference and measured numbers from this lab.
---

## Overview {#overview}

`nvidia/parakeet-ctc-0.6b-Vietnamese` is the speech recognition model this lab runs **locally**, on your own CPU or GPU, with no cloud API involved. It is the reference self-hosted option in every screen that transcribes: Live Transcription, File Transcription and Benchmark.

This chapter separates three kinds of knowledge that are easy to mix up:

1. **The Parakeet family** — what NVIDIA publishes about Parakeet models in general (FastConformer encoder + CTC, RNN-T or TDT decoder).
2. **This specific checkpoint** — what the model card of the Vietnamese CTC 0.6B model says, and only that.
3. **This lab's implementation and measurements** — how `backend/app/providers/stt/parakeet.py` downloads, loads, warms up and runs the model, and what was measured on the development laptop.

Capabilities of one Parakeet variant (for example native streaming or long-audio local attention in other checkpoints) are **not** automatically capabilities of the Vietnamese checkpoint. The background on CTC, encoders and decoding is in [Automatic Speech Recognition](/knowledge/speech-recognition).

## What problem does it solve? {#problem}

A team that needs Vietnamese transcripts has broadly three options: a managed cloud ASR service, a multimodal LLM, or a self-hosted model. Self-hosting answers concerns that cloud services cannot:

- **Data stays on your machine.** Classroom or meeting recordings never leave the server.
- **No per-minute API fee.** You pay for hardware, electricity and operations instead — which is not zero (see [System design](/knowledge/system-design)).
- **Works offline** once the checkpoint is downloaded.
- **Predictable behaviour.** Same checkpoint, same decoding → same output; no silent model updates.

Parakeet CTC 0.6B Vietnamese is a good candidate because it is specialized for Vietnamese, is published with an explicit commercial-use license, is small enough for a 4 GB laptop GPU, and — being CTC — decodes very fast.

## Simple explanation {#simple}

::: basic
**What Parakeet is.** A neural network, about 600 million numbers ("parameters") learned from roughly 2,000 hours of Vietnamese speech with transcripts. Given a recording, it writes what was said, with punctuation and capital letters.

**Why it does not need the internet.** The whole model is one file (2.44 GB) downloaded once from Hugging Face into the lab's `backend/models` folder. After that, recognition is just arithmetic on your own processor. No audio is sent anywhere.

**How it reads audio.** It listens to the sound in tiny slices, compresses every 80 milliseconds of sound into one "summary", and for each summary says which piece of text (or "nothing") is being spoken. A simple rule then glues the pieces into words. That rule is CTC, explained step by step in [Automatic Speech Recognition](/knowledge/speech-recognition#ctc).

**CPU or GPU?** Both work. On the lab's laptop, the GPU processed audio about 30 times faster than real time on short sentences, the CPU about 6–7 times faster than real time. Thirty minutes of audio took 15 seconds on the GPU and about 2 minutes on the CPU.

**Why a Vietnamese-only model can be an advantage.** All of its capacity is spent on Vietnamese: six tones, dialects, Vietnamese spelling. A multilingual model spreads the same capacity across dozens of languages.

**When it is not the right choice.** If you need speakers separated, translation, a summary in the same step, languages other than Vietnamese, or truly word-by-word live captions with sub-second delay, you need other tools or another model.
:::

::: technical
In one sentence: Parakeet-CTC-0.6B Vietnamese is a **FastConformer encoder with 8× depthwise-separable convolutional subsampling and a CTC output layer over a BPE tokenizer**, distributed as a single NeMo `.nemo` archive, run through `ASRModel.restore_from(...)` and `model.transcribe(...)` on PyTorch. It is a non-streaming (full-context) model; the lab provides live transcription by chunk-based inference around it.
:::

## Architecture {#architecture}

```mermaid
flowchart LR
  A["Audio: mono 16 kHz float32"] --> B["Feature extraction: log-mel, 10 ms hop"]
  B --> C["Subsampling: 3 depthwise-separable conv layers, 8x, 80 ms per frame"]
  C --> D["FastConformer blocks: self-attention + conv kernel 9 + feed-forward"]
  D --> E["CTC decoder: linear + softmax over BPE tokens + blank"]
  E --> F["Greedy collapse: merge repeats, drop blanks"]
  F --> G["Transcript with punctuation + word/segment/char timestamps"]
```

The required high-level view — **Audio → Feature Extraction → FastConformer Encoder → CTC Decoder → Transcript** — is the five-box spine of the diagram above; the extra boxes show where subsampling and the collapse rule happen.

### The Parakeet family {#parakeet-family}

NVIDIA's NeMo documentation defines Parakeet as "a family of ASR models with a FastConformer Encoder and a CTC, RNN-T, or TDT decoder", and lists checkpoints such as Parakeet-CTC-0.6B/1.1B, Parakeet-RNNT-0.6B/1.1B, Parakeet-TDT-1.1B and Parakeet-TDT-0.6B V2 [ref:nemo-asr-models].

| Variant (examples) | Decoder | Language(s) per model card | License per model card | Notes |
|---|---|---|---|---|
| parakeet-ctc-1.1b | CTC | English, lowercase, no punctuation | CC-BY-4.0 | Developed with Suno.ai [ref:hf-parakeet-ctc-1.1b] |
| parakeet-tdt-0.6b-v3 | TDT | 25 European languages (no Vietnamese) | CC-BY-4.0 | PnC; local attention for long audio; chunked streaming script [ref:hf-parakeet-tdt-v3] |
| **parakeet-ctc-0.6b-Vietnamese** | **CTC** | **Vietnamese** (title: "Unified Vietnamese–English CS") | **NVIDIA Open Model License Agreement** | This lab's model [ref:hf-parakeet-vi] |

Facts verified on 2026-12-09. The point of this table: licenses, languages and features differ **per checkpoint**. Long-audio local attention and streaming scripts documented for TDT v3 are not documented for the Vietnamese CTC checkpoint.

### FastConformer {#fastconformer}

FastConformer is NVIDIA's redesign of the Conformer encoder (convolution-augmented Transformer). The paper by Rekesh et al. (ASRU 2023) changes the downsampling scheme [ref:fastconformer-2023]:

- **8× downsampling instead of 4×**: frames go from 10 ms to 80 ms, using three depthwise-separable convolutional subsampling layers with 256 channels.
- **Smaller convolution kernel** inside the Conformer blocks: 9 instead of 31.
- Result reported in the paper: about 2.9× fewer multiply-adds for the encoder with global attention and about 2.8× faster than an equivalent Conformer; NeMo's documentation describes the encoder as "about 2.4x faster" in its own comparison [ref:nemo-asr-models].
- **Limited-context attention** plus a global token, after fine-tuning, lets the paper's models transcribe up to 11 hours in one pass.

::: vendor
The Parakeet Vietnamese model card describes the model as "Parakeet-CTC (also known as FastConformer-CTC) … an optimized version of Conformer model … with 8x depthwise-separable convolutional downsampling with CTC loss", with 600 million parameters [ref:hf-parakeet-vi]. Layer count, hidden size and number of attention heads are not stated on the card; they are in the checkpoint's embedded configuration.
:::

::: technical
Why 8× matters for this model: one second of speech becomes 12.5 encoder frames. A 30-second chunk is 375 frames, so the self-attention matrix per head per layer is $375^2 \approx 1.4 \times 10^5$ entries — cheap. Thirty minutes in one pass would be 22,500 frames and $\approx 5 \times 10^8$ entries per head per layer — the reason the model card warns that maximum input length depends on GPU memory and the lab splits long audio. The model card does not say the Vietnamese checkpoint was fine-tuned for limited-context attention, so the lab does not switch it to local attention.
:::

### The CTC decoder {#ctc-decoder}

On top of the encoder sits a CTC head: a linear projection from each encoder frame to the vocabulary size plus one blank, followed by log-softmax. Decoding is the collapse rule from Graves et al. (2006) — merge repeats, then remove blanks [ref:graves-ctc-2006]. With NeMo's default greedy decoding this is a per-frame argmax, which is why decoding time is negligible compared with the encoder.

The tokenizer is a subword (BPE) tokenizer built from the training transcripts; the model was trained with NeMo's `speech_to_text_ctc_bpe.py` example and the FastConformer CTC configuration [ref:hf-parakeet-vi]. The card does not publish the vocabulary size.

Unlike the TDT and RNN-T members of the family [ref:tdt-2023], this checkpoint has **no prediction network**: outputs at different frames are conditionally independent given the audio. That makes it fast and fully parallel, and is the reason an optional external language model exists.

### What the model card says {#model-card-facts}

::: vendor
As of 2026-12-09, per the model card and file listing [ref:hf-parakeet-vi] [ref:hf-parakeet-vi-files]:

| Item | Model card |
|---|---|
| Name / version | Parakeet-CTC-0.6B Unified Vietnamese–English CS; version "Parakeet-CTC-0.6B-unified ASR Vietnamese_1.1" |
| Architecture | FastConformer-CTC, 8× depthwise-separable conv downsampling, CTC loss |
| Parameters | 600 million |
| License | NVIDIA Open Model License Agreement; "ready for commercial and non-commercial use" |
| Language | Vietnamese (vi) |
| Input | Audio (.wav, .mp3, .flac, .ogg, .m4a), **mono required**, max length depends on GPU memory |
| Output | Text string; most training transcripts had punctuation & capitalization generated by Qwen3 (FLEURS kept original PnC); "does not handle special characters" |
| Timestamps | `transcribe(..., timestamps=True)` → `timestamp['word']`, `['segment']`, `['char']` |
| Checkpoint | `parakeet-ctc-0.6b-vi.nemo`, 2.44 GB |
| Optional LM | 4-gram KenLM `.bin` (174 MB) + filtered lexicon (9.1 MB); Flashlight decoder, beam_size 64, beam_alpha 0.3, beam_beta 0.5, beam_size_token 32, beam_threshold 20.0; LM trained on Vietnamese Wikipedia + dictionary + proper/place names |
| Training data | ~2,000 h from 10 datasets: Common Voice 20.0, VietMed-L, LSVSC, FLEURS, InfoRe 2, FOSD, VAIS, VLSP 2020, VSV-1100, MS-SNSD |
| WER (PnC errors excluded) | Blind test: VIVOS 5.96, VLSP 2021 Task 2 8.99, ViMD 11.02, Gigaspeech 2 11.23 (avg 9.30). In-domain: MCV-Vi-20 8.58, FOSD 9.67, LSVSC 5.15, FLEURS 6.86, VLSP 2021 Task 1 13.60, VietMed 14.52 (avg 9.73) |
| Runtime / hardware | NeMo 2.6; GPUs Ampere, Blackwell, Hopper, Volta (tested on A10, A100, A30, H100, Jetson Orin, L4, L40, T4, V100); Linux preferred |
| Fine-tuning | Supported (can be used as a pre-trained checkpoint) |

The license page itself is titled "NVIDIA Open Model License Agreement" (last modified 2025-10-24) and states that models are commercially usable and that NVIDIA claims no ownership of outputs [ref:nvidia-open-model-license]. Read the full agreement before commercial deployment; this summary is not legal advice.
:::

The card states neither the input sample rate nor whether the WER table used greedy or LM decoding. NeMo's inference documentation states that audio must be 16 kHz mono [ref:nemo-asr-inference], and the lab's research notes record `sample_rate: 16000` in the checkpoint's preprocessor configuration [ref:project-model-research].

::: warning What is not on the card
The model card (2026-12-09) does not document native streaming, ONNX export, TensorRT, or quantized (INT8/INT4) versions of this checkpoint. The Hugging Face hub lists some third-party quantized derivatives, which were not evaluated. This lab therefore claims **none** of these features.
:::

## How it works {#how-it-works}

### NVIDIA NeMo and PyTorch {#nemo-pytorch}

::: basic
**PyTorch** is the engine that does the math (matrix multiplications on CPU or GPU). **NeMo** is NVIDIA's toolkit built on top of PyTorch that knows how speech models are assembled: how to read the `.nemo` file, compute the spectrogram, run the encoder and decode CTC. The lab calls NeMo; NeMo calls PyTorch; PyTorch calls the CPU or the CUDA GPU.
:::

::: technical
| Layer | Role in this lab | Version on the dev machine |
|---|---|---|
| `nemo_toolkit[asr]` | Restores the model class from the `.nemo` archive (config + weights + tokenizer), provides `transcribe()`, preprocessing, decoding, timestamps | 2.6.2 (card: NeMo 2.6) |
| PyTorch | Tensors, autograd-free inference (`torch.inference_mode()`), CUDA kernels, caching allocator, `torch.autocast` | 2.8.0+cu126 |
| CUDA runtime / driver | GPU execution | CUDA 12.6 wheels, driver 546.30 |
| `huggingface_hub` | Downloads the single checkpoint file | — |

A `.nemo` file is a NeMo archive bundling the model configuration, the trained weights and tokenizer artifacts, so `restore_from()` can rebuild the exact `ASRModel` subclass (here a CTC BPE model) without any code describing the architecture. Importing NeMo is itself expensive (tens of seconds on first import), which is visible in the lab's cold-load measurements.
:::

### Model loading lifecycle in this lab {#loading-lifecycle}

Nothing is loaded at backend startup. The registry builds one provider instance per model lazily, and the model is loaded on first use or from Model Management [ref:project-registry].

```mermaid
sequenceDiagram
  participant UI as Model Management or first request
  participant P as ParakeetProvider
  participant R as Registry
  participant HF as Hugging Face Hub
  participant NM as NeMo + PyTorch
  UI->>P: load(device)
  alt checkpoint missing
    P->>HF: hf_hub_download(model, "parakeet-ctc-0.6b-vi.nemo")
    HF-->>P: backend/models/nvidia__parakeet-ctc-0.6b-Vietnamese/...
  end
  opt device is cuda
    P->>R: make_room_on_gpu(self)
    R-->>P: other local models on CUDA unloaded
  end
  P->>NM: import nemo.collections.asr
  P->>NM: ASRModel.restore_from(path, map_location=device)
  P->>NM: model.eval() then model.to(device)
  opt device is cuda
    P->>NM: warm-up transcribe of 2 s noise, then synchronize + empty_cache
  end
  P-->>UI: loaded, import_s, load_s, cuda_warmup_s
```

Step by step, as implemented in `backend/app/providers/stt/parakeet.py` [ref:project-parakeet-provider]:

1. **Where the model is stored.** `local_dir` = `MODELS_DIR` / `nvidia__parakeet-ctc-0.6b-Vietnamese`, file `parakeet-ctc-0.6b-vi.nemo`. On the dev machine: `backend/models/nvidia__parakeet-ctc-0.6b-Vietnamese/parakeet-ctc-0.6b-vi.nemo` (2.44 GB). The repository is public, so `HF_TOKEN` is optional.
2. **Download** with `hf_hub_download(..., local_dir=...)`. If the file is already there, the call returns in under 2 s and is reported as "already cached".
3. **GPU exclusivity.** Before loading on CUDA, `make_room_on_gpu` unloads every other local model resident on the GPU when `LOCAL_GPU_EXCLUSIVE=true` (default). The reason is in the code comment: Parakeet + PhoWhisper + Sortformer reached 3.9 of 4.0 GB, causing OOM or silent WDDM paging that distorted timings [ref:project-registry].
4. **Restore** with `ASRModel.restore_from(path, map_location=device)`, then `eval()` and `.to(device)`. On CPU, `TORCH_NUM_THREADS` (if set > 0) fixes the thread count.
5. **CUDA warm-up.** One 2-second transcription of low-level noise, `torch.cuda.synchronize()`, then `torch.cuda.empty_cache()`. Counted as load time, never as inference time.
6. **Move** between CPU and GPU without reloading from disk (`_move`), emptying the CUDA cache when leaving the GPU.
7. **Unload** drops the reference, runs `gc.collect()` and `torch.cuda.empty_cache()`.

::: project
Why step 5 exists — benchmark report, section 6 [ref:project-benchmark-report]: the first CUDA inference allocated ~4.7 GB on the 4 GB GPU, spilled into shared system memory (WDDM), and PyTorch's caching allocator kept reusing the spilled blocks. Long-audio GPU RTF was 0.054 with a VRAM peak of 4.69 GB; after adding warm-up + `empty_cache` at load, RTF became **0.0083** with a peak of 2.49 GB.
:::

### CPU and GPU inference {#cpu-gpu-inference}

::: basic
The same model file runs on both. The CPU has a handful of powerful cores; the GPU has thousands of small ones that are ideal for the large matrix multiplications inside the encoder. Both give the **same text** in this lab (identical WER in fp32), only the speed differs.
:::

::: technical
`_decode()` wraps `model.transcribe()` in `torch.inference_mode()` (no autograd bookkeeping). On CPU, PyTorch uses its intra-op thread pool — the lab measured ~7.6 cores busy on average on the 8-core/16-thread Ryzen. On CUDA, the encoder runs as GPU kernels; the provider calls `torch.cuda.synchronize()` before stopping the clock so measured time includes all queued GPU work.

Precision: on CUDA, `fp16`/`bf16` options use `torch.autocast` — the weights stay fp32 in memory, selected operations run in half precision. This is **not** weight quantization and does not halve VRAM for weights.
:::

::: project
Benchmark B1, run `984090bf` (VIVOS-50, 213.7 s audio, 3 repeats + 1 warm-up) [ref:project-benchmark-report]:

| Target | WER | CER | RTF | Latency mean / p95 (s) | Cold load (s) | VRAM peak |
|---|---|---|---|---|---|---|
| CPU fp32 | 5.76% | 2.78% | 0.151 | 0.644 / 0.968 | 50.9* | — |
| GPU fp32 | 5.76% | 2.78% | **0.034** | 0.147 / 0.158 | 11.4 | 2.37 GB |
| GPU fp16 (autocast) | 8.80% | 6.23% | 0.037 | 0.157 / 0.219 | 11.5 | 2.34 GB |

\* First load in the process, including the NeMo import (~10–30 s); later loads 6–9 s. GPU cold load includes CUDA warm-up. GPU was ~4.4× faster than CPU. fp16 autocast was **not faster and less accurate** (deletions 21 → 78), so it is not recommended.
:::

### Batch transcription {#batch-transcription}

`model.transcribe()` accepts a list of file paths or NumPy arrays and a `batch_size` [ref:nemo-asr-inference]. The lab always passes in-memory float32 arrays (already decoded and resampled to 16 kHz by the audio pipeline), so NeMo never touches the original MP3/M4A files.

- **Short audio** (≤ 1.2 × `parakeet_chunk_seconds`, i.e. ≤ 36 s with the default 30 s): one call with one clip.
- **Long audio**: `plan_vad()` plans ~30 s chunks cut at the quietest point near each target boundary, clips are decoded in groups of `batch_size`, and `merge_chunk_words()` shifts word timestamps to absolute time and joins the chunks. A `CancelToken` is checked between groups.

::: project
Benchmark B4, run `200595e8` (VIVOS-long, 1804.9 s ≈ 30 min, full file) [ref:project-benchmark-report]: GPU fp32 WER 9.18%, RTF **0.0083**, 15.0 s processing, VRAM peak 2.49 GB; CPU fp32 WER 9.18%, RTF 0.068, 123.2 s, RSS peak 8.0 GB. 60-minute audio has **not** been measured.
:::

::: project
Benchmark B8, runs `b5605240` / `92b1074b` (VIVOS-20, CPU, 4 concurrent requests): throughput 8.30 / 7.59 s of audio per second versus ≈ 6.6 s/s sequential; latency per request rose to 1.84–2.02 s mean; all 80 outputs identical to sequential runs. One model instance serializes inference (the provider holds a lock), so concurrency adds queueing, not throughput. More throughput needs batching or more instances [ref:project-benchmark-report].
:::

### Buffered inference vs native streaming {#buffered-vs-streaming}

::: basic
"Streaming" in the strict sense means the model updates its words continuously while you are still speaking. Parakeet Vietnamese was not published as a streaming model. The lab's Live Transcription therefore collects about 10 seconds of audio, cuts at a quiet moment, transcribes that piece, and shows the result — about one chunk length plus roughly one second after you spoke. Between finals, the lab can show a provisional ("partial") text by re-transcribing the unfinished piece.
:::

::: technical
NeMo distinguishes **buffered** pipelines, which use "overlapping chunks with any offline model", from **cache-aware** streaming models that "process each frame once using cached activations" and must be trained for it [ref:nemo-asr-inference] [ref:nemo-asr-models]. The Vietnamese checkpoint is a full-context offline model; nothing on its card indicates cache-aware training. The provider declares `native_streaming=False, buffered_streaming=True`.

The live path, from `backend/app/recording/session.py` [ref:project-live-session]:

1. Browser AudioWorklet resamples to 16 kHz PCM16 and sends sequence-numbered frames over WebSocket.
2. Every frame is appended to `audio.pcm` on disk first (capture never waits for AI).
3. When ≥ `LIVE_CHUNK_SECONDS` (default 10) are pending, the scheduler cuts at the **quietest point of the last 2 s** and enqueues a `ChunkTask` (sample range only) into a bounded queue (`LIVE_QUEUE_MAX`, default 4); overflow goes to a backlog list, never dropped.
4. The inference worker reads the range from disk, skips pure silence, and calls `ParakeetProvider.transcribe()` in the local thread pool; word timestamps are shifted by the chunk offset.
5. Optional partials: every 2 s, if the worker is idle, the still-open chunk is re-decoded (local models only, so no cloud cost).
6. On Stop, the remaining audio is forced into a final chunk; the WAV and transcript are written.
:::

::: project
Benchmark B6, live session `8ee99e68` (Parakeet CPU, 10 s chunks, 19.6 s audio with pause/resume): chunk latency mean 0.95 s (n = 3, p95 not available), final transcript 0.96 s after Stop, 0 sequence gaps, 0 lost audio. A chunk's final text appears about chunk_seconds + ~1 s after speech [ref:project-benchmark-report].
:::

### Timestamps {#timestamps-parakeet}

With `timestamps=True`, NeMo returns a `Hypothesis` whose `timestamp` dict contains `word`, `segment` and `char` entries [ref:hf-parakeet-vi]. The lab converts them in `_hyp_to_dict()` into `{"word","start","end"}` and `{"start","end","text"}` lists rounded to milliseconds. These feed SRT export, chunk merging and the alignment of ASR words with Sortformer speaker turns in Speaker Diarization.

Precision limits: an encoder frame is 80 ms and CTC emissions are peaky, so word boundaries are approximate. The lab found CTC timestamps off by ~0.1–0.3 s at chunk edges; merging overlapping chunks by timestamp alone produced repeated/missing words (overlap 10/2: WER 12.27%, 157 insertions), fixed by text alignment inside the overlap (WER 9.96%, 46 insertions) [ref:project-benchmark-report].

### Optional language model and lexicon {#lm-lexicon}

The model repository ships a 4-gram KenLM binary (174 MB) and a filtered lexicon (9.1 MB) intended for beam search with the Flashlight decoder, with recommended parameters listed on the card [ref:hf-parakeet-vi-files] [ref:hf-parakeet-vi]. NeMo's documentation explains the shallow-fusion score `acoustic_score + beam_alpha*lm_score + beam_beta*seq_length`, and that KenLM and beam decoders are not installed by default [ref:nemo-ngram-lm].

::: unverified
The lab **does not** use the LM or the lexicon: it decodes greedily. Installing the Flashlight bindings on Windows was not verified, and the effect of the LM on WER (VIVOS or classroom audio) has not been measured. The card does not report WER with versus without the LM. A lexicon can also block correct out-of-lexicon names and new terms.
:::

## Worked example {#example}

### Code examples from this project {#code-examples}

**1. Download and restore** — adapted from `ParakeetProvider.download()` / `load()` in `backend/app/providers/stt/parakeet.py` [ref:project-parakeet-provider]:

```python
from pathlib import Path
from huggingface_hub import hf_hub_download
import nemo.collections.asr as nemo_asr

MODEL = "nvidia/parakeet-ctc-0.6b-Vietnamese"
CKPT = "parakeet-ctc-0.6b-vi.nemo"
local_dir = Path("backend/models") / MODEL.replace("/", "__")   # MODELS_DIR / nvidia__parakeet-ctc-0.6b-Vietnamese

hf_hub_download(MODEL, CKPT, local_dir=str(local_dir))           # once; later runs are offline

device = "cuda"   # or "cpu"
model = nemo_asr.models.ASRModel.restore_from(str(local_dir / CKPT), map_location=device)
model.eval()
model = model.to(device)
```

**2. CUDA warm-up** — the real method from the same file:

```python
def _cuda_warmup(self) -> float:
    import torch
    t0 = time.perf_counter()
    x = (0.01 * np.random.default_rng(0).standard_normal(16000 * 2)).astype(np.float32)
    with torch.inference_mode():
        self._model.transcribe([x], batch_size=1, timestamps=True, verbose=False)
    torch.cuda.synchronize()
    torch.cuda.empty_cache()
    return round(time.perf_counter() - t0, 2)
```

**3. Decoding with optional autocast** — the real `_decode()` method:

```python
def _decode(self, clips: list[np.ndarray], options: STTOptions) -> list:
    import torch
    model = self._model
    precision = options.precision if self._device == "cuda" else "fp32"
    dtype = {"fp16": torch.float16, "bf16": torch.bfloat16}.get(precision)
    with torch.inference_mode():
        if dtype is not None:
            with torch.autocast("cuda", dtype=dtype):
                return model.transcribe(clips, batch_size=max(1, options.batch_size),
                                        timestamps=options.timestamps, verbose=False)
        return model.transcribe(clips, batch_size=max(1, options.batch_size),
                                timestamps=options.timestamps, verbose=False)
```

**4. Reading the hypothesis** — usage in a standalone script, mirroring `_hyp_to_dict()`:

```python
import numpy as np
import soundfile as sf

audio, sr = sf.read("sample_16k_mono.wav", dtype="float32")   # must already be 16 kHz mono
assert sr == 16000 and audio.ndim == 1

hyp = model.transcribe([audio], batch_size=1, timestamps=True, verbose=False)[0]
print(hyp.text)
for w in hyp.timestamp["word"]:
    print(f'{w["start"]:7.2f} {w["end"]:7.2f}  {w["word"]}')
```

`soundfile` is used here only for the standalone example; inside the lab, audio is decoded with FFmpeg and passed as arrays. The provider raises `bad_sample_rate` if anything other than 16 kHz reaches it.

### Turning measurements into capacity {#numbers}

RTF (real-time factor) = processing time ÷ audio duration. From B1, CPU RTF 0.151 means one second of audio costs 0.151 s of processing, i.e. about 6.6× faster than real time; GPU RTF 0.034 is about 29×. B4's 30-minute file at RTF 0.0083 took 15.0 s. Remember that RTF is throughput, not live latency.

```calculator
rtf
```

Weight memory: 600 million parameters × 4 bytes (fp32) ≈ 2.4 GB, consistent with the 2.44 GB checkpoint file and with the 2.37 GB torch VRAM peak measured on short sentences — the weights dominate. The calculator excludes activations, CUDA context and allocator overhead.

```calculator
model-memory
```

For live use, combine chunk length, per-chunk inference time and the number of simultaneous recordings:

```calculator
concurrency
```

## Deep dive {#deep-dive}

### Why fp16 autocast hurt this model {#fp16}

::: technical
Two effects explain B1. **Speed**: for short utterances on a small GPU, the run time is dominated by kernel launches, feature extraction and fixed overhead rather than by matrix-multiply throughput, so half precision gains little (RTF 0.034 → 0.037). **Accuracy**: autocast changes numerics inside the encoder and the log-softmax; with a CTC head trained in fp32, small shifts can flip a token's argmax to blank — exactly what the deletion count shows (21 → 78). Weight memory does not shrink under autocast (2.37 → 2.34 GB peak). The model card does not publish half-precision results. Conclusion for this lab: keep fp32 unless a future measurement on your hardware says otherwise.
:::

### Long audio and memory {#long-audio}

::: technical
The model card states the maximum input length is limited by GPU memory [ref:hf-parakeet-vi]; the encoder uses full self-attention, so memory grows with the square of the number of frames. The provider therefore splits anything longer than 1.2 × `parakeet_chunk_seconds` (setting in `backend/app/core/config.py`, default 30.0) into silence-aligned chunks, decodes them in batches and keeps only per-chunk text and word timestamps — intermediate tensors are not accumulated on the GPU. Measured VRAM peak on 30 minutes stayed at 2.49 GB.

NeMo documents a local-attention mode for long audio (`change_attention_model("rel_pos_local_attn", ...)`) [ref:nemo-asr-inference], and the FastConformer paper shows it works after fine-tuning with a global token [ref:fastconformer-2023]. Whether the Vietnamese checkpoint keeps its accuracy with local attention is **not verified**, so the lab does not use it.

Chunk boundaries cost accuracy: B5 shows full-file decoding (internal ~30 s silence cuts) at 9.18% WER and VAD 10 s at 7.84%, versus fixed 10 s at 11.58% (run `833a2770`). See [Automatic Speech Recognition](/knowledge/speech-recognition#chunk-boundary).
:::

### Deployment requirements {#deployment}

| Requirement | What the lab uses / measured | Vendor statement |
|---|---|---|
| OS | Windows 11 native (no WSL) — works | Linux preferred/supported |
| GPU | RTX 3050 Ti Laptop 4 GB (Ampere), driver 546.30 — works | Ampere, Blackwell, Hopper, Volta; tested on data-centre GPUs and Jetson Orin |
| CPU-only | Ryzen 7 5800H, RTF 0.151 (short), 0.068 (30 min) | Not discussed on the card |
| RAM | RSS peak 4.4 GB (CPU, short) to 8.0 GB (CPU, 30 min) | Not stated |
| VRAM | Peak 2.37–2.49 GB (fp32) | Not stated |
| Disk | 2.44 GB checkpoint (+ 183 MB LM/lexicon if used) | File sizes on the hub |
| Software | Python 3.11, torch 2.8.0+cu126, nemo_toolkit 2.6.2 | NeMo 2.6, `pip install -U nemo_toolkit['asr']` |
| Network | Only for the first download | — |

Step-by-step setup is in [Parakeet setup](/guide/setup-parakeet); hardware background in [Hardware & infrastructure](/knowledge/hardware-infrastructure).

### Why Vietnamese specialization can be an advantage {#vietnamese-specialization}

::: technical
A 600M-parameter model whose tokenizer, training data and PnC labels are all Vietnamese spends its entire vocabulary and capacity on Vietnamese syllables and tone marks, rather than sharing a multilingual tokenizer across scripts. Its ~2,000-hour training mix of ten datasets includes, for example, crowd-sourced read speech (Common Voice), medical speech (VietMed-L) and a noisy-speech corpus (MS-SNSD) [ref:hf-parakeet-vi]. The trade-off is reach: it does not translate, does not transcribe other languages, and English terms rely on what the Vietnamese–English "CS" training covers, which has no published evaluation.
:::

## Advantages {#advantages}

- **Local and private**: no audio leaves the machine; offline after one download.
- **Fast**: CTC greedy decoding; on a 4 GB laptop GPU, 30 minutes of audio in 15 s; CPU still ~6.6× faster than real time on short sentences.
- **Accurate on clean Vietnamese**: 5.76% normalized WER on VIVOS-50 in this lab, consistent with the 5.96% VIVOS figure on the card.
- **Readable output**: punctuation and capitalization included.
- **Word timestamps** for subtitles, diarization alignment and chunk merging.
- **Explicit license** that allows commercial use (NVIDIA Open Model License Agreement).
- **Deterministic**: CPU and GPU fp32 gave identical WER; concurrent runs produced identical outputs.

## Limitations {#limitations}

- **Not a native streaming model**: live captions are chunk-based with ~chunk length + ~1 s delay.
- **Full attention**: long audio must be chunked; chunk boundaries can cost accuracy.
- **No diarization, no translation, Vietnamese only.**
- **Telephone / narrow-band audio** was visibly worse in this lab (no reference, so no WER).
- **No published ONNX, TensorRT or quantized version** of this checkpoint; fp16 autocast degraded accuracy here.
- **Cold start**: 50.9 s first load on CPU (NeMo import included), 11.4 s on GPU.
- **Hardware and OS** used here (Windows, 4 GB laptop GPU) are outside the vendor's listed test configurations.
- **Single instance = sequential**: concurrency increases latency, not throughput.

### When Parakeet is not suitable {#when-not-suitable}

| Need | Why Parakeet Vietnamese does not fit | Look at |
|---|---|---|
| Sub-second, word-by-word live captions | Offline model; chunk-based live only | Native streaming services; [Real-time speech](/knowledge/realtime-speech) |
| Many languages in one model | Vietnamese only | [Whisper ecosystem](/knowledge/whisper-ecosystem) |
| Transcript + summary + structured answer in one call | ASR only | [Gemini multimodal](/knowledge/gemini-multimodal) |
| No GPU and many simultaneous streams | CPU ≈ 6–7 real-time streams in theory, before queueing | Managed ASR or a GPU server |
| Who-spoke-when | No diarization | Sortformer in [Speaker diarization](/diarization) |
| Heavy domain jargon or many names | No hotword biasing in the lab's greedy path | Test the KenLM path, fine-tune, or a service with custom vocabulary |

## Common misconceptions {#misconceptions}

| Misconception | Reality |
|---|---|
| "Parakeet supports streaming, so this model does." | Streaming is a property of specific checkpoints/scripts; the Vietnamese CTC card documents none. |
| "Self-hosted means free." | No API fee, but server, electricity, maintenance and people cost money. |
| "fp16 halves memory and doubles speed." | Autocast keeps fp32 weights; here it was not faster and raised WER from 5.76% to 8.80%. |
| "5.76% WER means it will be ~6% in my classroom." | VIVOS is clean read speech; spontaneous, noisy, multi-speaker audio will be worse. |
| "GPU gives better accuracy than CPU." | Same weights, same fp32 math → identical WER; only speed differs. |
| "Running 4 requests at once gives 4× throughput." | One instance serializes; B8 showed latency up, throughput roughly flat. |
| "The model needs the internet to work." | Only the first download; inference is fully local. |

## In this lab {#in-this-lab}

- **Model Management** shows Parakeet's status (Cần tải mô hình / Needs download → Đang tải / Downloading → Sẵn sàng sử dụng / Ready → Đã nạp vào bộ nhớ / Loaded) and the actions Tải mô hình, Nạp, Nạp lại, Giải phóng, Kiểm tra. Loading on GPU automatically unloads other local GPU models.
- **Inference device** (CPU / GPU) and **precision** live under **Advanced settings**; keep fp32.
- **Live Transcription** uses 10 s chunks cut at the quietest point of the last 2 s, with optional partial results; status "Đang tải mô hình" covers the cold load.
- **File Transcription** handles long files through internal ~30 s silence-aligned chunks; Technical details show RTF, latency, CPU/RAM/VRAM and the raw config.
- **Benchmark** can run Parakeet on CPU and GPU side by side, with repeats, warm-up runs and cold-start measurement, to reproduce B1 on your machine.

::: project
Summary of the lab's measurements (BENCHMARK_REPORT, 2026-12-09) [ref:project-benchmark-report]: WER **5.76%** on VIVOS-50 (vendor: 5.96% on VIVOS test) — CPU RTF 0.151, GPU RTF 0.034 (run `984090bf`); 30-minute file RTF 0.0083 on GPU / 0.068 on CPU (run `200595e8`); fp16 autocast 8.80% WER, not recommended; silence-aligned chunking 7.84% vs fixed 10 s 11.58% (run `833a2770`). Recommendation from the report: Parakeet on GPU is a strong self-host candidate, but the decision should be confirmed on 1–2 hours of real classroom audio with transcripts.
:::
