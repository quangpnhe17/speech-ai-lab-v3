---
title: AI Fundamentals
description: AI, machine learning, deep learning, generative AI, LLMs, foundation models and the difference between model, engine, framework, runtime, service, managed service and self-hosted — mapped to Parakeet, Gemini, Amazon Transcribe, NeMo and PyTorch.
---

## Overview {#overview}

People use the word "AI" for very different things: a research field, a file of numbers on a disk, a Python library, a cloud API that bills per second, or a product feature. When a team compares "Parakeet vs Gemini vs Amazon Transcribe", it is in fact comparing **things of different kinds**: a downloadable model, a family of multimodal foundation models reached through an API, and a fully managed speech service whose internal models are never shown to the customer.

This chapter gives you a vocabulary that keeps those layers apart. It covers two groups of concepts:

1. **What kind of intelligence** — Artificial Intelligence, Machine Learning, Deep Learning, neural networks, Generative AI, Large Language Models, multimodal AI, specialized models and foundation models.
2. **How the intelligence is packaged and delivered** — AI model, AI engine, AI framework, AI runtime, AI service, managed AI service and self-hosted AI.

Every concept is mapped to something concrete in this lab: NVIDIA Parakeet, Google Gemini, Amazon Transcribe, NVIDIA NeMo and PyTorch.

## What problem does it solve? {#problem}

Vague words lead to wrong decisions. A few examples that happen in real projects:

- "Gemini is free because we already have a Google account" — confusing a **model** with a **service** that has its own pricing and quotas.
- "Parakeet costs nothing" — confusing **no API fee** with **no operating cost**. A self-hosted model still needs a server, electricity, storage and someone to operate it.
- "Let's just quantize Transcribe to make it faster" — Amazon Transcribe is a **managed service**; you cannot touch its weights, precision or hardware.
- "NeMo is the model" — NeMo is a **framework/toolkit**; the model is the `.nemo` checkpoint that NeMo loads.
- "An LLM can do speech recognition, so it must be better than a specialized ASR model" — a general model is not automatically better at a narrow task, and it behaves differently (it generates text rather than aligning sound to text).

Clear vocabulary lets a PM ask the right question ("who runs this, and who pays for the GPU?"), a tester know what can be configured, and a developer know which layer to debug.

## Simple explanation {#simple}

::: basic
Think of a **restaurant**.

- **AI** is the whole idea of "cooking" — making a machine do something that looks intelligent.
- **Machine Learning (ML)** is learning to cook from many examples instead of following a hand-written recipe. You show the system thousands of dishes and their ratings, and it figures out the rules.
- **Deep Learning (DL)** is a particular way of learning from examples: a very large stack of simple steps (layers) that together can learn complicated patterns such as speech or images.
- A **neural network** is the "kitchen layout" deep learning uses: many small units connected in layers.
- A **model** is the trained chef's knowledge, written down as a huge table of numbers. For Parakeet, that is one file of about 2.4 GB.
- A **framework** (PyTorch, NeMo) is the kitchen equipment and the cookbook format: the tools used to build and run models.
- A **runtime** is the kitchen actually switched on: the program and drivers that execute the model on a CPU or GPU.
- A **service** is a counter where you place an order and get food back, without seeing the kitchen. Gemini API and Amazon Transcribe are services.
- **Managed** means another company owns and runs the kitchen; you pay per order. **Self-hosted** means you own the kitchen: no per-order fee, but you pay for rent, power and staff.

In this lab, **Parakeet** is a chef you hired and run in your own kitchen (self-hosted, local). **Gemini** and **Amazon Transcribe** are restaurants you order from (cloud, managed).
:::

::: basic
Some other words you will see:

- **Generative AI** creates new content (text, images, audio) instead of only choosing between fixed answers.
- A **Large Language Model (LLM)** is a generative model trained on huge amounts of text that predicts the next piece of text. Chat assistants are built on LLMs.
- **Multimodal AI** can take more than one type of input — for example text plus audio plus images — in the same request. Gemini is multimodal: you can give it an audio file and ask it to transcribe or summarize it.
- A **foundation model** is a large, general model that can be adapted to many tasks. A **specialized model** is trained for one job. Parakeet Vietnamese is a specialized model: it only turns Vietnamese speech into text.
:::

