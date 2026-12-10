---
title: Test datasets and reference transcripts
description: Create datasets, add audio, enter and verify versioned reference transcripts, use them in benchmarks.
---

## What are test datasets for? {#overview}

To know whether a processing method is really better, it must run **several times on the same audio** and be compared with a **reference transcript** checked by a person. The [Test Datasets](/datasets) screen stores those audio samples with their description so every later benchmark reuses exactly the same data.

The lab ships VIVOS-50 (50 read sentences), VIVOS-long (30 min concatenated), VIVOS-50 joined (4 min with punctuation) and a two-person phone call without a reference. These are read speech in a quiet room — not yet representative of a real classroom.

## Create a dataset {#create}

1. Click **Create dataset**.
2. Enter a folder name (lower-case letters, digits, dashes), a display name and a category (e.g. “Discussion”, “Southern accent”).
3. Record the **source** and the speakers' **consent**. Do not collect student data without permission.

## Add audio samples {#add-items}

Select a dataset, click **Add audio sample** and choose an uploaded file or a recording. The audio is **copied** into the dataset; the original is unchanged. The lab measures duration, format, sample rate, channels and the SHA-256 hash (to be sure two benchmarks used the same file). Accent, number of speakers and recording conditions are entered by you — the lab does not guess them.

You can also save directly from [Live Transcription](/live) or after stopping a live benchmark with **Save recording to a dataset**.

## Reference transcripts and versions {#reference-versions}

- Every edit of a reference creates **a new version**; older versions are never overwritten.
- Status: **Verified** (a person listened and checked it), **Unverified** (just typed), **AI draft** (machine generated).
- AI drafts are **never** used to compute WER. To use one, correct it and save it as a human version, then mark it verified.
- Benchmarks record which reference version and status they used, so old results stay explainable when the reference changes.

## Writing a good reference {#good-reference}

Listen sentence by sentence and type **exactly what was said** (including English words, repetitions and fillers if you evaluate verbatim transcripts). Add punctuation if you want to measure punctuation and sentence boundaries. Do not copy an AI result and skim it — the AI's mistakes would become the “answer key”.

## Use in a benchmark {#use-in-benchmark}

Click **Benchmark this dataset**, or choose the *Dataset* tab in step 1 of [Quality Benchmark](/benchmark). Every configuration runs on all samples; WER is aggregated (total errors / total reference words).

## Delete a sample {#delete}

Deleting a sample requires confirmation; its audio and reference versions are removed. Existing benchmark results keep their transcripts and the audio hash. Built-in datasets are read-only.
