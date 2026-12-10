# Speech AI Benchmark Lab — Vietnamese Speech-to-Text Quality Lab (V3)

Phòng thí nghiệm **đánh giá chất lượng chuyển giọng nói tiếng Việt thành văn bản**: đầy đủ, chính xác, có dấu câu và ngắt
đoạn tự nhiên — chứng minh bằng benchmark có kiểm soát. Engine: NVIDIA Parakeet CTC 0.6B Vietnamese (self-host), Google
Gemini, Amazon Transcribe; phụ: PhoWhisper, Faster-Whisper.

Dự án **không** sửa và không phụ thuộc source code của Trí Đức (chỉ đọc; Legacy Baseline hiện **BLOCKED**, xem
[docs/TRIDUC_LEGACY_BASELINE.md](docs/TRIDUC_LEGACY_BASELINE.md)).

## V3 — quality-first

- **Điều hướng 9 mục**: Tổng quan · Nhận diện trực tiếp · Nhận diện file · Benchmark chất lượng · Bộ dữ liệu kiểm thử ·
  Lịch sử · Kiến thức AI · Hướng dẫn · Cài đặt (gồm Quản lý mô hình). Tóm tắt / phân đoạn người nói / TTS được **tạm ẩn**
  (code giữ nguyên; bật lại bằng `ENABLE_DEFERRED_FEATURES=true` + `VITE_ENABLE_DEFERRED=1`).
- **Nhận diện trực tiếp theo khoảng nghỉ** (endpointing) thay vì cắt mỗi 10 giây; văn bản liền mạch, đoạn văn chỉ ngắt khi
  hết câu và nghỉ lâu; kết quả tạm thời/chính thức tách bạch; lưu bản ghi vào bộ dữ liệu.
- **Benchmark chất lượng** với 3 chế độ: **micro trực tiếp** (một micro → nhiều pipeline song song), **file**, **phát lại theo
  thời gian thực**. Mỗi target là một pipeline (engine · thiết bị · tiền xử lý · chia audio · ghép · xử lý văn bản); có mẫu
  thí nghiệm chỉ đổi một yếu tố; WER/CER, S/D/I, độ đầy đủ, F1 ranh giới câu/dấu phẩy, lặp nghi ngờ, phân tích lỗi có tô màu;
  nhập văn bản chuẩn sau khi chạy; báo cáo có hash audio, phiên bản văn bản chuẩn và giới hạn.
- **Bộ dữ liệu kiểm thử**: metadata thật (không đoán), văn bản chuẩn có phiên bản (không ghi đè), trạng thái xác minh;
  bản nháp AI không bao giờ được dùng làm chuẩn.
- Chiến lược chia audio: fixed · adaptive (V2) · overlap · silence · **Silero VAD** · hybrid · full. Tiền xử lý bật/tắt độc lập.
- Kết quả đo: [docs/BENCHMARK_REPORT.md](docs/BENCHMARK_REPORT.md) (V3 ở đầu). Nghiên cứu:
  [STT_QUALITY_RESEARCH](docs/STT_QUALITY_RESEARCH.md) · [EXPERIMENT_PLAN](docs/STT_QUALITY_EXPERIMENT_PLAN.md) ·
  [PROVIDER_CAPABILITY_MATRIX](docs/PROVIDER_CAPABILITY_MATRIX.md) · [IMPLEMENTATION_PLAN_V3](docs/IMPLEMENTATION_PLAN_V3.md) ·
  [FEATURE_SCOPE_V3](docs/FEATURE_SCOPE_V3.md) · Thiết kế: [audio](docs/AUDIO_PROCESSING_DESIGN.md) ·
  [transcript](docs/TRANSCRIPT_PROCESSING_DESIGN.md) · [live benchmark](docs/LIVE_BENCHMARK_DESIGN.md) ·
  [datasets](docs/DATASET_GUIDE.md) · [TEST_REPORT](docs/TEST_REPORT.md).
- Thí nghiệm có kiểm soát: `cd backend; .venv/Scripts/python.exe scripts/run_experiments.py http://127.0.0.1:8000 B D E C S FL`
  (tạo dataset ghép: `scripts/make_concat_dataset.py`).
- Silero VAD: `.venv/Scripts/python.exe -m pip install --no-deps silero-vad` (dùng torch sẵn có, không nâng cấp gì).
- File tạm của backend (NeMo giải nén checkpoint 2,4 GB mỗi lần nạp) nằm ở `backend/.tmp` (cấu hình `TMP_DIR`), không ở ổ C.

