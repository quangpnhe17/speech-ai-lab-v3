---
title: Thiết kế và triển khai hệ thống AI thực tế
description: Từ mô hình đến hệ thống chạy thật: self-host, cloud, hybrid, model serving, provider abstraction, tích hợp Java Spring Boot với Python AI service, độ tin cậy, quyền riêng tư, chi phí — và phân tích các lựa chọn Speech-to-Text cho Trí Đức.
---

## Tổng quan {#overview}

Một mô hình AI chạy tốt trong notebook mới chỉ là 20% của bài toán. 80% còn lại là **hệ thống**: nhận audio từ trình duyệt, xếp hàng công việc, nạp và giải phóng mô hình, xử lý lỗi mạng và giới hạn tần suất của API cloud, lưu trữ an toàn dữ liệu nhạy cảm, đo lường, triển khai và trả tiền cho tất cả những thứ đó.

Chương này đi qua các quyết định kiến trúc của một hệ thống Speech AI ứng dụng, dùng chính Speech AI Benchmark Lab làm ví dụ (code thật, có đường dẫn), sau đó áp dụng vào **case study Speech-to-Text của dự án Trí Đức**: giữ Gemini, chuyển sang Parakeet tự host, dùng Amazon Transcribe, hay kiến trúc hybrid.

::: warning Chưa có giải pháp cuối cùng
Chương này **không** chọn giải pháp cho Trí Đức. Gemini và Amazon Transcribe **chưa được benchmark** trong lab (không có credentials), và **chưa có audio lớp học thật kèm văn bản chuẩn** nào được đánh giá. Mọi so sánh chất lượng giữa các phương án vì vậy còn để ngỏ. Phần case study trình bày các phương án, trade-off và dữ liệu còn thiếu để ra quyết định.
:::

## Công nghệ giải quyết vấn đề gì? {#problem}

Các câu hỏi một kiến trúc AI ứng dụng phải trả lời:

| Câu hỏi | Ví dụ trong Speech AI |
|---|---|
| Mô hình chạy ở đâu? | Máy chủ của mình (self-host), dịch vụ cloud, hay cả hai |
| Ai gọi mô hình, gọi thế nào? | Backend Java gọi Python qua REST; trình duyệt đẩy audio qua WebSocket |
| Việc nặng chạy ở đâu để không làm treo hệ thống? | Worker pool, hàng đợi job |
| Khi lỗi thì sao? | Timeout, retry có backoff, idempotency, trạng thái job "interrupted" |
| Đổi nhà cung cấp có phải viết lại hệ thống? | Provider abstraction + registry |
| Dữ liệu học sinh được bảo vệ ra sao? | Đồng ý, lưu giữ có thời hạn, không gửi ra cloud khi chưa được phép |
| Tốn bao nhiêu và mở rộng thế nào? | RTF → năng lực → số GPU → chi phí mỗi giờ audio |

## Giải thích đơn giản {#simple}

::: basic
Hãy coi hệ thống AI như một **nhà hàng**:

- **Mô hình AI** là đầu bếp. Có đầu bếp nhà mình (**self-host**: trả lương cố định dù vắng khách) và đầu bếp thuê ngoài theo món (**cloud API**: trả tiền theo từng đĩa, không phải nuôi bếp).
- **Hybrid** là kết hợp: món chính nấu tại bếp nhà, món tráng miệng đặt ngoài.
- **Hàng đợi job** là phiếu gọi món treo trên bếp. Khách không đứng chờ ở cửa bếp; họ nhận số phiếu và được báo khi món xong (đó là mẫu **async job**).
- **Provider abstraction** là thực đơn chuẩn: quầy phục vụ chỉ cần biết "một phần phở", không cần biết đầu bếp nào nấu. Đổi đầu bếp không phải in lại thực đơn.
- **Retry có backoff**: gọi điện cho nhà cung cấp không được thì chờ một lúc rồi gọi lại, mỗi lần chờ lâu hơn, và có giới hạn số lần.
- **Bảo mật**: chìa khoá kho (API key) chỉ nằm ở bếp (backend), không bao giờ đưa cho khách (trình duyệt).

Với Trí Đức, câu hỏi lớn là: nên "thuê bếp ngoài" (Gemini, Amazon Transcribe) hay "tự nấu" (Parakeet trên máy chủ riêng), hay kết hợp — và quyết định phải dựa trên **chất lượng đo được trên audio lớp học thật**, chi phí và quy định về dữ liệu học sinh.
:::

::: basic
Một số từ viết tắt dùng trong chương:

