---
title: AI Benchmark & Evaluation
description: How to measure the quality, speed, resource use and cost of speech recognition models fairly and reproducibly — WER, CER, DER, RTF, percentiles, cost per audio hour and an analysis of this project's real data.
---

## Overview {#overview}

You cannot choose a speech recognition model (ASR — Automatic Speech Recognition) on the feeling that it "sounds right", or on a vendor's marketing figure. You need a **benchmark**: a controlled measurement procedure in which several models process **the same audio**, their output is compared with **the same reference transcript** written by a human, under **the same hardware conditions**, and everything is recorded so that someone else can run it again.

This chapter covers the four groups of metrics the Speech AI Benchmark Lab measures:

| Group | Question | Main metrics |
|---|---|---|
| Quality | How correctly does the model hear? | WER, CER, S/D/I, DER (speaker diarization) |
| Speed | How fast is it, how long does the user wait? | RTF, latency, P50/P95/P99, throughput, cold start |
| Resources | How much CPU, RAM, GPU, VRAM does it use? | Process CPU %, RSS, VRAM peak |
| Cost | What does an hour of audio cost? | USD per audio hour, monthly cost (API + infrastructure) |

The chapter ends with an analysis of the project's real measurements (`docs/BENCHMARK_REPORT.md`) together with all of their caveats.

## What problem does it solve? {#problem}

The project's real problem: the Trí Đức system, in its first phase, uses Gemini on audio cut into fixed 10-second pieces, and its Vietnamese recognition quality is not good enough. There are alternatives — self-hosted Parakeet, Amazon Transcribe, a different chunking strategy — but each has different cost, latency and risk. Without a benchmark, the discussion turns into personal opinion.

A benchmark solves three problems:

1. **Objective comparison.** Numbers can only be compared when the audio, the reference and the scoring method are the same.
2. **Surprises are found.** The project's benchmark found that fixed 10 s cuts clearly increase errors compared with cutting at silences, and that fp16 mode made the model less accurate without making it faster — neither had been predicted.
3. **Cost decisions are grounded.** Only a real speed (RTF) tells you how many classrooms one server can serve, which you can then compare with a cloud API price.

## Simple explanation {#simple}

::: basic
Picture a dictation test. The teacher reads a passage (the **audio**) and three students write it down (three **AI models**). The teacher holds the original text (the **reference transcript**). To mark fairly, the teacher:

- Reads **the same passage** to all three, not more slowly for one of them.
- Compares each student's work with **the original**, never one student's work with another's.
- Counts errors with the same rule: a wrong word, a missing word and an extra word are all errors.
- Decides in advance whether capital letters and punctuation count — and applies the decision to all three.

An AI benchmark does exactly that, and additionally measures the time taken (speed), the "effort" spent (CPU, memory) and the "fee" (API or server cost).

A few terms:

- **WER (Word Error Rate)**: wrong words divided by the number of words in the original. Lower is better. A WER of 5% means about 5 errors for every 100 words (syllables) of the original.
- **RTF (Real-Time Factor)**: processing time divided by audio length. An RTF of 0.1 means 10 minutes of audio take 1 minute to process. Smaller is faster.
- **Latency**: how long the user waits to see a result.
- **Cost per audio hour**: lets you compare cloud services (billed per second or per token) with your own server (billed per month).
:::

::: basic
An important note for PMs and BAs: **a single number is never enough**. "Model A has 5% WER" says nothing unless you know what audio it was measured on (book reading in a quiet room, or a noisy classroom), whether capital letters and punctuation were normalised, and whether the model had already "seen" that audio during training. Every number in a report needs its context.
:::

## Architecture of a benchmark {#architecture}

A complete ASR benchmark consists of the blocks below. In the lab they are implemented by `backend/app/benchmark/runner.py` (the engine), `backend/app/benchmark/accuracy.py` (scoring) and `backend/app/monitoring/system.py` (resource measurement) [ref:project-runner].

```mermaid
flowchart LR
    A["Original audio"] --> B["Normalise audio to 16 kHz mono"]
    R["Human reference transcript"] --> N["Text normalisation strict / normalized"]
    B --> T1["Model A"]
    B --> T2["Model B"]
    B --> T3["Model C"]
    T1 --> H["Recognised text"]
    T2 --> H
    T3 --> H
    H --> N
    N --> S["Align and count S, D, I"]
    S --> M["WER, CER"]
    T1 -.-> P["Measure time and resources"]
    T2 -.-> P
    T3 -.-> P
    P --> K["RTF, latency, CPU, RAM, VRAM"]
    M --> O["Report with machine profile and library versions"]
    K --> O
    C["Price catalogue with verification date"] --> O
```

For each "target" (a combination of model + device + numeric precision + chunking strategy) the runner follows a fixed order:

```mermaid
sequenceDiagram
    participant R as Runner
    participant P as Provider
    participant S as ResourceSampler
    R->>P: unload (if cold start measurement is on)
    R->>P: ensure_loaded(device) — load_s measured separately
    loop warm-up (excluded from statistics)
        R->>P: transcribe(item)
    end
    loop repeats x items
        R->>S: start sampling every 0.5 s
        R->>P: transcribe(item)
        P-->>R: text, metrics, usage
        R->>S: stop, take final sample
    end
    R->>R: aggregate corpus WER/CER, RTF, percentiles, cost
```

