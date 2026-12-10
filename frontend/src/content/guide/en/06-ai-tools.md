---
title: AI tools — speaker diarization, summarization, text to speech
description: How to use the three supporting AI tools and what to know about reliability, data sent to the cloud and cost.
---

## Hidden in V3 {#deferred-v3}

In the V3 scope the app focuses only on speech-to-text quality. Summarization, speaker diarization and text to speech **are hidden** from the navigation; their code is kept and only re-enabled with `ENABLE_DEFERRED_FEATURES=true` (backend) and `VITE_ENABLE_DEFERRED=1` (frontend). The content below describes those features for reference.

## Overview {#overview}

The **AI TOOLS** group in the sidebar has three screens that complement speech recognition:

| Tool | Answers the question | Runs where |
|---|---|---|
| [Speaker Diarization](/diarization) | Who spoke when? | Local (Sortformer, pyannote) or cloud (Amazon Transcribe) |
| [Summarization](/summary) | What are the main points of the conversation? | Cloud only (Gemini or Amazon Bedrock) |
| [Text to Speech](/tts) | What does this text sound like when read aloud? | Cloud only (Amazon Polly) |

Every cloud action asks for confirmation before sending data and may cost money. Cloud services must be configured first: [Gemini](/guide/setup-gemini), [AWS](/guide/setup-aws).

## Speaker diarization {#diarization}

### What does it do? {#diarization-what}

Speaker diarization splits audio into **speaker turns** and assigns each turn to a speaker. Combined with the transcript, you can read it as a dialogue: "SPEAKER_1: … / SPEAKER_2: …".

Important things to understand:

- **Labels are anonymous.** The app only knows "the first voice", "the second voice"…, labelled SPEAKER_1, SPEAKER_2. It **does not identify people** and does not know who is the teacher or who is a student.
- **The number of speakers is an estimate and can be wrong.** The model guesses how many voices there are. In the project's test on a 5-minute call between 2 people, Sortformer detected 4 speakers, the 2 extra labels covering very little time [ref:bench-report].
- **Turns come from an acoustic model**, not from an AI guessing from the text.

### Available engines {#diarization-engines}

| Engine | Type | Notes |
|---|---|---|
| NVIDIA Streaming Sortformer | Local | Default. Supports **up to 4 speakers**. Tested in this project |
| pyannote | Local, optional | Needs extra installation and model access approval; **not verified** in this project |
| Amazon Transcribe (speaker labels) | Cloud | Needs AWS configuration; asks for confirmation; fees apply; not tested for real |

### Step by step {#diarization-steps}

1. Open [Speaker Diarization](/diarization). If you came from a "Speaker diarization" button on a transcription screen, the audio and transcript are already selected.
2. Choose the **audio**: upload, a previous upload, a recording, or a dataset.
3. Choose the **engine**. For Sortformer or pyannote, also choose the **Inference device** (CPU or GPU).
4. Choose the **recognition technology used to attach text** (for example Parakeet). This produces a timestamped transcript that is matched to the turns. If a transcript already exists from File Transcription, the app reuses it and skips recognition.
5. (Optional) Enter the **maximum number of speakers** if you know it. Not every engine uses this value.
6. Run it. If you chose Amazon Transcribe or a cloud recognition technology, confirm sending the audio outside.
7. Watch the progress: the app transcribes (if needed), then diarizes.

### Reading the results {#diarization-results}