## V2 — song ngữ, trải nghiệm người dùng, hướng dẫn và kiến thức AI

- **Tiếng Việt (mặc định) / English**: nút **VI / EN** trên header (hoặc *Cài đặt → Ngôn ngữ*), đổi tức thì, lưu sau khi tải lại,
  không làm gián đoạn ghi âm hay benchmark. Ngôn ngữ giao diện không đổi ngôn ngữ nhận diện. Xem [docs/I18N_GUIDE.md](docs/I18N_GUIDE.md).
- **Kết quả dễ hiểu cho người không chuyên AI**: mặc định hiển thị thời lượng, thời gian xử lý, "nhanh gấp N lần thời gian thực",
  tỷ lệ lỗi (chỉ khi có văn bản chuẩn), xử lý trên máy hay cloud, phí API; thông số kỹ thuật nằm trong *Chi tiết kỹ thuật*.
- **Hướng dẫn sử dụng** — `/guide`: 12 bài (bắt đầu, từng màn hình, thiết lập Parakeet / Gemini / AWS, FAQ, xử lý sự cố).
- **Kiến thức AI** — `/knowledge`: 12 chương Speech AI & Applied AI Engineering, hai mức *Cơ bản / Chuyên sâu*, sơ đồ, công thức,
  code, nguồn tham khảo có ngày kiểm chứng; 6 công cụ tính tại `/knowledge/tools`.
- Mở tài liệu hay đổi màn hình khi đang ghi âm / đang so sánh không làm mất phiên (header hiện phiên đang chạy để quay lại).
- Báo cáo: [UX_IMPROVEMENT_REPORT](docs/UX_IMPROVEMENT_REPORT.md) · [TEST_REPORT](docs/TEST_REPORT.md) ·
  [KNOWLEDGE_CENTER_DESIGN](docs/KNOWLEDGE_CENTER_DESIGN.md) · [AI_KNOWLEDGE_RESEARCH](docs/AI_KNOWLEDGE_RESEARCH.md).
> Kết quả đo thực tế xem [docs/BENCHMARK_REPORT.md](docs/BENCHMARK_REPORT.md).

## Kiến trúc tóm tắt

```
frontend/  Vue 3 + TypeScript + Vite + Pinia + vue-i18n + Element Plus + ECharts + Lucide (AudioWorklet capture)
           · docs platform: markdown-it + DOMPurify + KaTeX + Mermaid; content in src/content (vi/en)
backend/   FastAPI modular monolith: audio (FFmpeg) · providers (stt/diarization/summarization/tts)
           · recording (WebSocket live) · benchmark · jobs · monitoring · storage (filesystem)
data/      recordings/ uploads/ transcriptions/ benchmarks/ summaries/ diarizations/ tts/ datasets/
```

Chi tiết: [docs/TECHNICAL_DESIGN.md](docs/TECHNICAL_DESIGN.md) · API: [docs/API_DESIGN.md](docs/API_DESIGN.md) (OpenAPI tại `http://127.0.0.1:8000/docs`).

## Yêu cầu hệ thống

| Thành phần | Đã kiểm chứng | Ghi chú |
|---|---|---|
| OS | Windows 11 (native) | Linux/WSL2 Ubuntu dùng cùng các bước (xem bên dưới) |
| Python | 3.11.17 | NeMo 2.6 / PyTorch 2.8 **không** hỗ trợ Python 3.14 |
| Node.js | 22.13 | npm 10 |
| FFmpeg | 9.1 (Gyan build) | cần cả `ffmpeg` và `ffprobe` |
| PyTorch | 2.8.0 + cu126 | driver NVIDIA ≥ 528 (CUDA 12.x minor-version compatibility) |
| NVIDIA NeMo | 2.6.2 | `nemo_toolkit[asr]` |
| RAM | ≥ 8 GB | Parakeet fp32 chiếm ~2.4 GB tham số, RSS backend ~4.5 GB khi chạy CPU |
| GPU (tuỳ chọn) | RTX 3050 Ti Laptop 4 GB | đủ cho Parakeet fp32 batch 1 |
| Ổ đĩa | ~12 GB | torch+NeMo ~6 GB, model 2.44 GB, cache HF |

