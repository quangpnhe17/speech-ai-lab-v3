# SPEECH AI LAB V3 — BÁO CÁO TRIỂN KHAI

**Cập nhật:** 10/12/2026 (sau tái kiểm toán)
**Đặc tả:** `design/TKCB/SPEECH_AI_LAB_V3_BUSINESS_REQUIREMENTS.md` + 11 mockup trong `design/`

---

## 1. Executive Summary

Báo cáo trước (00:22) ghi 27/27 task DONE, nhưng tái kiểm toán cho thấy V3 **chưa từng chạy thật**:
- DB không có lượt nhận diện hay phiên Benchmark nào;
- cả hai backend đang chạy đều trả 404 cho `/api/v3`;
- ảnh nghiệm thu được chụp với dashboard rỗng ở sai kích thước.

Phiên này đã chạy hệ thống thật, sửa các lỗi nghiệp vụ và độ chính xác phát hiện được, rồi nghiệm thu lại.

**Đã kiểm chứng thực tế trên máy này:**

| Hạng mục | Kết quả |
|---|---|
| Benchmark BM-00001 | Parakeet × 3 cấu hình × 5 mẫu = 15 lượt, 15 thành công |
| Benchmark BM-00002 | Parakeet (4 cấu hình), Gemini (2), PhoWhisper (1) × 5 mẫu = 35 lượt; 15 tái sử dụng từ BM-00001, 10 lượt Gemini lỗi rồi được Retry thành công. Độ phủ 100%, xếp hạng trên cùng 5 mẫu |
| Thử nghiệm nhận diện | EXP-00001/00002 (Parakeet + Gemini, có văn bản chuẩn, WER/CER, diff đỏ/xanh); EXP-00003 ghi âm trực tiếp (streaming thật, lưu kết quả trực tiếp) |
| HTML Report | Tự tạo khi xong, tạo lại không cần chạy lại, mở offline, không chứa credential (`artifacts/BM-00002_report.html`) |
| Dashboard 5 tab | Hiển thị từ dữ liệu Benchmark thật |

**Kết quả thật (vivos-test, 5 mẫu, 65 từ chuẩn; quá nhỏ để kết luận nghiên cứu):**

| Giải pháp | WER | Thời gian / 60 s audio |
|---|---|---|
| PhoWhisper RAW | 0,0% (xem lưu ý nhiễm dữ liệu, mục 7) | 80 s |
| Parakeet RAW / A / B / A+B | 4,62% (cả 4 cấu hình bằng nhau) | 6,5 s với A |
| Gemini B | 4,62% | 21 s |
| Gemini RAW | 6,15% | 27 s |

Trên đoạn ghép 3,9 phút (EXP-00002), Gemini bỏ sót 106 từ (WER 23,2%), Parakeet đạt 8,96%.

**Chưa đạt:**
- giao diện chưa pixel-perfect (mục 6);
- Azure/AWS chưa kiểm chứng được vì chưa có credential;
- một số module kế thừa (M03 phiên bản, M05, M07) chưa được kiểm lại sâu.

## 2. Tiến độ

| Nhóm | Trạng thái |
|---|---|
| Phase 1–7 (phiên trước) | Mã đã có; trước phiên này chưa được kiểm chứng chạy thật |
| Tái kiểm toán R-T1…R-T11 | DONE |
| R-T12 pixel-perfect header/KPI | TODO |
| R-T13 Azure/AWS thật | BLOCKED (thiếu credential) |
| R-T14 chuẩn hóa số khi chấm | TODO |
| R-T15 kiểm lại sâu M03/M05/M07 | TODO |

Chi tiết task: `SPEECH_AI_LAB_V3_IMPLEMENTATION_PLAN.md` mục 5.

## 3. Lỗi đã sửa trong phiên này

