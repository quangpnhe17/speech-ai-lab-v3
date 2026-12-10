# Technical Design — Speech AI Benchmark Lab

## 1. Bối cảnh & mục tiêu

Dự án Trí Đức (Vue + Spring Boot + WebSocket + Gemini, chunk 10 s) có chất lượng nhận diện tiếng Việt chưa tốt.
Lab này đo **khách quan** (cùng audio, cùng reference) chất lượng – tốc độ – tài nguyên – chi phí của:
Parakeet CTC 0.6B Vietnamese (self-host) so với Gemini và Amazon Transcribe, và thử diarization + tóm tắt.

Tài liệu `speech-to-text-report.md` **không có** trong workspace → baseline Trí Đức được *tái tạo gần đúng*
(Gemini, chunk cố định 10 s, prompt tự viết) và luôn được gắn nhãn "approximate baseline".

## 2. Kiến trúc tổng thể

```
Browser (Vue 3)                                   Backend (FastAPI, 1 process)
┌──────────────────────────┐   REST /api/*         ┌───────────────────────────────────────────┐
│ Views (10 screens)       │ ───────────────────▶ │ api/ (routers, OpenAPI, error envelope)    │
│ Pinia store              │   WS /ws/jobs/{id}    │ jobs/ JobManager (bounded thread pools)    │
│ useRecorder ─ AudioWorklet│ ◀────────────────── │ recording/ RecordingSession (live)         │
│   mic → sinc resample 16k │   WS /ws/recordings  │ services/ transcription pipeline, cost,    │
│   → PCM16 frames (100 ms) │ ───────────────────▶ │           datasets                         │
└──────────────────────────┘                       │ benchmark/ runner, accuracy (jiwer)        │
                                                   │ providers/ stt · diarization · summary · tts│
                                                   │ audio/ ffmpeg, chunking, io                │
                                                   │ monitoring/ psutil + NVML + torch.cuda      │
                                                   │ storage/ filesystem (UUID dirs, atomic JSON)│
                                                   └───────────────────────────────────────────┘
```

Modular monolith: một process, các module tách theo trách nhiệm; không database, Redis hay queue ngoài.

## 3. Quyết định kiến trúc (ADR tóm tắt)

| # | Quyết định | Lý do / hệ quả |
|---|---|---|
| ADR-1 | Python 3.11 venv riêng (uv), không dùng Python 3.14 hệ thống | NeMo 2.6/PyTorch 2.8 chưa hỗ trợ 3.14 |
| ADR-2 | torch 2.8.0+cu126, NeMo 2.6.2, Windows native | NeMo yêu cầu torch ≥ 2.6; bản 2.8 là thế hệ cùng thời NeMo 2.6; chạy được native, không cần WSL (đã kiểm chứng) |
| ADR-3 | Không database (filesystem, UUID dir, JSON ghi atomic) | Đúng phạm vi v1, dễ đọc/backup, chống path traversal bằng UUID |
| ADR-4 | Inference trong `ThreadPoolExecutor` bounded: `local` = 1 worker, `cloud` = 4 | Không block event loop; model local không tranh tài nguyên → benchmark sạch; không spawn nhiều process chứa model |
| ADR-5 | Model nạp lazy, cache trên đĩa, không nạp lúc khởi động | Tránh tốn RAM/VRAM; cold start được đo riêng |
| ADR-6 | Live = chunk-based/buffered, không gọi là "streaming" | Parakeet/Gemini không có native streaming đã xác minh; chỉ Amazon Transcribe streaming là native |
| ADR-7 | Audio live ghi xuống đĩa **trước** khi vào hàng đợi inference | Queue chỉ chứa mô tả (offset), không giữ audio trong RAM; khi chậm → backlog, không bỏ audio |
| ADR-8 | Resample phía trình duyệt bằng windowed-sinc trong AudioWorklet | Chuyển đổi sample rate thật (lọc chống alias), không sửa WAV header; không dùng ScriptProcessorNode |
| ADR-9 | Cloud chỉ chạy khi chọn provider **và** `confirm_cloud=true` | Tránh phát sinh chi phí ngoài ý muốn |
| ADR-10 | Giá cloud lưu trong `configs/pricing.json` kèm nguồn + ngày xác minh | Không hardcode giá chưa xác minh |
| ADR-11 | Diarization local mặc định = NeMo Streaming Sortformer v2 | Không gated (CC-BY-4.0), chạy trong NeMo đã cài; pyannote là tuỳ chọn (gated + torchcodec trên Windows) |
| ADR-12 | Bedrock structured output = forced tool use | Nova Lite không hỗ trợ native structured output; tool input schema = schema Pydantic |

## 4. Provider contract

`STTProvider` (`app/providers/stt/base.py`):
- `capabilities`: batch, native_streaming, buffered_streaming, timestamps, word_timestamps, diarization, punctuation, cpu, gpu, precisions, max_request_seconds, notes.
- `is_configured()`, `status()`, `health_check()` (không chạy inference có phí).
- `transcribe(audio_np, sr, options, cancel)` — đồng bộ, luôn chạy trong worker thread.
- `transcribe_file(wav_path, ...)` — tuỳ chọn (AWS batch qua S3, Gemini Files API cho file > 9 phút).
- Model local thêm `download / load(device) / unload / ensure_loaded`.

Thêm provider mới: viết class, đăng ký trong `providers/registry.py`. Pipeline, benchmark, UI tự nhận (UI đọc `/api/models`).

## 5. Pipelines

