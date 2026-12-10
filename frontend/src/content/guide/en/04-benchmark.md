---
title: Benchmark
description: Run several technologies on the same audio, read the results table, weigh quality against speed, export reports and understand the limits of the results.
---

## What is a benchmark? {#what-is-benchmark}

A **benchmark** is a controlled test: several technologies process **the same audio**, the results are measured **the same way**, and then they are placed side by side. The [Benchmark](/benchmark) screen does this automatically and stores every run in [Benchmark History](/history).

A benchmark answers questions such as:

- How much faster is Parakeet on a GPU than on a CPU? Is the accuracy different?
- Parakeet or PhoWhisper: which one makes fewer mistakes on our audio?
- How does the way audio is split into chunks affect the error rate?

## Three benchmark modes {#three-modes}

| Mode | Where the audio comes from | Use it to |
|---|---|---|
| **Live microphone** | You speak on the Benchmark screen; one microphone is opened and every configuration gets the same stream | Compare visually while speaking; results appear side by side |
| **Audio file** | A file, recording or dataset, processed as fast as possible | Controlled quality comparison, repeated runs |
| **Real-time replay** | Existing audio is fed into the live pipeline at its original pace, one configuration at a time | Measure latency and interim-result stability; reproduce the same situation |

File Benchmark is **not** Replay: File may run faster than real time and uses file segmentation; Replay uses exactly the live pipeline. After a live benchmark, listen again, type the reference and click **Save as benchmark result**; re-running a live benchmark replays the recorded audio.

Each configuration is a **pipeline**: engine, device, preprocessing, audio segmentation, merging and text processing. Use **Experiment presets** for configurations that differ in one factor only. Background: [Audio segmentation and transcript quality](/knowledge/segmentation-quality).

## Why use the same audio? {#same-audio}

Recognition results depend heavily on the audio: clean read speech in a quiet room gives a far lower error rate than a noisy phone call. If each technology is tested on different audio, you cannot tell whether a difference comes from the technology or from the audio.

Using the same audio and the same reference transcript removes that factor. For a similar reason the app runs technologies **sequentially** by default, so they do not compete for the CPU/GPU and distort the speed measurements.

## What is a reference transcript? {#reference-transcript}

A **reference transcript** is an **exact** written record of what is said in the audio, written or checked by a **person**. It is the "answer key" used to score each technology.

- **With a reference** → the app computes the WER and CER error rates for each technology.
- **Without a reference** → you can still compare speed, resources and cost, but the accuracy columns show N/A.

::: warning Do not use AI output as the reference
The app never uses a model's output as the answer key. If you do that yourself, you only measure how similar two models are, not which one is right.
:::

How to write a good reference:

1. Listen to the audio and type exactly what is said, including repeated words or fillers if they were really spoken.
2. Do not polish the sentences and do not summarize.
3. Double-check Vietnamese tone marks: a missing or wrong tone mark counts as an error.

## Running a benchmark {#how-to-run}

1. Open [Benchmark](/benchmark).
2. **Step 1 — Input data.** Choose one of three sources:
   - **Upload** a new file or pick a previous upload.
   - A **recording** from [Live Transcription](/live) (the "Compare with another technology" button after a recording preselects it).
   - A **dataset**: public datasets that already include reference transcripts, such as VIVOS. Datasets must be prepared beforehand by whoever installed the app, with the `prepare_datasets.py` script [ref:readme]; if the list is empty, ask the administrator to run it.
