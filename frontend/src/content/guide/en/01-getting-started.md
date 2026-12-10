---
title: Getting started
description: What the app does, which technologies work right away, when audio leaves your computer, and a 5-minute first tour.
---

## What is this app? {#what-is-it}

**Speech AI Benchmark Lab** is a "lab" that runs on your computer so you can try, measure and compare **Vietnamese speech recognition** technologies (Speech-to-Text, STT for short: turning spoken words into text).

You do not need to code or have a deep AI background. The app is a web interface you open in a browser, and every action has a clear button. This guide explains each step in plain language; when you want to understand the "why", links take you to the [AI Knowledge Center](/knowledge).

## What problem does it solve? {#problem}

When a project team has to choose a speech recognition technology, the usual questions are:

- Which technology recognizes Vietnamese **more accurately** on our kind of audio?
- Which one is **faster**, and how powerful does the computer need to be?
- How **much does a cloud service cost**, and what about running a model ourselves?
- Does the audio have to **leave our machine**?

Instead of trusting marketing pages or someone else's numbers, the app lets you run the technologies on **your own audio**, measure the results the same way and keep them for comparison. The numbers measured on the project's development machine are collected in `docs/BENCHMARK_REPORT.md` [ref:bench-report].

## What can you do? {#what-you-can-do}

The features are grouped by purpose:

| Purpose | Screen | What you can do |
|---|---|---|
| **Experience** | [Live Transcription](/live), [File Transcription](/file) | Speak into the microphone and watch text appear; upload a recording and get a transcript (the written text) with timestamps |
| **Evaluate** | [Benchmark](/benchmark), [Benchmark History](/history) | Run several technologies on the same audio, compare accuracy, speed, resources and cost in one table; export reports |
| **Learn** | [AI Knowledge Center](/knowledge), [User Guide](/guide) | Learn how the models work, what each figure means and how to use the app |

There is also an **AI Tools** group: [Speaker Diarization](/diarization) (who spoke when), [Summarization](/summary) and [Text to Speech](/tts). See [AI tools](/guide/ai-tools).

## Which technologies work right away? {#ready-technologies}

The app distinguishes **AI that runs on your machine (local)** from **cloud AI services**. The table shows the situation on the project's development machine as of 2026-12-09:

| Technology | Type | Works right away? | Notes |
|---|---|---|---|
| NVIDIA Parakeet CTC 0.6B Vietnamese | Local | **Yes** | The main recognition model. Runs on CPU or GPU; loaded into memory automatically the first time you use it |
| VinAI PhoWhisper-small | Local | Yes, **if the model has been downloaded** | Check in [Model Management](/models) |
| NVIDIA Sortformer (speaker diarization) | Local | **Yes** | Up to 4 speakers |
| Google Gemini | Cloud | **Needs configuration** (API key) | See [Set up Gemini](/guide/setup-gemini) |
| Amazon Transcribe, Amazon Bedrock, Amazon Polly | Cloud | **Needs configuration** (AWS account) | See [Set up AWS](/guide/setup-aws) |

::: note Testing status
The Gemini and AWS integrations are implemented in the app but have **not been tested for real** in this project because no credentials were available [ref:bench-report]. Without configuration the app still works normally; these technologies simply show "Not configured" and cannot be selected.
:::

The quickest way to see what is ready on your machine is to open [Model Management](/models) and look at the status column. Each status is explained in [Model management and settings](/guide/models-settings#model-statuses).

## Local AI vs cloud AI from a user's point of view {#local-vs-cloud}

For a user, the difference comes down to four points:

| | AI on your machine (local) | Cloud AI service |
|---|---|---|
| **Where the audio goes** | Stays on the computer running the app | Sent over the Internet to the provider (Google, Amazon) |
| **What you need** | The model downloaded and enough RAM; a GPU is optional | An API key or AWS account, and an Internet connection |
| **Cost** | No API fee; still costs electricity, hardware and operations effort | Pay per amount of audio or text processed |
| **First run** | Slower, because the model must be loaded into memory | No model to load on your machine |

When you pick a local technology you also see an **Inference device** choice (CPU or GPU). For cloud technologies this choice is hidden because the processing happens on the provider's servers.

## Is my audio sent outside? {#is-audio-sent-outside}

**Only when you deliberately choose a cloud technology and confirm.**

- With Parakeet, PhoWhisper or Sortformer, audio and results stay on the machine running the app, in the `data/` folder.
- When you choose Gemini or an AWS service, the app always shows a warning dialog saying the data will be sent to a cloud service and may cost money. If you cancel, nothing is sent.
- The app's server also rejects any cloud request that does not carry that confirmation, so you cannot send audio out "by accident" [ref:readme].

::: warning Sensitive data
Do not send recordings of students, customers or internal data to the cloud without proper permission. When in doubt, use a local technology.
:::

## What costs can there be? {#costs}

| Cost | When it applies |
|---|---|
| Cloud provider API fees | Each time you confirm sending audio or text to Gemini, Amazon Transcribe, Bedrock or Polly. A benchmark with several repeats sends the same audio several times |
| Electricity and hardware wear | When running local models, especially on a GPU or with long audio |
| Servers and operations | If a local model is later deployed for many users |

"No API fee" **does not mean free**: running locally still needs a machine, power and someone to operate it. The **Cost estimate** tab in [Benchmark](/benchmark) helps you compare both approaches for a given number of audio hours per month. Reference prices verified on 2026-12-09 are in the benchmark report [ref:bench-report].

## A 5-minute first tour {#first-tour}

Before you start, whoever installed the app needs to start the backend and the frontend (commands in [Troubleshooting](/guide/troubleshooting#start-commands)). Then open `http://localhost:5173` in your browser.

1. **Check the connection.** Look at the header: the backend status should say it is running. If it shows disconnected, see [Backend offline](/guide/troubleshooting#backend-offline).
2. **See what is ready.** Open [Model Management](/models). Parakeet should be "Ready" or "Loaded".
3. **Try speaking.** Open [Live Transcription](/live), click "Check microphone permission", allow the browser to use the microphone, then click "Start recording". Speak a few Vietnamese sentences for about 20–30 seconds. The first time, you may have to wait while the model loads.
4. **Stop and listen.** Click "Stop". Play the audio back, read the transcript and try downloading it.
5. **Try a file.** Open [File Transcription](/file), upload a short MP3 or WAV file, keep Parakeet as the technology, click "Start transcription" and read the result summary.
6. **Switch the interface language.** Click VI / EN in the header. This only changes the display language, not the recognition language.

Once you are comfortable, read [Benchmark](/guide/benchmark) to evaluate the technologies on your own audio.

## Where to go next {#next-steps}

- [Live transcription](/guide/live-transcription) and [File transcription](/guide/file-transcription) for everyday use.
- [Frequently asked questions](/guide/faq) for quick answers.
- [AI fundamentals](/knowledge/ai-fundamentals) if you want to understand what an AI model is.
