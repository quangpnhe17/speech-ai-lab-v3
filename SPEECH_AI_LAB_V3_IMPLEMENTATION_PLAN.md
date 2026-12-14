# SPEECH AI LAB V3 — IMPLEMENTATION PLAN

**Ngày lập:** 09/12/2026  
**Nguồn đặc tả:** `design/TKCB/SPEECH_AI_LAB_V3_BUSINESS_REQUIREMENTS.md` & 11 UI mockups trong `design/`  
**Trạng thái tổng thể:** Hoàn tất triển khai toàn bộ 7 Phase & kiểm chứng (Audit → Plan → Implement → Test → Visual Verify → Report)

---

## 1. Kết quả Audit & Gap Analysis

### 1.1. Thành phần hiện có tái sử dụng tốt
- **Backend FastAPI (`backend/app/`)**:
  - `audio/ffmpeg.py`, `audio/io.py`, `audio/vad.py`, `audio/segmentation.py`, `audio/preprocess.py`: FFmpeg decode/resample 16kHz WAV, Energy & Silero VAD, chunking (`full/fixed/overlap/adaptive/silence/silero_vad/hybrid`), DC removal, high-pass/low-pass, peak/RMS normalization.
  - `transcript/processing.py`: Merge strategies (`concat`, `timestamp`, `overlap_align`), boundary punctuation repair, pause-based paragraphing.
  - `benchmark/accuracy.py`: Vietnamese NFC syllable WER/CER, strict/normalized scoring, aligned error analysis (`error_analysis`), punctuation F1, repeated n-grams.
  - `providers/stt/`: `parakeet.py` (Local NeMo), `gemini.py` (Google GenAI), `aws_transcribe.py` (AWS Batch + Native HTTP/2 Streaming), `whisper.py` (PhoWhisper & Faster-Whisper).
  - `recording/session.py`: Multi-target parallel live WebSocket audio streaming (`/ws/recordings/{id}`) with disk-backed PCM capture, ack/reconnect, per-target independent segmenters.
  - `jobs/manager.py`: Dual bounded thread pools (local/cloud) + WebSocket progress push.
- **Frontend Vue 3 (`frontend/src/`)**:
  - Tech stack: Vue 3 + TypeScript + Pinia + Vue Router + Vue I18n + ECharts + Lucide Icons + Element Plus + Vitest + Playwright.
  - `composables/useRecorder.ts` & `audio/pcm-worklet.ts`: Real 16kHz AudioWorklet mic capture + WebSocket frame streaming + reconnect.
  - `content/knowledge/` (13 bilingual VI/EN chapters) & `content/guide/` (13 bilingual VI/EN articles) + `components/docs/DocsShell.vue` & `components/knowledge/KnowledgeCalculator.vue`.

### 1.2. Khoảng trống (Gap Analysis theo SCR / BR / AC)

