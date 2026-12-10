---
title: Whisper Ecosystem
description: Whisper's encoder-decoder architecture, faster-whisper/CTranslate2, PhoWhisper for Vietnamese, a comparison with Parakeet CTC, and why the 0.64% WER result must not be used for ranking.
---

## Overview {#overview}

**Whisper** is a family of automatic speech recognition (ASR) models published by OpenAI at the end of 2022; both the code and the weights are released under the MIT license [ref:whisper-repo]. Around it, a whole ecosystem has grown:

- **OpenAI Whisper**: the original models and the `openai-whisper` Python package.
- **faster-whisper**: the same Whisper models running on **CTranslate2**, an inference engine optimized for Transformers [ref:faster-whisper].
- **PhoWhisper**: Whisper models **fine-tuned for Vietnamese** by VinAI Research on 844 hours of data [ref:phowhisper-repo].

This chapter explains how Whisper works, why it is slower than Parakeet CTC in this project, how a *model*, a *framework*, a *runtime* and an *optimized implementation* differ, and most importantly why the **PhoWhisper 0.64% WER** measured in this project **must not be used for ranking**.

::: project Status in this project (2026-12-09)
- **PhoWhisper-small** is installed and was measured (run `fd902f58`, section B2 of `docs/BENCHMARK_REPORT.md`) [ref:bench-report].
- **faster-whisper is not installed**: the adapter exists in `backend/app/providers/stt/whisper.py` but has **never been run** — status NOT VERIFIED [ref:whisper-provider] [ref:model-research].
- Original OpenAI Whisper (the `openai-whisper` package) has no dedicated provider in this project.
:::

## What problem does it solve? {#problem}

Before Whisper, a good ASR system was typically trained on carefully labelled data (audio plus human-checked transcripts): limited in volume and often limited to one language. Out-of-domain speech (a different microphone, noise, regional accents) degraded quality sharply.

Whisper took the opposite approach: training on **680,000 hours** of audio with transcripts collected from the Internet (weak supervision), multilingual and multitask [ref:whisper-paper]. The goal is a model that works **zero-shot** across many languages and audio conditions without retraining.

The surrounding ecosystem addresses two further problems:

| Problem | Solution |
|---|---|
| Original Whisper is slow and memory hungry | faster-whisper / CTranslate2: same model, faster runtime, INT8 quantization |
| Multilingual Whisper is not great at Vietnamese | PhoWhisper: fine-tuned on 844 hours of Vietnamese from many regions |

## Simple explanation {#simple}

::: basic
Think of Whisper as **a person who listens and then writes down what was said, word by word**:

1. The person listens to a whole passage of up to **30 seconds** (the "ears" — the *encoder*).
2. Then writes **one word at a time**, and before each new word looks back at what has been written so far to decide what comes next (the "hand" — the *decoder*).

Because the writing happens one word after another, a longer passage needs more steps. This is why Whisper (and PhoWhisper) is **slower** than Parakeet: Parakeet listens once and "reads out" all the letters at the same time.

The upside of word-by-word writing is that the model can do several jobs just by changing the "instruction" at the start of its answer: transcribe Vietnamese, translate into English, include timestamps or not… The downside is that it sometimes **writes sentences nobody said** — called *hallucination* — most often when the audio is silent or just noise.

Three names to keep apart:

- **Whisper**: OpenAI's original "brain".
- **PhoWhisper**: that brain after VinAI taught it a lot more Vietnamese.
- **faster-whisper**: not a new brain, but **a faster machine** to run the same brain.
:::

::: technical
Whisper is a **sequence-to-sequence** model: the input is a sequence of acoustic features (a log-mel spectrogram), the output a sequence of text tokens. It learns the conditional probability

$$P(y_1,\dots,y_N \mid X) = \prod_{i=1}^{N} P(y_i \mid y_{<i}, X)$$

where $X$ is the encoded audio and $y_i$ the $i$-th token. This factorization forces **autoregressive** decoding: computing $y_i$ requires $y_{<i}$. Parakeet CTC, in contrast, assumes output frames are conditionally independent given the audio, so the label distribution for every frame is produced in **a single forward pass**.
:::

## Architecture {#architecture}

### Encoder-decoder Transformer {#whisper-encoder-decoder}

```mermaid
flowchart LR
  A["Audio 16 kHz, up to 30 s"] --> B["80-channel log-mel spectrogram, 3000 frames"]
  B --> C["2 Conv1D layers + GELU, second with stride 2"]
  C --> D["Transformer encoder, 1500 positions"]
  D -->|"cross-attention"| E["Transformer decoder"]
  F["Special tokens: start, language, task"] --> E
  E --> G["Next token"]
  G -->|"appended to decoder input"| E
  G --> H["Text and timestamps"]
```

