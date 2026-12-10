# Implementation Plan & Progress

Cập nhật: 2026-12-09. Ký hiệu: ✅ PASS (đã chạy, kiểm chứng) · 🟡 PARTIAL · ⚪ NOT VERIFIED (có code, chưa chạy được) · ⛔ BLOCKED (thiếu credentials/tài nguyên).

## Phase 0 — Research & Technical Design ✅
- [x] Kiểm tra workspace: trống; **không có** `speech-to-text-report.md` → baseline Trí Đức tái tạo gần đúng.
- [x] Môi trường: Windows 11, Python hệ thống 3.14 (không dùng được) → Python 3.11.17 qua uv; Node 22.13; GPU RTX 3050 Ti 4 GB (driver 546.30, CUDA 12.3); không có WSL Ubuntu; Docker Desktop tắt; ổ C còn 16 GB → cache đặt ở D:.
- [x] Nghiên cứu tài liệu chính thức: Parakeet, Gemini, Transcribe, Bedrock, Polly, Sortformer, pyannote, Silero, PhoWhisper (AI_MODEL_RESEARCH.md).
- [x] Compatibility: NeMo 2.6.2 cần torch ≥ 2.6; cài NeMo từ PyPI kéo torch 2.15 CPU → ghim torch 2.8.0+cu126.
- [x] Thiết kế kiến trúc, ADR, rủi ro (TECHNICAL_DESIGN.md).

## Phase 1 — Foundation ✅
- [x] FastAPI modular monolith, pydantic-settings, error envelope, OpenAPI (45 paths).
- [x] Health/system info/resources (psutil + NVML + torch.cuda), storage filesystem (UUID, atomic, quota, cleanup).
- [x] Vue 3 + TS + Vite + Pinia + Router + Element Plus + ECharts + Lucide; layout sidebar/header; 10 màn hình.

## Phase 2 — Parakeet core ✅
- [x] Download (HF Hub, cache local), local checkpoint restore, offline inference.
- [x] CPU baseline trước, rồi GPU; precision fp16/bf16 bằng autocast (đo: không lợi).
- [x] FFmpeg validate/decode/resample (giữ file gốc), MP3/WAV kiểm chứng; chunking full/fixed/overlap/vad; audio dài chia ~30 s.
- [x] File transcription screen, export TXT/JSON/SRT, metrics tài nguyên.

## Phase 3 — Live transcription ✅ (Parakeet)
- [x] AudioWorklet + windowed-sinc resampler → 16 kHz PCM16; level meter; chọn mic; kiểm tra quyền.
- [x] WebSocket: seq + ACK, phát hiện gap, resend sau reconnect, grace period.
- [x] Ghi audio xuống đĩa trước inference; bounded queue + overflow backlog + backpressure event (không bỏ audio).
- [x] Chunk cắt tại điểm im lặng; final/partial (buffered re-decode); pause/resume/stop; chunk cuối < 1 chunk; phát lại & tải audio/transcript.
- ⚪ Network disconnect E2E tự động (logic có, chưa test tự động).

## Phase 4 — Cloud providers ⛔ (code hoàn chỉnh, chưa chạy thật)
- [x] Gemini: chunk inline + Files API, retry/backoff có giới hạn (429/5xx/timeout), timeout, usage tokens, health (metadata).
- [x] Amazon Transcribe batch: S3 upload, job name duy nhất, polling, parse JSON (words, speakers), cleanup chỉ tài nguyên của lab.
- [x] Amazon Transcribe streaming: SDK chính thức, credential chain bridge, live native streaming + simulated replay cho benchmark.
- [x] App khởi động & Parakeet hoạt động khi thiếu credentials (E2E kiểm chứng); bắt buộc `confirm_cloud`.
- ⛔ Kiểm thử thực tế Gemini / Transcribe: không có `GEMINI_API_KEY`, AWS credentials, S3 bucket.

## Phase 5 — Benchmark engine ✅ (local)
- [x] WER/CER strict + normalized (NFC), S/D/I, completeness, punctuation; N/A khi không có reference.
- [x] RTF, latency percentiles theo số mẫu, TTFT, cold start, preprocess, CPU/RAM/GPU/VRAM, API calls, tokens, cost.
- [x] Sequential (mặc định) / parallel / concurrency; repeats; warm-up; cancel (lưu kết quả một phần).
- [x] History, detail, so sánh nhiều run, transcript side-by-side + word diff, ECharts, export JSON/CSV/MD/TXT, rerun, delete.
- [x] Cost analysis có nguồn giá + ngày xác minh, override, self-host ≠ miễn phí, capacity theo RTF đo được.

## Phase 6 — AI enhancement 🟡
- [x] Diarization NeMo Streaming Sortformer v2 + alignment ASR (word-level) + DER; UI timeline, ẩn/hiện speaker, export. ✅
- ⚪ pyannote community-1 (adapter có; chưa cài vì gated + torchcodec trên Windows).
- ⛔ AWS speaker labels; ⛔ Summarization Gemini/Bedrock (code + schema + hierarchical sẵn sàng); ⛔ Polly TTS (và Polly không hỗ trợ tiếng Việt).
- 🟡 VAD: energy VAD dùng cho chunking/silence ✅; Silero VAD chưa tích hợp.

