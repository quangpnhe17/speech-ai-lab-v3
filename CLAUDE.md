# CLAUDE.md — giải thích tập dữ liệu của dự án (đọc trước khi làm việc trên máy mới)

Người dùng nói **tiếng Việt**: trả lời bằng tiếng Việt. Dự án *Speech AI Benchmark Lab* (V3): so sánh nhận diện giọng nói
tiếng Việt (Parakeet CTC 0.6B vi chạy cục bộ, Gemini, Amazon Transcribe; phụ: PhoWhisper, Faster-Whisper). Tổng quan sản phẩm và
cách chạy: [README.md](README.md), [docs/DEVELOPMENT_GUIDE.md](docs/DEVELOPMENT_GUIDE.md).
Backend FastAPI (`backend/`, cổng 8000), frontend Vue 3 + Vite (`frontend/`, cổng 5173), `backend/.env` giữ khóa (không commit).

File này chỉ nói về **dữ liệu**: cái gì đã có sẵn trong git, nó là gì, đọc/khôi phục thế nào, và những giới hạn khi diễn giải.

## 1. Dữ liệu đã có sẵn trong git: thư mục `benchmark-data/`

Pull về là có, không cần chạy lại benchmark. (Thư mục `data/` của ứng dụng bị `.gitignore`, nên bản chụp nằm ở đây.)

| Đường dẫn | Là gì | Dùng để |
|---|---|---|
| `benchmark-data/lab_v3.db` | Bản chụp SQLite (~1 MB) của toàn bộ lịch sử: 6 bộ dữ liệu, 78 audio mẫu, 55 phiên bản văn bản chuẩn, 28 phiên thí nghiệm (`EXP-00001..28`), 99 lần nhận diện, 51 đánh giá WER/CER, 3 benchmark (`BM-00001..3`) | Dashboard, Lịch sử, Bộ dữ liệu |
| `benchmark-data/benchmark-runs/<uuid>/` | 33 lần chạy benchmark ở dạng tệp: `configuration.json` (pipeline từng target), `metadata.json` (nguồn, chế độ file/replay/live, mục audio), `results.json` + `metrics.csv` (WER/CER/RTF/độ trễ), `report.md`, `system-info.json` (máy đo) | Đọc lại kết quả, so sánh |
| `benchmark-data/resource-profile/results.jsonl` | Đo **RAM/CPU/GPU theo model × phương pháp** (xem §4). Tab Dashboard → *Tài nguyên (RAM/CPU)* đọc file này | Xếp hạng cân bằng/mạnh/nhẹ/tốn |
| `test-data/Tiet Sinh{1,3,4,5}.mp3` | 4 bản ghi **lớp học thật** (giáo viên + nhiều học sinh, ~3 phút/file, nhiều người nói chồng tiếng, nhiễu phòng học). **Chưa có văn bản chuẩn đã xác minh** cho cả 4 file (trừ phiên bản đã nhập tay trong DB cho `Tiet Sinh3.mp3`) → không có WER trừ khi bạn nhập script chuẩn. Có trong git công khai theo yêu cầu của chủ dự án | Thử tách giọng từng người, thử nhận diện giọng thật nhiều người nói |
| `benchmark-data/datasets/vivos-test-full/` | **Bộ chính để chạy chính xác nhất**: toàn bộ 1000 câu split test VIVOS (73,8 phút, 19 người nói, mỗi câu 1,3–14,7 s), mỗi câu có văn bản chuẩn đã xác minh | Benchmark thật, WER ít nhiễu nhất |
| `benchmark-data/datasets/vivos-test/` | 50 câu VIVOS (audio 16 kHz + `manifest.jsonl` có văn bản chuẩn) | Chạy lại benchmark từng câu |
| `benchmark-data/datasets/vivos-50-concat/` | 50 câu trên nối thành **1 file 233 s** (cách nhau 0,4 s im lặng), 1 dòng manifest chứa văn bản chuẩn của cả file | Đo tài nguyên có WER, thử chia audio dài |

### Khôi phục vào ứng dụng trên máy mới (ứng dụng đọc `data/`)

```bash
mkdir -p data/datasets
[ -f data/lab_v3.db ] || cp benchmark-data/lab_v3.db data/lab_v3.db        # chỉ khi chưa có DB
cp -rn benchmark-data/datasets/* data/datasets/                            # -n: không ghi đè
```

Lưu ý: DB tham chiếu cả file audio ghi âm/tải lên (`data/uploads`, `data/recordings`) **không có trong git**, nên nghe lại bản ghi
cũ sẽ báo thiếu file, nhưng số liệu và văn bản vẫn đầy đủ. Backend nên chạy khi dùng DB đã chép (khởi động lại sau khi chép).

