---
title: Automatic Speech Recognition
description: From sound waves to text: the ASR pipeline, CTC, RNN-T, TDT, attention, beam search, text normalization and the specific challenges of Vietnamese.
---

## Overview {#overview}

Automatic Speech Recognition (ASR), also called Speech-to-Text (STT), turns an audio signal into written text. Every screen of this lab that produces a transcript — Live Transcription, File Transcription, Benchmark — runs an ASR system underneath.

This chapter explains *how* such a system works: what happens between the microphone and the sentence on screen, which design families exist (CTC, RNN-T, TDT, attention encoder–decoder, multimodal LLMs), how the final text is chosen (greedy decoding, beam search, language-model fusion), and why recognition still fails in predictable ways — especially for Vietnamese.

It sits between [Digital audio](/knowledge/digital-audio) (how sound becomes numbers) and the model chapters ([NVIDIA Parakeet](/knowledge/nvidia-parakeet), [Whisper](/knowledge/whisper-ecosystem), [Gemini](/knowledge/gemini-multimodal)). Concepts here are general knowledge unless marked as vendor information or project measurement.

## What problem does it solve? {#problem}

Speech is the fastest way people produce language, but text is what software can search, summarize, translate, subtitle and archive. ASR bridges the two.

The hard part is that speech is **continuous and unsegmented**. Nobody pauses between words; one syllable flows into the next; the same word sounds different depending on the speaker, microphone, room and emotion. The audio of a 10-second sentence at 16 kHz is 160,000 numbers, while the target may be 25 syllables. An ASR system must decide *what* was said and implicitly *where* each unit is, without anyone labelling the boundaries.

| Input | Output |
|---|---|
| A long sequence of samples (16,000 per second) | A short sequence of tokens (a few per second) |
| No word boundaries | Words separated by spaces, ideally with punctuation and capitals |
| Noise, accent, overlap, channel effects | One clean, readable sentence |

::: basic
Think of a court stenographer who hears a conversation and writes it down. They do not hear "letters"; they hear a continuous stream and use their knowledge of the language to decide which words were said. An ASR model is trained to do the same thing, from thousands of hours of recordings paired with their transcripts.
:::

## Simple explanation {#simple}

::: basic
An ASR system works in a few stages:

1. **Listen in small slices.** The audio is cut into tiny overlapping windows (about 25 milliseconds each, one every 10 ms). For each slice the system measures how much energy there is at each pitch range. The result looks like a picture of the sound, called a *spectrogram* (see [Digital audio](/knowledge/digital-audio)).
2. **Recognize sound patterns.** A neural network (the *acoustic model* or *encoder*) reads this picture and, for each short moment, estimates which pieces of text are likely being spoken.
3. **Pick the most sensible text.** A *decoder* turns those moment-by-moment guesses into one sentence. It can be simple (always take the best guess) or smarter (keep several candidate sentences and check them against knowledge of the language).
4. **Clean up for humans.** Add punctuation and capital letters, and optionally turn "hai mươi lăm phần trăm" into "25%".

**Why it sometimes fails.** The model only knows what it heard during training. A strong regional accent, a noisy classroom, a rare surname, an English technical term in the middle of a Vietnamese sentence, two people talking at once, or audio that was cut in the middle of a word all push the input away from what the model has seen.

**WER** (Word Error Rate) is the usual score: the number of wrong, missing and extra words divided by the number of words in the correct transcript. Lower is better; 5% means roughly one mistake every twenty words. It is not "100% minus accuracy", and it can exceed 100%. Details are in [Benchmark & evaluation](/knowledge/benchmark-evaluation).
:::

::: technical
Formally, ASR searches for the token sequence $Y = (y_1,\dots,y_U)$ that best explains the acoustic observation $X = (x_1,\dots,x_T)$, with $T \gg U$:

$$
\hat{Y} = \arg\max_{Y} \; P(Y \mid X)
$$

Classical systems factor this with Bayes' rule into an acoustic model $P(X \mid Y)$, a pronunciation lexicon and a language model $P(Y)$, glued together by HMMs and weighted finite-state transducers. Modern **end-to-end** systems model $P(Y \mid X)$ (or an alignment-marginalized version of it) directly with one neural network, and optionally re-introduce a language model at decoding time (*LM fusion*). The rest of this chapter is about the three questions every end-to-end design must answer:

1. **Representation** — what features does the network read, and how much does it shorten the time axis?
2. **Alignment** — how does the model handle the unknown mapping between $T$ frames and $U$ tokens (CTC, transducer, attention)?
3. **Search** — how is $\hat{Y}$ found in practice (greedy, beam, LM fusion)?
:::

## Architecture {#architecture}

### The ASR pipeline {#asr-pipeline}