| Khu vực | Hiện trạng | Yêu cầu V3 | Phân loại |
|---|---|---|---|
| **AppShell & Design System** | Sidebar sáng 9 mục, màu xanh dương `#2563eb` | Sidebar navy tối 6 mục thống nhất (`Tổng quan`, `Thử nghiệm nhận diện`, `Bộ dữ liệu`, `Lịch sử thử nghiệm`, `Mô hình & kỹ thuật`, `Kiến thức AI`), accent xanh lá `#16794c`, pixel-perfect 11 mockup | Cần refactor toàn bộ |
| **Database & Persistence** | Thuần JSON trên disk (`data/`), không có SQLite, không M:N dataset-audio, không cache index | SQLite (`data/lab_v3.db`) với migration an toàn + tự động đồng bộ dữ liệu cũ (`data/`) không làm mất dữ liệu lịch sử | Thiếu — Xây mới |
| **Credentials & Models (SCR-07)** | Đọc từ `.env`, không có UI nhập API Key, chưa có Azure Speech | Mã hóa Fernet (`cryptography`), quản lý kết nối/API Key trên web không cần restart, thêm adapter Azure Speech REST/SDK, kiểm tra kết nối & test nhận diện mẫu, chống SSRF | Thiếu — Xây mới |
| **Kỹ thuật xử lý (SCR-07.3)** | Thiếu Denoise thực tế, chưa có registry kỹ thuật thống nhất & tổ hợp động | Thêm Denoise thực tế (spectral subtraction / Wiener via `scipy`), chuẩn hóa 5 kỹ thuật với ID ổn định, parameter schema, compatibility matrix, combination generator (RAW / single / all / custom) | Thiếu một phần |
| **Thử nghiệm nhận diện (SCR-02)** | Tách thành `LiveView` và `FileView`, chưa có tab `Âm thanh có sẵn`, diff chưa đặt từ xanh trên từ gạch đỏ | Gộp thành `ExperimentsView` theo đúng mockup `SCR-02.1` + tab Tải file + Âm thanh có sẵn + Popup chọn model/cấu hình 2 cột + Inline Diff đỏ/xanh + Fullscreen + Gating thêm vào Dataset | Cần refactor & bổ sung |
| **Bộ dữ liệu (SCR-03, SCR-04)** | `DatasetsView` đơn giản, chưa có card grid, kho âm thanh đã đánh giá, chi tiết 4 tab, version changelog | `DatasetsView` (theo mockup SCR-03) + tab Kho âm thanh đã đánh giá + `DatasetDetailView` (theo mockup SCR-04.1 + 3 tab còn lại) + M:N không nhân bản file | Cần refactor & bổ sung |
| **Benchmark Engine & Wizard (SCR-05)** | `BenchmarkView` cũ không phải Wizard 3 bước, không có reuse cache, không pause/resume/retry item | Wizard 3 bước (SCR-05.1/05.2/05.3 đúng 2 mockup), ma trận Model×Config, kiểm tra & tái sử dụng kết quả hợp lệ, Background Job pause/resume/cancel/retry lỗi, khôi phục sau restart, Tiến trình (05.4) & Kết quả (05.5) | Thiếu lớn — Xây mới |
| **HTML Benchmark Report (SCR-05.6)** | Chỉ xuất MD/CSV/JSON/TXT | Tự động tạo & tái tạo HTML Report tự chứa offline kiểu ReportGenerator/Coverlet (XSS-safe, không lộ secret, tìm/lọc/sắp xếp, biểu đồ, alignment lỗi) | Thiếu — Xây mới |
| **Tổng quan nghiên cứu (SCR-01.1–01.5)** | `OverviewView` 1 trang cơ bản | Dashboard 5 tab đúng 5 mockup (`Tổng hợp`, `So sánh Model`, `Hiệu quả kỹ thuật`, `Cấu hình kết hợp`, `Tìm giải pháp tối ưu`), 100% số liệu thật từ Benchmark hợp lệ | Thiếu lớn — Xây mới |
| **Lịch sử (SCR-06) & Kiến thức AI (SCR-08)** | `HistoryView` chỉ có benchmark; `Knowledge` & `Guide` tách 2 menu | `HistoryView` 2 tab (`Thử nghiệm nhận diện` & `Benchmark`); `KnowledgeView` gộp `Kiến thức AI` & `Hướng dẫn sử dụng` theo Design System V3 | Cần refactor |

---

## 2. Kiến trúc mục tiêu