## How it works {#how-it-works}

### Benchmark, dataset, reference and ground truth {#dataset-reference}

- **Benchmark**: a controlled measurement procedure — data, execution, scoring and reporting. A benchmark is not a number.
- **Dataset**: a set of (audio, reference transcript) pairs plus provenance and licence information. The lab stores datasets as `data/datasets/<name>/manifest.jsonl` — each line has `id`, `audio_filepath`, `duration`, `text` [ref:project-plan].
- **Reference transcript**: the correct text of the audio, listened to and written down by a **human**.
- **Ground truth**: the broader concept — the true value of whatever is being measured (text, speaker time stamps, number of speakers). For ASR the ground truth is usually the reference transcript; for diarization it is an RTTM file stating who speaks from which second to which second.

::: warning Never use a model's output as the reference
If you use Gemini's transcript as the "reference" to score Parakeet, you measure **similarity to Gemini**, not accuracy. The lab refuses to compute WER without a reference: `full_evaluation` returns `available: false` with the reason "Model outputs are never used as ground truth" [ref:project-accuracy].
:::

### Train/test split and data leakage {#data-leakage}

A model learns from **training data**; its real quality can only be measured on **test data** it has never seen. This separation is the **train/test split**.

**Data leakage** happens when information that would not be available at prediction time is used when building the model, which yields overly optimistic performance estimates and poorer performance on genuinely new data [ref:sklearn-pitfalls]. In ASR the most common form is **data contamination**: sentences from the test set are part of the checkpoint's training data.

::: project A leakage warning sign in this project (run `fd902f58`)
PhoWhisper-small reached 0.64% WER on VIVOS-50, while the PhoWhisper paper reports 6.33% for the small model on VIVOS test — about 10 times lower. The report concludes that the VIVOS sentences are very likely part of the checkpoint's training data (the 844-hour training list could not be verified). **The 0.64% figure is not used for ranking.** Parakeet, by contrast, reached 5.76% on the same set, consistent with its published 5.96% on VIVOS test, and its model card lists VIVOS as a blind test [ref:project-report].
:::

Lesson: when a model is suddenly much better than its own published number, be suspicious before celebrating.

### WER — Word Error Rate {#wer}

WER is derived from the **minimum edit distance** (Levenshtein) between the reference word sequence and the recognised word sequence:

$$
\text{WER} = \frac{S + D + I}{N} = \frac{S + D + I}{S + D + H}
$$

- $S$ (substitutions): words **replaced** by another word.
- $D$ (deletions): reference words **missing** from the output.
- $I$ (insertions): **extra** words that are not in the reference.
- $H$ (hits): correct words.
- $N = S + D + H$: number of words in the **reference**.

JiWER — the library used by the lab — computes the edit distance with RapidFuzz [ref:jiwer-docs].

**Why can WER exceed 100%?** Because $I$ is in the numerator but is not bounded by $N$. Reference "vâng" (1 word), output "vâng ạ em hiểu rồi" (5 words): $H = 1$, $I = 4$, WER $= 4/1 = 400\%$. This really happens with generative models (LLMs, Whisper) when they invent sentences during silence or repeat themselves.

**Why is WER not "1 − accuracy"?** If accuracy is defined as $H/N$ (the share of reference words recognised correctly), then $1 - H/N = (S + D)/N$ — **without $I$**. The example above has $H/N = 100\%$ but WER $= 400\%$. The two quantities measure different things; saying "10% WER means 90% accurate" is wrong. The lab reports a separate **completeness** metric $= (N - D)/N$ — the share of reference words that were not dropped — and states clearly that it is not the complement of WER [ref:project-accuracy].

::: technical
**Corpus WER versus averaged WER.** There are two ways to aggregate WER over many utterances:

$$
\text{WER}_{\text{corpus}} = \frac{\sum_i (S_i + D_i + I_i)}{\sum_i N_i}
\qquad
\overline{\text{WER}} = \frac{1}{n}\sum_i \frac{S_i + D_i + I_i}{N_i}
$$

They diverge when short utterances have high error rates. Checked with the project's jiwer 3.1.0: the pairs ("vâng" → "vâng ạ em hiểu rồi") and ("các em mở sách trang mười hai" → fully correct) give corpus WER $= 4/8 = 50\%$ but a per-utterance average of $(400\% + 0\%)/2 = 200\%$. The lab's runner uses **corpus-level** aggregation (`jiwer.process_words` receives a list of references and a list of hypotheses), the standard way to aggregate WER [ref:project-runner].

**Alignments are not unique.** When several edit sequences have the same cost, S/D/I counts can differ while the total stays the same. For "hôm nay lớp mình học bài mới" → "hôm nay lớp minh học mới nhé", jiwer reports S=3, D=0, I=0 (replacing "bài mới" with "mới nhé"), while a human marker might count S=1, D=1, I=1. The total is 3 and WER is 3/7 either way. Compare **WER** across models; use the S/D/I breakdown to diagnose trends (for example, deletions jumping at chunk boundaries).
:::