| Vấn đề | Sửa | File |
|---|---|---|
| Streaming giả lập | `replay` = chunked thật, TTFT tính theo thời gian thực; file pipeline luôn ghi `batch` | `backend/app/services/experiments.py` |
| Ghi âm trực tiếp không hiển thị streaming và bị chạy lại batch | Hiển thị partial/final theo từng model; lưu đúng kết quả trực tiếp; giải pháp có A/C/D chạy Batch sau ghi, có ghi nhãn | `frontend/src/views/v3/ExperimentsView.vue`, `backend/app/services/experiments.py`, `backend/app/api/v3_experiments.py` |
| Xếp hạng trên tập mẫu khác nhau | Lấy tập mẫu tham chiếu; giải pháp không phủ đủ bị liệt kê, không xếp hạng | `backend/app/benchmark/engine_v3.py`, `backend/app/services/dashboard.py` |
| Dashboard đếm trùng kết quả tái sử dụng | Mỗi cặp (mẫu, model, cấu hình) chỉ lấy kết quả mới nhất | `backend/app/services/dashboard.py` |
| Tái sử dụng hiệu năng khác điều kiện | Lưu concurrency/resource theo lượt; loại thời gian của kết quả khác điều kiện (`perf_excluded`) | `engine_v3.py`, `experiments.py` |
| Thời gian gồm cả nạp model | Nạp model trước khi bấm giờ | `experiments.py` |
| p95 sai với ít mẫu | Dùng nearest-rank | `engine_v3.py` |
| Duplicate job | 409 khi cấu hình trùng đang chạy, hoặc phiên đã có worker | `engine_v3.py` |
| Gemini 404 (model đã ngừng) | Seed theo `GEMINI_STT_MODEL`; cập nhật bản ghi qua API web | `backend/app/db/database.py` |
| Độ phủ dashboard 70% thay vì 100% | Đếm theo cặp (mẫu, giải pháp) duy nhất | `dashboard.py` |
| "Cân bằng" chọn giải pháp chậm nhất | WER thấp nhất trên biên Pareto với thời gian ≤ max(20 s, 1,5× nhanh nhất) | `dashboard.py` |
| Lọc "Chỉ số" không tác dụng; thiếu lọc theo mockup; heatmap ngưỡng cứng | Sửa cả ba | `frontend/src/views/v3/DashboardView.vue` |
| Top bar thiếu chuông/avatar | Thêm, dùng dữ liệu thật | `frontend/src/App.vue`, `frontend/src/styles/v3.css` |
| 2 test phụ thuộc credential thật trên máy | Cô lập | `backend/tests/test_unit.py`, `backend/tests/test_v3_integration.py` |

## 4. API mới / thay đổi

- `POST /api/v3/experiments/from-recording`: lưu kết quả ghi âm trực tiếp. Body gồm `recording_id`, `audio_sample_id` và `solutions` (mỗi phần tử có `target_id`, `model_id`, `technique_ids`).
- `GET /api/v3/dashboard`:
  - tham số mới `dataset_version` (`latest`, `all` hoặc tên phiên bản);
  - response có thêm `comparison_basis` (`sample_count`, `included_solutions`, `excluded_solutions`) và `filters_meta.versions`.
- `POST /api/v3/benchmarks`: trả 409 khi trùng cấu hình đang chạy.
- Summary của benchmark có thêm:
  - `wer_common`, `cer_common`, `rank`, `comparable` cho từng giải pháp;
  - `excluded_solutions`, `common_sample_count`, `fully_comparable`, `ranking_basis`, `perf_excluded`, `streaming_kinds`.

Không có migration DB mới; dùng lại các cột sẵn có (`execution_env_json`, `streaming_kind`).

## 5. Kiểm thử (chạy thật trong phiên này)

| Bộ | Lệnh | Kết quả |
|---|---|---|
| Backend toàn bộ (trừ `test_live_parallel`) | `pytest tests/ --ignore=tests/test_live_parallel.py` | 80 passed, 2 skipped |
| Test mới về độ chính xác | `tests/test_v3_accuracy.py` | 4 passed |
| Test mới lưu ghi âm trực tiếp | `tests/test_v3_live_persist.py` | passed (trong bộ trên) |
| Frontend typecheck + build | `npm run build` | PASS |
| Frontend unit | `npx vitest run` | 48 passed |
| E2E ghi âm trực tiếp (mic giả phát VIVOS, Parakeet thật) | `npx playwright test e2e/v3-live.spec.ts` | 1 passed |
| E2E visual 11 màn | `npx playwright test e2e/v3-visual-verify.spec.ts` | 1 passed |

Biến môi trường cho E2E: `E2E_FRONTEND_URL=http://localhost:5174 E2E_BACKEND_URL=http://127.0.0.1:8010`.