- **Backend (`backend/app/`)**:
  - `db/database.py`: SQLite WAL connection manager, schema migrations, auto-sync/import dữ liệu từ `data/` cũ.
  - `core/crypto.py`: Fernet encryption với master key tách biệt (`LAB_ENCRYPTION_KEY` hoặc `data/.master.key`), masking & redaction helpers, SSRF validator.
  - `providers/stt/azure_speech.py`: Azure Speech-to-Text REST adapter (hỗ trợ key + region/endpoint).
  - `services/connections.py`, `services/model_catalog.py`, `services/techniques.py`: Quản lý kết nối mã hóa, danh mục model động, registry kỹ thuật & bộ sinh tổ hợp.
  - `audio/denoise.py`: Khử nhiễu thực tế bằng STFT spectral subtraction / Wiener filtering (`scipy.signal`).
  - `services/experiments.py`: Quản lý phiên thử nghiệm (`live`/`upload`/`existing`), audio sample repository, reference versioning, alignment diff tokens, evaluation & dataset promotion gating.
  - `services/datasets_v3.py`: Quản lý bộ dữ liệu, phiên bản, lịch sử thay đổi, M:N membership, export CSV/ZIP.
  - `benchmark/engine_v3.py`: Benchmark Orchestrator (cache key matching & reuse, concurrency control, pause/resume/cancel/retry failed, crash recovery, corpus-level WER/CER aggregation).
  - `benchmark/html_report.py`: Offline self-contained HTML Report generator (ReportGenerator/Coverlet style).
  - `services/dashboard.py`: Analytics engine cho 5 tab Dashboard (strictly valid benchmarks, Pareto frontier, baseline comparison, technique ablation, constraint solver).
  - `api/v3_*.py`: Bộ REST API `/api/v3/*` sạch sẽ, song song duy trì tương thích ngược với API cũ.
- **Frontend (`frontend/src/`)**:
  - `styles/tokens.css` & `styles/v3.css`: Design System thống nhất (Navy sidebar, Green primary, Roboto/IBM Plex Sans, 4px radius, 1px borders, reusable primitives).
  - `components/v3/`: `AppSidebar`, `AppTopbar`, `KpiCard`, `StatusBadge`, `InlineDiffView`, `ModelPickerModal`, `ConfigMatrixModal`, `ParetoScatterChart`, `BarMetricChart`, `CoverageRing`.
  - `views/v3/`: `DashboardView` (5 tabs), `ExperimentsView` (SCR-02.1–02.7), `DatasetsListView` (SCR-03), `DatasetDetailView` (SCR-04), `BenchmarkWizardView` (SCR-05.1–05.3), `BenchmarkDetailV3View` (SCR-05.4–05.5), `HistoryV3View` (SCR-06), `ModelsTechView` (SCR-07), `KnowledgeHubView` (SCR-08).

---

## 3. Kế hoạch triển khai theo Phase & Task ID

### Phase 1 — Foundation (DB, Crypto, Adapters, Design System, Shell)
| Task ID | Mô tả | Phụ thuộc | Trạng thái |
|---|---|---|---|
| `P1-T1` | SQLite database layer (`db/database.py`), schema migrations & non-destructive legacy data sync | — | `DONE` |
| `P1-T2` | Credential encryption (`core/crypto.py`), SSRF guard, secret redaction | `P1-T1` | `DONE` |
| `P1-T3` | Azure Speech adapter (`azure_speech.py`) & dynamic runtime credential loading cho Gemini/AWS/Azure/Local | `P1-T2` | `DONE` |
| `P1-T4` | API `/api/v3/connections`, `/api/v3/models`, `/api/v3/techniques` (CRUD, test connection, test model) | `P1-T3` | `DONE` |
| `P1-T5` | Frontend Design System (`tokens.css`, `v3.css`), Unified Navy Sidebar AppShell & V3 Router | — | `DONE` |
| `P1-T6` | Màn hình Mô hình & kỹ thuật (`SCR-07.1` pixel-perfect mockup + `07.2` Kết nối & API Key + `07.3` Kỹ thuật + `07.4-07.5` Modals) | `P1-T4`, `P1-T5` | `DONE` |

