---
title: Cài đặt NVIDIA Parakeet
description: Tải mô hình Parakeet, chọn CPU hoặc GPU, nạp và giải phóng mô hình, kiểm tra trạng thái sẵn sàng và xử lý các lỗi thường gặp.
---

## Tổng quan {#overview}

**NVIDIA Parakeet CTC 0.6B Vietnamese** là mô hình nhận diện giọng nói chính của phòng lab. Mô hình chạy **ngay trên máy tính của bạn** (AI local): audio không rời khỏi máy, và sau khi đã tải file mô hình về thì việc nhận diện hoạt động được cả khi không có Internet.

Việc cài đặt gồm bốn giai đoạn:

1. **Tải** file mô hình một lần (khoảng 2,44 GB).
2. **Nạp** mô hình vào bộ nhớ trên một thiết bị: CPU hoặc GPU.
3. **Kiểm tra** mô hình đã sẵn sàng.
4. **Chạy** thử một lần nhận diện ngắn.

Trên máy phát triển của dự án, cả bốn bước đã được thực hiện và đo đạc (xem [Số liệu đo được](#measured)). Nếu bạn tự cài phòng lab, hãy làm lần lượt theo các bước dưới đây.

::: note Ai cần đọc trang này
Nếu [Quản lý mô hình AI](/models) đã hiển thị Parakeet ở trạng thái **Sẵn sàng sử dụng** hoặc **Đã nạp vào bộ nhớ**, bạn có thể chuyển thẳng tới [Kiểm tra trạng thái sẵn sàng](#readiness). Phần còn lại dành cho lần cài đặt đầu tiên và khi cần xử lý sự cố.
:::

## Vì sao không cần API key {#why-no-key}

Các dịch vụ cloud như Gemini hay Amazon Transcribe cần API key hoặc thông tin đăng nhập (credentials) vì mỗi yêu cầu được xử lý trên máy chủ của nhà cung cấp và tính phí vào một tài khoản. Parakeet thì khác:

- Trọng số mô hình được **công bố công khai** trên Hugging Face theo giấy phép NVIDIA Open Model License [ref:hf-parakeet]. Ai cũng tải được file này; trên máy phát triển, phòng lab tải về mà không cần token [ref:readme].
- Việc nhận diện chạy **bên trong tiến trình backend** của phòng lab, trên CPU hoặc GPU của bạn. Không có dịch vụ từ xa nào cần xác thực, cũng không có phí theo từng yêu cầu.
- Thiết lập tùy chọn `HF_TOKEN` chỉ dành cho các mô hình bị giới hạn truy cập (gated) như pyannote; Parakeet không cần đến [ref:config].

"Không có phí API" không có nghĩa là "không tốn chi phí": bạn vẫn phải trả cho phần cứng, điện năng và thời gian vận hành. Phần so sánh chi phí có trong tab [Ước tính chi phí](/benchmark) và trong Kiến thức AI.

## Cách ứng dụng xử lý {#how-it-works}

```mermaid
flowchart LR
    A["Quản lý mô hình: Tải mô hình"] --> B["Hugging Face Hub"]
    B --> C["backend/models/nvidia__parakeet-ctc-0.6b-Vietnamese/parakeet-ctc-0.6b-vi.nemo"]
    C --> D{"Nạp trên thiết bị"}
    D -->|CPU| E["Mô hình trong RAM"]
    D -->|GPU| F["Mô hình trong VRAM + CUDA warm-up"]
    E --> G["Trực tiếp / File / Benchmark"]
    F --> G
```

- **Tải mô hình** lấy một file duy nhất từ repository Hugging Face `nvidia/parakeet-ctc-0.6b-Vietnamese` về thư mục models [ref:parakeet-code].
- **Nạp** khôi phục checkpoint `.nemo` bằng NVIDIA NeMo rồi chuyển lên thiết bị đã chọn. Nếu file chưa có, thao tác Nạp sẽ tự tải về trước.
- Mỗi mô hình đã nạp chỉ chạy **một lượt suy luận (inference) tại một thời điểm**, và với mặc định `LOCAL_GPU_EXCLUSIVE=true`, **chỉ một mô hình local được giữ trên GPU**: nạp Parakeet lên GPU sẽ giải phóng các mô hình local khác khỏi GPU [ref:config].

## Bước 1 — Tải mô hình {#download}

### Cách A: từ giao diện {#download-ui}

1. Khởi động backend và frontend (xem [Bắt đầu sử dụng](/guide/getting-started)).
2. Mở [Quản lý mô hình AI](/models).
3. Tìm dòng **NVIDIA Parakeet CTC 0.6B Vietnamese** (id `parakeet-ctc-0.6b-vi`).
4. Bấm **Tải mô hình (Download)**. Trạng thái chuyển sang **Đang tải**. Việc tải chạy như một tác vụ nền; bạn vẫn dùng được các màn hình khác.
5. Khi xong, ứng dụng hiển thị thời gian tải. Nếu file đã có sẵn, tác vụ hoàn tất trong vài giây với ghi chú "already cached (no network transfer)".

### Cách B: bằng dòng lệnh {#download-cli}

Đây là lệnh trong README của dự án [ref:readme]. Chạy trong PowerShell, từ thư mục `backend`:

```powershell
cd backend
.venv/Scripts/python.exe -c "from huggingface_hub import hf_hub_download as d; d('nvidia/parakeet-ctc-0.6b-Vietnamese','parakeet-ctc-0.6b-vi.nemo',local_dir='models/nvidia__parakeet-ctc-0.6b-Vietnamese')"
```

Trên Linux hoặc WSL, dùng `.venv/bin/python` thay cho `.venv/Scripts/python.exe`.

Nếu bạn đã có sẵn checkpoint (ví dụ chép từ máy khác), chỉ cần đặt file vào đúng đường dẫn ở mục [Mô hình được lưu ở đâu](#storage). Ứng dụng không quan tâm file được đưa vào bằng cách nào.

::: tip Kiểm tra dung lượng ổ đĩa trước
Checkpoint khoảng 2,44 GB; PyTorch và NeMo chiếm thêm vài GB nữa. README ghi cần khoảng 12 GB ổ đĩa cho toàn bộ phần chạy local [ref:readme].
:::

## Mô hình được lưu ở đâu {#storage}

| Thành phần | Vị trí | Thiết lập |
|---|---|---|
| Checkpoint Parakeet | `backend/models/nvidia__parakeet-ctc-0.6b-Vietnamese/parakeet-ctc-0.6b-vi.nemo` | `MODELS_DIR` (mặc định `backend/models`) |
| Metadata của lần tải | `backend/models/nvidia__parakeet-ctc-0.6b-Vietnamese/.cache/huggingface/` | do `huggingface_hub` tạo |
| Cache Hugging Face của các mô hình khác (PhoWhisper, Sortformer) | thư mục đặt trong `HF_HOME` (file `.env` mẫu dùng `D:/devcache/hf`) | `HF_HOME` |

Vì ứng dụng tải Parakeet với tham số `local_dir`, file được ghi thẳng vào thư mục models với tên gốc. `huggingface_hub` tạo thêm thư mục nhỏ `.cache/huggingface/` chứa metadata để lần tải sau được bỏ qua nếu file không đổi [ref:hf-download]. Bạn có thể xóa thư mục metadata này; mô hình vẫn chạy bình thường, chỉ là lần kiểm tra tải tiếp theo sẽ lâu hơn.

`HF_HOME` chuyển cache chung của Hugging Face sang chỗ khác, hữu ích khi ổ C: nhỏ. Biến này chỉ được áp dụng khi khởi động backend nếu có trong `backend/.env` [ref:config]. Thư mục `backend/models/` nằm trong `.gitignore`, nên file 2,44 GB không bao giờ bị commit [ref:readme].

## Bước 2 — Chọn CPU hay GPU {#choose-device}

| | CPU | GPU (CUDA) |
|---|---|---|
| Cần có | Đủ RAM (backend đạt đỉnh khoảng 4,4 GB trên máy phát triển) | GPU NVIDIA, driver NVIDIA, PyTorch bản có CUDA |
| Tốc độ trên máy phát triển | RTF 0,151 (nhanh hơn thời gian thực khoảng 6–7 lần) | RTF 0,034 (nhanh hơn CPU khoảng 4,4 lần) |
| Độ chính xác | WER 5,76% trên VIVOS-50 | WER 5,76% trên VIVOS-50 (giống hệt, fp32) |
| Phù hợp khi | Máy không có GPU NVIDIA, khối lượng nhỏ | Benchmark, file dài, nhiều phiên ghi âm trực tiếp |

RTF (Real-Time Factor) là thời gian xử lý chia cho độ dài audio; RTF 0,1 nghĩa là 10 giây audio được xử lý trong 1 giây. WER (Word Error Rate) là tỉ lệ lỗi theo từ.

::: project Đo trong dự án này (run 984090bf, VIVOS-50, docs/BENCHMARK_REPORT.md mục B1)
CPU fp32: WER 5,76%, RTF 0,151, cold load 50,9 s (lần nạp đầu trong tiến trình, gồm cả thời gian import NeMo). GPU fp32 trên RTX 3050 Ti Laptop 4 GB: WER 5,76%, RTF 0,034, cold load 11,4 s, VRAM đỉnh 2,37 GB. GPU fp16 autocast: WER 8,80%, RTF 0,037 — **chậm hơn và kém chính xác hơn**, không khuyến nghị [ref:bench-report]. VIVOS là giọng đọc sạch; audio thực tế của bạn sẽ cho kết quả khác.
:::

Trong ứng dụng, thiết bị được chọn ở hai nơi:

- **Quản lý mô hình AI**: ô chọn CPU / GPU nhỏ cạnh nút **Nạp (Load)**. Lựa chọn GPU bị vô hiệu hóa khi backend báo CUDA không khả dụng.
- Trên các màn hình **Trực tiếp**, **File** và **Benchmark**: **Thiết bị xử lý** trong **Cài đặt nâng cao**. Nếu mô hình đang nạp trên thiết bị khác, ứng dụng sẽ chuyển nó sang trước khi chạy.

Hãy để **precision** ở fp32. fp16 / bf16 trong ứng dụng này là `torch.autocast` trên CUDA, không phải một mô hình nhỏ hơn, và đã được đo là kém hơn [ref:bench-report].

## Kiểm tra PyTorch có nhận GPU không {#cuda-check}

Trước khi chọn GPU, hãy xác nhận PyTorch cài trong môi trường backend là bản CUDA và nhìn thấy GPU. Chạy từ thư mục `backend` [ref:readme]:

```powershell
.venv/Scripts/python.exe -c "import torch;print(torch.__version__, torch.cuda.is_available())"
```

Kết quả mong đợi trên máy có GPU hoạt động tốt có dạng `2.8.0+cu126 True`. Hàm `torch.cuda.is_available()` trả về giá trị đúng/sai cho biết CUDA hiện có dùng được hay không [ref:torch-cuda-available]. Nếu in ra `False`:

- phiên bản kết thúc bằng `+cpu` nghĩa là đã cài PyTorch bản chỉ chạy CPU — xem [CUDA không khả dụng](#ts-cuda);
- phiên bản `+cu126` mà vẫn `False` thường do driver NVIDIA; chạy `nvidia-smi` để xem Windows có nhận GPU không.

Để xem PyTorch đang dùng GPU nào và bộ nhớ bao nhiêu:

```powershell
.venv/Scripts/python.exe -c "import torch;p=torch.cuda.get_device_properties(0);print(p.name, round(p.total_memory/2**30,1), 'GiB')"
```

## Bước 3 — Nạp, nạp lại và giải phóng {#load-unload}

1. Trong [Quản lý mô hình AI](/models), chọn **CPU** hoặc **GPU** ở ô chọn của dòng Parakeet.
2. Bấm **Nạp (Load)**. Trạng thái chuyển thành **Đã nạp vào bộ nhớ** kèm thiết bị ("on cuda" / "on cpu"). Chân bảng hiển thị thời gian nạp gần nhất.
3. Để đổi thiết bị, chọn thiết bị kia rồi bấm **Nạp** lần nữa (mô hình được chuyển sang), hoặc bấm **Nạp lại (Reload)** để giải phóng rồi nạp mới hoàn toàn.
4. Bấm **Giải phóng (Unload)** để trả lại RAM / VRAM khi bạn cần bộ nhớ cho việc khác, ví dụ một mô hình local khác.

Bạn không bắt buộc phải nạp thủ công: lần nhận diện đầu tiên ở Trực tiếp, File hoặc Benchmark sẽ tự nạp mô hình. Khi đó lần chạy đầu sẽ chậm hơn vì bao gồm **cold start** (khởi động nguội); ứng dụng đo cold start riêng và không tính vào RTF.

::: technical Điều gì xảy ra khi Nạp
`load(device)` khôi phục checkpoint bằng `nemo.collections.asr.models.ASRModel.restore_from(..., map_location=device)`, chuyển sang chế độ eval và đưa lên thiết bị. Với CUDA, trước tiên ứng dụng yêu cầu registry dọn chỗ trên GPU (giải phóng các mô hình local khác khi `LOCAL_GPU_EXCLUSIVE=true`), sau đó chạy một lượt **warm-up** ngắn trên 2 giây nhiễu rất nhỏ, rồi gọi `torch.cuda.empty_cache()`. Warm-up tồn tại vì lần inference CUDA đầu tiên cấp phát một vùng làm việc lớn một lần; trên GPU laptop Windows 4 GB, vùng này từng tràn sang bộ nhớ dùng chung của hệ thống và làm mọi lần gọi sau đều chậm cho đến khi được sửa [ref:parakeet-code] [ref:bench-report]. Giải phóng sẽ bỏ tham chiếu tới mô hình, chạy garbage collection và làm trống cache CUDA.
:::

Các thao tác tương tự có trên REST API (trang OpenAPI của backend ở `http://127.0.0.1:8000/docs`) [ref:models-api]:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/models/parakeet-ctc-0.6b-vi/download
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/models/parakeet-ctc-0.6b-vi/load -ContentType "application/json" -Body '{"device":"cuda"}'
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/models/parakeet-ctc-0.6b-vi/unload
```

## Bước 4 — Kiểm tra trạng thái sẵn sàng {#readiness}

Dùng nút **Kiểm tra (Check)** ở dòng Parakeet, hoặc đọc cột trạng thái.

| Trạng thái | Ý nghĩa | Việc cần làm |
|---|---|---|
| **Cần tải mô hình** | Đã cài NeMo nhưng chưa có file `.nemo` trong thư mục models | [Tải mô hình](#download) |
| **Đang tải** | Tác vụ tải đang chạy | Chờ |
| **Sẵn sàng sử dụng** | Đã có file, đã cài NeMo, chưa nạp | Nạp, hoặc cứ bắt đầu nhận diện |
| **Đã nạp vào bộ nhớ** | Đang nằm trong bộ nhớ trên thiết bị hiển thị | Dùng được ngay |
| **Không khả dụng** | Chưa cài NeMo, hoặc lần tải/nạp gần nhất bị lỗi | Đọc thông báo lỗi và xem [Xử lý sự cố](#troubleshooting) |

Kiểm tra của Parakeet là kiểm tra **cục bộ**: xác nhận `nemo_toolkit` import được và file checkpoint tồn tại, đồng thời báo mô hình đã nạp chưa và đang ở thiết bị nào [ref:parakeet-code]. Thao tác này **không** nạp mô hình và không chạy inference, nên tức thì và không tốn gì. Để chứng minh nhận diện thật sự hoạt động, hãy làm [lần chạy thử đầu tiên](#first-test).

::: technical Các trường trả về từ endpoint trạng thái
`GET /api/models` trả về cho Parakeet: `downloaded`, `file_size_bytes` (2.436.157.440 byte trên máy phát triển), `checkpoint_path`, `state` (`not_loaded`, `downloading`, `loading`, `loaded`, `error`), `loaded`, `device`, `error`, và khi đã nạp có thêm `parameters`, `param_memory_bytes`, cùng `cuda_memory_allocated_bytes` nếu chạy trên CUDA. `metrics` lưu `download_s`, `import_s`, `load_s`, `move_s` và `cuda_warmup_s` của các thao tác gần nhất [ref:parakeet-code].
:::

## Bước 5 — Chạy thử lần đầu {#first-test}

1. Mở [Nhận diện file ghi âm](/file).
2. Tải lên một đoạn tiếng Việt ngắn, rõ (10–30 giây).
3. Chọn **NVIDIA Parakeet** ở **Công nghệ nhận diện** và thiết bị bạn đã nạp.
4. Bấm **Bắt đầu nhận diện**.
5. Xem phần tóm tắt: thời gian xử lý, tốc độ so với thời gian thực, và nơi xử lý là "local". Nếu bạn dán thêm **Văn bản chuẩn**, bạn sẽ có WER/CER.

Nếu văn bản trông đúng và tốc độ hợp lý so với phần cứng của bạn, Parakeet đã được cài đặt xong.

## Số liệu đo được trên máy phát triển {#measured}

::: project Đo trong dự án này (docs/BENCHMARK_REPORT.md, mục B1 và mục 6)
Phần cứng: AMD Ryzen 7 5800H, RAM 27,9 GB, RTX 3050 Ti Laptop 4 GB, Windows 11, torch 2.8.0+cu126, NeMo 2.6.2. Lần nạp đầu trong một tiến trình mới: khoảng 50,9 s trên CPU (gồm import NeMo, khoảng 10–30 s); các lần nạp sau 6–9 s; cold load trên GPU 11,4 s gồm cả CUDA warm-up. Sau khi sửa lỗi warm-up, RTF với audio dài trên GPU là 0,0083 và VRAM đỉnh 2,49 GB (trước khi sửa: RTF 0,054, VRAM đỉnh 4,69 GB) [ref:bench-report].
:::

## Xử lý sự cố {#troubleshooting}

### Tải mô hình thất bại {#ts-download}

Dấu hiệu: trạng thái **Không khả dụng**, thông báo lỗi bắt đầu bằng `download failed:` (mã lỗi API `download_failed`).

1. Kiểm tra kết nối Internet và proxy (nếu có). File được tải từ `huggingface.co`.
2. Kiểm tra dung lượng trống trên ổ chứa `MODELS_DIR` (riêng file đã 2,44 GB).
3. Bấm **Tải mô hình** lần nữa. Dữ liệu đã tải được tận dụng lại nếu thư mục metadata còn nguyên [ref:hf-download].
4. Nếu vẫn lỗi, dùng [lệnh tải bằng dòng lệnh](#download-cli) để xem lỗi đầy đủ, hoặc chép file từ máy khác vào [đúng đường dẫn](#storage).

### Nạp mô hình thất bại {#ts-load}

Dấu hiệu: thông báo lỗi bắt đầu bằng `load failed:` (mã lỗi API `model_load_failed`).

| Nguyên nhân | Cách xử lý |
|---|---|
| `nemo_toolkit not installed` | Cài NeMo theo README: PyTorch CUDA trước, rồi `nemo_toolkit[asr]`, rồi ghim lại PyTorch [ref:readme] |
| File `.nemo` bị thiếu hoặc hỏng (ví dụ sau khi chép bị gián đoạn) | Xóa file và tải lại; kích thước đúng là 2.436.157.440 byte |
| Không đủ RAM | Đóng bớt chương trình, giải phóng các mô hình local khác, rồi thử lại |
| Sai phiên bản Python | NeMo 2.6 / PyTorch 2.8 không hỗ trợ Python 3.14; dự án dùng Python 3.11 [ref:readme] |

### CUDA không khả dụng {#ts-cuda}

Dấu hiệu: lựa chọn GPU bị mờ, hoặc lỗi `CUDA GPU requested but torch.cuda.is_available() is False`.

1. Chạy [lệnh kiểm tra CUDA](#cuda-check).
2. Nếu phiên bản kết thúc bằng `+cpu`, việc cài NeMo từ PyPI đã thay PyTorch bằng bản chỉ chạy CPU — đây là sự cố dự án đã thực sự gặp. Cài lại bản CUDA từ index của PyTorch như trong README [ref:readme]:

```powershell
py -m uv pip install --python .venv/Scripts/python.exe torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu126
```

3. Nếu phiên bản là `+cu126` mà CUDA vẫn không khả dụng, hãy cập nhật driver NVIDIA (README ghi driver từ 528 trở lên cho CUDA 12.x) và kiểm tra `nvidia-smi`.
4. Khởi động lại backend sau mọi thay đổi: khả năng CUDA được xác định khi provider được tạo.

### GPU hết bộ nhớ {#ts-oom}

Dấu hiệu: thông báo lỗi có `CUDA out of memory`, hoặc nạp trên GPU thất bại nhưng trên CPU thì được.

1. **Giải phóng** các mô hình local khác trong Quản lý mô hình AI (PhoWhisper, Sortformer). Giữ `LOCAL_GPU_EXCLUSIVE=true` để ứng dụng tự làm việc này [ref:config].
2. Đóng các chương trình khác đang dùng GPU (game, trình duyệt dùng GPU nhiều). `nvidia-smi` liệt kê các chương trình này.
3. Giảm **batch size** về 1 và dùng xử lý theo đoạn (mặc định chia đoạn 30 giây theo khoảng lặng cho audio dài) trong **Cài đặt nâng cao**.
4. Chuyển về **CPU** — độ chính xác như nhau, chỉ chậm hơn.

Lưu ý `nvidia-smi` hiển thị bộ nhớ do allocator của PyTorch giữ trong cache là "đang dùng" kể cả khi không có tensor nào chiếm [ref:torch-cuda-notes]; ứng dụng làm trống cache sau warm-up và khi giải phóng.

### Lần nạp đầu chậm {#ts-slow-load}

Lần nạp đầu trong một tiến trình backend mới phải import NeMo và khôi phục checkpoint 2,44 GB: khoảng 50,9 s trên CPU và 11,4 s trên GPU ở máy phát triển, sau đó 6–9 s cho các lần nạp tiếp theo [ref:bench-report]. Đây là hành vi bình thường. Để không mất thời gian này giữa buổi demo, hãy bấm **Nạp** trước khi bắt đầu. Cold start được báo cáo riêng và không bao giờ tính vào RTF.

### GPU bỗng chậm sau một phiên dài {#ts-slow-gpu}

Trên GPU laptop Windows dung lượng nhỏ, bộ nhớ có thể tràn sang bộ nhớ dùng chung của hệ thống (WDDM). Nếu các lần chạy GPU chậm hơn hẳn bình thường, bấm **Nạp lại (Reload)** trên GPU: thao tác này chạy lại warm-up và giải phóng cache [ref:parakeet-code].

## Danh sách kiểm tra {#checklist}

- [ ] `torch.cuda.is_available()` là `True` (chỉ khi bạn muốn dùng GPU)
- [ ] Checkpoint có ở `backend/models/nvidia__parakeet-ctc-0.6b-Vietnamese/parakeet-ctc-0.6b-vi.nemo`
- [ ] Quản lý mô hình AI hiển thị **Sẵn sàng sử dụng** hoặc **Đã nạp vào bộ nhớ**
- [ ] **Kiểm tra** trả về OK
- [ ] Một đoạn thử 10–30 giây được nhận diện đúng ở [Nhận diện file ghi âm](/file)
- [ ] Precision để ở fp32