## Phase 7 — Additional models 🟡
- [x] PhoWhisper (Transformers) — benchmark thật trên VIVOS-50; kết quả WER nghi nhiễm dữ liệu (xem BENCHMARK_REPORT).
- ⚪ faster-whisper: adapter có, chưa cài (CTranslate2 + cuDNN 9 trên Windows).
- ⚪ ONNX / quantization Parakeet: NVIDIA không công bố → không triển khai, không tuyên bố.
- ⚪ KenLM + lexicon beam search (flashlight) chưa thử.

## Phase 8 — Production-like validation 🟡
- [x] E2E Playwright 9/9 (fake mic, model thật). Backend pytest 30 pass / 2 skip (cloud). Vitest 10/10. vue-tsc + build OK.
- [x] Long audio 30 phút (xem báo cáo). 🟡 60 phút chưa chạy.
- [x] Concurrency benchmark (throughput). ⚪ Load test nhiều phiên live đồng thời.
- ⚪ Docker / Compose (file có, chưa build).
- [x] Tài liệu đầy đủ (README + 11 docs).

## Architectural decisions log
Xem TECHNICAL_DESIGN.md §3 (ADR-1 … ADR-12). Các quyết định phát sinh khi triển khai:
- 2026-12-09: Gemini mặc định `gemini-3.5-flash-lite` vì `gemini-2.5-flash` ngừng 2026-12-01.
- 2026-12-09: Transcribe tính phí theo giây, không tối thiểu 15 s (giá 2026-11) → sửa công thức billed_seconds.
- 2026-12-09: ResourceSampler thêm mẫu cuối — run GPU ngắn (0.13 s) trước đó không có mẫu CPU.
- 2026-12-09: pyannote.metrics 4.x đổi API (`detail=True` trả float) → dùng `compute_components`.
- 2026-12-09: Benchmark bị huỷ: lưu kết quả một phần, job kết thúc `cancelled`.
- 2026-12-09: Diarization mặc định Sortformer streaming v2 (không gated, chạy trong NeMo sẵn có).
- 2026-12-09: Chính sách 1 model local trên GPU (`LOCAL_GPU_EXCLUSIVE=true`) — 3 model cùng nằm trên GPU 4 GB gây tràn bộ nhớ.
- 2026-12-09: CUDA warm-up + `empty_cache` khi nạp Parakeet — lần inference đầu cấp phát 4.7 GB gây tràn WDDM (RTF 0.054 → 0.0083).
- 2026-12-09: Ghép chunk overlap bằng căn chỉnh văn bản trong vùng overlap (WER 12.27% → 9.96%).
- 2026-12-09: PhoWhisper bỏ timestamp token, tự chia clip ≤ 25 s.
- 2026-12-09: Khởi động lại backend đánh dấu benchmark đang chạy/đang chờ là `interrupted`.

## Vấn đề chưa xác minh / việc tiếp theo
1. Cấp `GEMINI_API_KEY`, AWS credentials + S3 bucket → chạy B3 (Parakeet vs Gemini Phase-1 style vs Transcribe) trên VIVOS-50.
2. Thu thập audio lớp học thật (có đồng ý) + transcript tham chiếu: nhiều người nói, ồn, giọng 3 miền, Việt–Anh.
3. Thử KenLM beam search, Sortformer v2.1, pyannote, Silero VAD, faster-whisper/PhoWhisper-CT2.
4. Docker build trên Linux có GPU; WSL2.
5. E2E cho rớt mạng giữa ghi âm; load test nhiều phiên live.
6. Phiên live dùng chung inference worker với benchmark (thiết kế để đo sạch) → khi đang chạy benchmark, live sẽ có backlog. Cân nhắc worker ưu tiên cho live.
7. Kết quả PhoWhisper trên VIVOS nghi nhiễm dữ liệu huấn luyện (WER 0.64% vs 6.33% công bố) — cần dữ liệu đánh giá riêng.
8. `/rerun` trả lỗi một lần (không tái hiện được) — theo dõi.

---

# V2 — Internationalization, End-user Experience, User Guide & AI Knowledge Center

Cập nhật: 2026-12-09. Nguồn yêu cầu: `SPEECH_AI_BENCHMARK_LAB_V2_MASTER_PROMPT.md`. Ký hiệu như trên.

## Plan (lập trước khi sửa code)

1. **Audit** toàn bộ backend/frontend/docs, chạy baseline test thật (backend 30 pass / 2 skip, Vitest 10/10, typecheck sạch).
   Kết quả audit: 100% text UI hardcode tiếng Anh; kết quả trình bày theo góc nhìn kỹ sư (RTF, S/D/I, RSS…); sidebar phẳng
   10 mục; rời màn hình Live làm **dừng ghi âm** (onBeforeUnmount); lỗi hiển thị nguyên văn message backend + mã lỗi.