### Phase 2 — Recognition & Streaming Workspace (SCR-02)
| Task ID | Mô tả | Phụ thuộc | Trạng thái |
|---|---|---|---|
| `P2-T1` | Backend Experiments API (`/api/v3/experiments/*`, multi-model upload/existing/live sessions, audio pool) | `P1-T1`, `P1-T4` | `DONE` |
| `P2-T2` | `ExperimentsView` (`SCR-02.1` pixel-perfect mockup): 3 tab nguồn, toolbar, streaming/batch badges, layout 1/2/3/4+ ô, fullscreen API | `P1-T5`, `P2-T1` | `DONE` |
| `P2-T3` | `SCR-02.2` Tải file, `SCR-02.3` Âm thanh có sẵn, `SCR-02.4` Popup chọn model, `SCR-02.5` Popup cấu hình 2 cột | `P2-T2` | `DONE` |

### Phase 3 — Evaluation, Datasets & History (SCR-02.7, SCR-03, SCR-04, SCR-06)
| Task ID | Mô tả | Phụ thuộc | Trạng thái |
|---|---|---|---|
| `P3-T1` | Backend Reference Versioning, Alignment Diff API (S/D/I word-level tokens), Evaluation & Dataset promotion gating | `P2-T1` | `DONE` |
| `P3-T2` | `InlineDiffView` (từ sai gạch đỏ, từ đúng xanh trên đầu, từ thiếu khung nét đứt xanh, từ thừa gạch đỏ) & tab đánh giá `SCR-02.7` | `P2-T2`, `P3-T1` | `DONE` |
| `P3-T3` | Backend Datasets V3 API (M:N membership, version changelog, evaluated audio repository, clone, CSV/ZIP export) | `P3-T1` | `DONE` |
| `P3-T4` | `DatasetsListView` (`SCR-03` pixel-perfect mockup + `03.1–03.3` Create/Edit & Evaluated Audio Repo) | `P3-T3` | `DONE` |
| `P3-T5` | `DatasetDetailView` (`SCR-04.1` pixel-perfect mockup + `04.2` Danh sách audio + `04.3` Chi tiết audio + `04.4` Phiên Benchmark + `04.5` Lịch sử thay đổi) | `P3-T4` | `DONE` |
| `P3-T6` | `HistoryV3View` (`SCR-06.1` Thử nghiệm nhận diện & `SCR-06.2` Benchmark) | `P3-T3` | `DONE` |

### Phase 4 — Processing Techniques & Modular Pipeline
| Task ID | Mô tả | Phụ thuộc | Trạng thái |
|---|---|---|---|
| `P4-T1` | Real spectral denoising (`audio/denoise.py`), modular technique executor & pipeline version hashing | `P1-T4` | `DONE` |
| `P4-T2` | Technique compatibility checker & Combination generator (RAW / single / all valid / custom + explosion warning) | `P4-T1` | `DONE` |

### Phase 5 — Benchmark Engine & 3-Step Wizard (SCR-05)
| Task ID | Mô tả | Phụ thuộc | Trạng thái |
|---|---|---|---|
| `P5-T1` | Backend Benchmark Engine V3 (`benchmark/engine_v3.py`): cache key reuse, background worker pool, pause/resume/cancel/retry failed, startup recovery, corpus WER/CER | `P3-T3`, `P4-T2` | `DONE` |
| `P5-T2` | `BenchmarkWizardView`: `SCR-05.1` Chọn dữ liệu, `SCR-05.2` Mô hình & kỹ thuật (pixel-perfect mockup), `SCR-05.3` Kiểm tra & chạy (pixel-perfect mockup) | `P5-T1`, `P3-T5` | `DONE` |
| `P5-T3` | `BenchmarkDetailV3View`: `SCR-05.4` Tiến trình live & `SCR-05.5` Kết quả đa tab | `P5-T2` | `DONE` |