## Cài đặt (Windows native — cách đã kiểm chứng)

### 1. Python 3.11 (không cần gỡ Python khác)

```powershell
py -m pip install --user uv
$env:UV_PYTHON_INSTALL_DIR="D:/devcache/pythons"; $env:UV_CACHE_DIR="D:/devcache/uv"   # tuỳ chọn: tránh ổ C đầy
py -m uv python install 3.11
cd backend
py -m uv venv .venv --python 3.11
```

### 2. FFmpeg

```powershell
winget install --id Gyan.FFmpeg -e
```
Backend tự tìm `ffmpeg/ffprobe` theo thứ tự: biến `FFMPEG_PATH`/`FFPROBE_PATH` → `PATH` → thư mục WinGet Packages.

### 3. PyTorch (CUDA) rồi NeMo — **đúng thứ tự**

```powershell
py -m uv pip install --python .venv/Scripts/python.exe torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu126
py -m uv pip install --python .venv/Scripts/python.exe "nemo_toolkit[asr]==2.6.*"
py -m uv pip install --python .venv/Scripts/python.exe torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu126   # ghim lại torch CUDA
py -m uv pip install --python .venv/Scripts/python.exe -e ".[cloud,dev]"
```
Lý do: cài `nemo_toolkit` từ PyPI sẽ kéo một bản torch **CPU-only** mới hơn (đã gặp: torch 2.15 CPU). Lệnh thứ ba đảm bảo torch CUDA 2.8.0.
Chỉ dùng CPU: thay `cu126` bằng `cpu`.

Kiểm tra: `.venv/Scripts/python.exe -c "import torch;print(torch.__version__, torch.cuda.is_available())"`.

### 4. Tải model Parakeet

Cách 1 — từ giao diện: *Model Management → Download* (hoặc tự tải khi Load lần đầu).
Cách 2 — dòng lệnh:
```powershell
.venv/Scripts/python.exe -c "from huggingface_hub import hf_hub_download as d; d('nvidia/parakeet-ctc-0.6b-Vietnamese','parakeet-ctc-0.6b-vi.nemo',local_dir='models/nvidia__parakeet-ctc-0.6b-Vietnamese')"
```
File `.nemo` (2.44 GB, NVIDIA Open Model License) nằm trong `backend/models/` (đã `.gitignore`). Sau khi tải, inference chạy **offline**.
Có thể đặt checkpoint có sẵn vào đúng đường dẫn trên (local checkpoint restore).

### 5. Cấu hình

```powershell
copy .env.example .env    # chỉnh sửa nếu cần; không commit .env
```

### 6. Chạy backend