::: vendor According to the Whisper paper
- Audio is resampled to 16,000 Hz; features are an **80-channel log-mel spectrogram** with 25 ms windows and a 10 ms stride; audio is split into 30-second segments [ref:whisper-paper-html].
- The encoder starts with 2 convolution layers (filter width 3, GELU), the second with stride 2, then adds sinusoidal position embeddings and runs pre-activation Transformer blocks [ref:whisper-paper-html].
- The decoder uses learned position embeddings, ties input/output token embeddings, and has **the same width and number of blocks** as the encoder [ref:whisper-paper-html].
- `large-v3` switches to **128 mel bins** and adds a Cantonese language token; the rest of the architecture is unchanged [ref:whisper-large-v3].
:::

::: technical
Positions per 30 s window, from the constants in `whisper/audio.py` [ref:whisper-audio-py]:

$$N_{\text{frames}} = \frac{30 \times 16000}{160} = 3000, \qquad N_{\text{enc}} = \frac{3000}{2} = 1500$$

Each encoder position covers 20 ms of audio (constant `TOKENS_PER_SECOND = 50`). Every input is **padded or trimmed to exactly 30 s**, so a 3-second sentence still pays the encoder cost of 30 seconds — an important detail when judging speed on short utterances such as VIVOS.
:::

### Multitask format and special tokens {#multitask-tokens}

Whisper has no separate "mode" per task. Everything is encoded as **a token sequence the decoder must predict**, and special tokens act as instructions [ref:whisper-repo] [ref:whisper-paper-html]:

| Token (name in the paper) | Meaning |
|---|---|
| start of transcript | Decoding starts |
| language token (e.g. `vi`) | One of 99 languages; also the output when the model identifies the language |
| no speech | Segment without speech |
| transcribe / translate | Write down in the original language, or translate into English |
| no timestamps | Do not predict timestamps |
| timestamp tokens | Times quantized to **20 ms**, relative to the segment start, interleaved with text |
| end of transcript | End |

Illustration (rewritten for readability, not measured output):

```text
[start] [vi] [transcribe] [no timestamps] xin chào các em [end]
[start] [vi] [transcribe] [0.00] xin chào các em [1.20] [1.20] hôm nay học về AI [3.40] [end]
```

The paper also describes **conditioning on previous text**: the transcript of the previous window is added to the decoder context to keep long transcriptions coherent [ref:whisper-paper-html].

### Model sizes {#model-sizes}

::: vendor Size table from the openai/whisper README (opened 2026-12-09)
| Size | Parameters | English-only | Multilingual | Required VRAM | Relative speed |
|---|---|---|---|---|---|
| tiny | 39 M | `tiny.en` | `tiny` | ~1 GB | ~10x |
| base | 74 M | `base.en` | `base` | ~1 GB | ~7x |
| small | 244 M | `small.en` | `small` | ~2 GB | ~4x |
| medium | 769 M | `medium.en` | `medium` | ~5 GB | ~2x |
| large | 1550 M | — | `large` | ~10 GB | 1x |
| turbo | 809 M | — | `turbo` | ~6 GB | ~8x |

Speeds are relative to `large`, on English speech, on an A100 [ref:whisper-repo]. `turbo` is an optimized `large-v3` and **is not trained for translation** [ref:whisper-repo].
:::

The paper adds the internal configuration (Table 1): tiny 4 layers / width 384 / 6 heads; base 6 / 512 / 8; small 12 / 768 / 12; medium 24 / 1024 / 16; large 32 / 1280 / 20 [ref:whisper-paper-html]. PhoWhisper uses the same five sizes tiny→large (39M to 1.55B parameters) [ref:phowhisper-repo].

### Parakeet CTC vs Whisper architecture {#parakeet-vs-whisper}

```mermaid
flowchart TD
  subgraph P["Parakeet CTC: non-autoregressive"]
    P1["Audio"] --> P2["FastConformer encoder, 8x subsampling"]
    P2 --> P3["Linear layer + softmax on every frame"]
    P3 --> P4["Greedy CTC: argmax, merge repeats, drop blanks"]
    P4 --> P5["Text"]
  end
  subgraph W["Whisper: autoregressive"]
    W1["Audio, padded to 30 s"] --> W2["Transformer encoder"]
    W2 --> W3["Decoder step 1"]
    W3 --> W4["Decoder step 2"]
    W4 --> W5["... step N"]
    W5 --> W6["Text"]
  end
```

| Criterion | Parakeet CTC 0.6B Vietnamese | Whisper / PhoWhisper |
|---|---|---|
| Architecture | FastConformer encoder + CTC [ref:hf-parakeet-vi] | Transformer encoder-decoder [ref:whisper-paper-html] |
| Decoding | One forward pass, all frames in parallel | Token by token, $N$ decoder steps |
| Input length | Flexible, bounded by GPU memory [ref:hf-parakeet-vi] | Fixed 30 s window |
| Languages | Vietnamese | 99 languages (Whisper); PhoWhisper specialised for Vietnamese |
| Tasks | Transcription only | Transcription, translation, language ID, timestamps |
| Timestamps | From CTC frame alignment | Timestamp tokens or cross-attention alignment |
| Hallucination risk | Lower: no generative language model | Present: the decoder can "keep writing" without speech |
| Measured here (GPU, VIVOS-50) | RTF 0.031 | PhoWhisper-small RTF 0.155 |