## Architecture {#architecture}

### Concept map: what kind of intelligence {#concept-map}

The first group of concepts nests inside each other, while generative AI, foundation models and specialized models are *ways of using* deep learning rather than new layers of the hierarchy.

```mermaid
flowchart TD
  AI["Artificial Intelligence (field)"] --> ML["Machine Learning (learn from data)"]
  ML --> DL["Deep Learning (many-layer neural networks)"]
  DL --> NN["Neural network (the model family)"]
  DL --> FM["Foundation models (broad data, many tasks)"]
  DL --> SM["Specialized models (one task)"]
  FM --> GEN["Generative AI"]
  GEN --> LLM["Large Language Models"]
  LLM --> MM["Multimodal models (text + audio + image)"]
  MM --> GEM["Gemini"]
  SM --> PAR["Parakeet CTC 0.6B Vietnamese (ASR)"]
  SM --> PHO["PhoWhisper-small (ASR)"]
```

Read it as "is a kind of" from top to bottom. The diagram is a teaching simplification: real systems overlap (for example, a multimodal model is not always built on top of an LLM, and some specialized models are produced by fine-tuning a foundation model).

### Stack: how intelligence is packaged and delivered {#delivery-stack}

The second group of concepts forms a **stack**. Each layer depends on the one below it.

```mermaid
flowchart TD
  APP["Application: Speech AI Benchmark Lab (Vue + FastAPI)"] --> SVC["AI service: an API that accepts audio and returns text"]
  SVC --> ENG["AI engine: pre-processing + model + decoding + chunking"]
  ENG --> MOD["AI model: architecture + trained weights (.nemo file)"]
  MOD --> FW["AI framework: NeMo toolkit on top of PyTorch"]
  FW --> RT["AI runtime: PyTorch execution + CUDA libraries"]
  RT --> HW["Hardware: CPU (Ryzen 7 5800H) or GPU (RTX 3050 Ti 4 GB)"]
```

When you self-host, **you own every layer** from the service down to the hardware. With a managed service, the vendor owns everything below the API; you only see the top.

### Comparison table {#comparison-table}

| Concept | One-line definition | Example in this lab | Who controls it |
|---|---|---|---|
| AI model | Architecture + learned parameters that map input to output | `parakeet-ctc-0.6b-vi.nemo` (2.44 GB) | Whoever has the file |
| AI framework | Library for defining, training and loading models | PyTorch; NVIDIA NeMo | Open-source projects |
| AI runtime | The software that actually executes the computation on hardware | PyTorch eager execution + CUDA on the GPU, CPU kernels on the Ryzen | You (self-hosted) / vendor (managed) |
| AI engine | Everything needed to turn a request into a result: pre-processing, model, decoding, post-processing | Parakeet provider: resample to 16 kHz, silence-aligned chunks, NeMo `transcribe()`, merge words | You (self-hosted) / vendor (managed) |
| AI service | An engine exposed through a network API | The lab's FastAPI backend; Gemini API; Amazon Transcribe API | Service owner |
| Managed AI service | A service whose models, hardware, scaling and updates are operated by a vendor | Amazon Transcribe, Gemini API, Amazon Bedrock | Vendor |
| Self-hosted AI | You run the model on hardware you control | Parakeet and PhoWhisper on the laptop CPU/GPU | You |

## How it works {#how-it-works}

### Artificial Intelligence {#ai}

Artificial Intelligence is the broad field of making computers perform tasks we associate with intelligence: understanding speech, recognizing images, planning, answering questions. It is a **field**, not a product. Older AI systems were often hand-written rules ("if the word contains X, do Y"); modern AI is dominated by systems that learn from data.

### Machine Learning {#ml}

Machine Learning is the part of AI where behaviour is **learned from examples** rather than programmed rule by rule. A model has adjustable numbers — Google's glossary defines parameters as "the weights and biases that a model learns during training" [ref:google-ml-glossary]. Training adjusts these numbers so that the model's outputs match the expected outputs (labels) on a training set. For speech recognition, the examples are pairs of *(audio, transcript)*.