### Substitution, insertion, deletion — an alignment example {#sdi-alignment}

Reference (7 syllables): `các em mở sách trang mười hai` ("children, open the book at page twelve")
Hypothesis: `em mở sạch trang mười hai nhé`

| Reference | các | em | mở | sách | trang | mười | hai | — |
|---|---|---|---|---|---|---|---|---|
| Hypothesis | — | em | mở | sạch | trang | mười | hai | nhé |
| Operation | **D** | hit | hit | **S** | hit | hit | hit | **I** |

$S = 1$, $D = 1$, $I = 1$, $H = 5$, $N = 7$ → WER $= 3/7 = 42.86\%$. This result was checked with `jiwer.process_words` (jiwer 3.1.0 in the project's environment); jiwer returns the alignment chunks `delete`, `equal`, `substitute`, `equal`, `insert` [ref:jiwer-process].

Note that "sách" (book) → "sạch" (clean) differs by **a single tone mark**, yet at word level it is a full substitution. In Vietnamese, tone marks carry meaning, so the lab **never strips diacritics** when scoring.

### CER — Character Error Rate {#cer}

CER uses the same formula on **characters**:

$$
\text{CER} = \frac{S_c + D_c + I_c}{N_c}
$$

In the example the reference has 29 characters (spaces included). Losing "các " (4 characters: c, á, c, space), replacing "á" with "ạ" (1 character) and adding " nhé" (4 characters) gives CER $= (1 + 4 + 4)/29 = 31.03\%$. CER is lower than WER because a wrong tone mark costs only one character.

CER helps distinguish a model that is "slightly wrong" (a wrong tone mark or letter) from one that is "badly wrong" (a different word). In the lab, CER is computed on the **normalised** string and spaces are kept as characters [ref:project-accuracy].

::: note Unicode characters and NFC
The letter "à" can be stored as 1 code point (precomposed, NFC) or 2 code points ("a" + combining grave accent, NFD). If the reference is NFC and the hypothesis NFD, the word "hoà" is scored as wrong even though it looks identical — tested with jiwer: 100% WER before normalisation, 0% after NFC. The lab applies NFC to both sides before scoring.
:::

### Text normalisation: strict and normalized {#normalization}

For the same utterance the reference may say "Hôm nay, lớp mình học bài mới." while the model outputs "hôm nay lớp mình học bài mới". Do case and punctuation count as errors? The lab computes **both** and records the method in every report [ref:project-accuracy]:

| Step | `strict` | `normalized` |
|---|---|---|
| Unicode NFC | Yes | Yes |
| Letter case | Kept — "Hôm" differs from "hôm" | Everything lowercased |
| Punctuation | Split into **separate tokens**: `. , ! ? ; : … " “ ” ( )` | **Removed**: punctuation, quotes, brackets, `/`, `\`; hyphens and dashes only when standalone (not between two word characters, so "2-3" is kept) |
| Vietnamese tone marks | **Always kept** | **Always kept** |
| Whitespace | Runs collapsed to one space | Runs collapsed to one space |
| Tokenisation | Whitespace (1 token = 1 syllable) | Whitespace (1 token = 1 syllable) |

A real run of `accuracy.evaluate`:

| Mode | Normalised reference | Hypothesis | Result |
|---|---|---|---|
| strict | `Hôm nay , lớp mình học bài mới .` (9 tokens) | `hôm nay lớp mình học bài mới` | S=1, D=2 → WER 33.33% |
| normalized | `hôm nay lớp mình học bài mới` (7 tokens) | identical | WER 0% |

Same recognition output, two completely different numbers — so **always state the normalisation mode** when you report WER.

::: technical
Implementation details of `normalize_text(s, mode)`:

- `strict`: `re.sub(r"([\.,!\?;:…\"“”\(\)])", r" \1 ", s)` inserts spaces around punctuation so each mark becomes a token. Single quotes and dashes are not in this list, so they only become tokens if they already stand alone.
- `normalized`: `s.lower()`, then `_PUNCT_RE` is replaced by a space. `_PUNCT_RE` matches `. , ! ? ; : … " ' “ ” ‘ ’ ( ) [ ] { } « » / \` and the dashes `- – —` only at a boundary (lookbehind/lookahead on `\w`).
- Both: `\s+` → one space, then `strip()`.

Besides WER/CER the lab computes **punctuation precision/recall/F1**, only when the reference **is** punctuated, by aligning the sequence of `. , ! ? ; : …` marks on their own — a position-agnostic proxy. For VIVOS-style references (no punctuation) it returns `available: false`. The method string (`METHOD`) — including the jiwer version — is stored in every benchmark result so readers know how a number was computed.
:::

### Vietnamese tokenisation {#vietnamese-tokenization}

Vietnamese is written with spaces between **syllables**, not words: "học sinh" (student) is one compound word made of two syllables. There are two ways to define a "word" for WER:

| Approach | Unit | Pros | Cons |
|---|---|---|---|
| Whitespace split | Syllable ("học", "sinh") | Simple, deterministic, tool-independent; the VIVOS/VLSP convention | A wrong syllable in a compound counts as one error |
| Word segmentation | Word ("học_sinh") | Closer to meaning | Result depends on the segmentation tool and its version; the tool may segment the reference and an erroneous hypothesis differently |

The lab uses the **whitespace split** (1 token = 1 syllable) and **does not** use word segmentation, because segmentation makes WER depend on a third model [ref:project-plan]. Consequence: syllable-level Vietnamese WER is **not directly comparable** with word-level English WER, nor with a report that used word segmentation.

### DER — Diarization Error Rate {#der}

Diarization answers "who spoke when". DER is measured in **time**, not words. Following pyannote.metrics [ref:pyannote-metrics]:

$$
\text{DER} = \frac{\text{false alarm} + \text{missed detection} + \text{confusion}}{\text{total}}
$$

- **False alarm**: duration of non-speech classified as speech.
- **Missed detection**: duration of speech classified as non-speech.
- **Confusion**: duration of speech attributed to the **wrong speaker**.
- **Total**: total reference speech duration, summed over all speakers.

The **collar** is a margin around each reference turn boundary that is excluded from scoring — human-annotated boundaries are not accurate to the millisecond. In pyannote.metrics, `collar` is the **total width** of the excluded region: 0.5 s (a common research setting) removes 250 ms before and 250 ms after each boundary; the default is 0. The `skip_overlap` parameter decides whether overlapping speech is scored (default: it is) [ref:pyannote-metrics].

::: project The project's DER (diarization `8d9ae82b`)
Two-person conversation, 5 minutes, Sortformer + Parakeet on GPU: DER **8.9%** = (miss 16.0 s + false alarm 3.1 s + confusion 1.9 s) / 236.4 s. The lab calls `DiarizationErrorRate(collar=0.25, skip_overlap=False)`, which under pyannote's definition ignores 0.125 s on each side of a boundary. The reference RTTM here was **derived from per-channel VAD of a stereo call** and is only approximate; the model detected 4 speakers where there were 2 (the two extra labels cover very little time) [ref:project-report].
:::

### Latency, RTF and throughput {#latency-rtf}

**RTF (Real-Time Factor)**:

$$
\text{RTF} = \frac{\text{processing time}}{\text{audio duration}}
\qquad
\text{faster than real time} = \frac{1}{\text{RTF}}\ \times
$$

RTF < 1 means faster than real time. RTF 0.034 → about $1/0.034 \approx 29\times$ faster than real time. In the lab, a target's RTF is **total processing time / total audio duration** over all successful measured runs, **excluding** model load time [ref:project-runner].

**Latency** is the time of an individual request — one file or one chunk. The lab records several kinds: processing time per request, end-to-end wall time (including preprocessing), and time to first transcript (TTFT). **RTF is not live latency**: in live mode with 10 s chunks, the last word of a chunk only appears after the chunk ends *plus* processing time — roughly 10 + 1 seconds after the speaker started that chunk, however small the RTF.

**Throughput** is the amount of audio processed per second of wall time:

$$
\text{throughput} = \frac{\sum \text{audio duration}}{\sum \text{processing time}} \ \ (\text{audio seconds per second})
$$

In sequential mode, throughput $= 1/\text{RTF}$. In concurrency mode the lab additionally reports requests/s and audio seconds per wall-clock second for the whole batch.

### Percentiles P50/P95/P99 {#percentiles}

An average hides the slow "tail". Google's SRE book warns that a service with a 100 ms average latency can still have 1% of requests taking 5 seconds, and that the 99th percentile of one backend can become the median response of a frontend that calls many backends [ref:sre-monitoring].

- **P50 (median)**: half of the requests are faster than this value.
- **P95**: 95% are faster; the slowest 5% lie above.
- **P99**: the slowest 1% lie above.

The lab computes percentiles by **linear interpolation** between neighbouring values of the sorted sample: position $k = (n-1)\,p$, value $= s_{\lfloor k \rfloor} + (s_{\lceil k \rceil} - s_{\lfloor k \rfloor})(k - \lfloor k \rfloor)$ [ref:project-latency].

**Why show P95 only with at least 20 samples?** With $n$ samples, P95 describes "the slowest 5%" — that is $0.05\,n$ samples. With 20 samples that is just **one** sample; with fewer than 20, P95 is an interpolation between the two slowest samples, practically the maximum, and says nothing about a distribution. Likewise P99 needs at least 100 samples. Thresholds in the code: P50 needs ≥ 2, P95 ≥ 20, P99 ≥ 100 samples; the sample `count` is always reported. The live session B6 had only 3 chunks, so it reports "p95: N/A, fewer than 20 samples" [ref:project-report].

### Cold start and warm inference {#cold-warm}

- **Cold start**: the first run must import libraries, read the checkpoint from disk, move weights to the GPU and initialise CUDA. It is slow and happens once per load.
- **Warm inference**: later runs, with the model already resident in memory.

The lab separates three phases: **cold start** measured on its own (`load_s`; "measure cold start" unloads and reloads the model), **warm-up runs** executed but excluded from statistics, and the real **measured runs**. Mixing cold start into RTF makes a large model look absurdly slow on short audio.

::: project Measured cold start (run `984090bf`)
CPU fp32: 50.9 s — the first load in the process, including the NeMo import (~10–30 s); later loads take 6–9 s. GPU fp32: 11.4 s (including CUDA warm-up). The report also records that the first CUDA inference once allocated ~4.7 GB on the 4 GB GPU, spilling into shared RAM (WDDM) — after adding a warm-up and `empty_cache` at load time, long-audio RTF dropped from 0.054 to 0.0083 [ref:project-report].
:::

### Resource monitoring {#resource-monitoring}

`ResourceSampler` samples every 0.5 s with psutil and NVML, plus a **final sample** on stop (psutil returns the average since the previous call, so runs shorter than 0.5 s still get numbers). Peak VRAM comes from `torch.cuda.max_memory_allocated` [ref:project-runner].

| Metric | Meaning | How to read it |
|---|---|---|
| Process CPU % | CPU used by the **backend process** | **100% = one logical core**; a 16-thread machine can reach 1600%. 764% ≈ 7.6 cores |
| System CPU % | Whole machine, 0–100% | Shows whether other processes compete for resources |
| RSS peak | Physical RAM held by the process | Includes model weights when running on CPU |
| VRAM peak (torch) | Maximum GPU memory allocated by PyTorch | Excludes CUDA context overhead |
| GPU util | % of time the GPU was busy (NVML) | Not a percentage of compute capacity |

::: warning Resources of cloud providers
For Gemini or Amazon Transcribe, the measured CPU/RAM belong only to the **local client** that sends the request and waits — not to the provider's inference resources. Every result in the lab carries a `scope` field stating this. Do not conclude that "Gemini uses only 2% CPU".
:::

### Concurrency {#concurrency}

Concurrency is the number of requests sent **at the same time**. A single model instance that processes requests sequentially is like a single checkout counter: more customers arriving at once do not make the cashier faster, they only lengthen the queue. Higher throughput needs **batching** (several requests in one model execution) or **more instances** (more counters).

The runner has three modes: `sequential` (default, targets run one after another — the cleanest speed numbers), `parallel` (all targets at once — measures **resource contention**; results carry a `contention_warning` and are not comparable with sequential ones) and `concurrency` (each target receives N simultaneous requests — measures throughput and queueing) [ref:project-runner].

### Cost per audio hour {#cost}

The common unit for comparison is **USD per audio hour**.

**Cloud APIs** charge by usage:

$$
C_{\text{cloud/month}} = \text{price per audio hour} \times \text{audio hours per month}
$$

**Self-hosting** charges for owning infrastructure, whether it is used or not:

$$
C_{\text{self/audio hour}} = \frac{C_{\text{server/month}} + C_{\text{operations/month}}}{\text{audio hours processed per month}}
$$

The maximum capacity of one sequential worker is $720 \text{ h/month} \times u / \text{RTF}$ audio hours, where $u$ is the real utilisation. The self-hosted cost per audio hour falls as usage grows — the opposite of cloud, where the unit price is roughly constant.

::: vendor Cloud unit prices (verified 2026-12-09)
- **Amazon Transcribe** (ap-southeast-1, standard, per the project's `pricing.json`): batch 0.0001 USD/second = **0.36 USD per audio hour**; streaming 0.0001667 USD/second ≈ **0.60 USD per hour**. Billed in one-second increments with no minimum; free tier of 60 minutes per month for 12 months [ref:aws-transcribe-pricing] [ref:project-cost].
- **Gemini 3.5 Flash-Lite** (paid tier, standard): input (including audio) 0.30 USD per 1M tokens, output (including thinking tokens) 2.50 USD per 1M tokens [ref:gemini-pricing]; audio counts as **32 tokens per second** (1 minute = 1,920 tokens) [ref:gemini-audio].

Prices change over time and by region — re-check them before putting them in a proposal.
:::

::: warning Self-hosting is not free
Parakeet has no API fee, but it still costs a server (bought or rented), power, monitoring, security updates, backups and engineering time. `cost.py` never reports self-hosted cost as zero: it separates "API fee = 0" from "infrastructure cost = entered by the user" [ref:project-cost].
:::

## Worked example {#example}

### WER/CER by hand and with the calculator {#example-wer}

Re-run the example above in the WER/CER calculator: reference `các em mở sách trang mười hai`, hypothesis `em mở sạch trang mười hai nhé`; the result must be S=1, D=1, I=1, WER 42.86%.

```calculator
wer-cer
```

The equivalent in Python with jiwer (the `process_words` / `process_characters` API of jiwer 3.x and 4.x [ref:jiwer-process]):

```python
import unicodedata
import jiwer

def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)

ref = nfc("các em mở sách trang mười hai")
hyp = nfc("em mở sạch trang mười hai nhé")

w = jiwer.process_words(ref, hyp)
c = jiwer.process_characters(ref, hyp)
print(f"S={w.substitutions} D={w.deletions} I={w.insertions} H={w.hits}")
print(f"WER={w.wer:.4f}  CER={c.cer:.4f}")   # WER=0.4286  CER=0.3103

# Each alignment chunk: equal / substitute / insert / delete
for chunk in w.alignments[0]:
    r = w.references[0][chunk.ref_start_idx:chunk.ref_end_idx]
    h = w.hypotheses[0][chunk.hyp_start_idx:chunk.hyp_end_idx]
    print(chunk.type, r, h)

# Text visualisation of the alignment
print(jiwer.visualize_alignment(w))

# Corpus-level WER: pass lists
refs = ["vâng", "các em mở sách trang mười hai"]
hyps = ["vâng ạ em hiểu rồi", "các em mở sách trang mười hai"]
print(jiwer.process_words(refs, hyps).wer)  # 0.5, not the 2.0 average
```

::: note jiwer version differences
The project uses jiwer 3.1.0. Since jiwer 4.0 an empty reference is accepted with defined behaviour (every hypothesis word is an insertion); in 3.x an empty reference raises an error — `accuracy.py` checks first and returns N/A [ref:jiwer-docs]. jiwer's default `wer_default` only collapses spaces, strips and splits on whitespace — it does **not** lowercase or remove punctuation [ref:jiwer-transformations]; the lab normalises text itself before calling jiwer.
:::

### Computing RTF and "× faster than real time" {#example-rtf}

B4 figures (run `200595e8`): VIVOS-long audio of 1804.9 s.

| Target | Processing time | RTF | Faster than real time |
|---|---|---|---|
| GPU fp32 | 15.0 s | $15.0 / 1804.9 \approx 0.0083$ | $\approx 120\times$ |
| CPU fp32 | 123.2 s | $123.2 / 1804.9 \approx 0.068$ | $\approx 14.7\times$ |

Enter these values in the RTF calculator to check:

```calculator
rtf
```

### Computing cost per audio hour {#example-cost}

**Amazon Transcribe batch**: $0.0001 \times 3600 = 0.36$ USD per hour; 100 hours per month → 36 USD.

**Gemini 3.5 Flash-Lite (estimate)**:

- Audio input: $3600 \times 32 = 115{,}200$ tokens → $115{,}200 / 10^6 \times 0.30 \approx 0.0346$ USD.
- Output: not measured. `cost.py` assumes 1 output token per 0.15 s of speech → $24{,}000$ tokens → $24{,}000/10^6 \times 2.50 = 0.06$ USD.
- Total ≈ 0.09–0.095 USD per hour — consistent with the report's "~0.09 USD".

::: unverified Limits of the Gemini estimate
The figure **excludes** the prompt text tokens sent with every request (10 s chunks → 360 requests per audio hour), thinking tokens, and the real output token density of Vietnamese. Gemini has not been run in the lab (no API key), so this is an estimate only.
:::

**Self-hosting**: the cost depends on your server price. The calculator below has no built-in prices — enter monthly audio hours, a cloud unit price, infrastructure cost and utilisation to see the break-even point. Break-even against Transcribe batch is $C_{\text{infra/month}} / 0.36$ audio hours per month.

```calculator
cost
```

## Deep dive {#deep-dive}

### Reproducible benchmarks {#reproducible}

A benchmark is valuable when someone else can run it again and get comparable results. The lab stores each run in `data/benchmarks/<run id>/` [ref:project-runner]:

| File | Content |
|---|---|
| `configuration.json` | Targets, audio source, repeats, warm-up, mode, concurrency |
| `system-info.json` | CPU, cores, RAM, GPU, library versions (torch, NeMo, transformers, jiwer…) |
| `providers/<key>/runs.json` | Every run: text, timings, resources, usage, cost |
| `results.json`, `metrics.csv`, `report.md` | Aggregated results, CSV table, Markdown report with a Method section |

::: technical
Reproducibility checklist:

1. **Warm-up**: at least one unscored run, to remove cold start, JIT, CUDA kernel initialisation and disk-cache effects.
2. **Repeats**: several measurements per item to obtain a latency distribution (B1 used 3 repeats × 50 utterances = 150 samples per target → enough for P95).
3. **Sequential**: one target at a time, `MAX_INFERENCE_WORKERS=1`, one local model on the GPU (`LOCAL_GPU_EXCLUSIVE=true`) — so two models never share 4 GB of VRAM and cause silent WDDM paging.
4. **Correct clocks**: `time.perf_counter()`; with CUDA, `synchronize()` before stopping the clock because GPU kernels run asynchronously.
5. **Record versions**: GPU driver, torch/CUDA, model library, checkpoint, jiwer. Moving from jiwer 3.x to 4.x changes behaviour for empty references.
6. **Deterministic models**: with Parakeet (greedy CTC) repeats produce identical text, so WER over all repeats equals single-run WER. Cloud LLMs may vary between runs; the runner scores **every** repeat so that variability becomes visible.
:::

### Designing a fair benchmark {#fair-design}

| Principle | Why |
|---|---|
| Same audio file, normalised to 16 kHz mono, for every provider | Different sample rate or codec means different input |
| Same reference, same normalisation mode | Strict and normalized give completely different numbers |
| Data certainly not in the training set | Avoid contamination (the PhoWhisper lesson) |
| Data that resembles the real task | VIVOS is clean read speech, optimistic compared with a classroom |
| Separate cold start, warm-up and measured runs | Do not penalise big models for load time |
| Run sequentially when measuring speed | Parallel mode measures contention, not clean speed |
| Same chunking when comparing models; vary chunking when comparing strategies | Change one variable at a time |
| Report sample counts, method, versions | Readers know how much to trust a number |
| Report failures too | Failed requests (429, timeouts) are part of service quality |

### Evaluating several models on the same audio {#same-audio}

On the [Benchmark](/benchmark) screen: choose **one** source (an upload, a recording or a dataset), paste the **Reference transcript**, add several technologies with "Add technology", then "Run benchmark". The results show an overview table and a **transcript comparison** with errors highlighted from the word alignment (`alignment_html_safe` returns `equal/substitute/insert/delete` chunks in normalized mode). For analysis outside the app, `jiwer.visualize_alignment` and `jiwer.collect_error_counts` give a text alignment and counts of the most frequently substituted, inserted and deleted words [ref:jiwer-alignment].

Read the result table in this order:

1. **Status, successful/failed**: did a target fail? Why?
2. **Normalized WER** (the main comparison), then **strict WER** (if the product needs case and punctuation).
3. **S/D/I**: many deletions → words are lost (often at chunk boundaries); many insertions → the model invents text or chunk merging duplicates words.
4. **RTF** and **latency p50/p95** with sample counts.
5. **Resources**: does peak VRAM fit the intended GPU? How many cores of process CPU?
6. **Cost per audio hour**: cloud from real usage; for self-hosting see the "Cost estimate" tab.

### Analysis of the project's real data {#project-data}

All numbers below are taken verbatim from `docs/BENCHMARK_REPORT.md` (measured 2026-12-09 on a Ryzen 7 5800H 8C/16T laptop, 27.9 GB RAM, RTX 3050 Ti Laptop 4 GB, Windows 11, sequential mode, 1 inference worker) [ref:project-report].

::: project B1 — Parakeet CPU vs GPU and precision (VIVOS-50, 3 repeats + 1 warm-up, 150 samples/target, run `984090bf`)
| Target | WER | CER | RTF | Latency mean / p50 / p95 (s) | Process CPU avg | VRAM peak |
|---|---|---|---|---|---|---|
| CPU fp32 | 5.76% | 2.78% | 0.151 | 0.644 / 0.594 / 0.968 | 764% | — |
| GPU fp32 | 5.76% | 2.78% | 0.034 | 0.147 / 0.140 / 0.158 | 771% | 2.37 GB |
| GPU fp16 (autocast) | 8.80% | 6.23% | 0.037 | 0.157 / 0.141 / 0.219 | 754% | 2.34 GB |
:::

Reading the table:

- **CPU and GPU fp32 give identical WER** (5.76%) — as expected with the same fp32 weights and greedy decoding; only speed differs. GPU is about 4.4× faster than CPU by RTF.
- **fp16 autocast is neither faster nor as accurate**: WER 5.76% → 8.80%, deletions 21 → 78, and a wider p95 (0.219 vs 0.158 s). Recommendation: do not use fp16 autocast for Parakeet.
- **Process CPU stays at ~7.6 cores in GPU mode.** The report does not analyse why; do not infer that the GPU was "idle". This shows why resources must be measured rather than assumed.
- P95 is reported because 150 samples ≥ 20.

::: project B5 — Chunking strategy (VIVOS-long 30 min, GPU, run `833a2770`)
| Chunking | WER | S / D / I | RTF |
|---|---|---|---|
| Fixed 10 s (Trí Đức Phase-1 style) | 11.58% | 307 / 188 / 56 | 0.013 |
| Overlap 10 s / 2 s | 9.96% | 282 / 146 / 46 | 0.017 |
| VAD 10 s (cut at silence) | 7.84% | 249 / 80 / 44 | 0.016 |
| Full file (provider splits ~30 s at silences) | 9.18% | 292 / 85 / 60 | 0.008 |
:::

This is the most important finding for Trí Đức: **same model, only the cutting changed**, and WER fell from 11.58% to 7.84% (fixed cuts are ~48% worse in relative terms). The S/D/I breakdown shows the cause: deletions fell from 188 to 80 — fixed cuts lose words at chunk boundaries. Caveat: VIVOS-long has artificial 0.4 s silences between sentences, which favours VAD; natural conversation has fewer clear pauses. Also, VIVOS-long WER (9.18% full file) is higher than VIVOS-50 (5.76%) because it is a different set of sentences concatenated into long audio — do not compare those two numbers directly.

::: project B8 — Concurrency (VIVOS-20, CPU, 4 simultaneous requests, runs `b5605240`, `92b1074b`)
Throughput 8.30 and 7.59 audio seconds per second; per-request latency mean 1.84 / 2.02 s, p95 2.31 / 2.50 s; 80/80 outputs identical to sequential runs (WER 10.61% on the first 20 utterances — a different set from VIVOS-50). The report compares this with a sequential throughput of ≈ 6.6 audio seconds per second (from B1's RTF of 0.151).
:::

A careful reading: concurrent throughput (7.6–8.3) is only slightly above the ~6.6 sequential figure, while per-request latency rises to ~1.8–2.0 s against B1's 0.644 s mean. The sequential and concurrent numbers come from **different utterance sets** (VIVOS-50 vs VIVOS-20), so the small throughput difference is not enough to claim a real speed-up. The report's conclusion stands: one model instance mostly queues requests; higher throughput needs batching or more instances.

::: warning What has not been measured
Gemini and Amazon Transcribe have **not been benchmarked** (no credentials) — no quality comparison with them exists. PhoWhisper's 0.64% is suspected contamination and is not used for ranking. VIVOS is clean read speech by a single speaker — results are optimistic compared with a real classroom. Strict WER (~22–27%) is high mainly because VIVOS references have no case or punctuation; use normalized WER for comparison. 60-minute audio, several parallel live sessions, Docker and WSL2 are not verified [ref:project-report].
:::

## Advantages {#advantages}

- **Objective and comparable**: same audio, same reference, same scoring — numbers mean something side by side.
- **Diagnostic**: S/D/I, percentiles and resources show *why* a configuration is worse (for example, deletions at chunk boundaries).
- **Links quality with cost**: measured RTF → server capacity → cost per audio hour → comparison with cloud.
- **Reproducible and auditable**: configuration, versions and raw data are stored per run ID.

## Limitations {#limitations}

- **WER treats every error equally**: "không" (no) misheard as "có" (yes) — a reversal of meaning — counts the same as "ạ" misheard as "à". WER does not measure semantic impact.
- **Depends on reference quality**: a wrong or inconsistent reference ("12" vs "mười hai") distorts WER.
- **Unrepresentative datasets**: clean read speech is optimistic; you need real classroom audio (several speakers, noise, English terms) recorded with the speakers' consent.
- **Speed depends on the machine**: RTF on a laptop RTX 3050 Ti does not transfer directly to a server GPU.
- **DER depends on the collar and the RTTM**: without a human-annotated RTTM, DER is only approximate.
- **Cloud results vary**: non-deterministic LLMs, rate limits and the network make every run different.

## Common misconceptions {#misconceptions}

| Misconception | Reality |
|---|---|
| "10% WER means 90% accurate" | WER includes insertions; $1 - \text{WER}$ is not accuracy and can be negative |
| "WER cannot exceed 100%" | Insertions are unbounded; 400% WER is possible |
| "Low RTF means low live latency" | Chunked live mode must wait for the chunk to end; latency ≈ chunk length + processing time |
| "Self-hosting is free" | No API fee, but servers, power and operations cost money |
| "A model beating its published WER is a great model" | It may be data contamination |
| "Run models in parallel to benchmark faster" | Parallel mode measures contention; its speed numbers are not comparable |
| "Average latency is enough" | Users feel the slow tail; you need P95/P99 with enough samples |
| "Cloud only uses 2% CPU" | That is the local client's CPU, not the provider's |

### Common benchmark mistakes {#common-mistakes}

1. Comparing one model's strict WER with another model's normalized WER.
2. Using one model's output as the reference.
3. Including cold start in RTF, or skipping warm-up.
4. Reporting P95 from 5 samples.
5. Aggregating WER as a per-utterance average instead of corpus level without saying so.
6. Benchmarking while a browser, IDE or another model occupies the GPU.
7. Not recording library, driver and checkpoint versions.
8. Changing several variables at once (model *and* chunking) and attributing the result to one.
9. Ignoring failed requests when judging cloud service quality.
10. Sending students' audio to the cloud for a benchmark without consent.

## In the Speech AI Benchmark Lab {#in-this-lab}

- **[Benchmark](/benchmark)**: four steps Input data → Reference transcript → Technologies to compare → Advanced settings (repeats, warm-up runs, sequential/parallel/concurrency mode, measure cold start). The button "+ Trí Đức Phase-1 style (Gemini, 10 s chunks)" adds a Gemini target with fixed 10 s chunks as an approximate reconstruction of the phase-1 baseline. Cloud targets always ask for cost confirmation before running.
- **Technical details** on the results: strict and normalized WER/CER, S/D/I, RTF, latency with sample counts, CPU/RAM/GPU/VRAM, cold start.
- **"Cost estimate" tab**: monthly cost of cloud versus self-hosting based on measured RTF.
- **[Benchmark History](/history)**: select two or more runs to compare; export JSON/CSV/MD/TXT.
- **[File Transcription](/file)**: paste an optional reference transcript to get WER/CER for one file.
- **[Speaker Diarization](/diarization)**: DER when a reference RTTM is available.
- **[Calculators](/knowledge/tools)**: `wer-cer`, `rtf`, `cost`, `concurrency`.

Read next: [Applied AI System Design](/knowledge/system-design) uses this chapter's measurements to analyse architecture options for Trí Đức; [Real-time speech](/knowledge/realtime-speech) explains chunks, VAD and live latency; step-by-step instructions are in the [User Guide — Benchmark](/guide/benchmark).