::: technical
The fundamental difference is the **independence assumption**. CTC computes $P(\pi_t \mid X)$ for each frame $t$ and sums over all alignment paths $\pi$ that collapse to the same label sequence; nothing depends on labels already emitted. Greedy decoding therefore costs little more than the encoder. Whisper trades parallelism for an **internal language model** in the decoder: it uses text context to fix spelling, add punctuation and capitalization — and the very same ability lets it produce fluent sentences *that are not in the audio*.
:::

## How it works {#how-it-works}

### From waveform to log-mel {#log-mel-input}

::: basic
Raw audio is a very fast-changing list of numbers (16,000 numbers per second). Whisper does not "hear" this list directly; it turns it into a **heat map** showing, for every 10 ms, which frequency bands carry energy — a *mel spectrogram*. The "mel" scale mimics how human hearing is more sensitive to low than to high frequencies. See [Digital audio](/knowledge/digital-audio).
:::

::: technical
`log_mel_spectrogram` uses an STFT with `N_FFT = 400` (25 ms) and `HOP_LENGTH = 160` (10 ms) [ref:whisper-audio-py], projects onto 80 mel filters (128 for large-v3), takes the log and scales to roughly $[-1, 1]$ [ref:whisper-paper-html]. The low-level README example shows this exact flow:

```python
import whisper

model = whisper.load_model("small")
audio = whisper.pad_or_trim(whisper.load_audio("audio.mp3"))   # pad/trim to 30 s
mel = whisper.log_mel_spectrogram(audio, n_mels=model.dims.n_mels).to(model.device)
_, probs = model.detect_language(mel)                            # language token
result = whisper.decode(model, mel, whisper.DecodingOptions(language="vi"))
print(result.text)
```

The snippet follows the README example [ref:whisper-repo]; the `language="vi"` argument was added for illustration and was not run in this project.
:::

### Autoregressive decoding {#autoregressive-decoding}

```mermaid
sequenceDiagram
  participant E as Encoder
  participant D as Decoder
  participant O as Output
  E->>D: 1500 hidden states (computed once)
  loop Until the end token
    D->>D: self-attention over emitted tokens (KV cache)
    D->>E: cross-attention over audio states
    D->>O: pick next token (greedy or beam)
  end
```

::: technical
Decoder steps must run **sequentially**. The KV cache avoids recomputing past tokens but cannot remove the loop. With beam size $B$, each step processes $B$ hypotheses in parallel, so decoder compute grows roughly $B$-fold (latency grows less thanks to GPU parallelism). Whisper's long-form transcription uses beam 5 and **temperature fallback**: start at temperature 0 and raise it by 0.2 up to 1.0 when the average log-probability falls below −1 or the gzip compression ratio exceeds 2.4 [ref:whisper-paper-html]. These defaults remain in `transcribe.py`: `compression_ratio_threshold=2.4`, `logprob_threshold=-1.0`, `no_speech_threshold=0.6` [ref:whisper-transcribe-py].
:::

### Audio longer than 30 seconds {#long-form}

Because the encoder only accepts 30 s, longer audio is processed in windows. Whisper's `transcribe()` slides a 30 s window and uses predicted timestamps to decide where the next window starts [ref:whisper-repo]. Hugging Face Transformers also offers a chunked mode with overlapping segments stitched together; the large-v3 model card says 30 s chunks are optimal for large-v3 and that the sequential method can be up to 0.5% WER more accurate [ref:whisper-large-v3].

### Timestamps {#timestamps}

Whisper offers two kinds of timestamps:

1. **Segment level**: timestamp tokens (20 ms steps) predicted by the decoder itself [ref:whisper-paper-html].
2. **Word level**: `word_timestamps=True` uses cross-attention patterns and dynamic time warping to align each word [ref:whisper-transcribe-py].

::: project Project finding: PhoWhisper needs timestamp tokens disabled
When PhoWhisper was asked to produce timestamps (`return_timestamps=True` in Transformers), generation **looped until the maximum length** ("did not predict an ending timestamp") — very slow and hallucinated. Before the fix the provider was unusable; after disabling timestamp tokens the measured RTF is 0.155 (section 6 of `docs/BENCHMARK_REPORT.md`) [ref:bench-report].

The fix in `whisper.py`: no timestamp tokens; audio longer than 30 s is split by the lab into **≤ 25 s silence-aligned clips**; each segment's timestamps are the clip boundaries [ref:whisper-provider].
:::

::: unverified
The code comment attributes this behaviour to PhoWhisper having been fine-tuned **without timestamp tokens**. The PhoWhisper paper does not discuss timestamps [ref:phowhisper-paper], so this is **the project's inference** from observed behaviour, not confirmed by VinAI.
:::

