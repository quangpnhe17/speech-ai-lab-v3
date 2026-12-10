# Requirements & Traceability

Trạng thái: **PASS** = đã chạy và kiểm chứng thực tế · **PARTIAL** = chạy được, còn giới hạn ghi rõ ·
**NOT VERIFIED** = đã code nhưng chưa chạy được trong môi trường này · **BLOCKED** = cần credentials/tài nguyên chưa có.

## Functional
| ID | Yêu cầu | Trạng thái | Bằng chứng / ghi chú |
|---|---|---|---|
| F01 | Live STT (mic, AudioWorklet, resample, WS, pause/resume/stop, partial/final, lưu & phát lại audio) | PASS (Parakeet) | E2E Playwright với fake mic VIVOS; pytest WS (không mất audio); Gemini/AWS live: BLOCKED |
| F02 | File STT (MP3/WAV/M4A/FLAC/OGG, metadata, player, chunking, export TXT/JSON/SRT) | PASS | E2E MP3 44.1 kHz stereo; pytest WAV; M4A/FLAC/OGG qua cùng đường FFmpeg (chưa có test riêng) |
| F02 | Audio 60 phút | PARTIAL | Đã chạy 30 phút (xem báo cáo); 60 phút chưa chạy |
| F03 | Multi-provider benchmark (devices, precision, chunk, batch, repeats, warm-up, concurrency, parallel) | PASS (local) | VIVOS-50 CPU/GPU/fp16; PhoWhisper; cloud targets BLOCKED |
| F04 | WER/CER/S/I/D, strict/normalized, NFC, punctuation, completeness, N/A khi thiếu reference | PASS | pytest unit |
| F05 | Performance metrics (cold start, RTF, latency percentiles, CPU/RAM/GPU/VRAM, API calls, tokens) | PASS | Model download time đo qua job download (đã tải trước nên lần đo = cache) |
| F06 | Cost analysis (giá có nguồn + ngày, override, self-host vs cloud, theo tháng/phiên) | PASS | pricing.json 2026-12-09; không coi self-host là miễn phí |
| F07 | Speaker diarization (turns, alignment ASR, ẩn speaker, export) | PASS (Sortformer) | DER 8.9% trên hội thoại 2 người (reference gần đúng); pyannote NOT VERIFIED; AWS BLOCKED |
| F08 | Summarization (Gemini, Bedrock, structured output, hierarchical, lưu prompt/model/latency/tokens/cost) | BLOCKED | Code + schema validation sẵn sàng; không có credentials |
| F09 | Model management (download/load/unload/reload, device, size, memory, health) | PASS (local) | E2E unload/load |
| F10 | History & reports (lưu theo run ID, so sánh, export JSON/CSV/TXT/MD, xoá, rerun) | PASS | E2E + pytest |
| TTS | Amazon Polly module riêng | BLOCKED | Polly không hỗ trợ vi-VN (đã xác minh); module liệt kê voice thật khi có credentials |

## Non-functional
| Yêu cầu | Trạng thái |
|---|---|
| Local-first, Parakeet chạy không cần cloud key | PASS |
| Không fake metrics / transcript / status / progress | PASS (progress chỉ do task báo; full mode không có tiến độ giả) |
| Không hardcode secret, secret không về frontend | PASS |
| Cloud chỉ chạy khi chọn + xác nhận | PASS (412 `cloud_confirmation_required`) |
| Không ảnh hưởng dự án Trí Đức | PASS (project độc lập) |
| Docker / Compose | NOT VERIFIED |
| WSL2/Linux | NOT VERIFIED (Windows native đã kiểm chứng) |
| Thêm provider không sửa pipeline | PASS (registry + capabilities) |