```mermaid
flowchart LR
  A["Audio file or microphone"] --> B["Decode and resample: mono 16 kHz float32"]
  B --> C["Feature extraction: log-mel spectrogram, 10 ms hop"]
  C --> D["Encoder: acoustic model, subsampling"]
  D --> E["Decoder: CTC / RNN-T / TDT / attention"]
  E --> F["Search: greedy or beam, optional LM"]
  F --> G["Post-processing: punctuation, casing, ITN"]
  G --> H["Transcript + timestamps"]
```

| Stage | What it does | Typical failure if done wrong |
|---|---|---|
| Decode / resample | Converts MP3, M4A, WEBM… to raw mono PCM at the model's sample rate | Wrong sample rate → speech sounds sped up or slowed down to the model → garbage output |
| Feature extraction | Short-time Fourier transform → mel filterbank → log | Clipping or very low gain flattens the features |
| Encoder | Deep network that turns features into high-level frame vectors | Out-of-domain audio (telephone band, far-field) degrades every later step |
| Decoder | Maps encoder frames to token probabilities, handling alignment | Wrong design for the latency target (e.g. autoregressive decoder for low-latency live use) |
| Search | Chooses the final token sequence | Greedy cannot recover from local mistakes; beam with a bad LM weight inserts or deletes words |
| Post-processing | Punctuation & capitalization (PnC), inverse text normalization (ITN) | Reference and hypothesis written in different conventions inflate WER |

### Acoustic features {#acoustic-features}

Most current ASR encoders read **log-mel filterbank features**: the waveform is cut into ~25 ms windows every 10 ms, each window goes through a Fourier transform, the energy spectrum is pooled into a fixed number of mel-spaced bands (the mel scale spaces bands the way human hearing does: dense at low frequencies, sparse at high ones), and a logarithm compresses the dynamic range. One second of audio therefore becomes about 100 feature vectors. The exact window, hop and number of mel bands are part of each model's preprocessor configuration and must be reproduced exactly at inference. Chapter [Digital audio](/knowledge/digital-audio) covers sample rate, spectrograms and mel scale in depth.

::: technical
The 10 ms hop matters for everything downstream. Self-attention cost grows with the square of the sequence length, so encoders **subsample** the time axis. Conformer-style encoders typically subsample 4× (40 ms per encoder frame); NVIDIA's FastConformer subsamples 8× — from 10 ms to 80 ms — with depthwise-separable convolutions [ref:fastconformer-2023]. At 80 ms per frame, 30 seconds of audio is 375 encoder frames. The subsampling also bounds the output rate: a CTC model cannot emit more tokens than it has frames (more precisely, repeated tokens need a blank between them), which is one reason subword tokens rather than single characters are used with aggressive subsampling.
:::

### Acoustic model and language model {#acoustic-model-language-model}

- The **acoustic model** answers "what sounds are present right now?" In end-to-end systems it is the encoder (plus the decoder head) and it outputs probabilities over text tokens, not phonemes.
- The **language model (LM)** answers "is this a plausible sentence in this language?" It knows that "học sinh" is far more common than "hộc sinh", even if the audio is ambiguous.

End-to-end models learn some language knowledge implicitly from their training transcripts, but a separately trained LM — on far more text than there is transcribed audio — can still help with rare words, names and domain vocabulary. For example, the Parakeet Vietnamese model card publishes an optional 4-gram KenLM trained on Vietnamese Wikipedia plus a dictionary and lists of proper and place names [ref:hf-parakeet-vi].

### Encoder and decoder {#encoder-decoder}