## Model, framework, runtime and optimized implementation {#model-framework-runtime}

These four terms are often mixed up when people say "running Whisper":

| Concept | Definition | Example in the Whisper ecosystem |
|---|---|---|
| **Model** | Architecture + trained weights. Determines *quality* (WER) | Whisper small, PhoWhisper-small, large-v3 |
| **Framework** | General-purpose library to define, train and run models | PyTorch, Hugging Face Transformers, NeMo |
| **Runtime / inference engine** | Software specialised in *running* trained models, optimised for speed and memory | CTranslate2 |
| **Optimized implementation** | A complete package using that runtime for one model family, including pre/post-processing | faster-whisper (Whisper on CTranslate2) |

```mermaid
flowchart TD
  M["Model: PhoWhisper-small weights"] --> F1["Framework: PyTorch + Transformers"]
  M --> CV["Conversion: ct2-transformers-converter"]
  CV --> R["Runtime: CTranslate2, CT2 format, INT8/FP16"]
  R --> I["Optimized implementation: faster-whisper"]
  F1 --> L1["Used by this project today: Transformers ASR pipeline"]
  I --> L2["Adapter present, not installed"]
```

::: basic
An analogy: the **model** is a recipe, a **framework** is a general-purpose kitchen, a **runtime** is a specialised production line that cooks only a few dishes but very fast, and **faster-whisper** is that production line pre-configured for the "Whisper" dish. Changing kitchens does not make the dish much better or worse — it mainly changes **speed and how many ingredients (memory)** you need. So every comparison must state *which model ran on which runtime*.
:::

### faster-whisper and CTranslate2 {#faster-whisper-ctranslate2}

::: vendor According to the faster-whisper and CTranslate2 READMEs (opened 2026-12-09)
- faster-whisper reimplements Whisper on CTranslate2 and claims to be **up to 4 times faster** than openai/whisper at the same accuracy with less memory; 8-bit quantization speeds it up further on CPU and GPU [ref:faster-whisper].
- CTranslate2 is a C++/Python library for Transformer inference that supports Whisper among its encoder-decoder models, with layer fusion, padding removal, batch reordering, in-place operations and caching allocators; CPU backends include Intel MKL, oneDNN, OpenBLAS, Ruy and Apple Accelerate; GPU via CUDA; MIT license [ref:ct2-repo].
- Models must first be **converted** to the CTranslate2 format. `ct2-transformers-converter` can also convert **fine-tuned** Whisper models in Transformers format [ref:faster-whisper].
- GPU execution needs cuBLAS for CUDA 12 and cuDNN 9; the latest ctranslate2 supports only CUDA 12 + cuDNN 9 [ref:faster-whisper].
- It offers a Silero-based VAD filter (by default removing only silences longer than 2 s), word timestamps, and a `BatchedInferencePipeline` [ref:faster-whisper].
:::

Part of the faster-whisper benchmark table (13 minutes of audio, **developer-published** numbers, not measured in this project) [ref:faster-whisper]:

| Setup | Implementation | Precision | Time | Memory |
|---|---|---|---|---|
| large-v2, RTX 3070 Ti 8 GB, beam 5 | openai/whisper | fp16 | 2m23s | 4708 MB VRAM |
| | faster-whisper | fp16 | 1m03s | 4525 MB VRAM |
| | faster-whisper | int8 | 59s | 2926 MB VRAM |
| | faster-whisper, batch 8 | int8 | 16s | 4500 MB VRAM |
| small, i7-12700K 8 threads, beam 5 | openai/whisper | fp32 | 6m58s | 2335 MB RAM |
| | faster-whisper | fp32 | 2m37s | 2257 MB RAM |
| | faster-whisper | int8 | 1m42s | 1477 MB RAM |

### Quantization {#quantization}

::: technical
CTranslate2 lets you pick a `quantization` at conversion time (`int8`, `int8_float32`, `int8_float16`, `int8_bfloat16`, `int16`, `float16`, `bfloat16`, `float32`) and a `compute_type` at load time (adding `default` and `auto`) [ref:ct2-quant].

- `int8_float16`: embedding and linear-layer weights stored as INT8, the remaining layers computed in float16. If the model was saved in float16, `int8` resolves to `int8_float16` [ref:ct2-quant].
- Storage type and compute type can differ: a model converted with `int8` can run in `float32`; if the backend has no optimized path for the stored type, the runtime converts to a fallback (e.g. `int16` is not optimized on GPU) [ref:ct2-quant].
- `auto` selects the fastest compute type supported by the device [ref:ct2-quant].

The project's `FasterWhisperProvider` adapter picks `float16` on CUDA and `int8` on CPU [ref:whisper-provider]:

```python
def _load(self, device: str):
    from faster_whisper import WhisperModel
    compute = "float16" if device == "cuda" else "int8"
    return WhisperModel(self.model_name, device=device, compute_type=compute)
```

