---
title: Benchmark history
description: Find, open, re-run, compare, export and delete saved benchmark runs.
---

## What is this screen for? {#overview}

Each time you click "Run benchmark" on the [Benchmark](/benchmark) screen, the app creates a **run** and stores its full configuration, machine information, measurements, transcripts and reports in the `data/benchmarks/` folder on the backend machine. [Benchmark History](/history) is where you look at all those runs again.

Runs are kept **until you delete them**. The app never deletes a run on its own, except when you deliberately use the storage cleanup in Settings (see [Deleting a run](#delete)).

## Finding an older run {#find}

The list shows the runs with these columns:

| Column | Meaning |
|---|---|
| File | Audio name, dataset name, or the name you gave the run |
| Time | Date and time the run started |
| Audio length | Total duration of the audio used |
| Technologies | The technologies compared, with their device (for example Parakeet on CPU and GPU) |
| Status | See the table below |

What the statuses mean:

| Status | Meaning |
|---|---|
| Queued / Running | The run has not finished; open it to see progress |
| Completed | Full results and reports are available |
| Cancelled | You clicked Cancel; results obtained before cancelling are still saved |
| Failed | An error stopped the run; open it to read the error message |
| Interrupted | The backend was stopped or restarted while the run was in progress |

Tip: give the run a **name** in the advanced settings before running it (for example "Weekly meeting 12 — CPU vs GPU") so it is easy to find later.

## Opening a run {#open}

1. Open [Benchmark History](/history).
2. On the row you want, click **"View results"**.
3. The results page appears exactly as right after the run: overview table, observations, transcript comparison, technical details and export buttons. How to read each part: [Reading the results](/guide/benchmark#reading-results).

If the run is still in progress, the page shows the progress and refreshes itself until it is done.

## Re-running a run {#rerun}

"Re-run" creates **a new run** with **exactly the old configuration**: the same audio, the same reference transcript, the same list of technologies, repeats and mode. The old run is kept so you can compare.

1. Open [Benchmark History](/history).
2. On the row you want to repeat, click **"Re-run"**.
3. The app switches to the new run's page and shows its progress.

Re-run when you:

- Want to check whether the results are stable (speed usually varies between runs).
- Have changed hardware, drivers or machine settings and want to measure again.
- Want to retry after a failure whose cause has been fixed.

::: warning Before re-running
- The original audio must **still exist**. If the upload or recording has been deleted (for example by a storage cleanup), the re-run will fail.
- If the run includes a **cloud technology**, re-running sends the audio outside again and **incurs real fees**.
- To change the configuration (add a technology, change repeats), create a new run in [Benchmark](/benchmark) instead.
:::

## Comparing several runs {#compare}

1. Open [Benchmark History](/history).
2. Tick the checkbox at the start of **at least two** rows.
3. Click **"Compare"**.
4. The results page opens with all technologies from the selected runs in one table and the same charts. Each row shows which run it belongs to (the first 8 characters of its id).

Ideas:

- Compare an original run and its re-run to see how stable the speed is.
- Compare the same configuration on two different audio sets (for example clean read speech and a real conversation) to see how much quality depends on the data.

::: note Fair comparisons
Only put numbers side by side when the runs used **the same audio and the same reference**, or when you deliberately want to see the effect of the data. Speeds from runs on two different machines are not directly comparable; check the machine information in Technical details.
:::

## Exporting reports {#export}

You can export in two places:

- **In the list**: use the **"Export"** action on a row.
- **On the results page**: the four buttons **JSON, CSV, MD, TXT** at the top.

What each format contains: [Exporting reports](/guide/benchmark#export). Reports only exist once a run has ended; if you export while it is still running, the app says the report is not ready (see [Report not ready](/guide/troubleshooting#report-not-ready)).

## Deleting a run {#delete}

1. Open [Benchmark History](/history).
2. On the row you want to remove, click **"Delete"**.
3. The app asks for confirmation. Confirm to delete, or cancel to keep it.

Deleting removes the run's whole folder in `data/benchmarks/` and **cannot be undone**. Export a report first if you need to keep the numbers. A running run cannot be deleted; cancel it first.

Deleting a run does **not** delete the audio files, recordings or transcripts it used.

### Is anything deleted automatically? {#automatic-cleanup}

**No.** The app does not delete data over time on its own. The only bulk deletion is the storage cleanup in [Settings](/settings): you choose a number of days, and after you confirm, the app deletes recordings, uploads, transcriptions, benchmark runs, summaries, diarization results and text-to-speech audio **older than that many days**. See [Storage and cleanup](/guide/models-settings#storage-cleanup).

When total storage reaches the limit (20 GB by default), the app refuses new uploads or recordings until you delete some data; it does not delete old runs to make room.