- **ASR / STT**: nhận diện giọng nói thành văn bản.
- **API**: giao diện để chương trình này gọi chương trình khác.
- **REST**: kiểu API gửi yêu cầu – nhận phản hồi qua HTTP.
- **WebSocket**: kết nối hai chiều giữ mở liên tục, phù hợp để đẩy audio và nhận kết quả từng phần.
- **GPU / VRAM**: card đồ hoạ và bộ nhớ riêng của nó, nơi mô hình lớn chạy nhanh.
- **RTF**: thời gian xử lý chia cho độ dài audio (xem [chương 11](/knowledge/benchmark-evaluation#latency-rtf)).
:::

## Kiến trúc {#architecture}

### Self-hosted, cloud và hybrid {#deployment-models}

```mermaid
flowchart LR
    subgraph SH["Self-hosted"]
        B1["Trình duyệt"] --> J1["Backend nghiệp vụ"]
        J1 --> P1["Python AI service"]
        P1 --> G1["GPU: Parakeet"]
    end
    subgraph CL["Cloud"]
        B2["Trình duyệt"] --> J2["Backend nghiệp vụ"]
        J2 --> C2["API cloud: Gemini / Transcribe"]
    end
    subgraph HY["Hybrid"]
        B3["Trình duyệt"] --> J3["Backend nghiệp vụ"]
        J3 --> P3["Python AI service: ASR local"]
        J3 --> C3["LLM cloud: chỉ nhận văn bản để tóm tắt"]
    end
```

| Tiêu chí | Self-hosted | Cloud API | Hybrid |
|---|---|---|---|
| Chi phí | Cố định theo tháng (máy chủ, vận hành) | Theo mức dùng | Kết hợp |
| Dữ liệu rời khỏi hạ tầng | Không | Audio gửi đi | Chỉ phần gửi cloud (ví dụ văn bản) |
| Vận hành | Tự lo GPU, cập nhật, giám sát | Nhà cung cấp lo | Cả hai |
| Mở rộng đột biến | Giới hạn bởi số GPU | Gần như tức thì, có rate limit | Tuỳ phần |
| Kiểm soát mô hình | Toàn quyền (phiên bản, cấu hình) | Mô hình có thể đổi phiên bản | Tuỳ phần |
| Tính năng sẵn có | Phải tự ghép (diarization, tóm tắt) | Thường đầy đủ hơn | Chọn phần tốt nhất từng bên |

### Kiến trúc của lab {#lab-architecture}

Lab là một **modular monolith**: một process FastAPI, các module tách theo trách nhiệm, không database, Redis hay queue ngoài (ADR-3, ADR-4) [ref:project-design]. Đây là lựa chọn phù hợp cho một công cụ đo trên một máy, **không** phải bản thiết kế cho production nhiều người dùng.

```mermaid
flowchart TD
    UI["Vue 3 frontend"] -->|"REST /api/*"| API["FastAPI routers"]
    UI -->|"WS /ws/recordings"| REC["RecordingSession live"]
    API --> JM["JobManager"]
    JM --> LP["Pool local: 1 worker"]
    JM --> CP["Pool cloud: 4 worker"]
    LP --> REG["Provider registry"]
    CP --> REG
    REG --> PK["Parakeet / PhoWhisper local"]
    REG --> GM["Gemini / AWS cloud"]
    JM -->|"WS /ws/jobs/id"| UI
    JM --> FS["Filesystem data/: job.json, kết quả"]
    REC --> FS
```

## Cơ chế hoạt động {#how-it-works}

### AI inference service và model serving {#inference-service}

**Inference service** là dịch vụ nhận dữ liệu đầu vào và trả kết quả của mô hình. **Model serving** là phần hạ tầng bên trong nó: nạp mô hình lên thiết bị, giữ trong bộ nhớ, nhận request, gom batch, phân phối lên GPU.

Có hai cách phổ biến:

- **Tự viết service** bằng FastAPI quanh thư viện mô hình (NeMo, transformers) — đơn giản, kiểm soát hết, như lab đang làm.
- **Dùng inference server chuyên dụng** như NVIDIA Triton: hỗ trợ **dynamic batching** (tự gom các request thành batch) và **instance groups** (chạy nhiều instance của mô hình để xử lý request song song; mặc định một instance mỗi GPU, có thể đặt nhiều instance trên mỗi GPU) [ref:triton-model-config].

Với tiếng Việt và Parakeet (định dạng `.nemo`), tự viết service quanh NeMo là con đường ngắn nhất; chuyển sang Triton là tối ưu hoá về sau khi đã có tải thật để đo.

### Provider abstraction {#provider-abstraction}

Mọi nhà cung cấp STT trong lab cùng tuân theo một hợp đồng. Trích từ `backend/app/providers/stt/base.py` [ref:project-stt-base]:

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

Ba điểm thiết kế đáng chú ý:

1. **`Capabilities` khai báo khả năng** thay vì giả định: `native_streaming`, `word_timestamps`, `diarization`, `punctuation`, `cpu`, `gpu`, `precisions`, `max_request_seconds`… Pipeline tự thích nghi, ví dụ chỉ ghép chunk theo timestamp từ khi provider có `word_timestamps`. Parakeet khai báo `native_streaming=False, buffered_streaming=True`; Gemini ghi chú "Output is generative: may paraphrase/hallucinate"; Amazon Transcribe streaming là provider duy nhất có `native_streaming=True`.
2. **`STTResult.usage`** trả về usage đo được (`api_calls`, `input_tokens`, `output_tokens`, `billed_seconds`) — chi phí được tính từ usage thật, không ước đoán.
3. **`health_check` không bao giờ chạy inference có phí** — nút "Kiểm tra" trên màn hình Quản lý mô hình an toàn với dịch vụ cloud.

`transcribe` là hàm đồng bộ và **luôn chạy trong worker thread**, không bao giờ trên event loop của FastAPI.

### Model registry, vòng đời và cache mô hình {#model-registry}

`backend/app/providers/registry.py` giữ **một instance cho mỗi provider**, khởi tạo lười (`@lru_cache`), **không nạp mô hình nào lúc khởi động** [ref:project-registry]. Thêm provider = viết class và thêm vào `_build_stt()`, không sửa pipeline; giao diện tự đọc danh sách từ `/api/models`.

Vòng đời một mô hình local:

```mermaid
flowchart LR
    A["Chưa tải"] -->|"Tải mô hình"| B["Có trên đĩa"]
    B -->|"Nạp: ensure_loaded"| C["Trong RAM/VRAM"]
    C -->|"Giải phóng: unload + empty_cache"| B
    C -->|"Nạp lại"| C
    C -->|"Mô hình local khác cần GPU"| B
```

- **Cache trên đĩa**: checkpoint tải một lần vào `MODELS_DIR` / `HF_HOME` (Parakeet `.nemo` 2,44 GB).
- **Cache trong bộ nhớ**: mô hình đã nạp được giữ để các request sau là warm inference.
- **Chính sách GPU độc quyền**: với `LOCAL_GPU_EXCLUSIVE=true` (mặc định), trước khi một mô hình local nạp lên CUDA, `make_room_on_gpu` unload mọi mô hình local khác đang ở CUDA. Lý do được ghi trong code: Parakeet + PhoWhisper + Sortformer = 3,9 GB trên GPU 4 GB gây OOM hoặc phân trang WDDM âm thầm làm sai lệch số đo; báo cáo ghi PhoWhisper chậm tới ~40 s/câu trong tình huống đó [ref:project-registry] [ref:project-report].

### Python AI service với FastAPI {#fastapi-service}

FastAPI có `BackgroundTasks` để chạy việc **sau khi** trả response, nhưng tài liệu chính thức nói rõ: với tính toán nặng không cần chia sẻ bộ nhớ với app, nên dùng công cụ lớn hơn như Celery (cần hàng đợi như RabbitMQ hoặc Redis, nhưng chạy được trên nhiều process và nhiều máy chủ) [ref:fastapi-background]. Inference mô hình là việc nặng, nên lab dùng một **JobManager** riêng với **thread pool có giới hạn** [ref:project-jobs]:

- Pool `local`: `MAX_INFERENCE_WORKERS` (mặc định 1) — mô hình local không tranh CPU/GPU.
- Pool `cloud`: `MAX_CLOUD_WORKERS` (mặc định 4) — gọi API là việc chờ I/O.
- Tiến độ chỉ do chính task báo (`job.report(done, total, message)`) — không có tiến độ giả.
- Huỷ hợp tác qua `CancelToken`, kiểm tra giữa các chunk.
- Trạng thái lưu ở `data/jobs/{id}/job.json`; khi backend khởi động lại, job đang chạy được đánh dấu `interrupted`.
- Trạng thái job được đẩy qua WebSocket `/ws/jobs/{id}`; frontend có polling dự phòng.

FastAPI khai báo WebSocket bằng `@app.websocket(path)`, gọi `await websocket.accept()`, nhận/gửi trong vòng lặp và bắt `WebSocketDisconnect` khi client đóng kết nối. Tài liệu cũng cảnh báo cách giữ danh sách kết nối trong bộ nhớ chỉ đúng với **một process** [ref:fastapi-websockets] — một điểm cần nhớ khi mở rộng ngang.

::: technical
Mẫu **async job** tối thiểu cho một Python AI service tách riêng (ví dụ minh hoạ, không phải code của lab — lab dùng `JobManager.submit` và `/ws/jobs/{id}` tương đương):

```python
# VÍ DỤ MINH HOẠ — không phải code của dự án
import uuid
from concurrent.futures import ThreadPoolExecutor
from fastapi import FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect

app = FastAPI()
gpu_pool = ThreadPoolExecutor(max_workers=1)      # một mô hình, một GPU, một worker
jobs: dict[str, dict] = {}                        # production: Redis / database
idem: dict[str, str] = {}                         # Idempotency-Key -> job_id

def run_asr(job_id: str, audio_uri: str) -> None:
    jobs[job_id]["status"] = "running"
    try:
        text = transcribe_with_loaded_model(audio_uri)   # gọi provider.transcribe(...)
        jobs[job_id].update(status="completed", text=text)
    except Exception as e:                               # lỗi được ghi, không nuốt
        jobs[job_id].update(status="failed", error=str(e)[:400])

@app.post("/v1/transcriptions", status_code=202)
def submit(body: dict, idempotency_key: str = Header(...)):
    if idempotency_key in idem:                    # Java gửi lại sau timeout → trả job cũ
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

Điểm cốt lõi: endpoint trả **202 Accepted** ngay với `job_id`; việc nặng nằm trong pool có giới hạn; client hỏi trạng thái hoặc nghe WebSocket. Bộ nhớ `jobs`/`idem` trong process chỉ đủ cho một instance — chạy nhiều instance cần lưu trạng thái ở Redis hoặc database.
:::

### Tích hợp Java Spring Boot {#java-integration}

Mô hình phổ biến cho Trí Đức: **Java xử lý nghiệp vụ, Python xử lý AI**. Java (Spring Boot) giữ người dùng, phân quyền, lớp học, buổi học, lưu trữ, WebSocket với trình duyệt; Python giữ mô hình và GPU.

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant J as Spring Boot
    participant S as Object storage
    participant P as Python AI service
    B->>J: WebSocket: khung PCM 16 kHz
    J->>S: ghi audio xuống lưu trữ bền vững
    J->>P: POST /v1/transcriptions + Idempotency-Key
    P-->>J: 202 Accepted, job_id
    P->>S: đọc audio
    P->>P: worker GPU: ASR
    P-->>J: trạng thái hoặc callback khi xong
    J->>J: lưu transcript, gắn với buổi học
    J-->>B: WebSocket: transcript
```

Nguyên tắc tích hợp:

| Vấn đề | Cách làm |
|---|---|
| REST cho job | Java gửi yêu cầu, nhận `job_id` ngay (202), không giữ HTTP connection chờ inference |
| WebSocket/streaming | Trình duyệt ↔ Java cho trải nghiệm live; Java ↔ Python có thể dùng WebSocket riêng nếu cần partial result, hoặc gửi từng chunk như job ngắn |
| Timeout | Timeout kết nối và timeout phản hồi ngắn cho lệnh submit; thời gian xử lý dài được theo dõi qua trạng thái job, không qua timeout HTTP |
| Idempotency | Mỗi yêu cầu mang `Idempotency-Key` (UUID); gửi lại sau timeout không tạo job trùng. IETF đang chuẩn hoá header này (Internet-Draft, chưa phải RFC) [ref:ietf-idempotency-key] |
| Retry | Chỉ retry lỗi tạm thời (5xx, timeout, 429) với backoff; không retry lỗi 4xx do dữ liệu sai |
| Hợp đồng dữ liệu | Schema rõ ràng (OpenAPI); Java không phụ thuộc chi tiết mô hình |

Spring `WebClient` là HTTP client không chặn (non-blocking), API dạng fluent dựa trên Reactor [ref:spring-webclient]. Timeout kết nối cấu hình qua `ChannelOption.CONNECT_TIMEOUT_MILLIS`, timeout phản hồi qua `HttpClient.create().responseTimeout(...)` của Reactor Netty [ref:spring-webclient-config].

::: technical
```java
// VÍ DỤ MINH HOẠ — không phải code của dự án; endpoint và DTO là giả định
@Service
public class SpeechJobClient {

    private final WebClient ai;

    public SpeechJobClient(WebClient.Builder builder) {
        HttpClient http = HttpClient.create()
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
                .responseTimeout(Duration.ofSeconds(10));     // chỉ cho lệnh submit/status
        this.ai = builder.baseUrl("http://ai-service:8000")    // mạng nội bộ, không public
                .clientConnector(new ReactorClientHttpConnector(http))
                .build();
    }

    /** Gửi job; requestId được tạo một lần và lưu cùng buổi học để gửi lại an toàn. */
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

Retry ở đây an toàn **chỉ vì** có `Idempotency-Key`: nếu lần gửi đầu đã tạo job nhưng phản hồi bị mất, lần gửi lại nhận về cùng `job_id`.
:::

### Worker và cô lập tài nguyên {#workers-isolation}

- **Tách pool theo loại việc**: inference local (CPU/GPU-bound) và gọi cloud (I/O-bound) có pool riêng để một loại không chặn loại kia (ADR-4) [ref:project-design].
- **Một mô hình mỗi GPU trên GPU nhỏ**: tránh tràn VRAM và phân trang.
- **Giới hạn luồng CPU**: `TORCH_NUM_THREADS` để một process PyTorch không chiếm hết core khi chạy chung với dịch vụ khác.
- **Ở production**: mỗi mô hình một container/process với giới hạn CPU, RAM và một GPU được gán riêng; Java backend và AI service ở các tiến trình khác nhau để sự cố mô hình (OOM, treo CUDA) không kéo sập nghiệp vụ.

### Xử lý lỗi và retry {#error-handling}

Retry của provider Gemini trong lab là ví dụ thật về **bounded retry với exponential backoff + jitter**, trích từ `backend/app/providers/stt/gemini.py` [ref:project-gemini]:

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

Thời gian chờ là $\min(30,\ 2^{n} + \text{jitter})$ giây với jitter ngẫu nhiên trong [0, 1); số lần thử tối đa theo `GEMINI_MAX_RETRIES` (mặc định 3), timeout mỗi request theo `GEMINI_TIMEOUT_SECONDS` (mặc định 120). Jitter làm các client không cùng retry một lúc. Lỗi được phân loại: 429 → `rate_limited`, còn lại → `provider_error` (HTTP 502), và **không bao giờ** trả transcript rỗng như thể thành công.

Các lớp phòng thủ khác trong lab: target cloud trả **412 `cloud_confirmation_required`** nếu chưa xác nhận chi phí; job bị huỷ giữa chừng vẫn lưu kết quả một phần; job đang chạy khi backend tắt được đánh dấu `interrupted` thay vì treo mãi ở "running".

### Observability: metrics, logs, traces {#observability}

Sách SRE của Google đề xuất bốn "tín hiệu vàng": **latency, traffic, errors, saturation**; theo dõi cả latency của request lỗi và dùng percentile cao (như P99) trong cửa sổ ngắn làm tín hiệu sớm của bão hoà [ref:sre-monitoring].

| Loại | Với Speech AI nên có |
|---|---|
| Metrics | RTF, latency P50/P95 mỗi chunk, độ dài hàng đợi, backlog live, VRAM/GPU util, tỉ lệ lỗi theo provider, số 429, token và giây audio bị tính phí |
| Logs | Mỗi job: id, provider, model + phiên bản, thiết bị, thời gian, lỗi — **không** ghi nội dung transcript hay audio vào log |
| Traces | Một trace id đi xuyên trình duyệt → Java → Python → provider để biết chậm ở đâu |
| Chất lượng | WER định kỳ trên một tập kiểm tra cố định (có đồng ý) để phát hiện chất lượng trôi khi đổi mô hình hoặc nhà cung cấp đổi phiên bản |

Lab hiện ghi metrics theo từng job/benchmark ra file JSON và hiển thị ở "Chi tiết kỹ thuật"; không có hệ thống tracing phân tán.

### Lưu trữ audio {#audio-persistence}

ADR-7 của lab: audio live được **ghi xuống đĩa trước** khi vào hàng đợi inference; hàng đợi chỉ chứa mô tả đoạn (offset), không giữ audio trong RAM. Khi inference chậm hơn tốc độ nói, hệ thống tạo **backlog** chứ không bỏ audio [ref:project-design]. Kết quả đo: phiên live E2E có 0 khoảng trống sequence và 0 audio bị mất [ref:project-report].

Nguyên tắc cho production: lưu bản gốc và bản chuẩn hoá 16 kHz, gắn metadata (buổi học, thời điểm, đồng ý, hạn xoá), lưu trên object storage có mã hoá; transcript lưu ở database nghiệp vụ.

### Quyền riêng tư dữ liệu {#data-privacy}

Audio lớp học chứa giọng nói của **học sinh** — nhiều em là trẻ vị thành niên — và có thể chứa tên, thông tin cá nhân, nội dung nhạy cảm.

| Nguyên tắc | Áp dụng |
|---|---|
| Đồng ý | Có sự đồng ý rõ ràng của giáo viên, học sinh và phụ huynh (khi cần) trước khi ghi âm và trước khi dùng audio để benchmark |
| Tối thiểu hoá | Chỉ ghi khi cần; chỉ gửi ra ngoài phần cần thiết (ví dụ văn bản thay vì audio) |
| Giới hạn lưu giữ | Đặt thời hạn xoá audio và transcript; lab có `STORAGE_LIMIT_GB` và API dọn dẹp theo ngày |
| Cloud có kiểm soát | Lab không gửi audio ra cloud nếu chưa chọn provider cloud **và** xác nhận (ADR-9); với AWS chỉ xoá S3 object/Transcribe job do chính lab tạo (`AWS_CLEANUP`) |
| Điều khoản nhà cung cấp | Kiểm tra điều khoản sử dụng dữ liệu, vùng lưu trữ và thời gian lưu của từng dịch vụ cloud trước khi gửi dữ liệu học sinh |
| Pháp lý | Tuân thủ quy định bảo vệ dữ liệu cá nhân hiện hành; chương này không phải tư vấn pháp lý |

`docs/BENCHMARK_PLAN.md` ghi rõ: **không** dùng dữ liệu học sinh hoặc dữ liệu nội bộ gửi sang cloud khi chưa có quyền.

### Bảo mật {#security}

- **Secret chỉ ở backend**: `GEMINI_API_KEY`, AWS credentials, `HF_TOKEN` nằm trong `.env`/biến môi trường của backend. API cài đặt chỉ trả **đã đặt / chưa đặt**, không bao giờ trả giá trị; trình duyệt không bao giờ thấy key. Đưa API key vào frontend nghĩa là ai mở DevTools cũng lấy được.
- **AI service không public**: chỉ backend Java gọi được (mạng nội bộ, xác thực service-to-service).
- **Kiểm tra đầu vào**: giới hạn dung lượng upload (`MAX_UPLOAD_MB`, mặc định 500) và thời lượng (`MAX_AUDIO_MINUTES`, mặc định 120); kiểm tra file bằng ffprobe; ID dạng UUID được validate để chống path traversal; tên file được làm sạch.
- **IAM tối thiểu** cho cloud: quyền chỉ trên bucket/prefix cần dùng.

### Triển khai {#deployment}

Lab đã kiểm chứng chạy **native trên Windows 11** với Python 3.11, torch 2.8.0+cu126, NeMo 2.6.2; Docker và WSL2 **chưa được kiểm chứng** [ref:project-report]. Với production, các điểm cần quyết định:

- **Ghim phiên bản** torch/CUDA/NeMo/driver và checkpoint (ADR-1, ADR-2) — xung đột phiên bản là rủi ro số một.
- **Container hoá** AI service với image có CUDA runtime; checkpoint mount từ volume hoặc tải lúc khởi động có cache.
- **Readiness**: dịch vụ chỉ nhận traffic sau khi nạp mô hình và chạy warm-up (cold start CPU đo được 50,9 s lần đầu, GPU 11,4 s).
- **Rolling update** khi đổi mô hình; chạy benchmark hồi quy trên tập kiểm tra cố định trước khi chuyển traffic.

### Khả năng mở rộng {#scalability}

```mermaid
flowchart LR
    LB["Java backend / hàng đợi job"] --> W1["AI worker 1 - GPU 0"]
    LB --> W2["AI worker 2 - GPU 1"]
    LB --> W3["AI worker N - GPU N"]
    W1 --> M1["1 instance Parakeet"]
    W2 --> M2["1 instance Parakeet"]
    W3 --> M3["1 instance Parakeet"]
```

- **Một instance mô hình mỗi GPU** (nhất là GPU nhỏ) là điểm khởi đầu an toàn; mở rộng ngang bằng cách thêm worker/GPU phía sau hàng đợi.
- **Concurrency không tự tăng throughput**: benchmark B8 cho thấy 4 request đồng thời vào một instance CPU chủ yếu làm tăng latency (mean 1,84–2,02 s mỗi request) [ref:project-report]. Cần **batching** hoặc **nhiều instance**.
- **Batching** tăng throughput nhưng tăng latency của request phải chờ gom batch — phù hợp xử lý file hơn live.
- **Năng lực lý thuyết** của một worker live ≈ $\lfloor 1/\text{RTF} \rfloor$ luồng thời gian thực (chưa tính hàng đợi) — `cost.py` dùng đúng công thức này cho `capacity_note`.

```calculator
concurrency
```

### Tối ưu chi phí {#cost-optimization}

| Biện pháp | Tác dụng |
|---|---|
| Bỏ qua chunk im lặng | Lab không gọi provider cho chunk im lặng → không tốn phí cloud, không tốn GPU |
| Chunk cắt tại khoảng lặng thay vì cắt cứng | Cải thiện WER mà không tăng chi phí (B5) |
| Chọn đúng chế độ | Batch rẻ hơn streaming (Transcribe: 0,36 so với 0,60 USD/giờ audio theo bảng giá dự án) |
| Gửi văn bản thay vì audio cho LLM | Tóm tắt trên transcript tốn ít token hơn nhiều so với gửi audio |
| Tăng utilization máy tự host | Chi phí cố định chia cho nhiều giờ audio hơn |
| Đo token thật | Thay giả định output token bằng usage đo được trước khi lập ngân sách |

### Lựa chọn mô hình {#model-selection}

Quy trình đề xuất, theo thứ tự:

1. **Ràng buộc cứng**: ngôn ngữ (vi-VN), dữ liệu có được rời hạ tầng không, latency live tối đa, ngân sách.
2. **Lọc theo khả năng** (`Capabilities`): native streaming? word timestamps? diarization? dấu câu?
3. **Benchmark trên dữ liệu đại diện** có văn bản chuẩn và đồng ý: WER normalized + strict, S/D/I, RTF, P95 ([chương 11](/knowledge/benchmark-evaluation)).
4. **Chi phí tổng** ở mức sử dụng dự kiến, gồm vận hành.
5. **Rủi ro vận hành**: phụ thuộc nhà cung cấp, đổi phiên bản mô hình, rate limit, giấy phép mô hình.

## Ví dụ thực tế: case study Speech-to-Text Trí Đức {#example}

### Bối cảnh {#case-context}

Trí Đức giai đoạn 1 (Vue + Spring Boot + WebSocket + Gemini) cắt audio thành đoạn cố định 10 giây và gửi từng đoạn cho Gemini; chất lượng tiếng Việt chưa tốt [ref:project-design]. Tài liệu báo cáo gốc của Trí Đức không có trong workspace, nên lab chỉ **tái tạo gần đúng** baseline: nút "+ Trí Đức Phase-1 style (Gemini, 10 s chunks)" trên màn hình [So sánh hiệu năng](/benchmark) thêm target Gemini với chunking `fixed`, 10 giây. Target này **chưa từng chạy** vì thiếu `GEMINI_API_KEY`.

Dữ liệu đã có và chưa có:

| Đã đo (VIVOS — giọng đọc sạch) | Chưa đo |
|---|---|
| Parakeet GPU/CPU: WER 5,76%, RTF 0,034 / 0,151 (B1) | Gemini với chunk 10 s và full file (B3 BLOCKED) |
| Cắt cứng 10 s làm WER tăng từ 7,84% (VAD 10 s) lên 11,58% với Parakeet (B5) | Amazon Transcribe batch/streaming (BLOCKED) |
| Live chunk 10 s trên CPU: latency mỗi chunk mean 0,95 s, n=3 (B6) | Audio lớp học thật có văn bản chuẩn |
| Diarization Sortformer 2 người: DER 8,9% với RTTM gần đúng (B7) | Nhiều phiên live song song, audio 60 phút |

### Phương án A — Giữ Gemini {#option-gemini}

```mermaid
flowchart LR
    B["Trình duyệt"] -->|"WS audio"| J["Spring Boot"]
    J -->|"chunk 10 s hoặc cắt tại khoảng lặng"| G["Gemini API"]
    G --> J
    J -->|"transcript"| B
```

- **Chi phí** (ước tính, Gemini 3.5 Flash-Lite): audio 32 token/giây × 0,30 USD/1 triệu token ≈ 0,035 USD/giờ; cộng output token (giả định) → khoảng **0,09 USD/giờ audio** [ref:gemini-pricing] [ref:gemini-audio] [ref:project-pricing]. Chưa gồm prompt mỗi request và thinking token; chưa đo.
- **Tài nguyên**: không cần GPU; backend chỉ chờ I/O.
- **Chất lượng**: **chưa đo**. Mô hình sinh văn bản có thể diễn đạt lại hoặc "bịa" (lab ghi chú trong `Capabilities`); WER có thể tăng mạnh qua insertions.
- **Cải tiến không cần đổi nhà cung cấp**: cắt tại khoảng lặng thay vì cắt cứng 10 s. Với Parakeet, thay đổi này giảm WER từ 11,58% xuống 7,84% trên VIVOS-long.

::: unverified Lợi ích của chunk cắt tại khoảng lặng với Gemini
Cải thiện của B5 được đo với **Parakeet**. Báo cáo khuyến nghị áp dụng cho cả Gemini, nhưng mức cải thiện với Gemini chưa được đo.
:::

### Phương án B — Chuyển sang Parakeet tự host {#option-parakeet}

```mermaid
flowchart LR
    B["Trình duyệt"] -->|"WS audio"| J["Spring Boot"]
    J -->|"REST job / chunk"| P["Python AI service FastAPI"]
    P --> G["GPU: Parakeet CTC 0.6B vi"]
    P --> J
    J -->|"transcript"| B
```

::: project Số đo Parakeet (VIVOS, laptop RTX 3050 Ti 4 GB)
WER 5,76% (VIVOS-50, khớp số công bố 5,96%); RTF GPU 0,034 (câu ngắn) / 0,0083 (audio 30 phút: 15,0 s); RTF CPU 0,151 / 0,068; VRAM peak ~2,4 GB fp32; cold load GPU 11,4 s. fp16 autocast kém hơn — không dùng [ref:project-report].
:::

- **Chi phí**: không có phí API; chi phí = máy chủ + điện + vận hành. Điểm hoà vốn so với Transcribe batch là $C_{\text{hạ tầng/tháng}} / 0{,}36$ giờ audio/tháng; so với Gemini ước tính là $C_{\text{hạ tầng/tháng}} / 0{,}09$.
- **Tài nguyên**: GPU 4 GB đủ cho một instance fp32; CPU 8 nhân vẫn nhanh hơn thời gian thực ~6–7 lần (lý thuyết, chưa tính hàng đợi).
- **Quyền riêng tư**: audio không rời hạ tầng.
- **Rủi ro**: cần năng lực vận hành GPU; chất lượng trên lớp học thật (nhiều người, ồn, xen tiếng Anh) chưa đo; không có native streaming (live là chunk-based); diarization cần thêm Sortformer (tối đa 4 người nói).

### Phương án C — Amazon Transcribe {#option-transcribe}

```mermaid
flowchart LR
    B["Trình duyệt"] -->|"WS audio"| J["Spring Boot"]
    J -->|"HTTP/2 streaming"| T["Transcribe streaming"]
    J -->|"S3 + batch job"| S["S3 + Transcribe batch"]
    T --> J
    S --> J
    J -->|"transcript"| B
```

::: vendor Amazon Transcribe với tiếng Việt (xác minh 2026-12-09)
vi-VN hỗ trợ **batch và streaming**; chuyển đổi số (transcribing numbers) chỉ ở batch; **không** hỗ trợ custom language model và redaction cho vi-VN [ref:aws-transcribe-languages]. Giá standard ở ap-southeast-1 theo bảng giá dự án: batch 0,36 USD/giờ audio, streaming ~0,60 USD/giờ; tính theo bước 1 giây, không có mức tối thiểu [ref:aws-transcribe-pricing] [ref:project-pricing].
:::

- **Ưu điểm**: native streaming thật (partial/final do dịch vụ trả về); speaker labels; không vận hành GPU.
- **Chi phí**: cao nhất trong các lựa chọn có giá xác minh, tăng tuyến tính theo giờ audio.
- **Chất lượng**: **chưa đo** trong lab.
- **Kiến trúc**: batch cần S3 bucket riêng và có độ trễ hàng đợi job — không phù hợp live; streaming cần đóng stream khi pause để tránh tính phí/timeout.

### Phương án D — Hybrid: ASR local + tóm tắt cloud {#option-hybrid}

```mermaid
flowchart LR
    B["Trình duyệt"] -->|"WS audio"| J["Spring Boot: nghiệp vụ, quyền, lưu trữ"]
    J -->|"REST job"| P["Python AI service"]
    P --> A["Parakeet ASR + Sortformer"]
    P -->|"transcript"| J
    J -->|"chỉ văn bản, sau khi đồng ý"| L["LLM cloud: Gemini hoặc Bedrock Nova Lite"]
    L -->|"tóm tắt có cấu trúc"| J
    J --> B
```

- **Java xử lý nghiệp vụ, Python xử lý AI**: tách vòng đời và tài nguyên — Java không cần CUDA, Python không cần biết lớp học hay phân quyền.
- **Audio không rời hạ tầng**; chỉ transcript (đã có thể lọc thông tin cá nhân) gửi cho LLM để tóm tắt.
- **Chi phí tóm tắt** tính theo token văn bản; ví dụ Nova Lite ở ap-southeast-1: 0,081 USD / 1 triệu token input, 0,324 USD / 1 triệu token output theo bảng giá dự án [ref:project-pricing]. Tóm tắt Gemini/Bedrock **chưa chạy** trong lab.
- **Phức tạp hơn**: hai hệ thống phải vận hành, hai loại sự cố.

### So sánh tổng hợp {#case-comparison}

| Tiêu chí | A. Gemini | B. Parakeet tự host | C. Transcribe | D. Hybrid |
|---|---|---|---|---|
| WER tiếng Việt đã đo | Chưa | 5,76% VIVOS-50 (giọng đọc sạch) | Chưa | ASR như B |
| Chi phí biến đổi | ~0,09 USD/giờ (ước tính) | 0 phí API | 0,36 / ~0,60 USD/giờ | LLM theo token văn bản |
| Chi phí cố định | Thấp | Máy chủ GPU + vận hành | Thấp | Máy chủ + vận hành |
| Audio rời hạ tầng | Có | Không | Có | Không |
| Native streaming | Không (chunk) | Không (chunk/buffered) | Có | Không (chunk/buffered) |
| Năng lực đội cần có | Tích hợp API | Vận hành GPU, MLOps | Tích hợp AWS | Cả hai |
| Rủi ro chính | Hallucination, rate limit, chất lượng chưa đo | Vận hành, chất lượng lớp học chưa đo | Chi phí, chất lượng chưa đo | Độ phức tạp |

### Những gì cần làm trước khi quyết định {#case-next-steps}

1. **Thu 1–2 giờ audio lớp học thật có đồng ý**, viết văn bản chuẩn (và RTTM nếu cần diarization). Đây là thước đo duy nhất phản ánh đúng bài toán [ref:project-report].
2. **Chạy B3**: Parakeet vs Gemini (chunk 10 s và cắt tại khoảng lặng) vs Transcribe trên cùng audio đó — cần API key và AWS credentials.
3. **Đo token thật** của Gemini để thay giả định output.
4. **Ước tính tải thật**: số lớp ghi âm đồng thời, số giờ audio/tháng → năng lực và chi phí bằng công cụ concurrency và cost.
5. **Đánh giá pháp lý và đồng ý** cho từng luồng dữ liệu gửi ra cloud.

Thay đổi rủi ro thấp có thể làm ngay, độc lập với nhà cung cấp: **bỏ cắt cứng 10 s**, chuyển sang cắt tại khoảng lặng.

## Phân tích chuyên sâu {#deep-dive}

### Hoạch định năng lực từ số đo {#capacity-planning}

::: technical
Gọi $L$ là số luồng live đồng thời, $c$ là độ dài chunk, $t$ là thời gian xử lý một chunk. Một worker tuần tự đáp ứng được nếu tổng thời gian xử lý trong một chu kỳ chunk không vượt độ dài chunk:

$$
\rho = \frac{L \cdot t}{c} < 1
$$

$\rho$ là mức sử dụng (utilization). Khi $\rho \to 1$, hàng đợi và latency tăng rất nhanh; khi $\rho > 1$, backlog tăng vô hạn. Với số đo B6 (CPU, $c = 10$ s, $t \approx 0{,}95$ s, chỉ 3 mẫu), giới hạn lý thuyết là $L < 10{,}5$; với RTF B1 trên CPU (0,151) là $L < 6{,}6$ — hai con số khác nhau vì điều kiện đo khác nhau (chunk 10 s so với câu ngắn ~4 s, số mẫu rất ít). Nên thiết kế ở $\rho \le 0{,}7$ để còn dư cho dao động và để P95 không xấu đi.

Với GPU (RTF 0,034 trên câu ngắn), $1/0{,}034 \approx 29$ luồng lý thuyết cho một instance — nhưng đây là số trên laptop RTX 3050 Ti và **chưa** được kiểm chứng với nhiều phiên live song song (báo cáo ghi NOT VERIFIED).

Latency cảm nhận của chế độ live chia chunk:

$$
\text{latency}_{\text{chữ cuối của chunk}} \approx c + w_{\text{hàng đợi}} + t
$$

Với $c = 10$ s, chữ đầu tiên của một chunk có thể phải chờ gần 11 giây mới hiện — đây là giới hạn của kiến trúc chunk-based, không phải của tốc độ mô hình. Muốn giảm cần chunk ngắn hơn (đổi lại WER tăng ở ranh giới — B5: 5 s cho 12,88%), partial result (buffered streaming) hoặc native streaming.
:::

### Trade-off: chunk ngắn, chunk dài và cắt tại khoảng lặng {#chunk-tradeoff}

| Chunking (B5, Parakeet GPU) | WER | RTF | Hệ quả kiến trúc |
|---|---|---|---|
| Fixed 5 s | 12,88% | 0,026 | Latency live thấp hơn, nhiều lỗi ranh giới, gấp đôi số request (cloud: gấp đôi overhead prompt) |
| Fixed 10 s | 11,58% | 0,013 | Baseline kiểu Phase-1 |
| VAD 10 s | 7,84% | 0,016 | Cùng latency mục tiêu, ít lỗi hơn rõ rệt |
| Fixed 30 s | 9,88% | 0,008 | Ít lỗi ranh giới hơn nhưng latency live ~30 s |

Đây là ví dụ điển hình của quyết định kiến trúc ảnh hưởng chất lượng nhiều hơn cả việc đổi mô hình.

### Hybrid đúng cách {#hybrid-done-right}

::: technical
- **Ranh giới dữ liệu rõ ràng**: chỉ đúng một chỗ (Java) được phép gửi dữ liệu ra cloud, có cờ đồng ý theo buổi học và log kiểm toán.
- **Provider abstraction ở cả hai tầng**: phía Python cho ASR (như `STTProvider`), phía Java hoặc Python cho LLM tóm tắt — để thay Gemini bằng Bedrock không ảnh hưởng nghiệp vụ.
- **Hạ cấp có kiểm soát (graceful degradation)**: LLM cloud lỗi → vẫn trả transcript, tóm tắt chuyển sang trạng thái "chờ thử lại"; GPU quá tải → job xếp hàng với thông báo thời gian dự kiến, không âm thầm bỏ audio.
- **Idempotency xuyên suốt**: khoá theo (buổi học, đoạn audio) để retry ở bất kỳ tầng nào cũng không tạo transcript trùng.
:::

## Ưu điểm {#advantages}

- **Provider abstraction** cho phép benchmark và thay nhà cung cấp mà không sửa pipeline hay giao diện.
- **Async job + worker pool có giới hạn** giữ backend phản hồi được khi inference nặng.
- **Tách Java/Python** cho phép mỗi bên dùng hệ sinh thái mạnh nhất và cô lập sự cố.
- **Hybrid** giữ audio nhạy cảm tại chỗ mà vẫn dùng được LLM mạnh cho phần văn bản.
- **Số đo thật** (RTF, VRAM, WER) biến tranh luận kiến trúc thành phép tính.

## Hạn chế {#limitations}

- Lab là **modular monolith một process**: không có database, Redis, queue ngoài, tracing — không trực tiếp dùng làm production nhiều người dùng.
- Số đo hiệu năng từ **một laptop** (RTX 3050 Ti 4 GB, Windows); máy chủ thật cần đo lại.
- Docker, WSL2, nhiều phiên live song song, audio 60 phút **chưa kiểm chứng**.
- Gemini, Amazon Transcribe, tóm tắt cloud **chưa chạy** — mọi so sánh với chúng là chưa có dữ liệu.
- Self-host đòi hỏi năng lực vận hành GPU mà đội có thể chưa có.

## Hiểu nhầm phổ biến {#misconceptions}

| Hiểu nhầm | Thực tế |
|---|---|
| "Self-host là miễn phí" | Không phí API, nhưng có máy chủ, điện, vận hành, thời gian kỹ sư |
| "Cloud luôn rẻ hơn" | Rẻ ở mức dùng thấp; ở mức dùng cao, chi phí cố định của self-host có thể thấp hơn trên mỗi giờ audio |
| "Gửi nhiều request đồng thời sẽ nhanh hơn" | Một instance mô hình chủ yếu xếp hàng; cần batching hoặc thêm instance |
| "Đổi sang mô hình tốt hơn là cách duy nhất tăng chất lượng" | Chỉ đổi cách cắt chunk đã giảm WER ~1/3 tương đối (B5) |
| "Để API key ở frontend cho tiện" | Ai mở DevTools cũng lấy được key |
| "Retry càng nhiều càng tốt" | Retry không giới hạn, không jitter làm quá tải thêm dịch vụ đang lỗi; retry không idempotent tạo dữ liệu trùng |
| "RTF nhỏ nghĩa là live gần như tức thì" | Live chunk-based luôn chờ ít nhất bằng độ dài chunk |
| "Hybrid là an toàn tuyệt đối về dữ liệu" | Văn bản gửi cho LLM vẫn có thể chứa thông tin cá nhân |

## Ứng dụng trong Speech AI Benchmark Lab {#in-this-lab}

- **[Quản lý mô hình AI](/models)**: vòng đời mô hình (Tải mô hình, Nạp, Nạp lại, Giải phóng, Kiểm tra); chỉ một mô hình local trên GPU tại một thời điểm; Kiểm tra cloud không chạy inference có phí.
- **[So sánh hiệu năng](/benchmark)**: nút "+ Trí Đức Phase-1 style (Gemini, 10 s chunks)" để chạy baseline khi có API key; so sánh Parakeet, Gemini, Transcribe trên cùng audio lớp học (khi có dữ liệu được phép).
- **Tab "Ước tính chi phí"** và [công cụ tính](/knowledge/tools) `concurrency`, `cost`: hoạch định năng lực và chi phí từ RTF đo được.
- **[Cài đặt](/settings)**: secret chỉ hiện đã đặt/chưa đặt; `MAX_INFERENCE_WORKERS`, `MAX_CLOUD_WORKERS`, `LOCAL_GPU_EXCLUSIVE`, `LIVE_CHUNK_SECONDS`, `STORAGE_LIMIT_GB` cấu hình ở backend.
- **[Nhận diện trực tiếp](/live)**: chunk-based 10 s mặc định — trải nghiệm trực tiếp giới hạn latency đã phân tích ở trên.
- **[Tóm tắt nội dung](/summary)**: mảnh "cloud summarization" của kiến trúc hybrid (Gemini hoặc Bedrock, cần xác nhận).

Đọc thêm: [Đánh giá và so sánh AI Model](/knowledge/benchmark-evaluation) cho cách đo; [Hạ tầng phần cứng](/knowledge/hardware-infrastructure) cho CPU/GPU/VRAM; các chương [Gemini](/knowledge/gemini-multimodal) và [AWS](/knowledge/aws-speech-genai) cho chi tiết từng dịch vụ; [Hướng dẫn cài đặt AWS](/guide/setup-aws) và [Gemini](/guide/setup-gemini) để có credentials chạy B3.
