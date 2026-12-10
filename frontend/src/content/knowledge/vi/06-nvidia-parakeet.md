---
title: Phân tích chuyên sâu NVIDIA Parakeet
description: Parakeet CTC 0.6B tiếng Việt từ trong ra ngoài: FastConformer, CTC, model card, NeMo/PyTorch, vòng đời nạp mô hình, CPU/GPU và số liệu đo thực tế trong lab.
---

## Tổng quan {#overview}

`nvidia/parakeet-ctc-0.6b-Vietnamese` là mô hình nhận diện giọng nói mà lab chạy **local**, trên chính CPU hoặc GPU của bạn, không qua bất kỳ cloud API nào. Đây là lựa chọn self-host tham chiếu ở mọi màn hình có phiên âm: Nhận diện trực tiếp, Nhận diện file ghi âm và So sánh hiệu năng.

Chương này tách bạch ba loại kiến thức rất dễ bị trộn lẫn:

1. **Họ Parakeet** — những gì NVIDIA công bố về các mô hình Parakeet nói chung (encoder FastConformer + decoder CTC, RNN-T hoặc TDT).
2. **Checkpoint cụ thể này** — những gì model card của mô hình CTC 0.6B tiếng Việt nói, và chỉ những điều đó.
3. **Cách lab triển khai và số liệu đo** — `backend/app/providers/stt/parakeet.py` tải, nạp, làm nóng và chạy mô hình ra sao, và đã đo được gì trên laptop phát triển.

Khả năng của một biến thể Parakeet (ví dụ native streaming hay local attention cho audio dài ở checkpoint khác) **không** mặc nhiên là khả năng của checkpoint tiếng Việt. Kiến thức nền về CTC, encoder và giải mã nằm ở chương [Cơ chế nhận diện giọng nói](/knowledge/speech-recognition).

## Công nghệ giải quyết vấn đề gì? {#problem}

Một nhóm cần transcript tiếng Việt về cơ bản có ba lựa chọn: dịch vụ ASR trên cloud, LLM đa phương thức, hoặc mô hình tự host. Tự host giải quyết những mối lo mà dịch vụ cloud không giải quyết được:

- **Dữ liệu ở lại trên máy của bạn.** Bản ghi lớp học hay cuộc họp không rời khỏi server.
- **Không có phí API theo phút.** Bù lại bạn trả tiền phần cứng, điện và vận hành — không phải bằng không (xem [Thiết kế hệ thống](/knowledge/system-design)).
- **Chạy offline** sau khi đã tải checkpoint.
- **Hành vi dự đoán được.** Cùng checkpoint, cùng cách giải mã → cùng kết quả; không có cập nhật mô hình "âm thầm".

Parakeet CTC 0.6B tiếng Việt là ứng viên tốt vì chuyên biệt cho tiếng Việt, được phát hành kèm giấy phép cho phép dùng thương mại rõ ràng, đủ nhỏ cho GPU laptop 4 GB, và — vì là CTC — giải mã rất nhanh.

## Giải thích đơn giản {#simple}

::: basic
**Parakeet là gì.** Một mạng nơ-ron gồm khoảng 600 triệu con số ("tham số") được học từ khoảng 2.000 giờ giọng nói tiếng Việt kèm transcript. Đưa vào một bản ghi âm, nó viết ra nội dung đã nói, có dấu câu và chữ hoa.

**Vì sao không cần internet.** Toàn bộ mô hình là một file (2,44 GB), tải một lần từ Hugging Face về thư mục `backend/models` của lab. Sau đó, nhận diện chỉ là phép tính trên bộ xử lý của chính bạn. Không có âm thanh nào bị gửi đi.