The **encoder** is the large part of the network (stacks of convolution and self-attention blocks, e.g. Conformer/FastConformer, or Transformer in Whisper). It turns the feature sequence into a shorter sequence of context-rich vectors $h_1,\dots,h_{T'}$.

The **decoder** turns those vectors into tokens. Four families matter for this lab:

```mermaid
flowchart TD
  ENC["Encoder frames h1 ... hT"] --> CTC["CTC head: one softmax per frame, incl. blank"]
  ENC --> RNNT["Transducer joint: frame x previous tokens, incl. blank"]
  ENC --> TDT["TDT joint: token + duration, can skip frames"]
  ENC --> AED["Attention decoder: autoregressive, cross-attention over all frames"]
  CTC --> OUT1["Parallel, fastest, no output dependency"]
  RNNT --> OUT2["Streaming-friendly, models output dependency"]
  TDT --> OUT3["Transducer accuracy, fewer decoding steps"]
  AED --> OUT4["Strong LM-like decoding, slower, can hallucinate"]
```

| Family | Output dependency | Natively monotonic alignment | Decoding cost | Examples |
|---|---|---|---|---|
| CTC | None (frames independent given the audio) | Yes | One pass, parallel over frames | Parakeet-CTC (this lab's main model) |
| RNN-T | Yes (prediction network) | Yes | Sequential over frames and tokens | Parakeet-RNNT |
| TDT | Yes | Yes, with frame skipping | Fewer steps than RNN-T | Parakeet-TDT |
| Attention encoder–decoder (AED) | Yes (full autoregressive decoder) | No (learned via attention) | Sequential, one token at a time | Whisper, PhoWhisper, Canary |

The Parakeet family name covers FastConformer encoders with CTC, RNN-T or TDT decoders [ref:nemo-asr-models]; see [NVIDIA Parakeet](/knowledge/nvidia-parakeet#parakeet-family).

## How it works {#how-it-works}

### CTC — Connectionist Temporal Classification {#ctc}

::: basic
CTC solves a simple-sounding problem: the model makes one guess every few tens of milliseconds, but a syllable lasts much longer than that. So the same token is guessed several times in a row, and between words there are moments with nothing to write.

CTC adds a special "nothing here" symbol, called the **blank** (written `_` below). The model writes one symbol per moment, then two rules produce the text:

1. **Merge** identical symbols that are next to each other.
2. **Delete** all blanks.

`x x _ i n n _ _ ch ào ào` → merge → `x _ i n _ ch ào` → delete blanks → `xin chào`.

The blank also lets the model write the *same* token twice on purpose: to get "ba ba" (the turtle), it writes `ba _ ba`. Without the blank, `ba ba` would merge into a single "ba".
:::

::: technical
CTC was introduced by Graves et al. (2006) to train recurrent networks on unsegmented sequences [ref:graves-ctc-2006]. The network outputs, at each frame $t$, a softmax $y^t$ over the token vocabulary extended with a blank $\varnothing$. A *path* $\pi \in L'^{T}$ is one symbol per frame; its probability assumes conditional independence between frames:

$$
p(\pi \mid X) = \prod_{t=1}^{T} y^{t}_{\pi_t}
$$

A many-to-one map $\mathcal{B}$ removes first repeated labels, then blanks. The paper's own example: $\mathcal{B}(a\varnothing ab\varnothing) = \mathcal{B}(\varnothing aa\varnothing\varnothing abb) = aab$ [ref:graves-ctc-2006]. The probability of a label sequence sums over all paths that collapse to it:

$$
P(Y \mid X) = \sum_{\pi \in \mathcal{B}^{-1}(Y)} \prod_{t=1}^{T} y^{t}_{\pi_t}
$$

This sum is computed efficiently with a forward–backward dynamic program over an extended label sequence (blanks inserted between labels and at both ends, length $2U+1$), and the training loss is $-\log P(Y \mid X)$. No frame-level alignment is ever needed.

Two consequences matter in practice:

- **Conditional independence.** Each frame's output is independent of the others given the audio, so CTC has no built-in model of the output language; it is fast and parallel but benefits from an external LM [ref:distill-ctc].
- **Peaky outputs.** Trained CTC models emit most frames as blank and fire a token in one or two frames. Token timestamps from CTC are therefore approximate — they mark where a token "fired", not where the sound starts and ends. This lab measured that CTC boundaries drift about 0.1–0.3 s at chunk edges [ref:project-benchmark-report].
:::

### Worked example of the collapse rule {#ctc-worked-example}

Suppose an encoder produces 12 frames for the phrase "xin chào ba ba" and the vocabulary uses subword tokens where `▁` marks the start of a word (as SentencePiece-style BPE tokenizers do).

| Frame | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Argmax | ▁xin | ▁xin | _ | ▁ch | ào | ào | _ | ▁ba | ▁ba | _ | ▁ba | _ |
| After merging repeats | ▁xin | | _ | ▁ch | ào | | _ | ▁ba | | _ | ▁ba | _ |
| After removing blanks | ▁xin | | | ▁ch | ào | | | ▁ba | | | ▁ba | |

Result: `▁xin ▁ch ào ▁ba ▁ba` → "xin chào ba ba". If frame 10 had been `▁ba` instead of blank, frames 8–11 would merge into one `▁ba` and the output would lose a word — a **deletion** in WER terms. This is exactly the kind of error a single frame of confusion can cause.

### RNN-T — the transducer {#rnnt}

::: basic
CTC guesses every moment independently, as if it forgot what it had already written. A **transducer** (RNN-T) adds a small "memory" of the text written so far. Before writing the next piece, it looks at both the sound and the previous words. This makes it better at producing well-formed sentences while still reading the audio strictly from left to right — a good fit for streaming.
:::

::: technical
Graves (2012) defines the RNN transducer with two networks: a **transcription network** $F$ that scans the input and produces vectors $f_1..f_T$, and a **prediction network** $G$ that scans the output sequence and produces $g_0..g_U$ [ref:graves-rnnt-2012]. A joint network combines them at each lattice point $(t,u)$:

$$
P(k \mid t,u) = \operatorname{softmax}\big(J(f_t, g_u)\big)_k, \quad k \in V \cup \{\varnothing\}
$$

Emitting $\varnothing$ ("output nothing") moves to the next frame $t+1$; emitting a token moves to $u+1$ on the same frame. The training loss sums over all monotonic paths through the $T \times U$ lattice with a forward–backward algorithm. In modern systems $F$ is a Conformer/FastConformer encoder and $G$ a small LSTM or stateless embedding network.

Trade-offs versus CTC: models output dependencies (usually better accuracy without an LM, especially for names and grammar), and is naturally streaming; but training memory is $O(T \cdot U \cdot |V|)$ for the joint and greedy decoding is a sequential loop, harder to parallelize than CTC's per-frame argmax.
:::

### TDT — Token-and-Duration Transducer {#tdt}

::: technical
TDT (Xu et al., 2023) extends the transducer so that each prediction is a **token and a duration** — how many encoder frames that token covers. The joint network has two independently normalized outputs, one over tokens and one over durations. At inference the decoder can **skip frames** according to the predicted duration instead of visiting every frame, which the authors report gives up to 2.82× faster inference than conventional transducers together with better accuracy on their ASR benchmarks [ref:tdt-2023]. Parakeet-TDT checkpoints use this decoder [ref:nemo-asr-models]. The Vietnamese checkpoint used in this lab is **CTC**, not TDT.
:::

::: basic
TDT is a faster transducer: besides "what to write", it also predicts "how long this lasts", so it can jump over the moments where nothing new happens instead of checking each one.
:::

### Attention {#attention}

Attention lets every position of a sequence look at every other position and decide what is relevant. It appears in two places in ASR:

- **Self-attention inside the encoder** (Transformer, Conformer, FastConformer): each audio frame gathers context from the whole utterance — useful to disambiguate a syllable by its neighbours.
- **Cross-attention in an encoder–decoder** (Whisper, PhoWhisper, Canary): the text decoder, while generating token $u$, attends over all encoder frames to find where to "listen". No explicit alignment rule exists; alignment is learned.

::: technical
Scaled dot-product attention:

$$
\operatorname{Attention}(Q,K,V) = \operatorname{softmax}\!\left(\frac{QK^{\top}}{\sqrt{d_k}}\right)V
$$

The $QK^{\top}$ matrix has $T'^2$ entries per head per layer, so memory and compute grow quadratically with the number of encoder frames. A rough illustration (not a measurement): 30 minutes of audio at 80 ms per frame is 22,500 frames; one full attention matrix would hold about $5 \times 10^8$ scores — around 2 GB in fp32 for a single head of a single layer if materialized naively. This is why long audio is either split into chunks or processed with **limited-context (local) attention**, which the FastConformer paper uses to transcribe up to 11 hours in one pass after fine-tuning with a global token [ref:fastconformer-2023]. NeMo documents switching compatible models to local attention with `change_attention_model("rel_pos_local_attn", ...)` [ref:nemo-asr-inference]; this lab instead splits long audio into ~30 s silence-aligned chunks.

Attention-based decoders are autoregressive: generating 25 tokens takes 25 sequential decoder steps, each attending over the full encoder output. That explains why this lab measured PhoWhisper-small about 5× slower than Parakeet-CTC on the same GPU (run `fd902f58`) [ref:project-benchmark-report]. Autoregressive decoders can also **hallucinate** — keep generating fluent text unsupported by the audio, or loop — because nothing forces monotonic progress through the frames.
:::

### Greedy decoding vs beam search {#greedy-vs-beam}

::: basic
- **Greedy decoding** takes the single best guess at every moment. Fast and simple, but if it makes a wrong choice early it cannot go back.
- **Beam search** keeps the *N* most promising partial sentences (the "beam") and extends them all, discarding weaker ones at each step. Slower, but it can recover from a locally attractive mistake — and it is the place where a language model can vote.
:::

::: technical
For CTC, greedy (best-path) decoding takes $\arg\max$ per frame and collapses. It returns the most probable *path*, not the most probable *label sequence*: many paths with moderate probability that all collapse to the same $Y$ can together outweigh one strong path [ref:distill-ctc]. **CTC prefix beam search** tracks label prefixes and keeps two scores per prefix (ending in blank / ending in non-blank) so that probabilities of all paths mapping to a prefix are summed.

| | Greedy | Beam search |
|---|---|---|
| Complexity per frame | $O(\lvert V \rvert)$ | $O(B \cdot \lvert V \rvert)$, with pruning |
| Uses external LM | No | Yes (shallow fusion) |
| Parallel over batch on GPU | Trivially | Harder; often CPU-bound |
| Typical use | Default for CTC/transducers | When a domain LM or hotwords are available |

For Parakeet-CTC the default NeMo decoding is greedy; the model card describes an optional beam search with KenLM and the Flashlight decoder [ref:hf-parakeet-vi]. This lab uses greedy only; KenLM beam search is listed as **not verified** in the benchmark report.
:::

### Language-model fusion {#lm-fusion}

::: technical
**Shallow fusion** adds a log-linear combination of the ASR score and an external LM score inside beam search:

$$
\hat{Y} = \arg\max_{Y} \; \log P_{\text{ASR}}(Y \mid X) + \alpha \log P_{\text{LM}}(Y) + \beta \, |Y|
$$

$\alpha$ controls how much the LM is trusted, $\beta$ is a length bonus that counteracts the LM's natural preference for short outputs (every extra word lowers $\log P_{\text{LM}}$). NeMo's documentation states it as `final_score = acoustic_score + beam_alpha*lm_score + beam_beta*seq_length` and notes that a negative beta favours shorter outputs [ref:nemo-ngram-lm]. $\alpha$ and $\beta$ are tuned on a development set (grid search); NeMo ships `eval_beamsearch_ngram_ctc.py` for that purpose. Decoder engines named there are the OpenSeq2Seq-based `beam` (CPU), `flashlight` (C++, optional lexicon) and `pyctcdecode` (supports word boosting); KenLM and the decoders are not installed by default [ref:nemo-ngram-lm].

A **lexicon** restricts beam search to words in a list (each word spelled as a token sequence). It removes non-words but also blocks correct out-of-lexicon words — names, new terms — unless they are added.

Other fusion forms exist (deep fusion, cold fusion, internal-LM subtraction); they require training changes and are outside the scope of this lab.
:::

::: unverified
Whether the Parakeet Vietnamese KenLM improves WER on VIVOS or on classroom audio has not been measured in this lab, and the model card's WER table does not state whether its numbers were obtained with greedy decoding or with the LM. Treat any gain as unknown until measured.
:::

### Timestamps {#timestamps}

A timestamp says *when* a word or segment was spoken. They are required for subtitles (SRT), for aligning ASR output with speaker diarization, and for merging overlapping chunks.

::: technical
- **CTC / transducer**: timestamps come from the alignment itself — the frame index where a token fires, multiplied by the frame duration (80 ms for an 8× subsampled encoder with a 10 ms hop). NeMo exposes word, segment and char timestamps for Parakeet models via `transcribe(..., timestamps=True)` and computes offsets with `time_stride = 8 * window_stride` [ref:nemo-asr-inference].
- **Attention decoders** have no explicit alignment; Whisper predicts special timestamp tokens, which only works if the checkpoint was trained with them (this lab found PhoWhisper looping when timestamp tokens were requested — see the report's bug table) [ref:project-benchmark-report].
- **Multimodal LLMs** generate text; any timestamp they write is a generated guess, not an acoustic alignment.

Precision is bounded by the frame duration and by CTC peakiness: a word "fires" somewhere inside its sound, so start/end times are approximate.
:::

### Punctuation and capitalization {#punctuation-capitalization}

Raw ASR output was historically lowercase without punctuation. Modern models are often trained on transcripts that already contain punctuation and capitals (PnC), so they output them directly. The Parakeet Vietnamese model card says most training transcripts had PnC generated by an LLM (Qwen3), and that its reported WER excludes PnC errors [ref:hf-parakeet-vi].

This matters for evaluation: VIVOS references have no capitals or punctuation, so comparing them with a PnC output in "strict" mode counts every comma and capital as an error. That is why the lab reports **normalized WER** (NFC, lowercase, punctuation removed) and why strict WER on VIVOS is around 22–27% while normalized WER is 5.76% [ref:project-benchmark-report].

### Text normalization and inverse text normalization {#text-normalization}

- **Text normalization (TN)** converts written forms to spoken forms: "25%" → "hai mươi lăm phần trăm". Used to prepare training transcripts and for TTS.
- **Inverse text normalization (ITN)** does the reverse on ASR output: "ngày hai mươi tháng mười một" → "ngày 20/11". Usually rule-based (weighted finite-state grammars). NVIDIA's NeMo-text-processing repository contains an inverse-text-normalization grammar folder for Vietnamese (`vi`) [ref:nemo-text-processing]; this lab does not apply ITN.

::: warning Normalization changes WER
If the reference says "20/11" and the model says "hai mươi tháng mười một", strict WER counts 1 substitution plus 3 insertions even though both are "correct". Always normalize reference and hypothesis with the same rules before comparing, and document the rules.
:::

## Worked example {#example}

### CTC greedy decoding in Python {#ctc-python}

The function below implements best-path CTC decoding on a matrix of log-probabilities (frames × vocabulary). It is self-contained (NumPy only) and reproduces the worked example above.

```python
import numpy as np

BLANK = 0
VOCAB = ["<blank>", "▁xin", "▁ch", "ào", "▁ba"]


def ctc_greedy_decode(log_probs: np.ndarray, vocab: list[str], blank: int = BLANK) -> tuple[str, list[int]]:
    """Best-path CTC decoding.

    log_probs: array of shape (T, V) with log-softmax scores per frame.
    Returns the decoded text and the frame index where each kept token fired.
    """
    best = log_probs.argmax(axis=-1)          # most likely symbol per frame, shape (T,)
    tokens, fired_at, prev = [], [], None
    for t, k in enumerate(best):
        if k != prev and k != blank:          # rule 1: merge repeats, rule 2: drop blanks
            tokens.append(vocab[k])
            fired_at.append(t)
        prev = k                              # a blank resets "prev", so "ba _ ba" keeps both
    text = "".join(tokens).replace("▁", " ").strip()
    return text, fired_at


# Build a toy (T=12, V=5) matrix whose argmax follows the worked example.
path = [1, 1, 0, 2, 3, 3, 0, 4, 4, 0, 4, 0]
log_probs = np.full((len(path), len(VOCAB)), np.log(0.02))
for t, k in enumerate(path):
    log_probs[t, k] = np.log(0.92)

text, frames = ctc_greedy_decode(log_probs, VOCAB)
print(text)        # xin chào ba ba
print(frames)      # [0, 3, 4, 7, 10]

# Approximate token start times for an 8x-subsampled encoder with a 10 ms hop (80 ms per frame):
print([round(f * 0.08, 2) for f in frames])   # [0.0, 0.24, 0.32, 0.56, 0.8]
```

What to notice:

- The loop is $O(T)$ after the argmax — CTC greedy decoding costs almost nothing compared with the encoder.
- Changing `path[9]` from `0` (blank) to `4` makes the output "xin chào ba": one blank decides whether a word exists.
- The timestamps are frame positions where a token *fired*, which is why CTC word boundaries are approximate.

In a real model, `log_probs` comes from the encoder + CTC head. With NeMo you do not write this loop yourself: `model.transcribe(...)` runs the preprocessor, encoder and the configured decoding strategy. See [NVIDIA Parakeet](/knowledge/nvidia-parakeet#code-examples) for the code this lab actually uses.

### Reading an error rate {#reading-wer}

Try the WER/CER calculator with the reference `xin chào ba ba` and hypothesis `xin chào ba`: one deletion over four reference tokens gives 25% WER. In Vietnamese, the lab tokenizes on whitespace, so **one token is one syllable** [ref:project-accuracy] — "WER" here is effectively a syllable error rate.

```calculator
wer-cer
```

## Deep dive {#deep-dive}

### Dedicated ASR model vs multimodal LLM {#dedicated-vs-llm}

Two very different kinds of system can produce a transcript:

| Aspect | Dedicated ASR model (Parakeet, Whisper, Amazon Transcribe) | Multimodal LLM reading audio (e.g. Gemini) |
|---|---|---|
| Training objective | Map audio to its verbatim transcript | General instruction following over text, image, audio |
| Output control | Fixed: transcript (+ timestamps) | Prompt-driven: transcript, summary, translation, JSON… |
| Alignment | CTC/transducer: monotonic, acoustic timestamps | None; generated text, timestamps (if any) are generated |
| Failure modes | Substitutions on rare words, deletions at boundaries | Plausible but unspoken text, paraphrasing, skipped passages, formatting drift |
| Determinism | Same input → same output (greedy) | Sampling and model updates can change output |
| Cost model | Local: hardware; managed ASR: per audio second | Per input/output token |
| Strength | Verbatim fidelity, speed, offline operation | Context understanding, instructions, combined transcribe+summarize |

::: technical
A multimodal LLM encodes audio into embeddings that are interleaved with text tokens, then a decoder-only language model generates the answer autoregressively. Because the decoder is optimized to produce *likely text given the prompt*, it may "correct" disfluencies, normalize numbers or fill gaps — useful for notes, harmful for verbatim evaluation. WER against a verbatim reference therefore partly measures prompt compliance. In this lab Gemini and AWS integrations exist but were **not tested** (no credentials), so no comparison numbers exist yet; see [Gemini multimodal](/knowledge/gemini-multimodal) and [AWS speech & GenAI](/knowledge/aws-speech-genai).
:::

### Code-switching {#code-switching}

Code-switching is mixing languages within a conversation or a sentence: "Chiều nay mình review cái pull request rồi deploy lên staging nhé." It is everyday reality in Vietnamese technical classrooms and offices.

Challenges: the English words are pronounced with Vietnamese phonology ("đi-ploi"), the tokenizer may not contain English subwords if training data was monolingual, and references may spell the same term in either language ("triển khai" vs "deploy").

::: vendor
The checkpoint `nvidia/parakeet-ctc-0.6b-Vietnamese` is titled "Parakeet-CTC-0.6B Unified Vietnamese–English CS", and its optional KenLM was built with a Vietnamese–English dictionary. The model card does not report any code-switching evaluation (as of 2026-12-09) [ref:hf-parakeet-vi].
:::

### Vietnamese speech recognition challenges {#vietnamese-challenges}

| Challenge | Why it is hard | Effect on ASR / evaluation |
|---|---|---|
| **Six tones** (ngang, huyền, sắc, hỏi, ngã, nặng in the Northern standard) | Tone is lexical: "ma, mà, má, mả, mã, mạ" are six different words. Tone is carried by pitch contour and voice quality over the whole syllable | A wrong tone is a full substitution. Southern speech commonly merges hỏi and ngã, so the model must map one sound to two spellings using context |
| **Monosyllabic writing** | Each syllable is written separately; a lexical word can span several syllables ("học sinh", "trí tuệ nhân tạo") | WER computed on whitespace tokens is a syllable error rate; it is not directly comparable to English WER |
| **Word segmentation** | Spaces do not mark word boundaries, so an LM or a lexicon must decide whether to work on syllables or segmented words | LMs trained on segmented words and models emitting syllables need consistent conventions |
| **Dialects** | Northern, Central and Southern accents differ in tones, initials (tr/ch, s/x, r/d/gi) and finals (-n/-ng, -t/-c) | Training data skew toward one accent raises errors on others |
| **Diacritics and Unicode** | The same visible letter can be precomposed or decomposed; tone mark placement varies ("hoà" vs "hòa") | Two identical-looking strings may not be equal; the lab normalizes to Unicode NFC and never strips diacritics [ref:project-accuracy] |
| **Loanwords and English terms** | "email", "laptop", "deadline", brand names, acronyms read letter by letter | Out-of-vocabulary errors, inconsistent spelling in references |

::: unverified
The Parakeet LM file name contains "newStyleTone", which suggests a particular tone-mark placement convention; the model card does not explain it. The lab's NFC normalization does not reconcile "hoà" and "hòa" (they are different code point sequences even in NFC). The impact on measured WER has not been quantified.
:::

### Why recognition fails {#why-errors}

::: basic
| Situation | What the model experiences | Typical result |
|---|---|---|
| Strong regional accent | Sound patterns rarer in training data | Wrong tone or wrong initial consonant |
| Noise (fans, traffic, classroom chatter) | Speech features partly masked | Missing words, invented short words |
| Proper names | Words never or rarely seen in training | Replaced by a common word that sounds similar |
| Technical jargon / English terms | Out-of-domain vocabulary | Phonetic Vietnamese spelling, split words |
| Several speakers | Different voices, distances, levels | Quieter speaker is partly lost |
| Overlapping speech | Two signals mixed in one channel | Only the dominant voice is transcribed, or a mixture |
| Audio cut mid-word | Half a syllable at the end of one chunk, half at the start of the next | Both halves misrecognized or dropped |
| Telephone / narrow-band audio | Upper frequencies missing | Many errors even for a strong model |
:::

::: technical
These map onto three error sources: **acoustic mismatch** (accent, noise, channel — the encoder sees out-of-distribution features), **lexical mismatch** (names, jargon — the token sequence has low prior probability, and without LM/hotword biasing the model prefers frequent alternatives), and **segmentation artefacts** (chunking, overlap — the model sees incomplete context). Overlap is a separation problem a single-speaker ASR model was not trained for; diarization (see [Speaker diarization](/guide/ai-tools)) labels turns but does not separate mixed audio. In this lab, ASR quality on a real 2-person telephone call was visibly worse than on VIVOS (many merged or wrong words), though without a reference no WER could be computed (diarization run `8d9ae82b`) [ref:project-benchmark-report].
:::

### Audio cut in the middle of a word {#chunk-boundary}

Fixed-length chunking cuts audio every *N* seconds regardless of speech. A cut that lands inside a syllable damages two chunks at once, and CTC models are particularly prone to **deleting** a truncated token. The lab measured this directly on 30 minutes of VIVOS audio with the same model and GPU:

::: project
Benchmark B5, run `833a2770` (VIVOS-long, 1804.9 s, Parakeet CTC on GPU) [ref:project-benchmark-report]:

| Chunking | WER | S / D / I |
|---|---|---|
| Fixed 10 s | 11.58% | 307 / 188 / 56 |
| Overlap 10 s / 2 s (word-aligned merge) | 9.96% | 282 / 146 / 46 |
| VAD 10 s (cut at silence) | **7.84%** | 249 / **80** / 44 |
| Full file (provider splits ~30 s at silence) | 9.18% | 292 / 85 / 60 |

Cutting at silence instead of every 10 s reduced WER from 11.58% to 7.84% (≈48% relative increase for fixed cuts), mainly by removing deletions at chunk boundaries (188 → 80). Caveat from the report: VIVOS-long has 0.4 s silences between sentences, which favours silence-based cutting; natural conversation has fewer clear pauses.
:::

```mermaid
flowchart LR
  subgraph FIXED["Fixed 10 s cut"]
    F1["chunk 1: ... hôm nay chúng ta học về trí tu"] --> F2["chunk 2: ệ nhân tạo ..."]
  end
  subgraph VAD["Silence-aligned cut"]
    V1["chunk 1: ... hôm nay chúng ta học về"] --> V2["chunk 2: trí tuệ nhân tạo ..."]
  end
```

This is why the lab's Live Transcription does not cut blindly: the live session cuts each chunk at the quietest point of its last 2 seconds [ref:project-live-session], and the File Transcription screen offers silence-aligned chunking. See [Real-time speech](/knowledge/realtime-speech) for latency trade-offs.

## Advantages {#advantages}

- **End-to-end models are simpler to deploy** than classical HMM pipelines: one network, one checkpoint, no separate pronunciation dictionary required.
- **CTC is fast and parallel**: decoding is a per-frame argmax; most cost is in the encoder, which runs efficiently on GPU and acceptably on CPU.
- **Monotonic alignment (CTC, RNN-T, TDT) gives real timestamps** and does not "invent" text far from the audio the way unconstrained autoregressive decoders can.
- **Language-specific models** can learn tones, dialects and Vietnamese spelling conventions from targeted data.
- **Optional LM fusion** lets you add domain text (course vocabulary, names) without retraining the acoustic model.

## Limitations {#limitations}

- **Domain shift** remains the dominant error source: read speech benchmarks (VIVOS) overestimate quality for spontaneous classroom speech.
- **CTC's independence assumption** limits grammatical consistency without an LM; peaky outputs make timestamps approximate.
- **Full self-attention scales quadratically** with audio length, so long recordings need chunking or local attention.
- **No ASR model separates overlapping speakers** by itself.
- **WER depends on conventions** (casing, punctuation, numbers, tone-mark placement); without normalization, numbers are not comparable across systems or papers.

## Common misconceptions {#misconceptions}

| Misconception | Reality |
|---|---|
| "WER 5% means 95% accuracy." | WER counts substitutions, deletions and insertions relative to the reference length; insertions can push it above 100%. |
| "A model with lower WER on VIVOS will be better in my classroom." | VIVOS is clean read speech from one speaker per utterance. Rank only on data that resembles your use case. |
| "The LLM transcribed it fluently, so it is accurate." | Fluency is not fidelity; multimodal LLMs may paraphrase or add text that was never spoken. |
| "Live mode is streaming, so latency is the RTF." | RTF measures processing speed over a whole file; chunk-based live output appears about one chunk length plus processing time after speech. |
| "Beam search always helps." | Without a good LM or with badly tuned α/β it can insert or delete words; it also costs more CPU. |
| "CTC timestamps are exact word boundaries." | They mark where a token fired, typically within a few frames (80 ms each) of the true position. |
| "Punctuation errors are ASR errors." | Depends on the metric definition; the lab reports normalized WER to separate them. |

## In this lab {#in-this-lab}

- **Recognition technology** select (File Transcription, Live Transcription, Benchmark) chooses between CTC (Parakeet), attention encoder–decoder (PhoWhisper; faster-whisper not installed), and cloud services (Gemini, Amazon Transcribe — implemented but not tested).
- **Reference transcript** enables WER/CER. The lab normalizes both sides with Unicode NFC, tokenizes on whitespace (one Vietnamese syllable per token) and reports strict and normalized variants [ref:project-accuracy].
- **Advanced settings → chunking** lets you reproduce benchmark B5 yourself: compare *fixed*, *overlap* and *silence-aligned* chunking on your own recording in [Benchmark](/benchmark).
- **Technical details** shows S/D/I counts — a high deletion count after chunking is the signature of cuts inside words.
- **Timestamps**: Parakeet's CTC word timestamps feed SRT export and are aligned with Sortformer turns in [Speaker diarization](/diarization).

::: project
Reference points measured on the development machine (BENCHMARK_REPORT, 2026-12-09): Parakeet CTC 0.6B normalized WER **5.76%** on VIVOS-50 (run `984090bf`), versus the vendor-reported 5.96% on VIVOS test; GPU RTF 0.034 on short sentences and 0.0083 on 30-minute audio (run `200595e8`). PhoWhisper-small's 0.64% WER (run `fd902f58`) is suspected data contamination and must not be used for ranking [ref:project-benchmark-report].
:::

Continue with [NVIDIA Parakeet](/knowledge/nvidia-parakeet) for the model this lab runs locally, or with [Benchmark & evaluation](/knowledge/benchmark-evaluation) to learn how to measure all of this correctly.
