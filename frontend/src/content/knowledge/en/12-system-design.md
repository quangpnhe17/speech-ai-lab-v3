---
title: Applied AI System Design
description: From a model to a production system: self-hosted, cloud and hybrid AI, model serving, provider abstraction, Java Spring Boot integration with a Python AI service, reliability, privacy, cost — and an analysis of Speech-to-Text options for Trí Đức.
---

## Overview {#overview}

An AI model that runs well in a notebook is only 20% of the job. The other 80% is the **system**: receiving audio from a browser, queueing work, loading and releasing models, handling network errors and cloud API rate limits, storing sensitive data safely, measuring, deploying — and paying for all of it.

This chapter walks through the architectural decisions of an applied Speech AI system, using the Speech AI Benchmark Lab itself as the example (real code, with paths), and then applies them to the **Trí Đức Speech-to-Text case study**: keep Gemini, move to self-hosted Parakeet, use Amazon Transcribe, or go hybrid.

::: warning No final solution has been selected
This chapter does **not** choose a solution for Trí Đức. Gemini and Amazon Transcribe have **not been benchmarked** in the lab (no credentials), and **no real classroom audio with reference transcripts** has been evaluated. Any quality comparison between the options therefore remains open. The case study presents the options, their trade-offs and the data still missing for a decision.
:::

## What problem does it solve? {#problem}

The questions an applied AI architecture must answer:

| Question | Speech AI example |
|---|---|
| Where does the model run? | Your own servers (self-hosted), a cloud service, or both |
| Who calls the model, and how? | A Java backend calls Python over REST; the browser pushes audio over WebSocket |
| Where does heavy work run so the system does not freeze? | Worker pools, a job queue |
| What happens on failure? | Timeouts, retry with backoff, idempotency, an "interrupted" job state |
| Does changing vendor mean rewriting the system? | Provider abstraction + registry |
| How is student data protected? | Consent, limited retention, nothing sent to the cloud without permission |
| What does it cost and how does it scale? | RTF → capacity → number of GPUs → cost per audio hour |

## Simple explanation {#simple}

::: basic
Think of an AI system as a **restaurant**:

- The **AI model** is the cook. You can have your own cook (**self-hosted**: a fixed salary even when there are no guests) or order from an outside kitchen per dish (**cloud API**: pay per plate, no kitchen to maintain).
- **Hybrid** combines both: the main course is cooked in-house, dessert is ordered in.
- The **job queue** is the row of order tickets above the stove. Guests do not stand at the kitchen door; they get a ticket number and are told when the dish is ready (the **async job** pattern).
- **Provider abstraction** is a standard menu: the waiter only needs to know "one bowl of phở", not which cook makes it. Changing cooks does not mean reprinting the menu.
- **Retry with backoff**: if the supplier does not answer the phone, wait a moment and call again, waiting longer each time, up to a limit.
- **Security**: the storeroom key (API key) stays in the kitchen (backend) and is never handed to guests (the browser).

For Trí Đức the big question is: "order from outside" (Gemini, Amazon Transcribe), "cook in-house" (Parakeet on your own server), or combine them — and the decision must rest on **quality measured on real classroom audio**, cost, and the rules on student data.
:::

::: basic
Abbreviations used in this chapter:

- **ASR / STT**: speech recognition, speech-to-text.
- **API**: an interface through which one program calls another.
- **REST**: request–response APIs over HTTP.
- **WebSocket**: a two-way connection kept open, suitable for pushing audio and receiving partial results.
- **GPU / VRAM**: a graphics card and its own memory, where large models run fast.
- **RTF**: processing time divided by audio duration (see [chapter 11](/knowledge/benchmark-evaluation#latency-rtf)).
:::

## Architecture {#architecture}

### Self-hosted, cloud and hybrid {#deployment-models}

```mermaid
flowchart LR
    subgraph SH["Self-hosted"]
        B1["Browser"] --> J1["Business backend"]
        J1 --> P1["Python AI service"]
        P1 --> G1["GPU: Parakeet"]
    end
    subgraph CL["Cloud"]
        B2["Browser"] --> J2["Business backend"]
        J2 --> C2["Cloud API: Gemini / Transcribe"]
    end
    subgraph HY["Hybrid"]
        B3["Browser"] --> J3["Business backend"]
        J3 --> P3["Python AI service: local ASR"]
        J3 --> C3["Cloud LLM: receives text only, for summaries"]
    end
```

| Criterion | Self-hosted | Cloud API | Hybrid |
|---|---|---|---|
| Cost | Fixed per month (servers, operations) | Per usage | Mixed |
| Data leaves your infrastructure | No | Audio is sent | Only what goes to the cloud (e.g. text) |
| Operations | You run GPUs, updates, monitoring | The vendor does | Both |
| Sudden scale-up | Limited by number of GPUs | Almost instant, subject to rate limits | Depends on the part |
| Model control | Full (version, configuration) | The vendor may change model versions | Depends on the part |
| Built-in features | You assemble them (diarization, summaries) | Usually richer | Best part of each side |

### The lab's architecture {#lab-architecture}

The lab is a **modular monolith**: one FastAPI process, modules split by responsibility, no database, Redis or external queue (ADR-3, ADR-4) [ref:project-design]. It suits a single-machine measurement tool; it is **not** a blueprint for multi-user production.

```mermaid
flowchart TD
    UI["Vue 3 frontend"] -->|"REST /api/*"| API["FastAPI routers"]
    UI -->|"WS /ws/recordings"| REC["Live RecordingSession"]
    API --> JM["JobManager"]
    JM --> LP["Local pool: 1 worker"]
    JM --> CP["Cloud pool: 4 workers"]
    LP --> REG["Provider registry"]
    CP --> REG
    REG --> PK["Parakeet / PhoWhisper local"]
    REG --> GM["Gemini / AWS cloud"]
    JM -->|"WS /ws/jobs/id"| UI
    JM --> FS["Filesystem data/: job.json, results"]
    REC --> FS
```

## How it works {#how-it-works}

### AI inference service and model serving {#inference-service}

An **inference service** receives input and returns model output. **Model serving** is the machinery inside it: loading the model onto a device, keeping it in memory, accepting requests, batching, dispatching to the GPU.

Two common approaches:

- **Write your own service** with FastAPI around the model library (NeMo, transformers) — simple and fully controlled, as the lab does.
- **Use a dedicated inference server** such as NVIDIA Triton: it supports **dynamic batching** (automatically combining requests into batches) and **instance groups** (several instances of a model so that multiple requests are handled simultaneously; by default one instance per GPU, configurable to several per GPU) [ref:triton-model-config].

For Vietnamese with Parakeet (a `.nemo` checkpoint), a self-written service around NeMo is the shortest path; moving to Triton is a later optimisation once real load can be measured.

### Provider abstraction {#provider-abstraction}

Every STT provider in the lab follows one contract. Excerpt from `backend/app/providers/stt/base.py` [ref:project-stt-base]:

```python
class STTProvider(ABC):
    id: str
    name: str
    vendor: str
    provider_type: Literal["local", "cloud"]
    model_name: str
    model_version: str = ""
    capabilities: Capabilities
    license: str = ""
    docs_url: str = ""

    # ---- configuration / lifecycle
    @abstractmethod
    def is_configured(self) -> tuple[bool, str]:
        """Return (configured, reason). Local: dependencies importable. Cloud: credentials present."""

    def health_check(self) -> dict:
        """Cheap connectivity/config check. Must not run paid inference."""
        ok, reason = self.is_configured()
        return {"ok": ok, "detail": reason}

    # ---- inference
    @abstractmethod
    def transcribe(self, audio: np.ndarray, sr: int, options: STTOptions,
                   cancel: CancelToken | None = None) -> STTResult:
        """Transcribe an in-memory mono float32 clip (one chunk)."""

    def transcribe_file(self, wav_path: Path, options: STTOptions,
                        cancel: CancelToken | None = None) -> STTResult | None:
        """Optional whole-file path (e.g. AWS batch job). Return None if not supported."""
        return None
```

Three design points worth noting:

1. **`Capabilities` declares abilities** instead of assuming them: `native_streaming`, `word_timestamps`, `diarization`, `punctuation`, `cpu`, `gpu`, `precisions`, `max_request_seconds`… The pipeline adapts, e.g. it merges chunks by word timestamps only when the provider has `word_timestamps`. Parakeet declares `native_streaming=False, buffered_streaming=True`; Gemini's notes say "Output is generative: may paraphrase/hallucinate"; Amazon Transcribe streaming is the only provider with `native_streaming=True`.
2. **`STTResult.usage`** returns measured usage (`api_calls`, `input_tokens`, `output_tokens`, `billed_seconds`) — cost is computed from real usage, not guessed.
3. **`health_check` never runs paid inference** — the "Check" button on the Model Management screen is safe with cloud services.

`transcribe` is synchronous and **always runs in a worker thread**, never on FastAPI's event loop.

### Model registry, lifecycle and caching {#model-registry}

`backend/app/providers/registry.py` keeps **one instance per provider**, created lazily (`@lru_cache`), and **loads no model at start-up** [ref:project-registry]. Adding a provider = writing a class and adding it to `_build_stt()`, with no pipeline change; the UI reads the list from `/api/models`.

Lifecycle of a local model:

```mermaid
flowchart LR
    A["Not downloaded"] -->|"Download"| B["On disk"]
    B -->|"Load: ensure_loaded"| C["In RAM/VRAM"]
    C -->|"Unload + empty_cache"| B
    C -->|"Reload"| C
    C -->|"Another local model needs the GPU"| B
```

- **Disk cache**: checkpoints are downloaded once into `MODELS_DIR` / `HF_HOME` (Parakeet `.nemo`, 2.44 GB).
- **Memory cache**: a loaded model stays resident so later requests are warm inference.
- **Exclusive GPU policy**: with `LOCAL_GPU_EXCLUSIVE=true` (default), before a local model is loaded onto CUDA, `make_room_on_gpu` unloads every other local model on CUDA. The reason is written in the code: Parakeet + PhoWhisper + Sortformer = 3.9 GB on a 4 GB GPU causes OOM or silent WDDM paging that distorts measurements; the report records PhoWhisper slowing to ~40 s per utterance in that situation [ref:project-registry] [ref:project-report].

### A Python AI service with FastAPI {#fastapi-service}

FastAPI offers `BackgroundTasks` for work that runs **after** the response is returned, but the official documentation is explicit: for heavy computation that does not need to share memory with the app, use bigger tools such as Celery (which need a queue such as RabbitMQ or Redis, but run across processes and servers) [ref:fastapi-background]. Model inference is heavy, so the lab uses its own **JobManager** with **bounded thread pools** [ref:project-jobs]:

- `local` pool: `MAX_INFERENCE_WORKERS` (default 1) — local models do not compete for CPU/GPU.
- `cloud` pool: `MAX_CLOUD_WORKERS` (default 4) — API calls are I/O waits.
- Progress is reported only by the task itself (`job.report(done, total, message)`) — no fake progress.
- Cooperative cancellation through `CancelToken`, checked between chunks.
- State is persisted to `data/jobs/{id}/job.json`; on restart, jobs that were running are marked `interrupted`.
- Job state is pushed over the WebSocket `/ws/jobs/{id}`; the frontend falls back to polling.

FastAPI declares a WebSocket with `@app.websocket(path)`, calls `await websocket.accept()`, receives and sends in a loop, and catches `WebSocketDisconnect` when the client closes. The docs also warn that keeping connections in an in-memory list only works within **a single process** [ref:fastapi-websockets] — worth remembering when scaling out.

::: technical
A minimal **async job** pattern for a separate Python AI service (illustrative example, not lab code — the lab's equivalents are `JobManager.submit` and `/ws/jobs/{id}`):

```python
# ILLUSTRATIVE EXAMPLE — not code from this project
import uuid
from concurrent.futures import ThreadPoolExecutor
from fastapi import FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect

app = FastAPI()
gpu_pool = ThreadPoolExecutor(max_workers=1)      # one model, one GPU, one worker
jobs: dict[str, dict] = {}                        # production: Redis / a database
idem: dict[str, str] = {}                         # Idempotency-Key -> job_id

def run_asr(job_id: str, audio_uri: str) -> None:
    jobs[job_id]["status"] = "running"
    try:
        text = transcribe_with_loaded_model(audio_uri)   # calls provider.transcribe(...)
        jobs[job_id].update(status="completed", text=text)
    except Exception as e:                               # errors are recorded, never swallowed
        jobs[job_id].update(status="failed", error=str(e)[:400])

@app.post("/v1/transcriptions", status_code=202)
def submit(body: dict, idempotency_key: str = Header(...)):
    if idempotency_key in idem:                    # Java resends after a timeout → same job
        return {"job_id": idem[idempotency_key]}
    job_id = str(uuid.uuid4())
    jobs[job_id] = {"status": "queued"}
    idem[idempotency_key] = job_id
    gpu_pool.submit(run_asr, job_id, body["audio_uri"])
    return {"job_id": job_id}

@app.get("/v1/jobs/{job_id}")
def status(job_id: str):
    if job_id not in jobs:
        raise HTTPException(404)
    return jobs[job_id]
```

The essentials: the endpoint returns **202 Accepted** immediately with a `job_id`; heavy work sits in a bounded pool; the client polls or listens on a WebSocket. In-process `jobs`/`idem` dictionaries only work for a single instance — several instances need the state in Redis or a database.
:::

### Java Spring Boot integration {#java-integration}

A common model for Trí Đức: **Java for business logic, Python for AI**. Java (Spring Boot) owns users, authorisation, classes, lessons, storage and the WebSocket to the browser; Python owns the models and the GPU.

```mermaid
sequenceDiagram
    participant B as Browser
    participant J as Spring Boot
    participant S as Object storage
    participant P as Python AI service
    B->>J: WebSocket: 16 kHz PCM frames
    J->>S: write audio to durable storage
    J->>P: POST /v1/transcriptions + Idempotency-Key
    P-->>J: 202 Accepted, job_id
    P->>S: read audio
    P->>P: GPU worker: ASR
    P-->>J: status or callback when done
    J->>J: store transcript, link to the lesson
    J-->>B: WebSocket: transcript
```

Integration principles:

| Concern | Approach |
|---|---|
| REST for jobs | Java submits and immediately receives a `job_id` (202); it never holds an HTTP connection open waiting for inference |
| WebSocket/streaming | Browser ↔ Java for the live experience; Java ↔ Python may use its own WebSocket when partial results are needed, or send each chunk as a short job |
| Timeouts | Short connect and response timeouts for submit; long processing is tracked through job state, not through an HTTP timeout |
| Idempotency | Every request carries an `Idempotency-Key` (UUID); a resend after a timeout does not create a duplicate job. The IETF is standardising this header (an Internet-Draft, not yet an RFC) [ref:ietf-idempotency-key] |
| Retry | Retry only transient errors (5xx, timeouts, 429) with backoff; never retry 4xx caused by bad input |
| Data contract | An explicit schema (OpenAPI); Java does not depend on model details |

Spring's `WebClient` is a non-blocking HTTP client with a fluent API based on Reactor [ref:spring-webclient]. The connect timeout is set with `ChannelOption.CONNECT_TIMEOUT_MILLIS` and the response timeout with Reactor Netty's `HttpClient.create().responseTimeout(...)` [ref:spring-webclient-config].

::: technical
```java
// ILLUSTRATIVE EXAMPLE — not code from this project; endpoint and DTOs are assumptions
@Service
public class SpeechJobClient {

    private final WebClient ai;

    public SpeechJobClient(WebClient.Builder builder) {
        HttpClient http = HttpClient.create()
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
                .responseTimeout(Duration.ofSeconds(10));     // for submit/status calls only
        this.ai = builder.baseUrl("http://ai-service:8000")    // internal network, not public
                .clientConnector(new ReactorClientHttpConnector(http))
                .build();
    }

    /** Submits a job; requestId is generated once and stored with the lesson so resends are safe. */
    public Mono<JobAccepted> submit(UUID requestId, String audioUri) {
        return ai.post().uri("/v1/transcriptions")
                .header("Idempotency-Key", requestId.toString())
                .bodyValue(new TranscribeRequest(audioUri, "vi"))
                .retrieve()
                .bodyToMono(JobAccepted.class)
                .retryWhen(Retry.backoff(3, Duration.ofSeconds(1))
                        .filter(SpeechJobClient::isTransient));
    }

    public Mono<JobStatus> status(String jobId) {
        return ai.get().uri("/v1/jobs/{id}", jobId)
                .retrieve()
                .bodyToMono(JobStatus.class);
    }

    private static boolean isTransient(Throwable t) {
        if (t instanceof WebClientResponseException e) {
            int code = e.getStatusCode().value();
            return code == 429 || code >= 500;
        }
        return t instanceof TimeoutException || t instanceof WebClientRequestException;
    }
}
```

The retry is safe **only because** of the `Idempotency-Key`: if the first submission created a job but its response was lost, the resend receives the same `job_id`.
:::

### Workers and resource isolation {#workers-isolation}

- **Separate pools per kind of work**: local inference (CPU/GPU-bound) and cloud calls (I/O-bound) have their own pools so one kind cannot block the other (ADR-4) [ref:project-design].
- **One model per GPU on small GPUs**: avoids VRAM overflow and paging.
- **Limit CPU threads**: `TORCH_NUM_THREADS` keeps one PyTorch process from taking every core when it shares a machine with other services.
- **In production**: one container/process per model with CPU and RAM limits and a dedicated GPU; the Java backend and the AI service run as separate processes, so a model failure (OOM, hung CUDA) does not bring down the business system.

### Error handling and retry {#error-handling}

The lab's Gemini provider is a real example of **bounded retry with exponential backoff + jitter**, excerpt from `backend/app/providers/stt/gemini.py` [ref:project-gemini]:

```python
def call_with_retry(fn, *, retries: int, what: str, cancel: CancelToken | None = None):
    """Bounded retry with exponential backoff + jitter for 429 / 5xx / timeouts only."""
    attempt = 0
    while True:
        try:
            return fn(), attempt
        except Exception as e:  # google.genai.errors.APIError carries .code
            code = getattr(e, "code", None) or getattr(e, "status_code", None)
            retryable = code in (408, 429, 500, 502, 503, 504) or "timed out" in str(e).lower() \
                or "timeout" in type(e).__name__.lower()
            if not retryable or attempt >= retries or (cancel and cancel.cancelled):
                ...
            delay = min(30.0, (2 ** attempt) + random.random())
```

The wait is $\min(30,\ 2^{n} + \text{jitter})$ seconds with a random jitter in [0, 1); the maximum number of retries comes from `GEMINI_MAX_RETRIES` (default 3) and the per-request timeout from `GEMINI_TIMEOUT_SECONDS` (default 120). Jitter keeps clients from retrying in lockstep. Errors are classified: 429 → `rate_limited`, anything else → `provider_error` (HTTP 502), and an empty transcript is **never** returned as if it were a success.

Other layers of defence in the lab: cloud targets return **412 `cloud_confirmation_required`** until the cost is confirmed; a job cancelled midway still saves partial results; a job that was running when the backend stopped is marked `interrupted` instead of hanging in "running" forever.

### Observability: metrics, logs, traces {#observability}

Google's SRE book proposes four "golden signals": **latency, traffic, errors, saturation**; it recommends tracking the latency of failed requests too and using a high percentile (such as P99) over a short window as an early signal of saturation [ref:sre-monitoring].

| Kind | For Speech AI you want |
|---|---|
| Metrics | RTF, per-chunk latency P50/P95, queue length, live backlog, VRAM/GPU utilisation, error rate per provider, number of 429s, billed tokens and audio seconds |
| Logs | Per job: id, provider, model + version, device, timings, errors — **never** transcript text or audio in logs |
| Traces | One trace id across browser → Java → Python → provider to see where time is spent |
| Quality | Periodic WER on a fixed, consented test set to detect quality drift when you change models or a vendor changes versions |

The lab currently writes per-job/per-benchmark metrics to JSON files and shows them under "Technical details"; it has no distributed tracing.

### Audio persistence {#audio-persistence}

The lab's ADR-7: live audio is **written to disk before** it enters the inference queue; the queue only holds chunk descriptors (offsets), not audio in RAM. When inference is slower than speech, the system builds a **backlog** instead of dropping audio [ref:project-design]. Measured result: the E2E live session had 0 sequence gaps and 0 lost audio [ref:project-report].

Principles for production: keep the original and the 16 kHz normalised copy, attach metadata (lesson, time, consent, deletion date), store on encrypted object storage; keep transcripts in the business database.

### Data privacy {#data-privacy}

Classroom audio contains **students'** voices — many of them minors — and may contain names, personal details and sensitive content.

| Principle | Application |
|---|---|
| Consent | Clear consent from teachers, students and parents (where required) before recording and before using audio for benchmarks |
| Minimisation | Record only when needed; send out only what is necessary (e.g. text instead of audio) |
| Limited retention | Set deletion periods for audio and transcripts; the lab has `STORAGE_LIMIT_GB` and a date-based cleanup API |
| Controlled cloud use | The lab sends no audio to the cloud unless a cloud provider is selected **and** confirmed (ADR-9); on AWS it only deletes S3 objects/Transcribe jobs it created itself (`AWS_CLEANUP`) |
| Vendor terms | Check each cloud service's data-use terms, storage region and retention before sending student data |
| Legal | Comply with applicable personal data protection rules; this chapter is not legal advice |

`docs/BENCHMARK_PLAN.md` states plainly: do **not** send student data or internal data to the cloud without permission.

### Security {#security}

- **Secrets only in the backend**: `GEMINI_API_KEY`, AWS credentials and `HF_TOKEN` live in the backend's `.env`/environment variables. The settings API only reports **set / unset**, never the value; the browser never sees a key. Putting an API key in the frontend means anyone who opens DevTools can take it.
- **The AI service is not public**: only the Java backend can call it (internal network, service-to-service authentication).
- **Input validation**: upload size limit (`MAX_UPLOAD_MB`, default 500) and duration limit (`MAX_AUDIO_MINUTES`, default 120); files checked with ffprobe; UUID ids validated against path traversal; file names sanitised.
- **Least-privilege IAM** in the cloud: permissions only on the bucket/prefix you need.

### Deployment {#deployment}

The lab is verified running **natively on Windows 11** with Python 3.11, torch 2.8.0+cu126 and NeMo 2.6.2; Docker and WSL2 are **not verified** [ref:project-report]. For production, decide on:

- **Pinned versions** of torch/CUDA/NeMo/driver and the checkpoint (ADR-1, ADR-2) — version conflicts are the number one risk.
- **Containerising** the AI service in an image with the CUDA runtime; checkpoints mounted from a volume or downloaded at start-up with a cache.
- **Readiness**: accept traffic only after the model is loaded and warmed up (measured cold start: 50.9 s on CPU the first time, 11.4 s on GPU).
- **Rolling updates** when changing models; run a regression benchmark on a fixed test set before switching traffic.

### Scalability {#scalability}

```mermaid
flowchart LR
    LB["Java backend / job queue"] --> W1["AI worker 1 - GPU 0"]
    LB --> W2["AI worker 2 - GPU 1"]
    LB --> W3["AI worker N - GPU N"]
    W1 --> M1["1 Parakeet instance"]
    W2 --> M2["1 Parakeet instance"]
    W3 --> M3["1 Parakeet instance"]
```

- **One model instance per GPU** (especially on small GPUs) is a safe starting point; scale out by adding workers/GPUs behind the queue.
- **Concurrency does not raise throughput by itself**: benchmark B8 showed that 4 simultaneous requests to one CPU instance mainly increased latency (mean 1.84–2.02 s per request) [ref:project-report]. You need **batching** or **more instances**.
- **Batching** raises throughput but adds latency for requests waiting to be batched — better suited to file processing than to live use.
- **Theoretical capacity** of one live worker ≈ $\lfloor 1/\text{RTF} \rfloor$ real-time streams (excluding queueing) — `cost.py` uses exactly this formula for its `capacity_note`.

```calculator
concurrency
```

### Cost optimisation {#cost-optimization}

| Measure | Effect |
|---|---|
| Skip silent chunks | The lab does not call a provider for silent chunks → no cloud fee, no GPU time |
| Cut chunks at silences instead of fixed cuts | Better WER at no extra cost (B5) |
| Choose the right mode | Batch is cheaper than streaming (Transcribe: 0.36 vs 0.60 USD per audio hour in the project's price catalogue) |
| Send text, not audio, to the LLM | Summarising a transcript uses far fewer tokens than sending audio |
| Raise self-hosted utilisation | Fixed costs are spread over more audio hours |
| Measure real tokens | Replace assumed output tokens with measured usage before budgeting |

### Model selection {#model-selection}

A recommended process, in order:

1. **Hard constraints**: language (vi-VN), whether data may leave your infrastructure, maximum live latency, budget.
2. **Filter by capability** (`Capabilities`): native streaming? word timestamps? diarization? punctuation?
3. **Benchmark on representative data** with references and consent: normalized + strict WER, S/D/I, RTF, P95 ([chapter 11](/knowledge/benchmark-evaluation)).
4. **Total cost** at the expected usage, including operations.
5. **Operational risk**: vendor lock-in, model version changes, rate limits, model licences.

## Worked example: the Trí Đức Speech-to-Text case study {#example}

### Context {#case-context}

Trí Đức phase 1 (Vue + Spring Boot + WebSocket + Gemini) cuts audio into fixed 10-second pieces and sends each to Gemini; Vietnamese quality is not good enough [ref:project-design]. Trí Đức's original report is not in the workspace, so the lab only **approximately reconstructs** the baseline: the button "+ Trí Đức Phase-1 style (Gemini, 10 s chunks)" on the [Benchmark](/benchmark) screen adds a Gemini target with `fixed` 10-second chunking. That target has **never run** because there is no `GEMINI_API_KEY`.

Data available and missing:

| Measured (VIVOS — clean read speech) | Not measured |
|---|---|
| Parakeet GPU/CPU: WER 5.76%, RTF 0.034 / 0.151 (B1) | Gemini with 10 s chunks and full file (B3 BLOCKED) |
| Fixed 10 s cuts raise WER from 7.84% (VAD 10 s) to 11.58% with Parakeet (B5) | Amazon Transcribe batch/streaming (BLOCKED) |
| Live 10 s chunks on CPU: per-chunk latency mean 0.95 s, n=3 (B6) | Real classroom audio with references |
| Sortformer diarization, 2 speakers: DER 8.9% against an approximate RTTM (B7) | Several parallel live sessions, 60-minute audio |

### Option A — Keep Gemini {#option-gemini}

```mermaid
flowchart LR
    B["Browser"] -->|"WS audio"| J["Spring Boot"]
    J -->|"10 s chunks or silence-aligned cuts"| G["Gemini API"]
    G --> J
    J -->|"transcript"| B
```

- **Cost** (estimate, Gemini 3.5 Flash-Lite): audio at 32 tokens/second × 0.30 USD per 1M tokens ≈ 0.035 USD per hour; plus (assumed) output tokens → about **0.09 USD per audio hour** [ref:gemini-pricing] [ref:gemini-audio] [ref:project-pricing]. Excludes per-request prompt tokens and thinking tokens; not measured.
- **Resources**: no GPU needed; the backend only waits on I/O.
- **Quality**: **not measured**. A generative model can paraphrase or invent text (the lab notes this in `Capabilities`); WER can rise sharply through insertions.
- **Improvement without changing vendor**: cut at silences instead of fixed 10 s. With Parakeet this change lowered WER from 11.58% to 7.84% on VIVOS-long.

::: unverified Benefit of silence-aligned chunks with Gemini
The B5 improvement was measured with **Parakeet**. The report recommends applying it to Gemini too, but the size of the improvement with Gemini has not been measured.
:::

### Option B — Move to self-hosted Parakeet {#option-parakeet}

```mermaid
flowchart LR
    B["Browser"] -->|"WS audio"| J["Spring Boot"]
    J -->|"REST job / chunk"| P["Python AI service FastAPI"]
    P --> G["GPU: Parakeet CTC 0.6B vi"]
    P --> J
    J -->|"transcript"| B
```

::: project Parakeet measurements (VIVOS, laptop RTX 3050 Ti 4 GB)
WER 5.76% (VIVOS-50, consistent with the published 5.96%); GPU RTF 0.034 (short utterances) / 0.0083 (30-minute audio: 15.0 s); CPU RTF 0.151 / 0.068; peak VRAM ~2.4 GB fp32; GPU cold load 11.4 s. fp16 autocast is worse — do not use it [ref:project-report].
:::

- **Cost**: no API fee; cost = servers + power + operations. Break-even against Transcribe batch is $C_{\text{infra/month}} / 0.36$ audio hours per month; against the Gemini estimate, $C_{\text{infra/month}} / 0.09$.
- **Resources**: a 4 GB GPU is enough for one fp32 instance; an 8-core CPU is still ~6–7× faster than real time (theoretical, excluding queueing).
- **Privacy**: audio never leaves your infrastructure.
- **Risks**: requires GPU operations skills; quality on real classrooms (several speakers, noise, English terms) not measured; no native streaming (live is chunk-based); diarization needs Sortformer in addition (at most 4 speakers).

### Option C — Amazon Transcribe {#option-transcribe}

```mermaid
flowchart LR
    B["Browser"] -->|"WS audio"| J["Spring Boot"]
    J -->|"HTTP/2 streaming"| T["Transcribe streaming"]
    J -->|"S3 + batch job"| S["S3 + Transcribe batch"]
    T --> J
    S --> J
    J -->|"transcript"| B
```

::: vendor Amazon Transcribe for Vietnamese (verified 2026-12-09)
vi-VN supports **batch and streaming**; transcribing numbers is batch only; custom language models and redaction are **not** supported for vi-VN [ref:aws-transcribe-languages]. Standard pricing in ap-southeast-1 per the project's price catalogue: batch 0.36 USD per audio hour, streaming ~0.60 USD per hour; billed in one-second increments with no minimum [ref:aws-transcribe-pricing] [ref:project-pricing].
:::

- **Advantages**: real native streaming (partial/final results from the service); speaker labels; no GPU to operate.
- **Cost**: the highest of the options with verified prices, growing linearly with audio hours.
- **Quality**: **not measured** in the lab.
- **Architecture**: batch needs your own S3 bucket and has job-queue latency — unsuitable for live; streaming must close the stream on pause to avoid charges/timeouts.

### Option D — Hybrid: local ASR + cloud summarisation {#option-hybrid}

```mermaid
flowchart LR
    B["Browser"] -->|"WS audio"| J["Spring Boot: business logic, auth, storage"]
    J -->|"REST job"| P["Python AI service"]
    P --> A["Parakeet ASR + Sortformer"]
    P -->|"transcript"| J
    J -->|"text only, after consent"| L["Cloud LLM: Gemini or Bedrock Nova Lite"]
    L -->|"structured summary"| J
    J --> B
```

- **Java for business logic, Python for AI**: separate lifecycles and resources — Java needs no CUDA, Python needs to know nothing about classes or permissions.
- **Audio stays in-house**; only the transcript (optionally with personal details filtered) goes to the LLM for summarisation.
- **Summarisation cost** is per text token; for example Nova Lite in ap-southeast-1: 0.081 USD per 1M input tokens, 0.324 USD per 1M output tokens per the project's price catalogue [ref:project-pricing]. Gemini/Bedrock summarisation has **not run** in the lab.
- **More complex**: two systems to operate, two kinds of failure.

### Side-by-side comparison {#case-comparison}

| Criterion | A. Gemini | B. Self-hosted Parakeet | C. Transcribe | D. Hybrid |
|---|---|---|---|---|
| Measured Vietnamese WER | No | 5.76% VIVOS-50 (clean read speech) | No | ASR as in B |
| Variable cost | ~0.09 USD/h (estimate) | No API fee | 0.36 / ~0.60 USD/h | LLM per text token |
| Fixed cost | Low | GPU server + operations | Low | Server + operations |
| Audio leaves infrastructure | Yes | No | Yes | No |
| Native streaming | No (chunks) | No (chunked/buffered) | Yes | No (chunked/buffered) |
| Team skills needed | API integration | GPU operations, MLOps | AWS integration | Both |
| Main risk | Hallucination, rate limits, quality unmeasured | Operations, classroom quality unmeasured | Cost, quality unmeasured | Complexity |

### What to do before deciding {#case-next-steps}

1. **Collect 1–2 hours of real classroom audio with consent** and write reference transcripts (and RTTM if diarization matters). This is the only measure that reflects the real problem [ref:project-report].
2. **Run B3**: Parakeet vs Gemini (10 s chunks and silence-aligned cuts) vs Transcribe on that same audio — needs an API key and AWS credentials.
3. **Measure Gemini's real token usage** to replace the output assumption.
4. **Estimate real load**: concurrent recording classrooms, audio hours per month → capacity and cost with the concurrency and cost calculators.
5. **Review legal basis and consent** for every data flow that goes to the cloud.

A low-risk change that can be made now, independent of the vendor: **drop fixed 10 s cuts** and switch to silence-aligned cuts.

## Deep dive {#deep-dive}

### Capacity planning from measurements {#capacity-planning}

::: technical
Let $L$ be the number of concurrent live streams, $c$ the chunk length and $t$ the processing time of one chunk. A single sequential worker keeps up if total processing time within one chunk period does not exceed the chunk length:

$$
\rho = \frac{L \cdot t}{c} < 1
$$

$\rho$ is the utilisation. As $\rho \to 1$, queueing and latency grow very quickly; with $\rho > 1$, the backlog grows without bound. With B6 measurements (CPU, $c = 10$ s, $t \approx 0.95$ s, only 3 samples) the theoretical limit is $L < 10.5$; with B1's CPU RTF (0.151) it is $L < 6.6$ — the two differ because the measurement conditions differ (10 s chunks versus short ~4 s utterances, very few samples). Design for $\rho \le 0.7$ to leave headroom for variance and keep P95 from degrading.

On the GPU (RTF 0.034 on short utterances), $1/0.034 \approx 29$ theoretical streams per instance — but this number comes from a laptop RTX 3050 Ti and has **not** been verified with several parallel live sessions (the report lists it as NOT VERIFIED).

Perceived latency in chunked live mode:

$$
\text{latency}_{\text{last word of a chunk}} \approx c + w_{\text{queue}} + t
$$

With $c = 10$ s, the first word of a chunk can wait almost 11 seconds before it appears — a limit of the chunk-based architecture, not of model speed. Reducing it requires shorter chunks (at the cost of more boundary errors — B5: 12.88% at 5 s), partial results (buffered streaming) or native streaming.
:::

### Trade-off: short chunks, long chunks and silence-aligned cuts {#chunk-tradeoff}

| Chunking (B5, Parakeet GPU) | WER | RTF | Architectural consequence |
|---|---|---|---|
| Fixed 5 s | 12.88% | 0.026 | Lower live latency, more boundary errors, twice as many requests (cloud: twice the prompt overhead) |
| Fixed 10 s | 11.58% | 0.013 | Phase-1 style baseline |
| VAD 10 s | 7.84% | 0.016 | Same target latency, clearly fewer errors |
| Fixed 30 s | 9.88% | 0.008 | Fewer boundary errors but ~30 s live latency |

A textbook case of an architectural decision affecting quality more than a model change does.

### Hybrid done right {#hybrid-done-right}

::: technical
- **A clear data boundary**: exactly one place (Java) is allowed to send data to the cloud, with a per-lesson consent flag and an audit log.
- **Provider abstraction on both layers**: in Python for ASR (like `STTProvider`), in Java or Python for the summarisation LLM — so replacing Gemini with Bedrock does not affect business logic.
- **Graceful degradation**: cloud LLM down → the transcript is still delivered and the summary moves to "retry pending"; GPU overloaded → jobs queue with an expected-time notice, audio is never silently dropped.
- **End-to-end idempotency**: key by (lesson, audio segment) so a retry at any layer never creates duplicate transcripts.
:::

## Advantages {#advantages}

- **Provider abstraction** lets you benchmark and swap vendors without touching the pipeline or the UI.
- **Async jobs + bounded worker pools** keep the backend responsive under heavy inference.
- **Separating Java and Python** lets each side use its strongest ecosystem and isolates failures.
- **Hybrid** keeps sensitive audio in-house while still using a strong LLM on text.
- **Real measurements** (RTF, VRAM, WER) turn architecture debates into arithmetic.

## Limitations {#limitations}

- The lab is a **single-process modular monolith**: no database, Redis, external queue or tracing — not directly usable as multi-user production.
- Performance numbers come from **one laptop** (RTX 3050 Ti 4 GB, Windows); real servers must be measured again.
- Docker, WSL2, several parallel live sessions and 60-minute audio are **not verified**.
- Gemini, Amazon Transcribe and cloud summarisation have **not run** — there is no data for any comparison with them.
- Self-hosting needs GPU operations skills the team may not have yet.

## Common misconceptions {#misconceptions}

| Misconception | Reality |
|---|---|
| "Self-hosting is free" | No API fee, but servers, power, operations and engineering time |
| "Cloud is always cheaper" | Cheaper at low usage; at high usage, self-hosting's fixed cost can be lower per audio hour |
| "Sending more concurrent requests is faster" | One model instance mostly queues them; you need batching or more instances |
| "A better model is the only way to improve quality" | Changing only the chunking reduced WER by about a third, relatively (B5) |
| "Put the API key in the frontend for convenience" | Anyone with DevTools can take it |
| "The more retries the better" | Unbounded retries without jitter pile load onto a failing service; non-idempotent retries create duplicates |
| "Small RTF means live is nearly instant" | Chunk-based live always waits at least one chunk length |
| "Hybrid makes data completely safe" | Text sent to an LLM can still contain personal data |

## In the Speech AI Benchmark Lab {#in-this-lab}

- **[Model Management](/models)**: the model lifecycle (Download, Load, Reload, Unload, Check); only one local model on the GPU at a time; the cloud Check never runs paid inference.
- **[Benchmark](/benchmark)**: the "+ Trí Đức Phase-1 style (Gemini, 10 s chunks)" button runs the baseline once an API key is available; compare Parakeet, Gemini and Transcribe on the same classroom audio (once permitted data exists).
- **"Cost estimate" tab** and the [calculators](/knowledge/tools) `concurrency` and `cost`: capacity and cost planning from measured RTF.
- **[Settings](/settings)**: secrets only show set/unset; `MAX_INFERENCE_WORKERS`, `MAX_CLOUD_WORKERS`, `LOCAL_GPU_EXCLUSIVE`, `LIVE_CHUNK_SECONDS`, `STORAGE_LIMIT_GB` are configured in the backend.
- **[Live Transcription](/live)**: 10 s chunks by default — experience first-hand the latency limit analysed above.
- **[Summarization](/summary)**: the "cloud summarisation" piece of the hybrid architecture (Gemini or Bedrock, confirmation required).

Further reading: [AI Benchmark & Evaluation](/knowledge/benchmark-evaluation) for how to measure; [Hardware & infrastructure](/knowledge/hardware-infrastructure) for CPU/GPU/VRAM; the [Gemini](/knowledge/gemini-multimodal) and [AWS](/knowledge/aws-speech-genai) chapters for service details; the [AWS setup](/guide/setup-aws) and [Gemini setup](/guide/setup-gemini) guides to obtain credentials for B3.