3. **Step 2 — Reference transcript.** Paste the reference transcript of the audio. Skip this when you chose a dataset (datasets already contain references).
4. **Step 3 — Technologies to compare.** Click **"Add technology"** for each configuration you want to test, then choose the technology, device (CPU/GPU) and chunking for each row. See [Choosing technologies](#choosing-technologies).
5. **Step 4 — Advanced settings** (optional):
   - **Repeats**: run each technology several times so speed figures are more stable.
   - **Warm-up runs**: the first runs are not counted, removing the slowness of a first run.
   - **Mode**: **sequential** (recommended, clean measurements), **parallel** (all technologies at once; speed figures are not comparable with each other) or **concurrency** (several simultaneous requests to one technology, to measure how it copes with load).
   - **Measure cold start**: unload the models before running so that model loading time is measured too.
6. Click **"Run benchmark"**.
7. If a cloud technology is included, the app tells you how many times the audio will be sent (repeats + warm-up runs, multiplied by the number of concurrent requests if any) and asks for confirmation because real fees apply.
8. Follow the progress: the percentage bar and the status of each technology. Click **Cancel** to stop; results obtained so far are still saved.
9. When it completes, the results page opens automatically.

## Choosing technologies {#choosing-technologies}

A "technology" in a benchmark is a combination: **model × device × precision × chunking**. Some useful combinations:

| Question you want answered | Add these rows |
|---|---|
| How much faster is the GPU than the CPU? | Parakeet / CPU and Parakeet / GPU, same chunking |
| Which model is more accurate? | Parakeet / GPU and PhoWhisper / GPU, same chunking |
| How does chunking matter? | Parakeet / GPU with "full file", "fixed 10 s" and "silence-aligned 10 s" |
| Local or cloud? | Parakeet / GPU and Gemini or Amazon Transcribe (configuration required, fees apply) |

Notes:

- Technologies that are not configured cannot be selected. The GPU device is only available when the machine and the model support it.
- Only one local model sits on the GPU at a time; when switching to another model the app unloads the previous one first. Sequential mode is therefore the safe choice.
- Amazon Polly is a text-to-speech technology and is **not** part of the recognition benchmark.

## Reading the results {#reading-results}

The results page has the following parts.

### Overview table {#overview-table}

Each row is one technology. The main columns:

| Column | Meaning | Better when |
|---|---|---|
| Technology | Model, device, chunking; plus the number of successful runs | — |
| WER (normalized) | Share of wrong/missing/extra words compared with the reference, ignoring capitals and punctuation | Lower |
| CER (normalized) | Like WER, but counted per character | Lower |
| WER (strict) | Counts capitals and punctuation too | Lower |
| S / D / I | Number of substituted (wrong) / deleted (missing) / inserted (extra) words | Lower |
| RTF | Processing time ÷ audio length. Below 1 is faster than real time | Lower |
| Latency (mean / p50 / p95) | Waiting time per request; p95 is only shown with 20 or more samples | Lower |
| Model load | Cold load time, or "warm" if the model was already in memory | Lower |
| CPU / RAM / GPU / VRAM | Machine resources used | Lower |
| Cost / audio hour | Estimated API fee for one hour of audio; local has no API fee | Lower |

For cloud technologies, CPU/RAM refer only to your machine (sending and receiving data), not to the provider's resources.

### Data-based observations {#observations}

The observations summarize in words what stands out in the measurements themselves (which technology made the fewest errors, which was fastest…). They only reflect this run; read them together with the [limits of the results](#limitations).

### Transcript comparison {#transcript-comparison}

Each technology's text is placed next to the reference, and the differences are highlighted: wrong words, missing words, extra words. For a dataset with many sentences, pick each item from the list. This is the fastest way to understand the **type of errors**: tone marks, proper names, or whole phrases lost where chunks were cut.

### Technical details {#technical-details}

Charts for WER/CER, RTF, latency and CPU; the machine at run time (CPU, RAM, GPU, library versions) and the full configuration of the run. The machine information matters when you compare with results from another computer.

## Comparing quality and speed {#quality-vs-speed}

A single technology rarely wins every column. A suggested way to weigh them:

1. **Filter on quality first.** Drop technologies whose WER is too high for your need (subtitles need fewer errors than internal notes, for example).
2. **Then look at speed.** For live transcription, RTF must be clearly below 1 so the machine keeps up with the speaker. For overnight file processing, speed matters less.
3. **Finally consider cost and data.** Cloud technologies charge per audio hour and send audio outside; local technologies need hardware and operations.

::: project Example measured in this project
Run `984090bf` (VIVOS-50, 3 repeats + 1 warm-up): Parakeet on CPU and GPU had the **same** WER of 5.76%, but the GPU had an RTF of 0.034 against 0.151 on CPU, about 4.4 times faster. GPU fp16 was not faster and its WER rose to 8.80% [ref:bench-report].
:::

The **Cost estimate** tab on the Benchmark screen converts this into a monthly cost for your number of audio hours and can use the measured Parakeet RTF. Detailed formulas: [Benchmark evaluation](/knowledge/benchmark-evaluation) and the cost calculator in [Calculators](/knowledge/tools).

## Exporting reports {#export}

The top of the results page has four export buttons:

| Format | Content | Use it when |
|---|---|---|
| **JSON** | All detailed results | Archiving, processing with other tools |
| **CSV** | A table of figures per technology | Opening in Excel/Google Sheets to make charts |
| **MD** | A readable Markdown report | Pasting into a wiki or project document |
| **TXT** | The same report as plain text | Sending by email or chat |

The export buttons only work once the run has finished. You can also export from [Benchmark history](/guide/benchmark-history#export).

## Limits of benchmark results {#limitations}

Read every number with these caveats in mind:

- **One run is one sample.** Speed varies with the state of the machine (other tasks, temperature, power saving). Use several repeats and compare several runs in [Benchmark History](/history) before concluding.
- **Results depend on the data.** VIVOS is clean read speech by one speaker; results on it are much **more optimistic** than on a real classroom or meeting with several people, noise and English words mixed in [ref:bench-report].
- **A model may have "seen" the test data.** In this project PhoWhisper reached 0.64% WER on VIVOS — abnormally low compared with its published figure — most likely because the test sentences were in its training data. **Do not use that number for ranking** [ref:bench-report].
- **Cloud technologies are untested.** Gemini and AWS have not been run for real in this project because no credentials were available, so there are no measurements for them yet [ref:bench-report].
- **Speed depends on hardware.** An RTF measured on an RTX 3050 Ti 4 GB laptop does not transfer as-is to another server.
- **RTF is not live latency.** A low RTF does not mean text appears the moment you speak; live transcription also waits for a full chunk.

The most trustworthy measure for a real decision is your own real audio, with a reference transcript checked by a person (and with the consent of the people recorded).

::: tip Read more
How WER, CER, RTF and latency percentiles are computed, and how to design a fair benchmark: [Benchmark evaluation](/knowledge/benchmark-evaluation).
:::