```powershell
cd backend
.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Kiểm tra: http://127.0.0.1:8000/api/health · OpenAPI: http://127.0.0.1:8000/docs

### 7. Chạy frontend

```powershell
cd frontend
npm install
npm run dev        # http://localhost:5173 (proxy /api, /ws -> 127.0.0.1:8000)
```
Build production: `npm run build` (kết quả trong `frontend/dist`).

### 8. Dataset benchmark (dữ liệu công khai, có reference của con người)

```powershell
cd backend
.venv/Scripts/python.exe scripts/prepare_datasets.py vivos --n 50            # VIVOS test (CC-BY-NC-SA-4.0)
.venv/Scripts/python.exe scripts/prepare_datasets.py conversation --minutes 5 # hội thoại 2 người (CC-BY-4.0)
.venv/Scripts/python.exe scripts/prepare_datasets.py vivos-long --minutes 30  # audio dài (ghép)
```

## Chạy CPU / GPU

- Mỗi màn hình có lựa chọn **Device** (CPU / GPU CUDA) cho model local. Chỉ một model được nạp khi cần, không nạp tất cả.
- Đổi thiết bị = chuyển model sang device mới (đo `move_s`). *Model Management* cho phép Load/Unload/Reload.
- `TORCH_NUM_THREADS` trong `.env` giới hạn số luồng CPU.
- Precision `fp16/bf16` chỉ là `torch.autocast` trên CUDA (không phải quantization). Đo thực tế: fp16 **không nhanh hơn** và WER tăng (xem báo cáo).

## Cấu hình Gemini

1. Tạo API key tại Google AI Studio.
2. `backend/.env`: `GEMINI_API_KEY=...` (mặc định `GEMINI_STT_MODEL=gemini-3.5-flash-lite`; `gemini-2.5-flash` đã ngừng 2026-12-01).
3. *Quản lý mô hình AI → Kiểm tra kết nối* kiểm tra model khả dụng (chỉ gọi metadata, không tốn phí inference).

Hướng dẫn đầy đủ (song ngữ, kiểm chứng theo tài liệu chính thức 2026-12-09): [docs/GEMINI_SETUP_GUIDE.md](docs/GEMINI_SETUP_GUIDE.md) hoặc `/guide/setup-gemini` trong ứng dụng.

## Cấu hình AWS

1. Credentials theo **provider chain chuẩn** (không hardcode key): `aws configure`, `aws sso login`, biến môi trường, hoặc IAM role. Có thể đặt `AWS_PROFILE`.
2. `AWS_REGION=ap-southeast-1` (vi-VN hỗ trợ batch + streaming tại Singapore).
3. Transcribe batch cần bucket S3 của bạn: `AWS_S3_BUCKET=...`; object được tạo dưới `AWS_S3_PREFIX/<uuid>/` và bị xoá sau job nếu `AWS_CLEANUP=true` (chỉ xoá object/job do lab tạo).
4. Quyền IAM tối thiểu: `transcribe:StartTranscriptionJob/GetTranscriptionJob/DeleteTranscriptionJob/ListTranscriptionJobs/StartStreamTranscription`, `s3:PutObject/GetObject/DeleteObject` trên prefix, `s3:ListBucket` (head), `bedrock:InvokeModel` (Converse), `polly:DescribeVoices/SynthesizeSpeech`.
5. Bedrock tại ap-southeast-1 cần inference profile: mặc định `BEDROCK_MODEL_ID=apac.amazon.nova-lite-v1:0`.

Hướng dẫn đầy đủ kèm IAM policy tối thiểu: [docs/AWS_SETUP_GUIDE.md](docs/AWS_SETUP_GUIDE.md) hoặc `/guide/setup-aws` trong ứng dụng.

Mọi lời gọi cloud đều cần thao tác chọn provider **và** xác nhận (`confirm_cloud=true`); thiếu credentials thì app vẫn chạy, provider hiển thị "not configured".

## Chạy benchmark

UI: *So sánh hiệu năng* → 1. chọn dữ liệu (upload / bản ghi / bộ dữ liệu) → 2. văn bản chuẩn (nếu không dùng bộ dữ liệu) → 3. thêm công nghệ (precision, chia đoạn, batch trong *Cài đặt nâng cao*) → *Chạy so sánh*. Kết quả mở tại *Lịch sử thử nghiệm*, xuất JSON/CSV/MD/TXT.

API (ví dụ):
```bash
curl -X POST localhost:8000/api/benchmarks -H "Content-Type: application/json" -d '{"source":{"type":"dataset","name":"vivos-test"},"targets":[{"provider":"parakeet-ctc-0.6b-vi","device":"cpu"},{"provider":"parakeet-ctc-0.6b-vi","device":"cuda"}],"repeats":1,"warmup_runs":1}'
```

## Kiểm thử

```powershell
cd backend;  .venv/Scripts/python.exe -m pytest -q            # unit + integration (tự skip khi thiếu model/credentials)
cd frontend; npm test                                          # Vitest (i18n parity, calculators, docs content, renderer…)
cd frontend; npx playwright install chromium; npm run e2e      # E2E thật (backend + frontend phải đang chạy)
```
Test cloud có phí chỉ chạy khi `LAB_ALLOW_CLOUD_TESTS=1`. Chi tiết: [docs/TEST_PLAN.md](docs/TEST_PLAN.md), kết quả V2: [docs/TEST_REPORT.md](docs/TEST_REPORT.md).

Tài liệu sinh từ nội dung trong ứng dụng (sau khi sửa `frontend/src/content`): `cd frontend; node scripts/build-docs.mjs`.
Rà soát giao diện bằng screenshot: `node scripts/visual-review.mjs <thư mục ảnh>` (frontend + backend đang chạy).

## Windows / WSL2 / Linux

- **Windows native**: đã kiểm chứng toàn bộ luồng Parakeet (CPU + CUDA), Sortformer, live WebSocket. NeMo in cảnh báo "Megatron/Apex not found" và "Redirects not supported" — vô hại cho ASR inference.
- **WSL2 Ubuntu / Linux**: các bước giống hệt, thay `.venv/Scripts/python.exe` bằng `.venv/bin/python`, cài FFmpeg bằng `sudo apt install ffmpeg`. GPU trong WSL2 cần driver NVIDIA cho Windows hỗ trợ WSL (không cài driver Linux bên trong WSL). Trạng thái: **NOT VERIFIED** trên máy phát triển (không có distro Ubuntu).
- **Docker**: `docker compose up --build` (cần NVIDIA Container Toolkit cho GPU). Trạng thái: **NOT VERIFIED**. Xem [docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md).

## Troubleshooting

| Triệu chứng | Nguyên nhân / cách xử lý |
|---|---|
| `torch.cuda.is_available()` = False sau khi cài NeMo | NeMo kéo torch CPU từ PyPI → cài lại torch từ index `cu126` (bước 3) |
| `UnicodeEncodeError ... cp1258` khi in transcript | Console Windows; đặt `PYTHONIOENCODING=utf-8` |
| `ffmpeg_missing` | Cài FFmpeg hoặc đặt `FFMPEG_PATH` / `FFPROBE_PATH` |
| Load model chậm lần đầu (~17 s) | Gồm import NeMo (~10 s) + restore checkpoint (~7 s); đo riêng là *cold start*, không tính vào RTF |
| Microphone "Denied" | Cho phép quyền mic cho `localhost:5173`; trang phải chạy trên `localhost` hoặc HTTPS |
| `cloud_confirmation_required` (412) | Phải xác nhận gửi dữ liệu ra cloud (UI hỏi tự động) |
| `provider_not_configured` (412) | Thiếu `GEMINI_API_KEY` / AWS credentials / `AWS_S3_BUCKET` |
| HTTP 429 khi chạy `prepare_datasets.py` | Hugging Face datasets-server giới hạn tốc độ; script tự backoff, chạy lại nếu cần |
| Ổ C đầy | Đặt `HF_HOME`, `UV_CACHE_DIR`, `PLAYWRIGHT_BROWSERS_PATH` sang ổ khác |

## Tài liệu

[REQUIREMENTS](docs/REQUIREMENTS.md) · [TECHNICAL_DESIGN](docs/TECHNICAL_DESIGN.md) · [AI_MODEL_RESEARCH](docs/AI_MODEL_RESEARCH.md) ·
[API_DESIGN](docs/API_DESIGN.md) · [BENCHMARK_PLAN](docs/BENCHMARK_PLAN.md) · [IMPLEMENTATION_PLAN](docs/IMPLEMENTATION_PLAN.md) ·
[TEST_PLAN](docs/TEST_PLAN.md) · [DEPLOYMENT_GUIDE](docs/DEPLOYMENT_GUIDE.md) · [DEVELOPMENT_GUIDE](docs/DEVELOPMENT_GUIDE.md) ·
[BENCHMARK_REPORT](docs/BENCHMARK_REPORT.md) ·
[USER_GUIDE_VI](docs/USER_GUIDE_VI.md) · [USER_GUIDE_EN](docs/USER_GUIDE_EN.md) · [GEMINI_SETUP_GUIDE](docs/GEMINI_SETUP_GUIDE.md) ·
[AWS_SETUP_GUIDE](docs/AWS_SETUP_GUIDE.md) · [I18N_GUIDE](docs/I18N_GUIDE.md) · [KNOWLEDGE_CENTER_DESIGN](docs/KNOWLEDGE_CENTER_DESIGN.md) ·
[KNOWLEDGE_CONTENT_INDEX](docs/KNOWLEDGE_CONTENT_INDEX.md) · [AI_KNOWLEDGE_RESEARCH](docs/AI_KNOWLEDGE_RESEARCH.md) ·
[UX_IMPROVEMENT_REPORT](docs/UX_IMPROVEMENT_REPORT.md) · [TEST_REPORT](docs/TEST_REPORT.md)

## Giấy phép dữ liệu & model

- Parakeet: NVIDIA Open Model License. Sortformer streaming v2: CC-BY-4.0. PhoWhisper: BSD-3-Clause.
- VIVOS: CC-BY-NC-SA-4.0 (chỉ dùng nghiên cứu, phi thương mại). Hội thoại datahiveai: CC-BY-4.0.
- Không gửi dữ liệu học sinh / dữ liệu nội bộ lên cloud khi chưa có sự cho phép phù hợp.