### 5.1 File pipeline
Upload (stream xuống đĩa, giới hạn `MAX_UPLOAD_MB`) → `ffprobe` validate → FFmpeg `aresample` → `normalized_16k.wav` (giữ file gốc) →
chunk plan (`full | fixed | overlap | vad`) → provider → merge → `transcript.txt`, `segments.json`, `metrics.json`.

- **Overlap**: mỗi chunk "sở hữu" vùng giữa hai điểm giữa overlap; chỉ giữ từ có midpoint trong vùng sở hữu → không trùng lặp. Provider không có word timestamps: khử trùng bằng so khớp hậu tố/tiền tố văn bản.
- **VAD chunks**: cắt tại frame năng lượng thấp nhất trong 3 s cuối trước mốc mục tiêu → ít cắt giữa từ.
- **Silence**: chunk im lặng được bỏ qua (không gọi provider, không tốn phí cloud), được đếm trong metrics.
- **Audio dài**: Parakeet tự chia chunk ~30 s (cắt theo khoảng lặng) vì full attention tăng bộ nhớ theo độ dài.

### 5.2 Live pipeline
```
AudioWorklet (mono, sinc → 16 kHz, Int16, khung 100 ms)
  → WS binary [uint32 seq | PCM16]  → RecordingSession.on_audio
      → append audio.pcm (flush)  → ack mỗi 5 khung
      → khi đủ chunk_seconds: cắt tại điểm im lặng nhất trong 2 s cuối → ChunkTask(start,end)
  → asyncio.Queue(maxsize=LIVE_QUEUE_MAX)  ─đầy→ overflow list + sự kiện "backpressure"
  → inference worker → provider.transcribe (thread pool) → "final" {start,end,text,words,latency,queue_wait}
  → partial: khi worker rảnh, giải mã lại chunk đang mở (chỉ model local, không tốn phí)
Stop: cắt chunk cuối (kể cả < 1 chunk) → chờ xử lý hết backlog → audio.pcm → original.wav → metadata
```
- **Pause**: client ngừng gửi; server cắt chunk tại điểm pause; timestamp theo trục audio (không tính thời gian pause).
- **Mất kết nối**: session giữ trên server `LIVE_RECONNECT_GRACE_SECONDS`; client tự reconnect, server trả `resume_from_seq`, client gửi lại khung chưa ACK (giữ tối đa 120 s). Hết thời gian chờ → tự finalize.
- **Seq gap**: server phát hiện và báo sự kiện `gap`; không âm thầm bỏ qua.
- **Amazon Transcribe streaming**: forward PCM trực tiếp qua SDK chính thức (HTTP/2); partial/final do dịch vụ trả về; pause đóng stream để tránh tính phí/timeout.

### 5.3 Phân biệt chế độ inference
| Thuật ngữ | Ý nghĩa trong lab |
|---|---|
| True/native streaming | Provider nhận luồng audio liên tục và trả kết quả tăng dần (Amazon Transcribe streaming) |
| Buffered streaming | Giải mã lại bộ đệm đang mở để có partial (Parakeet live partials) |
| Chunk-based inference | Mỗi chunk N giây là một request độc lập (Parakeet/Gemini live, Phase-1 Trí Đức) |
| Batch inference | Toàn bộ file một lần (`full`), AWS batch job |
| Simulated real-time replay | Phát lại file theo thời gian thực vào streaming API để benchmark (AWS streaming) |

## 6. Job manager
Job ID (UUID), status (`queued/running/completed/failed/cancelled/interrupted`), progress do task tự báo (`done/total/message`,
không có fake progress; chế độ `full` không có tiến độ trung gian), thời điểm, lỗi, `result_ref`. Huỷ hợp tác qua `CancelToken`
(kiểm tra giữa các chunk/bước). Lưu `data/jobs/{id}/job.json`; job đang chạy khi backend khởi động lại → `interrupted`.
WebSocket `/ws/jobs/{id}` đẩy trạng thái (frontend fallback polling).

## 7. Đo lường
- Thời gian: `time.perf_counter`; CUDA `synchronize()` trước khi dừng đồng hồ.
- Cold start = import + restore checkpoint (hoặc chuyển device), tách khỏi RTF.
- `ResourceSampler` 0.5 s (psutil + NVML) + mẫu cuối (psutil trả trung bình từ lần gọi trước → chính xác cho run ngắn); peak VRAM từ `torch.cuda.max_memory_allocated`.
- CPU process: 100% = 1 logical core. Cloud: chỉ là tài nguyên client cục bộ.

## 8. Bảo mật & dữ liệu
- Secrets chỉ trong `.env`/env; `/api/settings/server` chỉ báo set/unset.
- ID là UUID được validate; filename upload được làm sạch; giới hạn dung lượng upload và tổng storage; API cleanup theo ngày.
- Chỉ xoá S3 object / Transcribe job do lab tạo (prefix + UUID riêng).
- Không gửi audio ra cloud khi chưa xác nhận.

## 9. Rủi ro đã xác định
| Rủi ro | Giảm thiểu |
|---|---|
| Xung đột torch/NeMo/CUDA | Ghim phiên bản, thứ tự cài đặt rõ ràng |
| VRAM 4 GB | batch 1, fp32 ~2.4 GB tham số; unload khi không dùng |
| VIVOS là read speech sạch → lạc quan so với lớp học thật | Ghi rõ trong báo cáo; khuyến nghị thu thập dữ liệu lớp học có đồng ý |
| Gemini có thể paraphrase/hallucinate | WER đo thực; ghi chú trong capabilities |
| Giá cloud thay đổi | `pricing.json` có ngày xác minh, cho phép override |
| Sortformer giới hạn 4 speaker | Ghi chú; pyannote / AWS cho nhiều speaker hơn |