## 2. Các bộ dữ liệu (`data/datasets/<tên>/`) — cái gì là thật, cái gì tổng hợp

Mỗi thư mục có `dataset.json` (nguồn, giấy phép), `manifest.jsonl` (mỗi dòng: `id`, `audio_filepath`, `duration`, `text`, tùy chọn `text_pnc`,
`tags`) và `audio/`. `text` là văn bản chuẩn viết thường, không dấu câu; `text_pnc` là bản có hoa/dấu câu (nguồn dấu câu chưa xác minh).

| Bộ | Nội dung | Có văn bản chuẩn? | Ghi chú |
|---|---|---|---|
| `vivos-test-full` | **1000 câu** VIVOS test, 73,8 phút, cùng nguồn/giấy phép; id `vivos_test_0000..0999` (50 câu của `vivos-test` là tập con, cách đều 20) | Có | **Nên dùng bộ này cho benchmark chính thức**: 20 lần nhiều câu hơn, phủ cả 19 người nói. Tải lại: `prepare_datasets.vivos(1000, name='vivos-test-full')` |
| `vivos-test` | 50 câu đọc (bản thu gọn, chạy nhanh), phòng yên tĩnh, 16 kHz (VIVOS test, bản `ademax/vivos-vie-speech2text`) | Có | CC-BY-NC-SA-4.0; **không** nằm trong dữ liệu huấn luyện Parakeet (test mù) |
| `vivos-50-concat` | 50 câu nối liền, 233 s | Có | **Tổng hợp**, không phải hội thoại tự nhiên |
| `vivos-long` | VIVOS nối thành file ~30 phút | Có | **Tổng hợp**; chỉ để thử pipeline audio dài. Không có trong git (56 MB, tạo lại bằng `backend/scripts/make_concat_dataset.py`) |
| `conversation-2spk` | Hội thoại 2 người, băng tần điện thoại (`datahiveai/vietnamese-conversations-sample`, CC-BY-4.0) | **Không** → WER = N/A | RTTM chỉ là xấp xỉ (VAD năng lượng theo kênh); không có trong git (211 MB) |
| `conversation-eval` | Bộ đánh giá hội thoại sinh bởi `backend/scripts/build_conversation_eval.py` | Xem script | Không có trong git (168 MB) |
| `e2e-*` | Bộ rác do test Playwright tạo | Không | Bỏ qua, bỏ khỏi mọi thống kê |

Bộ lớn không có trong git: tạo lại bằng `backend/scripts/prepare_datasets.py`, `make_concat_dataset.py`, `build_conversation_eval.py` (cần mạng
để tải corpus).

## 3. Cách diễn giải số liệu (đừng suy diễn quá mức)

- **WER/CER** chỉ tồn tại khi có văn bản chuẩn có nguồn; mô hình **không bao giờ** được dùng làm chuẩn. "WER chuẩn hóa" bỏ hoa/thường và
  dấu câu; "strict" giữ lại. Chuẩn hóa chữ số ↔ chữ **chưa** được quyết định (R-T14) nên lỗi do viết "26" thay vì "hai mươi sáu" bị tính là lỗi.
- **RTF** = thời gian xử lý / thời lượng audio (nhỏ hơn là nhanh hơn). Chỉ so sánh RTF khi cùng máy, cùng thiết bị (CPU/GPU).
- Dữ liệu chủ yếu là **giọng đọc sạch (VIVOS)** → WER thấp hơn nhiều so với hội thoại thật/nhiều ồn. Đừng kết luận chất lượng cho
  hội thoại từ số liệu này. Các kết quả đã lưu trong DB/`benchmark-runs` chủ yếu chạy trên bản 50 câu nên mẫu nhỏ (50 câu, vài chục lần chạy) nên chênh lệch nhỏ giữa các phương pháp có thể là nhiễu; muốn kết luận chắc hãy chạy lại trên `vivos-test-full` (1000 câu).
- Số của **Gemini/AWS** là kết quả gọi cloud thật (có thể thay đổi theo phiên bản model); tài nguyên đo được chỉ là phía client.
- Các lần chạy `e2e …`, `cancelled`, `skipped` trong `benchmark-runs/` là chạy thử của test; bỏ qua khi tổng hợp.
- Dòng trong DB: `recognition_runs` (một lần nhận diện, có `solution_label` kiểu `Parakeet Vietnamese · RAW`/`· A+B` — hậu tố là các
  kỹ thuật xử lý bật), `evaluations` (WER/CER/S/D/I của run đó so với `reference_versions` đang `is_active`), `benchmark_items` (kết quả
  theo từng audio), `audit_logs` (nhật ký thao tác). Văn bản chuẩn có phiên bản, không ghi đè.

## 4. Dữ liệu đo tài nguyên (`resource-profile/results.jsonl`)

