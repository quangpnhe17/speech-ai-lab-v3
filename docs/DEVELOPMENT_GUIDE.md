# Development Guide

## Cấu trúc mã nguồn

```
backend/app/
├── main.py                 FastAPI app, lifespan, CORS, routers
├── core/                   config (pydantic-settings), errors (envelope)
├── schemas/api.py          Pydantic request/response models
├── api/                    system, models, media (uploads/recordings/WS), transcriptions, benchmarks, ai (diar/summary/tts/jobs)
├── audio/                  ffmpeg (probe/decode/resample), chunking (plan/merge/VAD), io (segment, PCM)
├── recording/session.py    Live WebSocket session (persistence, queue, backpressure, partial/final)
├── providers/
│   ├── stt/                base (contract), parakeet, gemini, aws_transcribe, whisper (faster-whisper, PhoWhisper)
│   ├── diarization/        sortformer, pyannote_diarizer, align (word↔speaker, DER)
│   ├── summarization/      summarizers (Gemini, Bedrock)
│   ├── tts/polly.py
│   ├── aws_common.py       boto3 session từ credential chain
│   └── registry.py         đăng ký provider
├── benchmark/              runner (modes, aggregation, CSV/MD), accuracy (WER/CER)
├── jobs/manager.py         job lifecycle, thread pools, WS notify
├── monitoring/system.py    system info, ResourceSampler
├── services/               transcription pipeline, cost, datasets
└── storage/store.py        filesystem storage (UUID, atomic JSON)
backend/configs/pricing.json   giá đã xác minh + nguồn
backend/scripts/prepare_datasets.py
frontend/src/
├── api/client.ts           fetch wrapper + error envelope + upload progress
├── audio/                  resampler.ts (windowed sinc), pcm-worklet.ts (AudioWorkletProcessor)
├── composables/            useRecorder (mic + WS + ACK/resend), useJob (WS/polling)
├── components/             ProviderConfig, AudioSourcePicker, TranscriptView, TranscriptCompare, CostAnalysis, EChart
├── views/                  10 màn hình + BenchmarkDetail
└── stores/app.ts           Pinia: health, models, settings, sysinfo
```

## Quy ước
- Code, identifiers, API contract: tiếng Anh. Tài liệu: tiếng Việt.
- Không block event loop: mọi việc nặng → `manager.submit(...)` hoặc `run_in_executor(manager.local_pool|cloud_pool, ...)`.
- Không fake: progress chỉ từ `job.report(done, total)` do task thực hiện; số liệu chỉ từ đo thực.
- Lỗi: raise `AppError(message, code=..., status_code=...)` → envelope tự động.
- Model local: lazy `ensure_loaded(device)`, khoá `RLock` quanh inference.

## Thêm một STT provider
1. Tạo `app/providers/stt/<name>.py`, kế thừa `STTProvider`, khai báo `id, name, vendor, provider_type, model_name, capabilities`.
2. Cài `is_configured()` (không gọi mạng), `transcribe(audio, sr, options, cancel)` trả `STTResult` (text, words/segments với timestamp tương đối, usage).
3. (Local) thêm `download/load/unload/ensure_loaded/status`; (cloud) `health_check()` không tốn phí, retry có giới hạn.
4. Đăng ký trong `providers/registry.py::_build_stt`.
5. Nếu tính phí: thêm mục vào `configs/pricing.json` (kèm `source`, `verified`) và nhánh trong `services/cost.py`.
6. Viết test unit (parse output) + integration (skip khi thiếu credentials).

UI tự hiển thị provider mới (đọc `/api/models`, capabilities quyết định device/precision/live).

## Chạy dev
```powershell
cd backend;  .venv/Scripts/python.exe -m uvicorn app.main:app --reload --port 8000
cd frontend; npm run dev
```
`--reload` khởi động lại process ⇒ model phải nạp lại (cold start ~17 s).

## Kiểm tra chất lượng
`npm run typecheck`, `npm test`, `npm run e2e`, `pytest -q`. Xem TEST_PLAN.md.

## Ghi chú Windows
- `PYTHONIOENCODING=utf-8` khi in tiếng Việt ra console.
- NeMo cảnh báo Megatron/Apex/OneLogger: vô hại cho ASR.
- `subprocess` dùng `CREATE_NO_WINDOW` để FFmpeg không bật cửa sổ console.