Quantization changes the arithmetic and **can** change WER. A lesson from this very project: for Parakeet, fp16 autocast was not faster and raised WER from 5.76% to 8.80% (run `984090bf`) [ref:bench-report]. Every precision must therefore have its WER measured again; never assume "INT8 has the same accuracy".
:::

## PhoWhisper: Whisper specialised for Vietnamese {#phowhisper}

::: vendor According to the PhoWhisper repository and paper (opened 2026-12-09)
- Authors: Thanh-Thien Le, Linh The Nguyen, Dat Quoc Nguyen (VinAI Research), ICLR 2024 Tiny Papers; BSD-3-Clause license [ref:phowhisper-repo].
- Initialized from the corresponding multilingual Whisper checkpoints and fine-tuned with Transformers on 8 A100 40 GB GPUs, global batch 64, 48,000 steps (~5 epochs) [ref:phowhisper-paper].
- **843.79 hours** of training data: CMV-Vi 3.04 h; **VIVOS 13.94 h (train split)**; VLSP 2020 Task-1 240.91 h; **private data 585.90 h** (26K speakers from 63 provinces and cities). Half of the training set is augmented with environmental noise [ref:phowhisper-paper].
:::

Published WER (lower is better) [ref:phowhisper-repo] [ref:phowhisper-paper]:

| Model | Params | CMV-Vi | VIVOS | VLSP 2020 T1 | VLSP 2020 T2 |
|---|---|---|---|---|---|
| PhoWhisper-tiny | 39M | 19.05 | 10.41 | 20.74 | 49.85 |
| PhoWhisper-base | 74M | 16.19 | 8.46 | 19.70 | 43.01 |
| PhoWhisper-small | 244M | 11.08 | **6.33** | 15.93 | 32.96 |
| PhoWhisper-medium | 769M | 8.27 | 4.97 | 14.12 | 26.85 |
| PhoWhisper-large | 1.55B | 8.14 | 4.67 | 13.75 | 26.68 |

For comparison, the Whisper paper reports a Vietnamese WER of 18.2 on Common Voice 9 and 10.3 on FLEURS for large-v2 [ref:whisper-paper-html] — showing the benefit of Vietnamese specialisation, although the test sets are not identical.

Usage through Transformers (as in the README) [ref:phowhisper-repo]:

```python
from transformers import pipeline
transcriber = pipeline("automatic-speech-recognition", model="vinai/PhoWhisper-small")
output = transcriber(path_to_audio_with_sampling_rate_16kHz)["text"]
```

## Worked example {#example}

::: project Parakeet vs PhoWhisper-small on GPU, VIVOS-50 — run `fd902f58`
| Target | WER | CER | RTF | Mean latency (s) | VRAM peak |
|---|---|---|---|---|---|
| Parakeet CTC 0.6B fp32 | 5.76% | 2.78% | **0.031** | 0.134 | 2.37 GB |
| PhoWhisper-small fp16 | **0.64%** (*) | 0.45% | 0.155 | 0.662 | 0.77 GB |

Machine: RTX 3050 Ti Laptop 4 GB, Windows 11, sequential runs [ref:bench-report]. (*) **Do not use PhoWhisper's WER to draw conclusions** — see [Data leakage](#data-leakage).
:::

How to read this table correctly:

- **Speed is trustworthy**: VIVOS-50 is 213.7 s for 50 sentences, about 4.3 s per sentence on average. PhoWhisper takes 0.662 s per sentence on average, Parakeet 0.134 s. The RTF ratio $0.155 / 0.031 = 5.0$ — PhoWhisper is about 5 times slower, as predicted by its autoregressive architecture.
- **Lower VRAM does not mean "lighter in every way"**: PhoWhisper-small has 244M parameters in fp16, Parakeet ~600M parameters in fp32 — the two configurations differ in both size and precision.
- **WER cannot be used for ranking**: 0.64% is about 10 times lower than the 6.33% that the authors themselves report for PhoWhisper-small on VIVOS.

You can recompute RTF and WER with the calculators below:

```calculator
rtf
```

```calculator
wer-cer
```

## Deep dive {#deep-dive}

### The cost of autoregressive decoding {#decoding-cost}

::: technical
An approximate cost model per clip:

$$T_{\text{Whisper}} \approx T_{\text{mel}} + T_{\text{enc}}(30\,\text{s}) + \sum_{i=1}^{N} T_{\text{dec}}(i), \qquad T_{\text{CTC}} \approx T_{\text{feat}} + T_{\text{enc}}(L) + T_{\text{proj}}$$

- $T_{\text{enc}}(30\,\text{s})$ is **constant** for every Whisper clip because input is always padded to 30 s, whereas the CTC encoder scales with the real length $L$.
- $N$ = number of output tokens (plus 3–4 "instruction" tokens at the start). Denser speech means larger $N$. Vietnamese has many tone marks, so a byte-level tokenizer may split it into more tokens than English for the same number of syllables (not measured in this project).
- Each $T_{\text{dec}}(i)$ is small but **cannot be parallelised over $i$**; on a GPU each step also pays a fixed kernel-launch overhead, so a stronger GPU does not shorten the loop proportionally.