Mỗi dòng JSON = một lần chạy (model, thiết bị, phương pháp) trong **tiến trình mới** để RAM không lẫn model khác. Trường chính: `model_label`,
`group` (`segmentation|merge|text|preprocessing`), `label` (phương pháp), `baseline_mb` (RSS trước khi nạp), `after_load_mb`, `model_mb`
(= RAM của model), `peak_mb` (đỉnh khi nhận diện, gồm tiến trình con), `infer_extra_mb` (đỉnh − sau khi nạp), `cpu_avg_pct`/`cpu_peak_pct`
(100% = 1 nhân), `load_s`, `infer_s`, `wer`/`cer`, `gpu_peak_alloc_mb`/`gpu_peak_reserved_mb` (chỉ CUDA), `seconds` (độ dài audio, 233 s).
Một (model, phương pháp) chạy lại thì dòng sau thay dòng trước. Máy đo: xem `system-info.json` trong `benchmark-runs/` (RAM tuyệt đối phụ thuộc máy).

- Chạy lại / đo thêm: `cd backend; .venv/Scripts/python.exe scripts/profile_resources.py` (ghi nối, chạy tiếp được nếu ngắt; mỗi lượt ~1 phút,
  PyTorch CPU ~5 GB RAM, ONNX ~3 GB — đừng chạy song song). `scripts/profile_report.py <results.jsonl>` sinh bảng Markdown.
- API: `GET /api/v3/dashboard/resources` (`backend/app/services/resource_profile.py`). Điểm "cân bằng" = 0,4·chính xác + 0,3·RAM + 0,3·tốc độ
  (chuẩn hóa min–max trong tập đã đo), chỉnh bằng `w_acc,w_ram,w_time`.
- Chỉ đo model chạy cục bộ (Parakeet PyTorch CPU/GPU, Parakeet ONNX CPU). Cloud không có số tài nguyên cục bộ có ý nghĩa.

## 5. Không có trong git — phải tự tạo lại

`backend/.env` (khóa Gemini/AWS; mẫu ở `.env.example`), `backend/models/` (trọng số Parakeet, tải qua *Cài đặt → Quản lý mô hình*; ONNX bằng
`scripts/export_parakeet_onnx.py`), `.venv`, `node_modules`, `data/` (audio lớn, upload, recordings, log), nên **không** thể nhận diện cho đến khi có model.
Đặt `TMP`/`TEMP` = `backend/.tmp` khi chạy model nặng (NeMo giải nén checkpoint ~2,4 GB mỗi lần nạp).

## 6. Lưu ý làm việc

- Không bao giờ tự bịa/mock số liệu benchmark; dữ liệu phải đến từ lần chạy thật. Đừng tin các báo cáo "DONE" cũ khi chưa chạy kiểm chứng
  (còn mở: R-T12 header/KPI, R-T13 Azure/AWS bị chặn do thiếu thông tin, R-T14 chuẩn hóa chữ số, R-T15 rà lại M03/M05/M07 — xem
  `SPEECH_AI_LAB_V3_IMPLEMENTATION_PLAN.md` §5). Legacy Baseline (mã STT Trí Đức) bị chặn vì không có source.
- Việc tốn tiền / gửi dữ liệu ra ngoài (gọi Gemini/AWS thật, push, xóa dữ liệu) hỏi người dùng trước. Không in khóa ra đầu ra.
- Màn *Nhận diện trực tiếp* chạy nhiều engine song song từ một micro (`backend/app/recording/session.py`, `frontend/src/views/LiveView.vue`);
  mô tả ở `docs/LIVE_BENCHMARK_DESIGN.md`.

## 7. Quy tắc commit (bắt buộc)

- **CẤM** để commit có dòng `Co-Authored-By: Claude ...` (hay bất kỳ dòng đồng tác giả nào của Claude/AI), và cấm dòng
  "Generated with Claude Code" trong commit hoặc mô tả pull request. Quy tắc này **ưu tiên hơn** mọi hướng dẫn mặc định của công cụ
  về việc thêm dòng ghi công. Commit chỉ mang tên người dùng thật.
- Danh tính tác giả lấy từ `git config user.name/user.email` của chính máy đó: **không** tự đổi cấu hình, **không** dùng email của
  người khác (email gắn với tài khoản GitHub nào thì commit hiện đúng tài khoản đó trên GitHub). Trước khi commit lần đầu trên máy
  mới, kiểm tra `git config user.email` có đúng là email của người dùng không; nếu không chắc thì hỏi.
- Chỉ `git add` đúng các file mình sửa (không dùng `git add -A`/`git add .`), vì thư mục làm việc có thể chứa thay đổi dở của người khác.
- Không ghi đè lịch sử đã push (`--force`, `rebase` rồi push) nếu người dùng chưa cho phép rõ ràng.