::: technical
Formally, supervised learning searches for parameters $\theta$ that minimize an average loss over a dataset:

$$
\theta^{*} = \arg\min_{\theta} \frac{1}{N}\sum_{i=1}^{N} \mathcal{L}\big(f_\theta(x_i),\, y_i\big)
$$

$f_\theta$ is the model, $x_i$ an input (for ASR: features of an audio clip), $y_i$ the target (the transcript) and $\mathcal{L}$ the loss. For Parakeet the loss is CTC (Connectionist Temporal Classification), which handles the fact that we know *what* was said but not *at which frame* each token was said. The minimization is done with gradient descent, "a mathematical technique to minimize loss" [ref:google-ml-glossary]. Chapter [AI Model Internals](/knowledge/model-internals) explains training, parameters and inference in detail.
:::

### Deep Learning and neural networks {#dl}

Deep Learning is Machine Learning with **neural networks that have many layers**. Google's glossary calls a deep model "a neural network containing more than one hidden layer" [ref:google-ml-glossary]. A neural network is built from layers; each layer multiplies its input by a weight matrix, adds a bias and applies a non-linear activation. Stacking many such layers lets the network learn representations step by step: in speech, early layers react to short acoustic patterns, later layers to sounds, syllables and words.

::: technical
Parakeet's configuration (read from `model_config.yaml` inside the `.nemo` archive of this lab) shows a typical deep network: an audio front-end producing 80 log-mel features every 10 ms, a convolutional subsampling stage with factor 8, then a `ConformerEncoder` with `n_layers: 24` and `d_model: 1024`, and finally a CTC decoder (`ConvASRDecoder`) with `num_classes: 1024` BPE tokens. The model card describes the architecture as FastConformer-CTC, "an optimized version of Conformer model with 8x depthwise-separable convolutional downsampling with CTC loss", with about 600 million parameters [ref:hf-parakeet-vi].
:::

### Generative AI {#genai}

Generative AI produces **new content** — text, images, audio, code — rather than only assigning a label. Google's glossary notes it is "an emerging transformative field with no formal definition" [ref:google-ml-glossary], so treat it as a family of capabilities rather than a precise technical class.

Speech recognition sits on the border. Parakeet *outputs* text, but it does not "make up" content: a CTC model scores, for every short audio frame, which token is most likely, and the decoder collapses those scores into a transcript. Gemini, by contrast, *generates* the transcript token by token like any other text answer. This difference matters in practice: a generative model can produce fluent text that was never said (a "hallucination"), while a CTC model tends to fail by dropping or misspelling words.

### Large Language Models {#llm}

A Large Language Model is, at a minimum, "a language model having a very high number of parameters" [ref:google-ml-glossary]. It is trained on very large text corpora to predict the next token, and then usually further tuned to follow instructions. LLMs are generative and general: the same model can summarize, translate, classify, answer questions and write code.

In this lab, LLMs are used for **summarization** (Gemini or Amazon Bedrock on the [Summarization](/summary) screen), not for the core Vietnamese ASR benchmark of Parakeet.

### Multimodal AI {#multimodal}

A multimodal model accepts — and sometimes produces — more than one type of data in one request. Google's audio documentation states that Gemini "can analyze and understand audio input and generate text responses", including "transcription and translation (speech to text)" and "describe, summarize, or answer questions about audio content" [ref:gemini-audio].

::: vendor
As of 2026-12-09, Google's Gemini audio documentation states that audio is represented at "32 tokens per second of audio (1 minute = 1,920 tokens)" and that a prompt can contain up to "9.5 hours of audio" [ref:gemini-audio]. The models page lists `gemini-3.5-flash-lite` as "our fastest, most cost-effective 3.5 model for high-throughput execution" [ref:gemini-models]; this is the default value of `GEMINI_STT_MODEL` in this lab.
:::

The token rate matters for cost and for context length: a 30-minute recording is 30 × 1,920 = 57,600 input tokens before you add any instructions.

### Specialized models and foundation models {#specialized-vs-foundation}

