# Test Plan

## 1. Cấp độ kiểm thử

| Cấp | Công cụ | Vị trí | Phụ thuộc |
|---|---|---|---|
| Backend unit | pytest | `backend/tests/test_unit.py` | FFmpeg (thật), không cần model |
| Backend integration | pytest + FastAPI TestClient (HTTP + WebSocket thật) | `backend/tests/test_integration.py` | Parakeet checkpoint + dataset VIVOS (tự skip nếu thiếu) |
| Cloud integration | pytest | cùng file | `LAB_ALLOW_CLOUD_TESTS=1` + credentials (có phí) |
| Frontend unit/component | Vitest + @vue/test-utils (jsdom) | `frontend/tests/unit/` | — |
| E2E | Playwright (Chromium) | `frontend/e2e/app.spec.ts` | Backend + Vite đang chạy, model thật, fake mic |

Mock **chỉ** dùng trong test tự động cần thiết (ví dụ `fetch` giả trong test error envelope của client).
Không mock để giả vờ inference: integration/E2E dùng model Parakeet thật.

## 2. Cách chạy

```powershell
# backend
cd backend
.venv/Scripts/python.exe -m pytest -q -rs
# cloud (có phí, chỉ khi được phép)
$env:LAB_ALLOW_CLOUD_TESTS="1"; .venv/Scripts/python.exe -m pytest -q -k "gemini or aws"

# frontend unit
cd frontend; npm test

# E2E: chạy backend (port 8000) + `npm run dev` (port 5173) trước
npx playwright install chromium
npm run e2e
```

Fake microphone: Chromium flags `--use-fake-device-for-media-stream --use-file-for-fake-audio-capture=e2e/fixtures/fake_mic_48k.wav`
(4 câu VIVOS, 48 kHz stereo → kiểm tra luôn bộ resample trong AudioWorklet). Reference ở `e2e/fixtures/fake_mic.json`.

## 3. Ma trận bao phủ

### Backend unit (24 test)
Audio preprocessing & resample (tone 440 Hz giữ đúng tần số; 11 kHz bị lọc, không alias) · invalid audio · đọc segment/PCM ·
chunking fixed/overlap (vùng sở hữu) · VAD cắt trong im lặng · silence · merge offset + khử trùng overlap · khử trùng văn bản ·
WER/CER tiếng Việt (dấu thanh là lỗi thật, NFC/NFD) · N/A khi thiếu reference · completeness/punctuation · RTF + percentile theo số mẫu ·
chi phí Transcribe/Gemini/self-host · kịch bản tháng (self-host không miễn phí) · provider chưa cấu hình · parse output Transcribe ·
alignment diarization · DER · storage (UUID, path traversal, filename) · job lifecycle (progress, cancel, lỗi) ·
chính sách 1 model/GPU · khôi phục run bị gián đoạn khi khởi động lại.

### Backend integration (6 + 2 cloud)
health/OpenAPI/error envelope · upload WAV + từ chối loại file · bắt buộc xác nhận cloud · **Parakeet inference thật trên VIVOS** (WER, word timestamps, SRT) ·
**WebSocket live**: gửi PCM theo seq, stop trước khi đủ chunk, không mất audio (duration khớp), không gap, có ACK, WAV phát lại được, WER ·
**benchmark thật** (2 target, repeats 2, warm-up 1, p95 = None khi < 20 mẫu, 4 định dạng report, xoá) · Gemini thật · AWS batch thật.

### Frontend unit (10 test)
SincResampler 48k/44.1k → 16k (độ dài, tần số, chống alias) · Int16 · word diff · format · error envelope client ·
TranscriptView (empty, timestamp, partial, seek) · TranscriptCompare · ProviderConfig (provider chưa cấu hình, ẩn device cho cloud).

### E2E (9 test)
| Kịch bản yêu cầu | Test |
|---|---|
| Điều hướng 10 màn hình, backend online | `navigation and backend health` |
| Cloud credentials missing | `cloud credentials missing...` |
| Invalid audio | `invalid audio upload...` |
| MP3 upload + model inference + WER | `MP3 upload → Parakeet CPU...` |
| Ghi âm trực tiếp, pause/resume, stop, playback | `live transcription...` |
| Stop trước khi đủ một chunk | `live: stop before one full chunk...` |
| Benchmark nhiều target + download report + history | `benchmark CPU vs GPU...` |
| Cancellation | `benchmark cancellation` |
| Model load/unload | `model management...` |

### Chưa tự động hoá / ghi nhận
| Kịch bản | Tình trạng |
|---|---|
| Provider timeout | Retry/timeout có trong code (Gemini `call_with_retry`, botocore config); chưa có test (cần cloud) |
| Network disconnect giữa ghi âm | Logic reconnect + resend + grace period có trong code; chưa có E2E tự động (cần giả lập rớt WS) — NOT VERIFIED |
| Silence | Unit test silence detection; E2E không riêng |
| Long audio 60 phút | Đã chạy 30 phút thủ công qua API (xem BENCHMARK_REPORT) |
| Load testing | Concurrency mode của benchmark; chưa có load test nhiều phiên live song song |
| Docker | NOT VERIFIED |
| `POST /api/benchmarks/{id}/rerun` lỗi 1 lần sau khi backend bị kill (không tái hiện được; response không được ghi lại) | Theo dõi — rerun hoạt động trong các lần thử sau |

## 4. Kết quả lần chạy gần nhất (2026-12-09, máy phát triển)
| Bộ | Kết quả |
|---|---|
| Backend unit + integration | 30 passed, 2 skipped (cloud, cần credentials) |
| Frontend unit | 10 passed |
| Frontend type check (`vue-tsc`) + build | OK |
| E2E Playwright | 9 passed |