Practical consequences:

1. **Short utterances are penalised**: a 4 s clip still pays for a 30 s encoder pass. Batching several utterances (the app exposes `batch size` under Advanced settings) uses the GPU better but does not remove the decoder loop.
2. **Live latency grows with the number of words**: in live mode (10 s chunks by default), each chunk waits for the decoder to emit all its words. This is the core difference from CTC. See [Real-time speech](/knowledge/realtime-speech).
3. **Token caps**: the project sets `max_new_tokens=220` for PhoWhisper [ref:whisper-provider] to stop runaway loops.
:::

### Memory {#memory}

::: technical
Weight memory is roughly $\text{params} \times \text{bytes per parameter}$ (GB = $10^9$ bytes). These are **weight-only estimates**, excluding activations, KV cache, CUDA context and allocator overhead:

| Model | Params | FP32 | FP16 | INT8 |
|---|---|---|---|---|
| tiny | 39M | 0.16 GB | 0.08 GB | 0.04 GB |
| small | 244M | 0.98 GB | 0.49 GB | 0.24 GB |
| medium | 769M | 3.08 GB | 1.54 GB | 0.77 GB |
| turbo | 809M | 3.24 GB | 1.62 GB | 0.81 GB |
| large | 1550M | 6.20 GB | 3.10 GB | 1.55 GB |

Compared with measurements: PhoWhisper-small fp16 has ~0.49 GB of weights and a measured VRAM peak of 0.77 GB (run `fd902f58`) — the difference is activations, cache and overhead [ref:bench-report]. On the development machine's 4 GB GPU, large in fp16 (3.1 GB of weights alone) is almost certainly too tight; INT8 via CTranslate2 might fit — faster-whisper's table lists large-v2 int8 at 2926 MB VRAM on an 8 GB GPU [ref:faster-whisper] — but this has **not been tried on the project machine**.
:::

```calculator
model-memory
```

::: warning One local model on the GPU at a time
When Parakeet, PhoWhisper and Sortformer all sat on the 4 GB GPU (3.9/4.0 GB), PhoWhisper slowed to ~40 s per sentence because memory spilled into shared system memory. The project switched to a **one model per GPU** policy (other models are unloaded automatically) [ref:bench-report]. See [Hardware and infrastructure](/knowledge/hardware-infrastructure).
:::

### CPU and GPU {#cpu-gpu}

- **PhoWhisper in this project**: fp16 on CUDA, fp32 on CPU (`torch_dtype` in `_load`) [ref:whisper-provider]. The official measurements exist only on GPU (run `fd902f58`); `BENCHMARK_REPORT.md` has no PhoWhisper CPU numbers.
- **faster-whisper on CPU** is where the developers optimised most (INT8, several BLAS backends) [ref:ct2-repo]; per their table, Whisper small INT8 on an 8-thread CPU processes 13 minutes of audio in 1m42s [ref:faster-whisper], i.e. an RTF of about $102/780 \approx 0.13$ — **a conversion of vendor numbers**, not a project measurement.
- **Windows + CUDA**: faster-whisper additionally needs cuBLAS 12 and cuDNN 9 DLLs [ref:faster-whisper] — an error-prone installation step that the project notes in the adapter [ref:whisper-provider].

### Hallucination on silence {#hallucination}

::: basic
Whisper is trained to "always write a fluent sentence", so when it hears silence, a fan or classroom noise it sometimes "invents" a perfectly natural sentence — a greeting or a thank-you that nobody said. In a classroom with many quiet stretches (students working, the teacher writing on the board) this is a real risk: the transcript can contain sentences that **never existed**, and readers struggle to spot them because they look plausible.
:::

::: technical
The Whisper paper lists stubborn failure modes: getting stuck in repeat loops, skipping the first or last few words, and "complete hallucination" — transcripts unrelated to the audio [ref:whisper-paper-html]. The large-v3 model card also warns that the model may output text that was not spoken, and that this may be worse for low-resource languages [ref:whisper-large-v3].

Mitigations (none removes the problem completely):

| Mechanism | Default | Meaning |
|---|---|---|
| `no_speech_threshold` | 0.6 | Drop a segment when the no-speech probability is high and log-prob is low [ref:whisper-transcribe-py] |
| `logprob_threshold` | −1.0 | Low average log-prob → decoding counted as failed, retry at a higher temperature |
| `compression_ratio_threshold` | 2.4 | Text that compresses too well (repetitive) → counted as failed |
| `condition_on_previous_text` | True | Disabling it reduces looping at the cost of less consistent text across windows |
| `hallucination_silence_threshold` | None | With word timestamps, skip silences longer than the threshold when a hallucination is suspected |
| VAD before decoding | faster-whisper: `vad_filter` | Remove non-speech with Silero VAD [ref:faster-whisper] |