A **foundation model** is a model "trained on broad data at scale" that is "adaptable to a wide range of downstream tasks" — the definition introduced by Bommasani et al. in 2021 [ref:bommasani-foundation]. Gemini and the models offered through Amazon Bedrock are foundation models.

A **specialized model** is trained for one task and one input domain. Parakeet CTC 0.6B Vietnamese only does Vietnamese speech-to-text. Its model card states it was trained on about 2,000 hours of Vietnamese speech from ten public datasets [ref:hf-parakeet-vi].

| | Specialized model (Parakeet) | Foundation model (Gemini) |
|---|---|---|
| Tasks | One: Vietnamese ASR | Many: transcribe, translate, summarize, answer… |
| Size | ~0.6 B parameters, runs on a 4 GB laptop GPU | Not published; runs on the vendor's infrastructure |
| Output | Aligned tokens with timestamps | Generated text (format follows the prompt) |
| Typical failure | Misspelled or dropped words | Fluent but invented or reformatted text |
| Control | Full (precision, device, chunking, batch) | Prompt, model choice, a few parameters |

Neither is "better" in general. A specialized model is usually cheaper, faster and more predictable on its narrow task; a foundation model is more flexible and can combine steps (for example transcribe and summarize in one call).

### AI model {#model}

An AI model is the **trained artifact**: an architecture (which layers, in which order) plus the learned parameters. On disk it is a checkpoint file. NVIDIA's documentation describes a `.nemo` checkpoint as "a tar file that bundles the model configurations (specified inside a YAML file)" together with the weights and auxiliary files such as the tokenizer [ref:nemo-checkpoints].

::: project
Verified in this lab on 2026-12-09 by listing the archive: `parakeet-ctc-0.6b-vi.nemo` (2,436,157,440 bytes) is a POSIX tar archive containing `model_config.yaml` (17 KB), `model_weights.ckpt` (2,435,852,259 bytes) and three tokenizer files (`tokenizer.model`, `tokenizer.vocab`, `vocab.txt`). Almost the entire file is weights: about 0.6 billion numbers × 4 bytes (FP32) ≈ 2.4 GB.
:::

A model file on its own does nothing. It needs a framework to load it, a runtime to execute it, and usually an engine around it to prepare inputs and interpret outputs.

### AI framework {#framework}

A framework is the **library used to define, train and load models**. PyTorch describes itself as "an optimized tensor library for deep learning using GPUs and CPUs" [ref:pytorch-docs]. NVIDIA NeMo is a higher-level toolkit on top: its README says it is "built for researchers and PyTorch developers working on Speech models" and "works with the Python, PyTorch, and CUDA versions of your choosing" [ref:nemo-github]. NeMo provides ready-made ASR building blocks (mel-spectrogram preprocessor, Conformer encoder, CTC decoder, `transcribe()`), and loads pretrained checkpoints, for example with `ASRModel.from_pretrained()` [ref:nemo-asr-docs].

The relationship in this lab: **NeMo (framework) uses PyTorch (framework + tensor library) to build the Parakeet model (artifact)**.

### AI runtime {#runtime}

The runtime is the **software that actually executes the model's computation** on specific hardware: it allocates memory, schedules operations and calls optimized kernels. In this lab the runtime is PyTorch's execution engine with CPU kernels on the Ryzen processor and CUDA kernels (from the CUDA 12.6 build of torch 2.8.0) on the RTX 3050 Ti. Other well-known runtimes, not used in this lab, include ONNX Runtime and NVIDIA TensorRT; a model has to be exported or converted to run on them.

::: note Framework vs runtime
The line between the two is blurry for PyTorch, which is both: you define the model in PyTorch (framework) and the same library runs it (runtime). The distinction becomes clear when you export a model to a different runtime: then the framework is only needed at build time.
:::

### AI engine {#engine}

"AI engine" has **no standard definition**; vendors use it loosely. In this handbook it means: **everything needed to turn a request into a usable result** around one or more models. For speech recognition this includes audio decoding and resampling, chunking, the model's forward pass, the decoding algorithm (greedy CTC, beam search), word timestamps and text post-processing.