2. **Nội dung song song**: viết spec định dạng (`docs/KNOWLEDGE_CENTER_DESIGN.md`) rồi giao 12 chương kiến thức + 12 bài
   hướng dẫn cho 8 tác tử nghiên cứu/viết chạy song song (web research bắt buộc, nguồn chính thức, nhật ký nghiên cứu).
3. **i18n nền tảng** → **dịch toàn bộ** → **UX Basic/Technical** cho 10 màn hình → **Docs platform** (renderer an toàn, search,
   TOC, level) → **calculators** → **tests** (unit + E2E) → **visual review bằng screenshot** → sửa lỗi → tài liệu.

## Phase status

| Phase | Trạng thái | Ghi chú |
|---|---|---|
| 0 Audit & research | ✅ | Baseline thật; research 2026-12-09 (xem `AI_KNOWLEDGE_RESEARCH.md`) |
| 1 i18n foundation | ✅ | vue-i18n 11, VI mặc định, switcher header + Settings, `localStorage.uiLocale`, `<html lang>`, Element Plus locale, formatters `Intl` |
| 2 Full translation | ✅ | Toàn bộ 12 màn hình/module; test parity vi/en + mọi key `t()` tồn tại; E2E quét raw key cả 2 ngôn ngữ |
| 3 End-user UX | ✅ | Basic view + *Cài đặt nâng cao* + *Chi tiết kỹ thuật*; số liệu dễ đọc; lỗi 3 phần; KeepAlive giữ ghi âm/benchmark |
| 4 User Guide | ✅ | `/guide`, 12 bài vi/en, search, FAQ, troubleshooting, Gemini/AWS setup; contextual help từ màn hình |
| 5 AI Knowledge Center | ✅ | `/knowledge`, 12 chương vi/en, Basic/Technical, 41 sơ đồ Mermaid, công thức KaTeX, code, nguồn có ngày kiểm chứng |
| 6 Interactive learning | ✅ | 6 calculator (`/knowledge/tools` + nhúng trong bài), validate input, song ngữ, unit-tested |
| 7 Regression & visual review | ✅ | Xem `TEST_REPORT.md`, `UX_IMPROVEMENT_REPORT.md` |
| 8 Final verification | ✅ | Backend + frontend chạy; tài liệu cập nhật |

## V2 architectural decisions

- **Một layout duy nhất + KeepAlive** cho `LiveView`, `FileView`, `BenchmarkView`: mở tài liệu / đổi màn hình / đổi ngôn ngữ không
  unmount các view này, nên ghi âm, WebSocket, upload và benchmark tiếp tục chạy; header hiện "đang ghi âm / đang so sánh" để quay lại.
  Không dùng `DocumentationLayout` riêng vì đổi layout gốc sẽ unmount các view đang giữ phiên.
- **Docs = Markdown trong source** (`frontend/src/content`), bundle bằng `import.meta.glob` (không CMS/DB/RAG/LLM runtime);
  metadata JSON chung cho 2 ngôn ngữ; `{#anchor}` giống nhau ở vi/en để đổi ngôn ngữ không mất vị trí.
- **Renderer an toàn**: markdown-it `html:false` + DOMPurify; chỉ giữ link nội bộ và `https:`; Mermaid `securityLevel: strict`, lazy-load.
- **Frontend sở hữu câu chữ lỗi**: backend giữ envelope `{code,message,details}`; chỉ thêm mã `gpu_out_of_memory` (additive).
- **Không chuyển WER thành accuracy**, không suy RTF thành độ trễ live, local = "Không có phí API" kèm ghi chú chi phí vận hành;
  nhận xét benchmark chỉ "trong lần chạy này", có xử lý đồng hạng, không xếp hạng công nghệ chưa kiểm thử.
- **Chạy lại benchmark có dịch vụ cloud phải xác nhận lại** (trước đây dùng lại xác nhận cũ đã lưu trong cấu hình).
- Tài liệu repo (`USER_GUIDE_VI/EN`, `GEMINI_SETUP_GUIDE`, `AWS_SETUP_GUIDE`, `KNOWLEDGE_CONTENT_INDEX`) **sinh từ cùng nguồn**
  bằng `frontend/scripts/build-docs.mjs` — không duy trì hai bản.

## V2 remaining / not verified

- ⛔ Gemini, Amazon Transcribe, Bedrock, Polly vẫn **chưa kiểm thử thực tế** (không có credentials). Hướng dẫn thiết lập và
  IAM policy tối thiểu được kiểm chứng theo tài liệu chính thức nhưng chưa chạy trên tài khoản thật.
- ⚪ Screen reader thật (NVDA/JAWS) chưa thử; đã có landmark, `aria-*`, focus ring, skip link, điều khiển bàn phím.
- ⚪ Bố cục trên Safari/Firefox chưa chụp (chỉ Chromium qua Playwright).