In this project, the faster-whisper adapter sets `vad_filter=False` because the lab's pipeline handles chunking [ref:whisper-provider]; PhoWhisper is bounded by `max_new_tokens=220` and silence-aligned clips. `BENCHMARK_REPORT.md` contains no dedicated measurement of hallucination rate on silence.
:::

### Data leakage {#data-leakage}

::: basic
Imagine an exam where the students **have already seen the questions**. A perfect score proves memory, not skill. AI works the same way: if the test sentences were in the training data, the model may "remember" them and score almost perfectly. This is called **data leakage** or **test-set contamination**.

The PhoWhisper 0.64% WER in this project shows exactly this symptom: about 10 times better than the figure its own authors publish. A result that is "much better than published" is a signal to investigate, not to celebrate.
:::

:::: technical
**Evidence and hypotheses.**

1. **Large deviation from the published figure**: 0.64% (measured) vs 6.33% (paper, PhoWhisper-small, VIVOS test) [ref:bench-report] [ref:phowhisper-paper]. In the same run with the same text normalization, Parakeet scored 5.76% — matching NVIDIA's published 5.96% [ref:hf-parakeet-vi]. The measurement pipeline and the data are therefore broadly trustworthy; the anomaly is specific to PhoWhisper.
2. **Training data related to VIVOS**: the paper states that the **VIVOS train split (13.94 h)** was used for training and the test split (0.75 h) was kept separate [ref:phowhisper-paper]. If that were the whole story, the test set would be clean in principle.
3. **What cannot be checked**: the 585.90 h of private data are not public [ref:phowhisper-paper], and nothing guarantees that the checkpoint released on Hugging Face was trained **exactly** on the data described in the paper.

::: unverified
The exact cause of 0.64% **has not been established**. The strongest hypothesis is that VIVOS test utterances (or near-duplicates) are present in the checkpoint's training data — through the private data or through a training run different from the paper's. Other explanations (text-normalization differences, a different VIVOS mirror) struggle to explain a 10× gap when Parakeet matches its published number, but they have not been excluded experimentally either.
:::

**Why it must not be used for ranking.** A benchmark is meant to predict quality on **future, unseen data** (real classrooms). A contaminated number measures memorisation, not generalisation. Ranking PhoWhisper first on the basis of 0.64% would lead to a wrong decision — one that could reverse completely on classroom audio.

The same rule applies in the other direction: Parakeet was trained on FLEURS, Common Voice, VLSP… [ref:hf-parakeet-vi], so **those sets are not used as the main yardstick** for Parakeet [ref:model-research]. The principle is identical for every model.
::::

### Designing a leak-free test {#leak-free-test}

```mermaid
flowchart LR
  A["Record new classroom audio, with consent"] --> B["Recording date after every model's release"]
  B --> C["Human transcripts with shared guidelines"]
  C --> D["Check n-gram overlap with public data"]
  D --> E["Keep private, never publish, never fine-tune on it"]
  E --> F["Run Benchmark on every model under the same conditions"]
  F --> G["Compare with published numbers: investigate anomalies"]
```

::: technical
Checklist:

1. **Temporally new data**: record after the release date of every checkpoint under comparison; it cannot be in their training data.
2. **Private data**: do not post it online or send it to a cloud provider under terms that allow using it to improve products (see [Gemini and multimodal AI](/knowledge/gemini-multimodal#privacy)).
3. **No random per-sentence split** when you fine-tune yourself: split by speaker and by session so the same voice or content never appears in both train and test.
4. **Check text overlap** between test references and known public transcripts (snippet below).
5. **Sanity check**: run each model on a public set it was *not* trained on and compare with the published number. A large gap in either direction must be explained before using results.
6. **Report the conditions**: dataset, sample count, text normalization, precision, run id.

```python
def ngrams(text: str, n: int = 5) -> set[tuple[str, ...]]:
    w = text.lower().split()
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}

def overlap_ratio(test_refs: list[str], known_texts: list[str], n: int = 5) -> float:
    """Share of test sentences with at least one n-gram also found in known text (e.g. public transcripts)."""
    known = set().union(*(ngrams(t, n) for t in known_texts))
    hit = sum(1 for r in test_refs if ngrams(r, n) & known)
    return hit / max(1, len(test_refs))
```

This illustrates the method; it is not a tool built into the app. A text-overlap check can only detect leakage when you **have** the training data to compare against; for a developer's private data (such as PhoWhisper's 585.90 h), the only remedy is new, private data as in steps 1–2.
:::

## Advantages {#advantages}

- **Multilingual and multitask** in one model: transcription, translation into English, language identification, timestamps [ref:whisper-paper-html].
- **Open licenses**: Whisper MIT [ref:whisper-repo], PhoWhisper BSD-3-Clause [ref:phowhisper-repo], CTranslate2 and faster-whisper MIT [ref:ct2-repo] [ref:faster-whisper].
- **Punctuated, capitalised output** thanks to the decoder's internal language model.
- **Many sizes**: from 39M to 1.55B parameters, easy to trade quality against resources.
- **PhoWhisper is specialised for Vietnamese** with multi-regional data and good published WER on Vietnamese test sets [ref:phowhisper-paper].
- **Rich runtime ecosystem**: Transformers, CTranslate2/faster-whisper, whisper.cpp…; INT8 on CPU is possible.

## Limitations {#limitations}

- **Autoregressive decoding is slower than CTC**: measured in this project, PhoWhisper-small is about 5 times slower than Parakeet on GPU [ref:bench-report].
- **Hard 30 s window**: long audio must be split; short utterances still pay for a 30 s encoder pass.
- **Hallucinations and loops**, especially on silence and low-resource languages [ref:whisper-large-v3].
- **Timestamps are not always usable**: in this project PhoWhisper has timestamp tokens disabled and only clip-level times remain [ref:whisper-provider].
- **Not true streaming**: Whisper processes segments; in this project every local model runs live mode chunk by chunk.
- **Contamination risk when evaluating** on public sets — as with VIVOS.
- **faster-whisper is unverified** in this project; on Windows it also needs extra CUDA DLLs.

## Common misconceptions {#misconceptions}

| Misconception | Reality |
|---|---|
| "faster-whisper is a better model than Whisper" | It is a different **runtime/implementation** for the same model; quality depends on weights and precision |
| "PhoWhisper's 0.64% WER makes it the best" | Suspected contamination; the authors publish 6.33% for small; not usable for ranking |
| "A strong GPU makes Whisper as fast as CTC" | The sequential decoder loop remains; the GPU only makes each step faster |
| "INT8 always keeps accuracy" | It must be re-measured; this project saw fp16 autocast raise Parakeet's WER |
| "Lower VRAM = a lighter model in every case" | Comparisons need the same precision and the same workload (short sentences vs long audio) |
| "Whisper hears long audio in one go" | The encoder only takes 30 s; long audio is windowed |
| "0.64% WER means 99.36% accuracy" | WER is not 100% minus accuracy; WER can exceed 100% — see [Benchmark evaluation](/knowledge/benchmark-evaluation) |

## In this lab {#in-this-lab}

**Where it appears in the app.**

- [Model Management](/models): PhoWhisper status (first use downloads from Hugging Face; Load / Unload) and faster-whisper (reported as not installed: "faster-whisper not installed").
- [File Transcription](/file) and [Benchmark](/benchmark): choose PhoWhisper under *Recognition technology*; under *Advanced settings* choose the device and batch size. Add a *Reference transcript* to get WER/CER.
- Backend configuration (`backend/.env`, see `backend/.env.example`): `PHOWHISPER_MODEL` (default `vinai/PhoWhisper-small`) and `FASTER_WHISPER_MODEL` (default `small` in the adapter) [ref:whisper-provider].

**How the PhoWhisper provider runs** (`backend/app/providers/stt/whisper.py`) [ref:whisper-provider]:

```python
outs = self._model(inputs, batch_size=bs,
                   generate_kwargs={"language": "vi", "task": "transcribe", "max_new_tokens": 220})
```

- Language forced to `vi` and task to `transcribe` (the model is not left to guess the language).
- No timestamp tokens; audio > 30 s is split into ≤ 25 s silence-aligned clips (`plan_vad`).
- Lazy loading: the model is loaded on first use, never at startup.

**If you want to try faster-whisper** (not done in this project):

```powershell
cd backend
.venv/Scripts/python.exe -m pip install faster-whisper
```

Then set `FASTER_WHISPER_MODEL` (for example `small`, or the path to a self-converted CTranslate2 directory). To run PhoWhisper on CTranslate2 it must be converted with `ct2-transformers-converter`, which the faster-whisper documentation describes as supporting fine-tuned Whisper models [ref:faster-whisper]:

```bash
ct2-transformers-converter --model vinai/PhoWhisper-small --output_dir phowhisper-small-ct2 --quantization float16
```

::: unverified
Not verified in this project: (1) installing faster-whisper and the CUDA DLLs on the Windows development machine; (2) PhoWhisper's quality and speed after conversion to CTranslate2; (3) whether PhoWhisper through faster-whisper hits the same timestamp-token problem — the adapter currently requests `word_timestamps=True`, so this must be checked before trusting results.
:::

**Recommendation.** With the data available today, Parakeet is the main self-hosting candidate because its numbers are trustworthy and it is much faster. To evaluate PhoWhisper (and Whisper in general) fairly, follow the [leak-free test design](#leak-free-test) with real classroom audio, then compare in [Benchmark](/benchmark) under identical conditions. Parakeet's architecture is covered in [NVIDIA Parakeet](/knowledge/nvidia-parakeet); ASR foundations in [Speech recognition](/knowledge/speech-recognition).