- **Timeline**: one row per speaker, coloured blocks show when they spoke. Use it to see at a glance who spoke most, who spoke little, and whether an "extra" label appears for only a few seconds.
- **Transcript by speaker turn**: each turn has a timestamp, speaker label and text. Click a turn to replay it.
- **Show/hide speaker labels**: hide labels if you only need continuous text.
- **Export TXT**: download the transcript by turn (with or without labels, following the current setting).
- **Summarize**: sends the labelled transcript to [Summarization](#summarization), which helps the summary tell different opinions apart.
- **Previous results**: a list of earlier diarization runs; click one to reopen it.

::: tip When the result looks wrong
- A label that appears for only a few seconds is most likely an extra label (noise, laughter, a speaker changing their voice).
- Two people with similar voices can be merged into one.
- Overlapping speech, loud noise and telephone audio make results worse.
- Sortformer distinguishes at most 4 people; larger meetings will have merged labels.
:::

Results are stored in `data/diarizations/`.

## Summarization {#summarization}

### What does it do? {#summarization-what}

Summarization sends a transcript to a large language model in the cloud (**Gemini** or **Amazon Bedrock**) and receives a structured summary. There is no local summarization option in the app.

Important things to know:

- **Always cloud, always confirmed.** A dialog reminds you that the transcript will be sent to a cloud service, may cost money, and that student or internal data should not be sent without permission.
- **The original transcript is never modified.** The summary is stored separately; the transcript stays visible word for word next to it so you can check.
- The model is instructed to **use only information found in the transcript** and not to guess; sections not covered by the transcript are left empty [ref:summarizers]. Even so, AI can misunderstand, especially when the transcript contains recognition errors. Always read it before using it.

### Step by step {#summarization-steps}

1. Open [Summarization](/summary).
2. Choose the **input**:
   - A **transcription** from File Transcription.
   - A **recording** from Live Transcription (its transcript is used).
   - A **diarization result** (a transcript with speaker labels).
   - **Pasted text**.
3. Check that the original transcript shown is the content you want to summarize.
4. Choose the **provider**: Gemini or Amazon Bedrock. If the provider is not configured, the app shows why.
5. (Optional) Leave the model field empty to use the backend's default model, or add **extra instructions** (for example "focus on decisions about the class schedule").
6. Click to generate the summary and **confirm** sending the text to the cloud.
7. When it is done, read the summary and use **Copy** or **Export Markdown** to keep it.

### What each section means {#summary-sections}

| Section | Content |
|---|---|
| **Topic** | What the conversation is about |
| **Overview** | A few sentences summarizing the whole content |
| **Key points** | The important points that were discussed |
| **Differing opinions** | Points where participants disagreed |
| **Agreements** | Points everyone agreed on |
| **Next actions** | Things to do after the conversation, if mentioned |
| **Open issues** | Questions or problems left unresolved |
| **Conclusion** | The conclusion that was stated; empty if the conversation reached none |

An empty section means the model found no such information in the transcript; it is not an error.

Each summary also records the model used, processing time, tokens and an **estimated cost**. Earlier summaries are listed in the history on the same screen and stored in `data/summaries/`.

## Text to speech {#text-to-speech}

### What does it do? {#tts-what}

[Text to Speech](/tts) (TTS) uses **Amazon Polly** to read a piece of text aloud into an audio file. It is a separate experimental module and is **not** part of the speech recognition benchmark.

::: warning No Vietnamese voice
Amazon Polly **does not support Vietnamese**: Polly's official language list does not include vi-VN (checked on 2026-12-09) [ref:polly-langs]. You can only use other languages, such as English. The app clearly shows whether Vietnamese voices exist in the region, based on the voice list fetched live from AWS.
:::

### Step by step {#tts-steps}

1. Configure AWS first (see [Set up AWS](/guide/setup-aws)). Without configuration the screen shows an error and no voices are available.
2. Open [Text to Speech](/tts).
3. Choose a **language**, then a **voice**. The voice list is fetched live from AWS, so it always reflects the voices currently available.
4. Choose a voice **engine** supported by that voice.
5. Enter the text, up to **3,000 characters** [ref:polly-code].
6. Click to generate the audio and **confirm**: Polly charges per character.
7. Listen in the player and download the audio file if needed. Files are stored in `data/tts/`.

## Read more {#read-more}

- [AWS for speech and GenAI](/knowledge/aws-speech-genai): how Transcribe, Bedrock and Polly work.
- [Gemini multimodal](/knowledge/gemini-multimodal): how Gemini models handle audio and text.