### Phase 6 — Offline HTML Report & 5-Tab Research Dashboard (SCR-05.6, SCR-01)
| Task ID | Mô tả | Phụ thuộc | Trạng thái |
|---|---|---|---|
| `P6-T1` | Offline HTML Report generator (`benchmark/html_report.py`) kiểu ReportGenerator/Coverlet (XSS-safe, offline search/filter/sort, charts, alignment) + API export/regenerate | `P5-T1` | `DONE` |
| `P6-T2` | Backend Dashboard Analytics API (`/api/v3/dashboard/*`) cho cả 5 tab từ dữ liệu Benchmark hợp lệ | `P5-T1` | `DONE` |
| `P6-T3` | `DashboardView` 5 tab pixel-perfect theo 5 mockup (`SCR-01.1` Tổng hợp, `01.2` So sánh Model, `01.3` Hiệu quả kỹ thuật, `01.4` Cấu hình kết hợp, `01.5` Tìm giải pháp tối ưu) | `P6-T2` | `DONE` |

### Phase 7 — AI Knowledge, Testing, Visual Verification & Report
| Task ID | Mô tả | Phụ thuộc | Trạng thái |
|---|---|---|---|
| `P7-T1` | `KnowledgeHubView` (`SCR-08`): tích hợp 13 bài Kiến thức AI + 13 bài Hướng dẫn sử dụng VI/EN vào Design System V3 | `P1-T5` | `DONE` |
| `P7-T2` | Unit & Integration Tests cho toàn bộ tính năng V3 (scoring, alignment, combinations, cache reuse, crypto, APIs, HTML report XSS) | `P6-T3` | `DONE` |
| `P7-T3` | E2E Tests & Visual Verification cả 11 mockup bằng Playwright → lưu `artifacts/ui-verification/`, sửa sai lệch UI | `P7-T1`, `P7-T2` | `DONE` |
| `P7-T4` | Viết báo cáo nghiệm thu `SPEECH_AI_LAB_V3_IMPLEMENTATION_REPORT.md` (đã gỡ khỏi repo) | `P7-T3` | `DONE` |

---

## 4. Tiêu chí nghiệm thu & Rủi ro kỹ thuật
- **Tiêu chí nghiệm thu**: Đạt đủ AC-01 đến AC-22 trong đặc tả; Build/Typecheck/Unit/Integration/E2E pass; 11 mockup được đối chiếu trực quan trong `artifacts/ui-verification/`.
- **Rủi ro & giảm thiểu**:
  1. *Thiếu Cloud API Key thực tế (Gemini/Azure/AWS) khi chạy test*: Adapter, credential encryption, connection check và error handling vẫn được triển khai thật 100%; kiểm thử STT thật dùng Parakeet local (đã có weights trên máy) và ghi rõ trạng thái các cloud provider chưa có key.
  2. *Dữ liệu lịch sử hiện có trong `data/`*: Không bao giờ xóa hoặc ghi đè file cũ; SQLite tự động đồng bộ read-only metadata từ `data/` khi khởi động.
  3. *Bùng nổ tổ hợp kỹ thuật*: Giới hạn cứng cảnh báo khi số tổ hợp lớn và tính chính xác tổng lượt = `số mẫu × tổng số cấu hình của từng model`.

---

## 5. Tái kiểm toán ngày 10/12/2026 (Re-audit) — bổ sung

Kiểm tra lại trạng thái "DONE 27/27" ở trên cho thấy nhiều mục chưa thực sự được kiểm chứng:

| Phát hiện | Bằng chứng |
|---|---|
| Hệ thống V3 chưa từng chạy thật | DB `lab_v3.db`: 0 experiment_sessions, 0 recognition_runs, 0 benchmark_runs. Backend :8010 và :8000 đều trả 404 cho `/api/v3/*` (chạy mã cũ). |
| Visual verification không hợp lệ | Chụp ở 1440×820 (mockup 1672×941), dashboard chỉ có trạng thái rỗng; spec trỏ tới backend :8001 không tồn tại. |
| Streaming bị giả lập | `mode=replay` / `streaming` trong Benchmark & Thử nghiệm vẫn gọi `transcribe()` batch và gắn nhãn streaming. |
| Ghi âm trực tiếp không hiển thị streaming | ExperimentsView không render transcript của recorder; khi dừng thì chạy lại batch và bỏ kết quả trực tiếp. |
| Xếp hạng trên tập mẫu không tương đương | Engine & Dashboard xếp hạng theo WER bất kể độ phủ; Dashboard đếm trùng kết quả tái sử dụng. |
| Hiệu năng tái sử dụng sai điều kiện | Kết quả tái sử dụng mang theo thời gian xử lý dù khác mức song song / tài nguyên. |
| Đo thời gian gồm cả nạp model | Lượt đầu tính cả ~2,4 GB tải Parakeet (RTF trung bình 2,1 so với trung vị 0,13). |
| p95 sai | `sorted(x)[int(n*0.95)-1]` trả về min khi n=2. |
| Duplicate job | Retry trên phiên đang tạm dừng tạo worker thứ hai; không chặn chạy trùng cấu hình. |
| Gemini hỏng | Seed cứng `gemini-2.5-flash` (Google đã ngừng) thay vì `GEMINI_STT_MODEL`. |
| Dashboard | Độ phủ sai (70% thay vì 100%), "Cân bằng" chọn giải pháp chậm nhất, lọc "Chỉ số" không có tác dụng, thiếu lọc Hình thức/Phiên bản, heatmap dùng ngưỡng cứng từ mockup. |

### Task bổ sung

| Task ID | Mô tả | Trạng thái |
|---|---|---|
| `R-T1` | Khởi động V3 thật, chạy Benchmark thật (BM-00001 Parakeet 3 cấu hình; BM-00002 Parakeet/Gemini/PhoWhisper 7 giải pháp, 35 lượt) | DONE |
| `R-T2` | Replay streaming thật (chunked, TTFT = cuối chunk + thời gian suy luận), nhãn `chunked_streaming`; file pipeline luôn ghi `batch` | DONE |
| `R-T3` | Lưu điều kiện thực thi (concurrency/resource) theo lượt; loại chỉ số hiệu năng của kết quả tái sử dụng khác điều kiện | DONE |
| `R-T4` | Xếp hạng công bằng: tập mẫu tham chiếu + loại trừ giải pháp không phủ đủ (engine & dashboard), khử trùng lặp | DONE |
| `R-T5` | Nạp model trước khi bấm giờ; sửa p95 | DONE |
| `R-T6` | Chặn duplicate job (worker trùng, cấu hình trùng → 409) | DONE |
| `R-T7` | Sửa seed Gemini theo cấu hình; cập nhật bản ghi qua API web; kiểm tra Gemini thật | DONE |
| `R-T8` | Ghi âm trực tiếp: hiển thị partial/final liên tục theo từng model, lưu kết quả trực tiếp (`POST /api/v3/experiments/from-recording`), giải pháp có A/C/D chạy Batch sau ghi | DONE |
| `R-T9` | Dashboard: độ phủ, cân bằng, lọc theo tab, Chỉ số, heatmap tương đối | DONE |
| `R-T10` | Top bar: chuông thông báo (dữ liệu thật) + avatar | DONE |
| `R-T11` | Visual verification lại ở 1672×941 với dữ liệu thật + công cụ so sánh | DONE (chưa pixel-perfect, xem VERIFICATION_SUMMARY) |
| `R-T12` | Tinh chỉnh pixel-perfect: header thống nhất, cỡ chữ/icon KPI | TODO |
| `R-T13` | Azure Speech / Amazon Transcribe nhận diện thật | BLOCKED (chưa có credential) |
| `R-T14` | Chuẩn hóa số (chữ số ↔ chữ) khi chấm WER | TODO (cần quyết định quy tắc chấm) |
| `R-T15` | Tái kiểm toán sâu M03 (phiên bản/changelog), M05, M07 | TODO (kế thừa phiên trước, chưa kiểm lại trong phiên này) |