::: technical
In this lab, the engine for Parakeet is the `ParakeetProvider` class (`backend/app/providers/stt/parakeet.py`) [ref:project-parakeet-provider]. It rejects audio that is not 16 kHz, keeps short clips whole, splits long audio into roughly 30-second silence-aligned chunks with `plan_vad`, decodes them in batches through NeMo's `model.transcribe(...)` inside `torch.inference_mode()`, and merges the chunk words back into one transcript (`merge_chunk_words`). It also owns the model lifecycle: download, load to CPU or CUDA, a CUDA warm-up inference, unload. Two engines using **the same model file** can therefore give different results — the project's chunking benchmark B5 shows WER from 7.84% to 12.88% depending only on how the audio is cut [ref:project-benchmark-report].
:::

### AI service {#service}

A service is an **engine exposed through an API** so that other programs can use it over a network: HTTP/REST, WebSocket or gRPC, with authentication, quotas and error handling. The lab's FastAPI backend is a small AI service for the Vue frontend. Gemini API, Amazon Transcribe and Amazon Bedrock are commercial AI services.

### Managed AI service {#managed}

A managed AI service is a service where **the vendor runs everything**: models, hardware, scaling, updates and availability. AWS describes Amazon Transcribe as a "fully managed, automatic speech recognition (ASR) service" [ref:aws-transcribe-product], and its developer guide says it "uses machine learning models to convert audio to text", in real time (streaming) or for files located in Amazon S3 (batch) [ref:aws-transcribe-what-is]. You never see those models; you send audio and receive a transcript. Amazon Bedrock "gives you access to hundreds of foundation models from leading AI companies" behind one endpoint [ref:aws-bedrock-product].

::: vendor
As of 2026-12-09, the Amazon Transcribe developer guide states the service is "pay-as-you-go", that pricing "is based on seconds of transcribed audio", and that usage is charged in 1-second increments with no minimum [ref:aws-transcribe-what-is]. Region support differs between batch and streaming (for example ap-southeast-1 Singapore lists both) [ref:aws-transcribe-what-is].
:::

### Self-hosted AI {#self-hosted}

Self-hosted AI means **you run the model on infrastructure you control**: a laptop, an on-premise server or your own cloud VM. You download the weights once, then inference happens without sending data to a third party and without per-request API fees. In exchange, you are responsible for hardware sizing, installation (Python, PyTorch, CUDA drivers, NeMo), model updates, monitoring, security and scaling.

The Parakeet model card states the model is released under the NVIDIA Open Model License and is "ready for commercial/non-commercial use" [ref:hf-parakeet-vi]. Always read the license itself before production use; "downloadable" does not automatically mean "free for every purpose".

## Worked example {#example}

Let us follow one 10-second Vietnamese recording through the two delivery models available in the lab.

```mermaid
sequenceDiagram
  participant U as User (browser)
  participant B as Lab backend (FastAPI)
  participant P as Parakeet engine (local)
  participant G as Gemini API (managed)
  U->>B: Upload audio, choose technology
  alt Self-hosted: Parakeet
    B->>B: Decode + resample to 16 kHz mono
    B->>P: transcribe(audio) on CPU or GPU
    P-->>B: text + word timestamps
  else Managed: Gemini
    B->>G: Audio + transcription instruction (API key, network)
    G-->>B: Generated text
  end
  B-->>U: Transcript, timing, cost, technical details
```

| Question | Parakeet (self-hosted) | Gemini (managed) | Amazon Transcribe (managed) |
|---|---|---|---|
| Kind of model | Specialized ASR model | Multimodal foundation model | Not disclosed (service hides the models) |
| Where does inference run? | This laptop (CPU or GPU) | Google infrastructure | AWS infrastructure |
| What do you configure? | Device, precision, chunking, batch size | Model name, prompt, timeout, retries | Language, region, features (e.g. speaker labels) |
| Per-request fee | None | Yes (tokens) | Yes (seconds of audio) |
| Fixed cost | Hardware, power, operation | None for idle time | None for idle time |
| Data leaves the machine? | No | Yes | Yes (via S3 for batch) |
| Tested in this lab? | Yes (B1–B8) | No — no API key | No — no credentials |