**Nó đọc âm thanh thế nào.** Mô hình nghe âm thanh theo từng lát rất nhỏ, nén mỗi 80 mili giây âm thanh thành một "bản tóm tắt", và với mỗi bản tóm tắt thì cho biết mẩu chữ nào (hoặc "không có gì") đang được nói. Sau đó một quy tắc đơn giản ghép các mẩu thành từ. Quy tắc đó là CTC, được giải thích từng bước ở [Cơ chế nhận diện giọng nói](/knowledge/speech-recognition#ctc).

**CPU hay GPU?** Cả hai đều chạy được. Trên laptop của lab, GPU xử lý câu ngắn nhanh hơn thời gian thực khoảng 30 lần, CPU khoảng 6–7 lần. Ba mươi phút audio mất 15 giây trên GPU và khoảng 2 phút trên CPU.

**Vì sao chuyên biệt tiếng Việt có thể là lợi thế.** Toàn bộ "sức chứa" của mô hình dành cho tiếng Việt: sáu thanh điệu, phương ngữ, chính tả tiếng Việt. Một mô hình đa ngôn ngữ phải chia cùng sức chứa đó cho hàng chục ngôn ngữ.

**Khi nào không phù hợp.** Nếu bạn cần tách người nói, dịch, tóm tắt ngay trong cùng một bước, ngôn ngữ khác tiếng Việt, hoặc phụ đề trực tiếp từng từ với độ trễ dưới một giây, bạn cần công cụ hoặc mô hình khác.
:::

::: technical
Tóm gọn một câu: Parakeet-CTC-0.6B tiếng Việt là **encoder FastConformer với subsampling 8× bằng tích chập depthwise-separable và lớp đầu ra CTC trên tokenizer BPE**, phát hành dưới dạng một archive NeMo `.nemo` duy nhất, chạy qua `ASRModel.restore_from(...)` và `model.transcribe(...)` trên PyTorch. Đây là mô hình không streaming (ngữ cảnh đầy đủ); lab cung cấp nhận diện trực tiếp bằng suy luận theo chunk bao quanh nó.
:::

## Kiến trúc {#architecture}

```mermaid
flowchart LR
  A["Audio: mono 16 kHz float32"] --> B["Trích xuất đặc trưng: log-mel, bước 10 ms"]
  B --> C["Subsampling: 3 lớp conv depthwise-separable, 8x, 80 ms mỗi khung"]
  C --> D["Các khối FastConformer: self-attention + conv kernel 9 + feed-forward"]
  D --> E["CTC decoder: linear + softmax trên token BPE + blank"]
  E --> F["Thu gọn greedy: gộp lặp, bỏ blank"]
  F --> G["Transcript có dấu câu + timestamp từ/đoạn/ký tự"]
```

Sơ đồ tổng quát theo yêu cầu — **Audio → Trích xuất đặc trưng → FastConformer Encoder → CTC Decoder → Transcript** — chính là "xương sống" năm khối của sơ đồ trên; các khối thêm vào cho thấy subsampling và quy tắc thu gọn diễn ra ở đâu.

### Họ mô hình Parakeet {#parakeet-family}

Tài liệu NeMo của NVIDIA định nghĩa Parakeet là "một họ mô hình ASR có FastConformer Encoder và decoder CTC, RNN-T hoặc TDT", và liệt kê các checkpoint như Parakeet-CTC-0.6B/1.1B, Parakeet-RNNT-0.6B/1.1B, Parakeet-TDT-1.1B và Parakeet-TDT-0.6B V2 [ref:nemo-asr-models].

| Biến thể (ví dụ) | Decoder | Ngôn ngữ theo model card | Giấy phép theo model card | Ghi chú |
|---|---|---|---|---|
| parakeet-ctc-1.1b | CTC | Tiếng Anh, chữ thường, không dấu câu | CC-BY-4.0 | Phát triển cùng Suno.ai [ref:hf-parakeet-ctc-1.1b] |
| parakeet-tdt-0.6b-v3 | TDT | 25 ngôn ngữ châu Âu (không có tiếng Việt) | CC-BY-4.0 | Có PnC; local attention cho audio dài; script chunked streaming [ref:hf-parakeet-tdt-v3] |
| **parakeet-ctc-0.6b-Vietnamese** | **CTC** | **Tiếng Việt** (tiêu đề: "Unified Vietnamese–English CS") | **NVIDIA Open Model License Agreement** | Mô hình của lab [ref:hf-parakeet-vi] |

Thông tin xác minh ngày 2026-12-09. Ý chính của bảng: giấy phép, ngôn ngữ và tính năng khác nhau **theo từng checkpoint**. Local attention cho audio dài và script streaming được ghi cho TDT v3 không được ghi cho checkpoint CTC tiếng Việt.

### FastConformer {#fastconformer}

FastConformer là thiết kế lại của NVIDIA cho encoder Conformer (Transformer bổ sung tích chập). Bài báo của Rekesh và cộng sự (ASRU 2023) thay đổi sơ đồ giảm mẫu [ref:fastconformer-2023]:

- **Giảm mẫu 8× thay vì 4×**: khung đi từ 10 ms lên 80 ms, dùng ba lớp subsampling tích chập depthwise-separable với 256 kênh.
- **Kernel tích chập nhỏ hơn** trong các khối Conformer: 9 thay vì 31.
- Kết quả bài báo báo cáo: encoder ít hơn khoảng 2,9 lần phép nhân-cộng khi dùng global attention và nhanh hơn khoảng 2,8 lần so với Conformer tương đương; tài liệu NeMo mô tả encoder "nhanh hơn khoảng 2,4 lần" trong phép so sánh riêng của họ [ref:nemo-asr-models].
- **Attention ngữ cảnh giới hạn** kèm một global token, sau khi fine-tune, giúp mô hình trong bài báo phiên âm tới 11 giờ trong một lượt.

::: vendor
Model card Parakeet tiếng Việt mô tả mô hình là "Parakeet-CTC (còn gọi là FastConformer-CTC) … phiên bản tối ưu của mô hình Conformer … với downsampling tích chập depthwise-separable 8x và hàm mất mát CTC", có 600 triệu tham số [ref:hf-parakeet-vi]. Số lớp, kích thước ẩn và số attention head không được ghi trên card; chúng nằm trong cấu hình đóng gói kèm checkpoint.
:::

::: technical
Vì sao 8× quan trọng với mô hình này: một giây lời nói thành 12,5 khung encoder. Một chunk 30 giây là 375 khung, nên ma trận self-attention mỗi head mỗi lớp có $375^2 \approx 1{,}4 \times 10^5$ phần tử — rất rẻ. Ba mươi phút trong một lượt sẽ là 22.500 khung và $\approx 5 \times 10^8$ phần tử mỗi head mỗi lớp — đó là lý do model card cảnh báo độ dài đầu vào tối đa phụ thuộc bộ nhớ GPU và lab chia nhỏ audio dài. Model card không nói checkpoint tiếng Việt được fine-tune cho attention ngữ cảnh giới hạn, nên lab không chuyển nó sang local attention.
:::

### CTC decoder {#ctc-decoder}

Bên trên encoder là một đầu CTC: phép chiếu tuyến tính từ mỗi khung encoder sang kích thước từ vựng cộng một blank, rồi log-softmax. Giải mã là quy tắc thu gọn của Graves và cộng sự (2006) — gộp lặp, rồi bỏ blank [ref:graves-ctc-2006]. Với greedy decoding mặc định của NeMo, đây là argmax theo từng khung, nên thời gian giải mã không đáng kể so với encoder.

Tokenizer là loại subword (BPE) xây dựng từ transcript huấn luyện; mô hình được huấn luyện bằng ví dụ `speech_to_text_ctc_bpe.py` của NeMo với cấu hình FastConformer CTC [ref:hf-parakeet-vi]. Card không công bố kích thước từ vựng.

Khác với các thành viên TDT và RNN-T trong họ [ref:tdt-2023], checkpoint này **không có prediction network**: đầu ra ở các khung khác nhau độc lập có điều kiện khi đã biết audio. Điều đó làm nó nhanh và song song hoàn toàn, và cũng là lý do có một mô hình ngôn ngữ bên ngoài tuỳ chọn.

### Model card nói gì {#model-card-facts}

::: vendor
Tính đến 2026-12-09, theo model card và danh sách file [ref:hf-parakeet-vi] [ref:hf-parakeet-vi-files]:

| Hạng mục | Model card |
|---|---|
| Tên / phiên bản | Parakeet-CTC-0.6B Unified Vietnamese–English CS; phiên bản "Parakeet-CTC-0.6B-unified ASR Vietnamese_1.1" |
| Kiến trúc | FastConformer-CTC, downsampling conv depthwise-separable 8×, hàm mất mát CTC |
| Số tham số | 600 triệu |
| Giấy phép | NVIDIA Open Model License Agreement; "sẵn sàng cho mục đích thương mại và phi thương mại" |
| Ngôn ngữ | Tiếng Việt (vi) |
| Đầu vào | Audio (.wav, .mp3, .flac, .ogg, .m4a), **bắt buộc mono**, độ dài tối đa phụ thuộc bộ nhớ GPU |
| Đầu ra | Chuỗi văn bản; phần lớn transcript huấn luyện có dấu câu và chữ hoa do Qwen3 sinh (FLEURS giữ PnC gốc); "không xử lý ký tự đặc biệt" |
| Timestamp | `transcribe(..., timestamps=True)` → `timestamp['word']`, `['segment']`, `['char']` |
| Checkpoint | `parakeet-ctc-0.6b-vi.nemo`, 2,44 GB |
| LM tuỳ chọn | KenLM 4-gram `.bin` (174 MB) + lexicon đã lọc (9,1 MB); decoder Flashlight, beam_size 64, beam_alpha 0.3, beam_beta 0.5, beam_size_token 32, beam_threshold 20.0; LM huấn luyện trên Wikipedia tiếng Việt + từ điển + tên riêng/địa danh |
| Dữ liệu huấn luyện | ~2.000 giờ từ 10 bộ dữ liệu: Common Voice 20.0, VietMed-L, LSVSC, FLEURS, InfoRe 2, FOSD, VAIS, VLSP 2020, VSV-1100, MS-SNSD |
| WER (không tính lỗi PnC) | Blind test: VIVOS 5.96, VLSP 2021 Task 2 8.99, ViMD 11.02, Gigaspeech 2 11.23 (TB 9.30). In-domain: MCV-Vi-20 8.58, FOSD 9.67, LSVSC 5.15, FLEURS 6.86, VLSP 2021 Task 1 13.60, VietMed 14.52 (TB 9.73) |
| Runtime / phần cứng | NeMo 2.6; GPU Ampere, Blackwell, Hopper, Volta (đã kiểm thử trên A10, A100, A30, H100, Jetson Orin, L4, L40, T4, V100); ưu tiên Linux |
| Fine-tune | Được hỗ trợ (dùng làm checkpoint tiền huấn luyện) |

Trang giấy phép có tiêu đề "NVIDIA Open Model License Agreement" (sửa đổi lần cuối 2025-10-24), nêu rằng mô hình được dùng thương mại và NVIDIA không nhận quyền sở hữu với đầu ra [ref:nvidia-open-model-license]. Hãy đọc toàn văn thoả thuận trước khi triển khai thương mại; phần tóm tắt này không phải tư vấn pháp lý.
:::

Card không nêu sample rate đầu vào, cũng không nói bảng WER dùng greedy hay có LM. Tài liệu suy luận của NeMo ghi audio phải là 16 kHz mono [ref:nemo-asr-inference], và ghi chú nghiên cứu của lab ghi nhận `sample_rate: 16000` trong cấu hình preprocessor của checkpoint [ref:project-model-research].

::: warning Những gì không có trên card
Model card (2026-12-09) không ghi nhận native streaming, xuất ONNX, TensorRT hay bản lượng tử hoá (INT8/INT4) của checkpoint này. Hugging Face hub có liệt kê một số bản lượng tử hoá do bên thứ ba tạo, nhưng chưa được đánh giá. Vì vậy lab **không** tuyên bố tính năng nào trong số này.
:::

## Cơ chế hoạt động {#how-it-works}

### NVIDIA NeMo và PyTorch {#nemo-pytorch}

::: basic
**PyTorch** là "động cơ" làm toán (nhân ma trận trên CPU hoặc GPU). **NeMo** là bộ công cụ của NVIDIA xây trên PyTorch, biết cách lắp ráp mô hình giọng nói: đọc file `.nemo`, tính spectrogram, chạy encoder và giải mã CTC. Lab gọi NeMo; NeMo gọi PyTorch; PyTorch gọi CPU hoặc GPU CUDA.
:::

::: technical
| Lớp | Vai trò trong lab | Phiên bản trên máy phát triển |
|---|---|---|
| `nemo_toolkit[asr]` | Khôi phục lớp mô hình từ archive `.nemo` (cấu hình + trọng số + tokenizer), cung cấp `transcribe()`, tiền xử lý, giải mã, timestamp | 2.6.2 (card: NeMo 2.6) |
| PyTorch | Tensor, suy luận không autograd (`torch.inference_mode()`), kernel CUDA, caching allocator, `torch.autocast` | 2.8.0+cu126 |
| CUDA runtime / driver | Thực thi trên GPU | Wheel CUDA 12.6, driver 546.30 |
| `huggingface_hub` | Tải file checkpoint duy nhất | — |

File `.nemo` là archive của NeMo đóng gói cấu hình mô hình, trọng số đã huấn luyện và các thành phần tokenizer, nên `restore_from()` dựng lại đúng lớp con `ASRModel` (ở đây là mô hình CTC BPE) mà không cần code mô tả kiến trúc. Bản thân việc import NeMo đã tốn thời gian (hàng chục giây ở lần import đầu), thể hiện rõ trong số đo cold load của lab.
:::

### Vòng đời nạp mô hình trong lab {#loading-lifecycle}

Không có gì được nạp khi backend khởi động. Registry tạo mỗi provider một instance theo kiểu lười (lazy), và mô hình chỉ được nạp ở lần dùng đầu tiên hoặc từ màn hình Quản lý mô hình AI [ref:project-registry].

```mermaid
sequenceDiagram
  participant UI as Quản lý mô hình hoặc request đầu tiên
  participant P as ParakeetProvider
  participant R as Registry
  participant HF as Hugging Face Hub
  participant NM as NeMo + PyTorch
  UI->>P: load(device)
  alt chưa có checkpoint
    P->>HF: hf_hub_download(model, "parakeet-ctc-0.6b-vi.nemo")
    HF-->>P: backend/models/nvidia__parakeet-ctc-0.6b-Vietnamese/...
  end
  opt device là cuda
    P->>R: make_room_on_gpu(self)
    R-->>P: giải phóng các model local khác trên CUDA
  end
  P->>NM: import nemo.collections.asr
  P->>NM: ASRModel.restore_from(path, map_location=device)
  P->>NM: model.eval() rồi model.to(device)
  opt device là cuda
    P->>NM: warm-up transcribe 2 s nhiễu, rồi synchronize + empty_cache
  end
  P-->>UI: loaded, import_s, load_s, cuda_warmup_s
```

Từng bước, theo `backend/app/providers/stt/parakeet.py` [ref:project-parakeet-provider]:

1. **Mô hình lưu ở đâu.** `local_dir` = `MODELS_DIR` / `nvidia__parakeet-ctc-0.6b-Vietnamese`, file `parakeet-ctc-0.6b-vi.nemo`. Trên máy phát triển: `backend/models/nvidia__parakeet-ctc-0.6b-Vietnamese/parakeet-ctc-0.6b-vi.nemo` (2,44 GB). Repository công khai nên `HF_TOKEN` là tuỳ chọn.
2. **Tải về** bằng `hf_hub_download(..., local_dir=...)`. Nếu file đã có, lời gọi trả về dưới 2 s và được báo là "already cached".
3. **Độc quyền GPU.** Trước khi nạp lên CUDA, `make_room_on_gpu` giải phóng mọi model local khác đang nằm trên GPU khi `LOCAL_GPU_EXCLUSIVE=true` (mặc định). Lý do có ghi trong chú thích code: Parakeet + PhoWhisper + Sortformer chiếm 3,9/4,0 GB, gây OOM hoặc phân trang WDDM âm thầm làm sai lệch số đo thời gian [ref:project-registry].
4. **Khôi phục** bằng `ASRModel.restore_from(path, map_location=device)`, rồi `eval()` và `.to(device)`. Trên CPU, `TORCH_NUM_THREADS` (nếu đặt > 0) cố định số luồng.
5. **Làm nóng CUDA.** Một lần phiên âm 2 giây nhiễu mức thấp, `torch.cuda.synchronize()`, rồi `torch.cuda.empty_cache()`. Được tính vào thời gian nạp, không bao giờ tính vào thời gian suy luận.
6. **Chuyển** giữa CPU và GPU mà không đọc lại từ đĩa (`_move`), xoá cache CUDA khi rời GPU.
7. **Giải phóng** bỏ tham chiếu, chạy `gc.collect()` và `torch.cuda.empty_cache()`.

::: project
Vì sao có bước 5 — báo cáo benchmark, mục 6 [ref:project-benchmark-report]: lần suy luận CUDA đầu tiên cấp phát ~4,7 GB trên GPU 4 GB, tràn sang bộ nhớ hệ thống dùng chung (WDDM), và caching allocator của PyTorch tiếp tục dùng lại các khối bị tràn đó. RTF audio dài trên GPU là 0,054 với VRAM đỉnh 4,69 GB; sau khi thêm warm-up + `empty_cache` lúc nạp, RTF còn **0,0083** với đỉnh 2,49 GB.
:::

### Suy luận trên CPU và GPU {#cpu-gpu-inference}

::: basic
Cùng một file mô hình chạy được trên cả hai. CPU có vài nhân mạnh; GPU có hàng nghìn nhân nhỏ, rất hợp với các phép nhân ma trận lớn trong encoder. Trong lab, cả hai cho ra **cùng một văn bản** (WER giống hệt ở fp32), chỉ khác tốc độ.
:::

::: technical
`_decode()` bọc `model.transcribe()` trong `torch.inference_mode()` (không ghi chép autograd). Trên CPU, PyTorch dùng thread pool nội bộ — lab đo được trung bình ~7,6 nhân bận trên Ryzen 8 nhân/16 luồng. Trên CUDA, encoder chạy thành các kernel GPU; provider gọi `torch.cuda.synchronize()` trước khi dừng đồng hồ để thời gian đo bao gồm mọi công việc GPU còn trong hàng đợi.

Độ chính xác số: trên CUDA, tuỳ chọn `fp16`/`bf16` dùng `torch.autocast` — trọng số vẫn ở fp32 trong bộ nhớ, chỉ một số phép toán chạy ở half precision. Đây **không** phải lượng tử hoá trọng số và không làm giảm một nửa VRAM cho trọng số.
:::

::: project
Benchmark B1, run `984090bf` (VIVOS-50, 213,7 s audio, 3 lần lặp + 1 warm-up) [ref:project-benchmark-report]:

| Target | WER | CER | RTF | Latency TB / p95 (s) | Cold load (s) | VRAM đỉnh |
|---|---|---|---|---|---|---|
| CPU fp32 | 5,76% | 2,78% | 0,151 | 0,644 / 0,968 | 50,9* | — |
| GPU fp32 | 5,76% | 2,78% | **0,034** | 0,147 / 0,158 | 11,4 | 2,37 GB |
| GPU fp16 (autocast) | 8,80% | 6,23% | 0,037 | 0,157 / 0,219 | 11,5 | 2,34 GB |

\* Lần nạp đầu tiên trong process, gồm cả import NeMo (~10–30 s); các lần sau 6–9 s. Cold load GPU gồm warm-up CUDA. GPU nhanh hơn CPU ~4,4 lần. fp16 autocast **không nhanh hơn và kém chính xác hơn** (lỗi xoá 21 → 78), nên không khuyến nghị.
:::

### Phiên âm theo batch {#batch-transcription}

`model.transcribe()` nhận danh sách đường dẫn file hoặc mảng NumPy và tham số `batch_size` [ref:nemo-asr-inference]. Lab luôn truyền mảng float32 trong bộ nhớ (đã được pipeline audio giải mã và resample về 16 kHz), nên NeMo không bao giờ đụng tới file MP3/M4A gốc.

- **Audio ngắn** (≤ 1,2 × `parakeet_chunk_seconds`, tức ≤ 36 s với mặc định 30 s): một lời gọi với một clip.
- **Audio dài**: `plan_vad()` lên kế hoạch các chunk ~30 s cắt tại điểm yên lặng nhất gần mỗi ranh giới mục tiêu, các clip được giải mã theo nhóm `batch_size`, và `merge_chunk_words()` dịch timestamp từ về thời gian tuyệt đối rồi ghép các chunk. `CancelToken` được kiểm tra giữa các nhóm.

::: project
Benchmark B4, run `200595e8` (VIVOS-long, 1804,9 s ≈ 30 phút, cả file) [ref:project-benchmark-report]: GPU fp32 WER 9,18%, RTF **0,0083**, xử lý 15,0 s, VRAM đỉnh 2,49 GB; CPU fp32 WER 9,18%, RTF 0,068, 123,2 s, RSS đỉnh 8,0 GB. Audio 60 phút **chưa** được đo.
:::

::: project
Benchmark B8, run `b5605240` / `92b1074b` (VIVOS-20, CPU, 4 request đồng thời): throughput 8,30 / 7,59 giây audio mỗi giây so với ≈ 6,6 s/s khi chạy tuần tự; latency mỗi request tăng lên trung bình 1,84–2,02 s; cả 80 kết quả giống hệt chạy tuần tự. Một instance mô hình xử lý tuần tự (provider giữ một khoá), nên chạy đồng thời chỉ thêm thời gian xếp hàng, không tăng throughput. Muốn tăng throughput cần batching hoặc nhiều instance [ref:project-benchmark-report].
:::

### Buffered inference và native streaming {#buffered-vs-streaming}

::: basic
"Streaming" theo nghĩa chặt là mô hình cập nhật chữ liên tục trong khi bạn vẫn đang nói. Parakeet tiếng Việt không được phát hành như một mô hình streaming. Vì thế màn hình Nhận diện trực tiếp của lab gom khoảng 10 giây audio, cắt tại một khoảnh khắc yên lặng, phiên âm đoạn đó và hiển thị kết quả — khoảng một độ dài chunk cộng chừng một giây sau khi bạn nói. Giữa các kết quả chính thức, lab có thể hiện văn bản tạm thời ("partial") bằng cách phiên âm lại đoạn chưa kết thúc.
:::

::: technical
NeMo phân biệt pipeline **buffered**, dùng "các chunk chồng lấn với bất kỳ mô hình offline nào", với mô hình streaming **cache-aware** "xử lý mỗi khung một lần nhờ các activation được cache" và phải được huấn luyện riêng cho việc đó [ref:nemo-asr-inference] [ref:nemo-asr-models]. Checkpoint tiếng Việt là mô hình offline ngữ cảnh đầy đủ; không có gì trên card cho thấy nó được huấn luyện kiểu cache-aware. Provider khai báo `native_streaming=False, buffered_streaming=True`.

Đường đi của chế độ live, theo `backend/app/recording/session.py` [ref:project-live-session]:

1. AudioWorklet trên trình duyệt resample về PCM16 16 kHz và gửi các frame có số thứ tự qua WebSocket.
2. Mọi frame được ghi nối vào `audio.pcm` trên đĩa trước tiên (thu âm không bao giờ chờ AI).
3. Khi đã có ≥ `LIVE_CHUNK_SECONDS` (mặc định 10) chưa xử lý, bộ lập lịch cắt tại **điểm yên lặng nhất trong 2 s cuối** và đưa một `ChunkTask` (chỉ là khoảng chỉ số mẫu) vào hàng đợi có giới hạn (`LIVE_QUEUE_MAX`, mặc định 4); phần tràn đưa vào danh sách backlog, không bao giờ bị bỏ.
4. Worker suy luận đọc đoạn đó từ đĩa, bỏ qua đoạn hoàn toàn im lặng, và gọi `ParakeetProvider.transcribe()` trong thread pool local; timestamp từ được cộng thêm offset của chunk.
5. Partial tuỳ chọn: cứ 2 s, nếu worker rảnh, chunk đang mở được giải mã lại (chỉ với mô hình local, nên không tốn phí cloud).
6. Khi Kết thúc, phần audio còn lại bị buộc thành chunk cuối; file WAV và transcript được ghi ra.
:::

::: project
Benchmark B6, phiên live `8ee99e68` (Parakeet CPU, chunk 10 s, 19,6 s audio có tạm dừng/tiếp tục): latency mỗi chunk trung bình 0,95 s (n = 3, chưa có p95), transcript cuối xuất hiện 0,96 s sau khi Kết thúc, 0 khoảng trống sequence, 0 audio bị mất. Văn bản chính thức của một chunk xuất hiện khoảng chunk_seconds + ~1 s sau khi nói [ref:project-benchmark-report].
:::

### Timestamp {#timestamps-parakeet}

Với `timestamps=True`, NeMo trả về một `Hypothesis` có dict `timestamp` chứa các mục `word`, `segment` và `char` [ref:hf-parakeet-vi]. Lab chuyển chúng trong `_hyp_to_dict()` thành danh sách `{"word","start","end"}` và `{"start","end","text"}` làm tròn tới mili giây. Chúng được dùng để xuất SRT, ghép chunk, và căn chỉnh từ ASR với lượt nói của Sortformer ở màn hình Phân đoạn người nói.

Giới hạn độ chính xác: một khung encoder dài 80 ms và CTC phát token dạng "gai nhọn", nên ranh giới từ chỉ gần đúng. Lab phát hiện timestamp CTC lệch ~0,1–0,3 s ở biên chunk; ghép chunk chồng lấn chỉ dựa vào timestamp sinh ra từ bị lặp/mất (overlap 10/2: WER 12,27%, 157 lỗi chèn), đã sửa bằng căn chỉnh văn bản trong vùng chồng lấn (WER 9,96%, 46 lỗi chèn) [ref:project-benchmark-report].

### Mô hình ngôn ngữ và lexicon tuỳ chọn {#lm-lexicon}

Repository của mô hình kèm một file KenLM 4-gram nhị phân (174 MB) và một lexicon đã lọc (9,1 MB) dành cho beam search với decoder Flashlight, cùng bộ tham số khuyến nghị ghi trên card [ref:hf-parakeet-vi-files] [ref:hf-parakeet-vi]. Tài liệu NeMo giải thích điểm shallow fusion `acoustic_score + beam_alpha*lm_score + beam_beta*seq_length`, và cho biết KenLM cùng các beam decoder không được cài sẵn [ref:nemo-ngram-lm].

::: unverified
Lab **không** dùng LM hay lexicon: lab giải mã greedy. Việc cài binding Flashlight trên Windows chưa được xác minh, và ảnh hưởng của LM tới WER (VIVOS hay audio lớp học) chưa được đo. Card không công bố WER có và không có LM. Lexicon còn có thể chặn những tên riêng, thuật ngữ mới đúng nhưng không có trong danh sách.
:::

## Ví dụ thực tế {#example}

### Code mẫu từ project {#code-examples}

**1. Tải về và khôi phục** — chuyển thể từ `ParakeetProvider.download()` / `load()` trong `backend/app/providers/stt/parakeet.py` [ref:project-parakeet-provider]:

```python
from pathlib import Path
from huggingface_hub import hf_hub_download
import nemo.collections.asr as nemo_asr

MODEL = "nvidia/parakeet-ctc-0.6b-Vietnamese"
CKPT = "parakeet-ctc-0.6b-vi.nemo"
local_dir = Path("backend/models") / MODEL.replace("/", "__")   # MODELS_DIR / nvidia__parakeet-ctc-0.6b-Vietnamese

hf_hub_download(MODEL, CKPT, local_dir=str(local_dir))           # chỉ lần đầu; các lần sau chạy offline

device = "cuda"   # hoặc "cpu"
model = nemo_asr.models.ASRModel.restore_from(str(local_dir / CKPT), map_location=device)
model.eval()
model = model.to(device)
```

**2. Làm nóng CUDA** — phương thức thật trong cùng file:

```python
def _cuda_warmup(self) -> float:
    import torch
    t0 = time.perf_counter()
    x = (0.01 * np.random.default_rng(0).standard_normal(16000 * 2)).astype(np.float32)
    with torch.inference_mode():
        self._model.transcribe([x], batch_size=1, timestamps=True, verbose=False)
    torch.cuda.synchronize()
    torch.cuda.empty_cache()
    return round(time.perf_counter() - t0, 2)
```

**3. Giải mã với autocast tuỳ chọn** — phương thức `_decode()` thật:

```python
def _decode(self, clips: list[np.ndarray], options: STTOptions) -> list:
    import torch
    model = self._model
    precision = options.precision if self._device == "cuda" else "fp32"
    dtype = {"fp16": torch.float16, "bf16": torch.bfloat16}.get(precision)
    with torch.inference_mode():
        if dtype is not None:
            with torch.autocast("cuda", dtype=dtype):
                return model.transcribe(clips, batch_size=max(1, options.batch_size),
                                        timestamps=options.timestamps, verbose=False)
        return model.transcribe(clips, batch_size=max(1, options.batch_size),
                                timestamps=options.timestamps, verbose=False)
```

**4. Đọc hypothesis** — dùng trong một script độc lập, tương tự `_hyp_to_dict()`:

```python
import numpy as np
import soundfile as sf

audio, sr = sf.read("sample_16k_mono.wav", dtype="float32")   # phải sẵn là 16 kHz mono
assert sr == 16000 and audio.ndim == 1

hyp = model.transcribe([audio], batch_size=1, timestamps=True, verbose=False)[0]
print(hyp.text)
for w in hyp.timestamp["word"]:
    print(f'{w["start"]:7.2f} {w["end"]:7.2f}  {w["word"]}')
```

`soundfile` chỉ dùng cho ví dụ độc lập này; bên trong lab, audio được giải mã bằng FFmpeg và truyền vào dưới dạng mảng. Provider báo lỗi `bad_sample_rate` nếu có audio khác 16 kHz đi tới nó.

### Biến số đo thành năng lực xử lý {#numbers}

RTF (real-time factor) = thời gian xử lý ÷ thời lượng audio. Từ B1, RTF CPU 0,151 nghĩa là mỗi giây audio tốn 0,151 s xử lý, tức nhanh hơn thời gian thực khoảng 6,6 lần; RTF GPU 0,034 là khoảng 29 lần. File 30 phút ở B4 với RTF 0,0083 mất 15,0 s. Hãy nhớ RTF là thông lượng, không phải độ trễ live.

```calculator
rtf
```

Bộ nhớ trọng số: 600 triệu tham số × 4 byte (fp32) ≈ 2,4 GB, khớp với file checkpoint 2,44 GB và với đỉnh VRAM 2,37 GB (torch) đo trên câu ngắn — trọng số chiếm phần lớn. Máy tính dưới đây không tính activation, CUDA context và phần dư của allocator.

```calculator
model-memory
```

Với chế độ live, hãy kết hợp độ dài chunk, thời gian suy luận mỗi chunk và số bản ghi đồng thời:

```calculator
concurrency
```

## Phân tích chuyên sâu {#deep-dive}

### Vì sao fp16 autocast làm hại mô hình này {#fp16}

::: technical
Hai hiệu ứng giải thích B1. **Tốc độ**: với câu ngắn trên GPU nhỏ, thời gian chạy bị chi phối bởi việc khởi chạy kernel, trích xuất đặc trưng và chi phí cố định, chứ không phải băng thông nhân ma trận, nên half precision lợi rất ít (RTF 0,034 → 0,037). **Độ chính xác**: autocast thay đổi số học bên trong encoder và log-softmax; với đầu CTC huấn luyện ở fp32, những dịch chuyển nhỏ có thể khiến argmax của một token lật thành blank — đúng như số lỗi xoá cho thấy (21 → 78). Bộ nhớ trọng số không giảm khi autocast (đỉnh 2,37 → 2,34 GB). Model card không công bố kết quả half precision. Kết luận cho lab: giữ fp32, trừ khi một phép đo sau này trên phần cứng của bạn cho kết quả khác.
:::

### Audio dài và bộ nhớ {#long-audio}

::: technical
Model card cho biết độ dài đầu vào tối đa bị giới hạn bởi bộ nhớ GPU [ref:hf-parakeet-vi]; encoder dùng self-attention đầy đủ nên bộ nhớ tăng theo bình phương số khung. Vì vậy provider chia mọi audio dài hơn 1,2 × `parakeet_chunk_seconds` (thiết lập trong `backend/app/core/config.py`, mặc định 30.0) thành các chunk cắt theo khoảng lặng, giải mã theo batch và chỉ giữ văn bản cùng timestamp từ của từng chunk — tensor trung gian không bị tích luỹ trên GPU. VRAM đỉnh đo được với 30 phút vẫn ở 2,49 GB.

NeMo mô tả chế độ local attention cho audio dài (`change_attention_model("rel_pos_local_attn", ...)`) [ref:nemo-asr-inference], và bài báo FastConformer cho thấy cách này hiệu quả sau khi fine-tune với global token [ref:fastconformer-2023]. Checkpoint tiếng Việt có giữ được độ chính xác với local attention hay không thì **chưa xác minh**, nên lab không dùng.

Ranh giới chunk có giá của nó: B5 cho thấy giải mã cả file (tự cắt ~30 s theo khoảng lặng) đạt WER 9,18% và VAD 10 s đạt 7,84%, so với cắt cứng 10 s là 11,58% (run `833a2770`). Xem [Cơ chế nhận diện giọng nói](/knowledge/speech-recognition#chunk-boundary).
:::

### Yêu cầu triển khai {#deployment}

| Yêu cầu | Lab dùng / đo được | Nhà cung cấp nêu |
|---|---|---|
| Hệ điều hành | Windows 11 native (không WSL) — chạy được | Ưu tiên/hỗ trợ Linux |
| GPU | RTX 3050 Ti Laptop 4 GB (Ampere), driver 546.30 — chạy được | Ampere, Blackwell, Hopper, Volta; kiểm thử trên GPU data center và Jetson Orin |
| Chỉ CPU | Ryzen 7 5800H, RTF 0,151 (câu ngắn), 0,068 (30 phút) | Card không đề cập |
| RAM | RSS đỉnh 4,4 GB (CPU, câu ngắn) đến 8,0 GB (CPU, 30 phút) | Không nêu |
| VRAM | Đỉnh 2,37–2,49 GB (fp32) | Không nêu |
| Ổ đĩa | Checkpoint 2,44 GB (+ 183 MB LM/lexicon nếu dùng) | Kích thước file trên hub |
| Phần mềm | Python 3.11, torch 2.8.0+cu126, nemo_toolkit 2.6.2 | NeMo 2.6, `pip install -U nemo_toolkit['asr']` |
| Mạng | Chỉ cần cho lần tải đầu | — |

Hướng dẫn cài đặt từng bước ở [Cài đặt Parakeet](/guide/setup-parakeet); kiến thức phần cứng ở [Phần cứng và hạ tầng](/knowledge/hardware-infrastructure).

### Vì sao chuyên biệt tiếng Việt có thể là lợi thế {#vietnamese-specialization}

::: technical
Một mô hình 600 triệu tham số có tokenizer, dữ liệu huấn luyện và nhãn PnC đều là tiếng Việt sẽ dành toàn bộ từ vựng và sức chứa cho âm tiết và dấu thanh tiếng Việt, thay vì chia một tokenizer đa ngôn ngữ cho nhiều hệ chữ. Tập huấn luyện ~2.000 giờ gồm mười bộ dữ liệu, ví dụ giọng đọc thu thập cộng đồng (Common Voice), giọng nói y khoa (VietMed-L) và một bộ dữ liệu giọng nói có nhiễu (MS-SNSD) [ref:hf-parakeet-vi]. Cái giá là phạm vi: mô hình không dịch, không phiên âm ngôn ngữ khác, và thuật ngữ tiếng Anh phụ thuộc vào phần huấn luyện "CS" Việt–Anh mà chưa có đánh giá công bố.
:::

## Ưu điểm {#advantages}

- **Local và riêng tư**: không âm thanh nào rời máy; chạy offline sau một lần tải.
- **Nhanh**: CTC greedy decoding; trên GPU laptop 4 GB, 30 phút audio xong trong 15 s; CPU vẫn nhanh hơn thời gian thực ~6,6 lần với câu ngắn.
- **Chính xác với tiếng Việt sạch**: normalized WER 5,76% trên VIVOS-50 trong lab, khớp với con số VIVOS 5,96% trên card.
- **Đầu ra dễ đọc**: có dấu câu và chữ hoa.
- **Timestamp mức từ** cho phụ đề, căn chỉnh phân đoạn người nói và ghép chunk.
- **Giấy phép rõ ràng** cho phép dùng thương mại (NVIDIA Open Model License Agreement).
- **Tất định**: CPU và GPU fp32 cho WER giống hệt; chạy đồng thời cho kết quả giống hệt.

## Hạn chế {#limitations}

- **Không phải mô hình native streaming**: phụ đề live theo chunk, trễ ~độ dài chunk + ~1 s.
- **Attention đầy đủ**: audio dài phải chia chunk; ranh giới chunk có thể làm giảm độ chính xác.
- **Không phân đoạn người nói, không dịch, chỉ tiếng Việt.**
- **Audio điện thoại / băng hẹp** kém rõ rệt trong lab (không có bản chuẩn nên không có WER).
- **Không có bản ONNX, TensorRT hay lượng tử hoá được công bố** cho checkpoint này; fp16 autocast làm giảm độ chính xác ở đây.
- **Khởi động lạnh**: lần nạp đầu 50,9 s trên CPU (gồm import NeMo), 11,4 s trên GPU.
- **Phần cứng và hệ điều hành** dùng ở đây (Windows, GPU laptop 4 GB) nằm ngoài cấu hình kiểm thử nhà cung cấp liệt kê.
- **Một instance = tuần tự**: chạy đồng thời làm tăng độ trễ, không tăng throughput.

### Khi nào Parakeet không phù hợp {#when-not-suitable}

| Nhu cầu | Vì sao Parakeet tiếng Việt không hợp | Nên xem |
|---|---|---|
| Phụ đề live từng từ, dưới một giây | Mô hình offline; live chỉ theo chunk | Dịch vụ native streaming; [Nhận diện thời gian thực](/knowledge/realtime-speech) |
| Nhiều ngôn ngữ trong một mô hình | Chỉ tiếng Việt | [Hệ sinh thái Whisper](/knowledge/whisper-ecosystem) |
| Transcript + tóm tắt + trả lời có cấu trúc trong một lần gọi | Chỉ làm ASR | [Gemini đa phương thức](/knowledge/gemini-multimodal) |
| Không có GPU mà nhiều luồng đồng thời | CPU ≈ 6–7 luồng thời gian thực theo lý thuyết, chưa tính xếp hàng | Dịch vụ ASR được quản lý hoặc server GPU |
| Ai nói lúc nào | Không phân đoạn người nói | Sortformer ở [Phân đoạn người nói](/diarization) |
| Nhiều thuật ngữ chuyên ngành hoặc tên riêng | Đường giải mã greedy của lab không có hotword biasing | Thử nhánh KenLM, fine-tune, hoặc dịch vụ có custom vocabulary |

## Hiểu nhầm phổ biến {#misconceptions}

| Hiểu nhầm | Thực tế |
|---|---|
| "Parakeet hỗ trợ streaming nên mô hình này cũng vậy." | Streaming là thuộc tính của từng checkpoint/script cụ thể; card CTC tiếng Việt không ghi nhận điều đó. |
| "Tự host là miễn phí." | Không có phí API, nhưng server, điện, bảo trì và con người đều tốn tiền. |
| "fp16 giảm một nửa bộ nhớ và nhanh gấp đôi." | Autocast giữ trọng số fp32; ở đây nó không nhanh hơn và làm WER tăng từ 5,76% lên 8,80%. |
| "WER 5,76% nghĩa là trong lớp học của tôi cũng ~6%." | VIVOS là giọng đọc sạch; lời nói tự nhiên, ồn, nhiều người sẽ kém hơn. |
| "GPU chính xác hơn CPU." | Cùng trọng số, cùng phép toán fp32 → WER giống hệt; chỉ khác tốc độ. |
| "Chạy 4 request cùng lúc thì throughput gấp 4." | Một instance xử lý tuần tự; B8 cho thấy độ trễ tăng, throughput gần như không đổi. |
| "Mô hình cần internet mới chạy được." | Chỉ cần ở lần tải đầu; suy luận hoàn toàn local. |

## Ứng dụng trong Speech AI Benchmark Lab {#in-this-lab}

- **Quản lý mô hình AI** hiển thị trạng thái Parakeet (Cần tải mô hình → Đang tải → Sẵn sàng sử dụng → Đã nạp vào bộ nhớ) và các thao tác Tải mô hình, Nạp, Nạp lại, Giải phóng, Kiểm tra. Nạp lên GPU sẽ tự giải phóng các model local khác đang ở GPU.
- **Thiết bị xử lý** (CPU / GPU) và **precision** nằm trong **Cài đặt nâng cao**; nên giữ fp32.
- **Nhận diện trực tiếp** dùng chunk 10 s cắt tại điểm yên lặng nhất trong 2 s cuối, có partial tuỳ chọn; trạng thái "Đang tải mô hình" là lúc cold load.
- **Nhận diện file ghi âm** xử lý file dài qua các chunk ~30 s nội bộ cắt theo khoảng lặng; Chi tiết kỹ thuật hiển thị RTF, latency, CPU/RAM/VRAM và cấu hình thô.
- **So sánh hiệu năng** có thể chạy Parakeet trên CPU và GPU song song, với số lần lặp, warm-up và đo cold start, để tái hiện B1 trên máy của bạn.

::: project
Tóm tắt số đo của lab (BENCHMARK_REPORT, 2026-12-09) [ref:project-benchmark-report]: WER **5,76%** trên VIVOS-50 (nhà cung cấp: 5,96% trên VIVOS test) — RTF CPU 0,151, RTF GPU 0,034 (run `984090bf`); file 30 phút RTF 0,0083 trên GPU / 0,068 trên CPU (run `200595e8`); fp16 autocast WER 8,80%, không khuyến nghị; chia chunk theo khoảng lặng 7,84% so với cắt cứng 10 s 11,58% (run `833a2770`). Khuyến nghị của báo cáo: Parakeet trên GPU là ứng viên self-host mạnh, nhưng quyết định cần được xác nhận trên 1–2 giờ audio lớp học thật có transcript.
:::