Không chạy: `test_live_parallel.py` (nặng RAM khi nạp nhiều model) và `e2e/v3.spec.ts`, `v2.spec.ts`, `app.spec.ts` (chưa chạy lại trong phiên này).

## 6. Visual Verification

Chi tiết trong `artifacts/ui-verification/VERIFICATION_SUMMARY.md`; ảnh so sánh nằm trong `artifacts/ui-verification/compare/`.
- Bố cục 11 màn khớp mockup ở mức cấu trúc (sai khác bố cục 5–8%).
- **Chưa pixel-perfect:**
  - header dùng chung khác các mockup dashboard (các mockup cũng không thống nhất với nhau);
  - cỡ chữ và icon KPI nhỏ hơn mockup;
  - dữ liệu thật mới có 3 model so với 5 trong mockup.

## 7. Hạn chế và chức năng chưa kiểm chứng

- **Azure Speech, Amazon Transcribe:** adapter có sẵn nhưng chưa có credential, nên chưa nhận diện thật. Streaming thực (native) chỉ có ở AWS và cũng chưa kiểm chứng.
- **PhoWhisper đạt WER 0% trên VIVOS:** rất có thể VIVOS nằm trong dữ liệu huấn luyện của PhoWhisper. Không dùng VIVOS để kết luận chất lượng PhoWhisper; cần bộ dữ liệu nội bộ của Trí Đức.
- **Chấm điểm nghiêm ngặt về chữ số:** "54" và "năm mươi tư" bị tính là lỗi (Gemini hay trả chữ số). Chưa chuẩn hóa vì đây là quyết định về quy tắc chấm (R-T14).
- **Hiệu năng các lượt Parakeet tái sử dụng trong BM-00002 hiển thị "—":** chúng được tạo trước khi hệ thống ghi điều kiện thực thi, nên bị loại có chủ đích. Chạy lại toàn bộ sẽ có số liệu.
- **Thời gian trên dashboard (tổng hợp nhiều Benchmark):** khử trùng lặp nhưng chưa lọc theo điều kiện thực thi. Bộ lọc này mới áp dụng trong phạm vi một phiên Benchmark.
- **Quy mô mẫu:** 5 mẫu là quá nhỏ để rút ra kết luận nghiên cứu. Các số ở trên chỉ chứng minh hệ thống chạy đúng.
- **Chưa kiểm lại sâu trong phiên này:** M03 (phiên bản, lịch sử thay đổi, xuất ZIP), M05 (lịch sử: retry, tải báo cáo), M07 (Kiến thức AI).
- **Baseline Trí Đức:** chưa có mã nguồn STT gốc (`D:\triduc` chỉ có skeleton).

## 8. Hướng dẫn vận hành

### Khởi động
```powershell
cd d:\FPT_HocTap\ai-benchmark\backend
$env:TMP="$PWD\.tmp"; $env:TEMP=$env:TMP     # C: gần đầy; đặt thư mục tạm trên D:
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

cd d:\FPT_HocTap\ai-benchmark\frontend
npm run dev -- --port 5173
```
Lưu ý: backend :8000 đang chạy trên máy là mã cũ (chưa có `/api/v3`). Cần khởi động lại để dùng V3; dev server không tự reload.

### Cấu hình Model & API Key
Vào **Mô hình & kỹ thuật**, tab **Kết nối & API Key**, chọn **Thêm kết nối**, chọn Provider và nhập Key/Region, rồi bấm **Kiểm tra**.
- Key được mã hóa phía backend và có hiệu lực ngay.
- Model ID (ví dụ Gemini `gemini-3.5-flash-lite`) sửa trong tab **Mô hình nhận diện**.

### Chạy Benchmark
Vào **Bộ dữ liệu**, chọn **Chạy Benchmark**, rồi đi qua 3 bước wizard. Benchmark chạy nền: đóng trình duyệt vẫn tiếp tục, và khi backend khởi động lại thì phiên chuyển sang trạng thái "Tạm dừng" để có thể tiếp tục. Dùng **Retry** để chỉ chạy lại các lượt lỗi.

### HTML Report
Mở chi tiết Benchmark và chọn **Xem HTML Report** hoặc **Tải HTML Report**. Có thể tạo lại báo cáo mà không chạy lại Benchmark.