::: project
From `docs/BENCHMARK_REPORT.md`, run `984090bf` (VIVOS-50, 3 repeats + 1 warm-up): Parakeet fp32 reached WER 5.76% on both CPU and GPU, with RTF 0.151 on CPU and 0.034 on GPU [ref:project-benchmark-report]. VIVOS is clean read speech, so real classroom audio will be harder. Gemini and Amazon Transcribe have **not** been measured because no credentials were available.
:::

## Deep dive {#deep-dive}

::: technical
**1. Where each product sits in the stack.** The table below separates artifact, framework, runtime, engine and service for every technology the lab mentions.

| Product | Model | Framework | Runtime | Engine | Service | Hosting |
|---|---|---|---|---|---|---|
| Parakeet CTC 0.6B vi | FastConformer-CTC, ~600 M params, `.nemo` | NeMo + PyTorch | PyTorch CPU / CUDA | `ParakeetProvider` (lab code) | Lab FastAPI backend | Self-hosted |
| PhoWhisper-small | Whisper-style encoder-decoder | Hugging Face Transformers + PyTorch | PyTorch | Lab provider | Lab backend | Self-hosted |
| Gemini | Multimodal foundation model (size not published) | Not disclosed | Not disclosed | Google | Gemini API | Managed |
| Amazon Transcribe | Not disclosed | Not disclosed | Not disclosed | AWS | Transcribe batch / streaming API | Managed |
| Amazon Bedrock | Many foundation models (e.g. the lab's default `apac.amazon.nova-lite-v1:0`) | Not disclosed | Not disclosed | AWS | Bedrock API | Managed |
| NeMo | — (it loads models) | Toolkit on PyTorch | Uses PyTorch | Provides `transcribe()` pipeline pieces | — | Library |
| PyTorch | — | Tensor library + autograd | Eager execution, CPU/CUDA kernels | — | — | Library |

"Not disclosed" is a fact about the vendor's documentation, not a guess about the internals.

**2. Responsibility shifts with the hosting model.** Self-hosting moves responsibility from the vendor to you; that is the real trade-off behind "free vs paid".

| Responsibility | Self-hosted | Managed |
|---|---|---|
| Model choice and version pinning | You (exact checkpoint, reproducible) | Vendor (models can change behind a name) |
| Precision, batch size, chunking | You | Vendor (mostly hidden) |
| Hardware sizing, GPU memory, cold start | You | Vendor |
| Scaling for many users | You (more instances, batching, queues) | Vendor (subject to quotas) |
| Data privacy | Data stays local | Data is sent to the vendor under its terms |
| Cost model | Fixed (servers, power, people) | Variable (per second / per token) |
| Failure modes | OOM, driver issues, slow CPU | Network errors, rate limits, quota, outages |

**3. Model ≠ engine ≠ service, measured.** The project benchmarks show why the layers must be kept apart:

- Same model, same hardware, different **engine settings**: fixed 10 s chunks gave WER 11.58%, silence-aligned 10 s chunks gave 7.84% (B5, run `833a2770`).
- Same model, same engine, different **runtime precision**: fp16 autocast raised WER from 5.76% to 8.80% and was not faster (B1, run `984090bf`).
- Same model, same engine, different **service load**: four concurrent requests on one CPU instance gave identical transcripts but higher latency, because one model instance processes requests sequentially (B8).

So a benchmark result is a property of the **whole stack** (model + engine + runtime + hardware + data), never of the model name alone.

**4. Version drift.** A self-hosted checkpoint is immutable: the same file gives the same output on the same stack. A managed service may update its models; a benchmark of a managed service is therefore a snapshot and must carry its date and model identifier.
:::

## Advantages {#advantages}

Having precise vocabulary brings concrete benefits:

- **Better comparisons**: you compare like with like (a specialized model on your hardware vs a managed service with its pricing), and you report which layer was varied.
- **Faster debugging**: a slow transcription can be a model problem (size), a runtime problem (CPU instead of GPU, wrong precision), an engine problem (bad chunking) or a service problem (queueing). Naming the layer narrows the search.
- **Honest cost discussions**: "no API fee" and "pay per second" are both visible, so self-hosted operating costs are not forgotten.
- **Clear ownership**: managed services move operations to the vendor; self-hosting gives control and privacy. The choice becomes explicit.

## Limitations {#limitations}

- **Terms overlap.** "Engine", "platform" and "service" are used inconsistently across vendors. This handbook fixes one meaning per term, but documentation you read elsewhere may differ.
- **Categories are not exclusive.** A foundation model can be fine-tuned into a specialized model; a multimodal model can also be called an LLM; PyTorch is both framework and runtime.
- **Managed services are black boxes.** Their architecture, size and precision are not published, so only end-to-end behaviour can be measured — and in this lab, Gemini and AWS have not been measured yet.
- **Definitions do not predict quality.** Knowing that Gemini is a foundation model tells you nothing about its WER on Vietnamese classroom audio. Only a benchmark on representative data does.

## Common misconceptions {#misconceptions}

| Misconception | Reality |
|---|---|
| "AI, ML and deep learning are synonyms." | They are nested: deep learning ⊂ machine learning ⊂ AI. |
| "NeMo is a model." | NeMo is a framework/toolkit. Parakeet is the model; the `.nemo` file is its checkpoint. |
| "Self-hosted means free." | No API fee ≠ no cost. Servers, power, storage and operators cost money. |
| "A bigger, general model is always more accurate." | On narrow tasks a specialized model can be more accurate, faster and cheaper. It must be measured. |
| "A managed service lets me choose the precision or the GPU." | You choose the API options the vendor exposes; hardware and precision are hidden. |
| "LLM output is transcription." | An LLM generates text; it can paraphrase, add punctuation or invent words. A CTC model aligns sound to tokens. |
| "If the model is the same, results are the same." | Engine settings (chunking, decoding), runtime precision and data change the result. |
| "Downloadable model = open source = any use allowed." | Check the license. Parakeet uses the NVIDIA Open Model License, not a classic open-source code license. |

## In this lab {#in-this-lab}

Where you meet these concepts in the app:

- **[Model Management](/models)** shows each technology with its type (local or cloud) and lifecycle: *Tải mô hình / Download* fetches the model artifact; *Nạp / Load* lets the framework and runtime put it into RAM or VRAM; *Giải phóng / Unload* frees it. Cloud services show *Chưa cấu hình dịch vụ / Not configured* until credentials are set; *Kiểm tra / Check* never runs paid inference.
- **[File Transcription](/file)** and **[Live Transcription](/live)**: the *Recognition technology* select chooses between self-hosted models (Parakeet, PhoWhisper) and managed services (Gemini, Amazon Transcribe). *Advanced settings* (device, precision, chunking, batch size) only make sense for self-hosted models — they are engine and runtime settings.
- **[Benchmark](/benchmark)** compares whole stacks. The result summary marks local vs cloud and API cost; the *Cost estimate* tab separates API fees from infrastructure cost.
- **[Summarization](/summary)** uses LLM-based managed services (Gemini, Amazon Bedrock) — generative AI applied to a transcript.
- **[Text to Speech](/tts)** uses Amazon Polly, a managed TTS service. It is generative speech output and is never part of the ASR benchmark.

::: project
Lab configuration keys that reflect these choices (from `backend/.env.example`): `MODELS_DIR` (where self-hosted model artifacts live), `LOCAL_GPU_EXCLUSIVE` (only one local model on the GPU at a time), `ALLOW_CLOUD` (whether managed services may be called), `GEMINI_STT_MODEL` (default `gemini-3.5-flash-lite`), `BEDROCK_MODEL_ID` (default `apac.amazon.nova-lite-v1:0`), `AWS_REGION` (default `ap-southeast-1`). See [Model Management and Settings](/guide/models-settings).
:::

Continue with [AI Model Internals](/knowledge/model-internals) to see what is inside the 2.4 GB model file and what happens when it is loaded and run, and with [AI Hardware & Infrastructure](/knowledge/hardware-infrastructure) for the CPU/GPU side of the runtime.
