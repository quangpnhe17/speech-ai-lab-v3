---
title: Whisper, Faster Whisper và PhoWhisper
description: Kiến trúc encoder-decoder của Whisper, faster-whisper/CTranslate2, PhoWhisper cho tiếng Việt, so sánh với Parakeet CTC và vì sao kết quả 0,64% WER không được dùng để xếp hạng.
---

## Tổng quan {#overview}

**Whisper** là họ mô hình nhận diện giọng nói (ASR — Automatic Speech Recognition) do OpenAI công bố cuối năm 2022, cả mã nguồn lẫn trọng số đều theo giấy phép MIT [ref:whisper-repo]. Từ Whisper đã hình thành cả một "hệ sinh thái":

- **OpenAI Whisper**: mô hình gốc và thư viện Python `openai-whisper`.
- **faster-whisper**: cùng mô hình Whisper nhưng chạy trên **CTranslate2**, một engine suy luận (inference) tối ưu cho Transformer [ref:faster-whisper].
- **PhoWhisper**: các mô hình Whisper được VinAI Research **fine-tune (tinh chỉnh) riêng cho tiếng Việt** trên 844 giờ dữ liệu [ref:phowhisper-repo].

Chương này giải thích Whisper hoạt động thế nào, vì sao nó chậm hơn Parakeet CTC trong dự án, khác biệt giữa *mô hình*, *framework*, *runtime* và *bản cài đặt tối ưu*, và quan trọng nhất: vì sao con số **PhoWhisper 0,64% WER** đo trong dự án **không được dùng để xếp hạng**.

::: project Trạng thái trong dự án (2026-12-09)
- **PhoWhisper-small** đã cài đặt và đo thực tế (run `fd902f58`, mục B2 của `docs/BENCHMARK_REPORT.md`) [ref:bench-report].
- **faster-whisper chưa được cài đặt**: adapter đã viết sẵn trong `backend/app/providers/stt/whisper.py` nhưng **chưa từng chạy** → trạng thái NOT VERIFIED [ref:whisper-provider] [ref:model-research].
- OpenAI Whisper gốc (thư viện `openai-whisper`) không có provider riêng trong dự án.
:::

## Công nghệ giải quyết vấn đề gì? {#problem}

Trước Whisper, một hệ thống ASR tốt thường được huấn luyện trên dữ liệu được gán nhãn kỹ (audio + transcript do người kiểm tra), khối lượng hạn chế, và thường chỉ cho một ngôn ngữ. Khi gặp giọng nói khác miền dữ liệu (micro khác, tiếng ồn, giọng địa phương), chất lượng giảm mạnh.

Whisper chọn hướng ngược lại: huấn luyện trên **680.000 giờ** audio có transcript thu thập từ Internet (gán nhãn "yếu" — weak supervision), đa ngôn ngữ và đa nhiệm [ref:whisper-paper]. Mục tiêu là một mô hình **dùng được ngay (zero-shot)** cho nhiều ngôn ngữ và nhiều loại audio mà không cần huấn luyện lại.

Hệ sinh thái xung quanh giải quyết thêm hai vấn đề:

| Vấn đề | Giải pháp |
|---|---|
| Whisper gốc chạy chậm, tốn bộ nhớ | faster-whisper / CTranslate2: cùng mô hình, runtime nhanh hơn, hỗ trợ lượng tử hóa INT8 |
| Whisper đa ngôn ngữ chưa thật tốt cho tiếng Việt | PhoWhisper: fine-tune trên 844 giờ tiếng Việt nhiều vùng miền |

## Giải thích đơn giản {#simple}

::: basic
Hãy hình dung Whisper như **một người nghe rồi viết lại từng chữ**:

1. Người đó nghe trọn một đoạn tối đa **30 giây** (phần "tai" — gọi là *encoder*).
2. Sau đó viết ra **từng chữ một**, mỗi lần viết thêm một chữ thì nhìn lại những gì đã viết và nghĩ xem chữ tiếp theo là gì (phần "tay" — gọi là *decoder*).

Vì viết lần lượt từng chữ, đoạn nói càng dài thì càng mất nhiều bước. Đây là lý do Whisper (và PhoWhisper) **chậm hơn** Parakeet: Parakeet nghe một lần rồi "đọc ra" toàn bộ chữ cùng lúc.

Ưu điểm của cách "viết từng chữ" là mô hình có thể làm nhiều việc bằng cách đổi "lời dặn" ở đầu câu trả lời: nhận diện tiếng Việt, dịch sang tiếng Anh, có ghi mốc thời gian hay không… Nhược điểm là đôi khi nó **viết ra cả những câu không ai nói** — gọi là *hallucination* (ảo giác), dễ gặp nhất khi audio im lặng hoặc toàn tiếng ồn.

Ba cái tên cần phân biệt:

- **Whisper**: "bộ não" gốc của OpenAI.
- **PhoWhisper**: bộ não đó được VinAI "học thêm" rất nhiều tiếng Việt.
- **faster-whisper**: không phải bộ não mới, mà là **một cỗ máy chạy nhanh hơn** cho cùng bộ não đó.
:::

::: technical
Whisper là mô hình **sequence-to-sequence** (chuỗi sang chuỗi): đầu vào là chuỗi đặc trưng âm thanh (log-mel spectrogram), đầu ra là chuỗi token văn bản. Nó học xác suất có điều kiện

$$P(y_1,\dots,y_N \mid X) = \prod_{i=1}^{N} P(y_i \mid y_{<i}, X)$$

trong đó $X$ là audio đã mã hóa và $y_i$ là token thứ $i$. Tích này buộc việc giải mã phải **tự hồi quy (autoregressive)**: muốn biết $y_i$ phải có $y_{<i}$. Ngược lại, Parakeet CTC giả định các khung (frame) đầu ra độc lập có điều kiện với nhau khi biết audio, nên toàn bộ phân phối nhãn cho mọi frame được tính trong **một lần forward**.
:::

## Kiến trúc {#architecture}

### Encoder-decoder Transformer {#whisper-encoder-decoder}

```mermaid
flowchart LR
  A["Audio 16 kHz, tối đa 30 s"] --> B["Log-mel spectrogram 80 kênh, 3000 frame"]
  B --> C["2 lớp Conv1D + GELU, lớp 2 stride 2"]
  C --> D["Encoder Transformer, 1500 vị trí"]
  D -->|"cross-attention"| E["Decoder Transformer"]
  F["Token đặc biệt: bắt đầu, ngôn ngữ, nhiệm vụ"] --> E
  E --> G["Token kế tiếp"]
  G -->|"nối vào đầu vào decoder"| E
  G --> H["Văn bản và mốc thời gian"]
```

::: vendor Theo bài báo Whisper
- Audio được lấy mẫu lại về 16.000 Hz; đặc trưng là **log-mel spectrogram 80 kênh**, cửa sổ 25 ms, bước nhảy 10 ms; audio chia thành đoạn 30 giây [ref:whisper-paper-html].
- Encoder bắt đầu bằng 2 lớp tích chập (filter width 3, GELU), lớp thứ hai có stride 2; sau đó cộng sinusoidal position embedding và đi qua các khối Transformer pre-activation [ref:whisper-paper-html].
- Decoder dùng learned position embedding, chia sẻ ma trận embedding đầu vào/đầu ra, có **cùng độ rộng và số khối** với encoder [ref:whisper-paper-html].
- `large-v3` đổi sang **128 mel bin** và thêm token tiếng Quảng Đông; phần kiến trúc còn lại giữ nguyên [ref:whisper-large-v3].
:::

::: technical
Tính số vị trí cho một cửa sổ 30 s từ các hằng số trong `whisper/audio.py` [ref:whisper-audio-py]:

$$N_{\text{frames}} = \frac{30 \times 16000}{160} = 3000, \qquad N_{\text{enc}} = \frac{3000}{2} = 1500$$

Mỗi vị trí encoder ứng với 20 ms audio (hằng số `TOKENS_PER_SECOND = 50`). Mọi đầu vào đều được **pad hoặc cắt về đúng 30 s**, nên một câu 3 giây vẫn tốn chi phí encoder của 30 giây — một đặc điểm quan trọng khi đánh giá tốc độ trên câu ngắn như VIVOS.
:::

### Định dạng đa nhiệm và token đặc biệt {#multitask-tokens}

Whisper không có "chế độ" riêng cho từng nhiệm vụ. Mọi thứ được mã hóa thành **chuỗi token mà decoder phải dự đoán**, và các token đặc biệt đóng vai trò "câu lệnh" [ref:whisper-repo] [ref:whisper-paper-html]:

| Token (tên trong bài báo) | Ý nghĩa |
|---|---|
| start of transcript | Bắt đầu giải mã |
| token ngôn ngữ (ví dụ `vi`) | Một trong 99 ngôn ngữ; cũng là đầu ra khi mô hình tự nhận dạng ngôn ngữ |
| no speech | Đoạn không có lời nói |
| transcribe / translate | Chép lại nguyên ngôn ngữ hay dịch sang tiếng Anh |
| no timestamps | Không dự đoán mốc thời gian |
| timestamp tokens | Mốc thời gian lượng tử hóa theo **20 ms**, tương đối với đầu đoạn, xen giữa văn bản |
| end of transcript | Kết thúc |

Ví dụ minh họa (viết lại cho dễ đọc, không phải đầu ra đo thực tế):

```text
[bắt đầu] [vi] [transcribe] [no timestamps] xin chào các em [kết thúc]
[bắt đầu] [vi] [transcribe] [0.00] xin chào các em [1.20] [1.20] hôm nay học về AI [3.40] [kết thúc]
```

Bài báo cũng mô tả **điều kiện hóa theo văn bản trước đó**: transcript của cửa sổ trước được đưa vào ngữ cảnh decoder để giữ mạch câu khi chép audio dài [ref:whisper-paper-html].

### Các kích thước mô hình {#model-sizes}

::: vendor Bảng kích thước trong README openai/whisper (mở ngày 2026-12-09)
| Kích thước | Tham số | Bản chỉ tiếng Anh | Bản đa ngôn ngữ | VRAM yêu cầu | Tốc độ tương đối |
|---|---|---|---|---|---|
| tiny | 39 M | `tiny.en` | `tiny` | ~1 GB | ~10x |
| base | 74 M | `base.en` | `base` | ~1 GB | ~7x |
| small | 244 M | `small.en` | `small` | ~2 GB | ~4x |
| medium | 769 M | `medium.en` | `medium` | ~5 GB | ~2x |
| large | 1550 M | — | `large` | ~10 GB | 1x |
| turbo | 809 M | — | `turbo` | ~6 GB | ~8x |

Tốc độ đo so với `large`, trên tiếng Anh, GPU A100 [ref:whisper-repo]. `turbo` là bản tối ưu của `large-v3`, **không được huấn luyện cho dịch** [ref:whisper-repo].
:::

Bài báo cho thêm cấu hình bên trong (Table 1): tiny 4 lớp / rộng 384 / 6 head; base 6 / 512 / 8; small 12 / 768 / 12; medium 24 / 1024 / 16; large 32 / 1280 / 20 [ref:whisper-paper-html]. PhoWhisper dùng đúng năm kích thước tiny→large (39M đến 1,55B tham số) [ref:phowhisper-repo].

### So sánh kiến trúc Parakeet CTC và Whisper {#parakeet-vs-whisper}

```mermaid
flowchart TD
  subgraph P["Parakeet CTC: không tự hồi quy"]
    P1["Audio"] --> P2["FastConformer encoder, subsampling 8x"]
    P2 --> P3["Lớp tuyến tính + softmax trên mọi frame"]
    P3 --> P4["Greedy CTC: argmax, gộp lặp, bỏ blank"]
    P4 --> P5["Văn bản"]
  end
  subgraph W["Whisper: tự hồi quy"]
    W1["Audio, pad về 30 s"] --> W2["Transformer encoder"]
    W2 --> W3["Decoder bước 1"]
    W3 --> W4["Decoder bước 2"]
    W4 --> W5["... bước N"]
    W5 --> W6["Văn bản"]
  end
```

| Tiêu chí | Parakeet CTC 0.6B Vietnamese | Whisper / PhoWhisper |
|---|---|---|
| Kiến trúc | FastConformer encoder + CTC [ref:hf-parakeet-vi] | Transformer encoder-decoder [ref:whisper-paper-html] |
| Giải mã | Một lần forward, mọi frame song song | Từng token, $N$ bước decoder |
| Độ dài đầu vào | Linh hoạt, giới hạn bởi bộ nhớ GPU [ref:hf-parakeet-vi] | Cửa sổ cố định 30 s |
| Ngôn ngữ | Tiếng Việt | 99 ngôn ngữ (Whisper); PhoWhisper chuyên tiếng Việt |
| Nhiệm vụ | Chỉ chép lời | Chép lời, dịch, nhận dạng ngôn ngữ, mốc thời gian |
| Mốc thời gian | Từ căn chỉnh frame CTC | Token thời gian hoặc căn chỉnh cross-attention |
| Rủi ro ảo giác | Thấp hơn: không có mô hình ngôn ngữ tự sinh | Có: decoder có thể "viết tiếp" khi không có lời nói |
| Đo trong dự án (GPU, VIVOS-50) | RTF 0,031 | PhoWhisper-small RTF 0,155 |

::: technical
Khác biệt cơ bản nằm ở **giả định độc lập**. CTC tính $P(\pi_t \mid X)$ cho mỗi frame $t$ rồi tổng hợp qua mọi đường căn chỉnh $\pi$ thu gọn về cùng chuỗi nhãn; không có thành phần nào phụ thuộc vào nhãn đã sinh. Vì vậy chi phí giải mã greedy gần như chỉ là chi phí encoder. Whisper đổi tính song song lấy một **mô hình ngôn ngữ nội tại** trong decoder: nó dùng ngữ cảnh văn bản để sửa chính tả, thêm dấu câu, viết hoa — nhưng cũng chính nhờ năng lực này mà nó có thể sinh câu trôi chảy *không có trong audio*.
:::

## Cơ chế hoạt động {#how-it-works}

### Từ sóng âm đến log-mel {#log-mel-input}

::: basic
Audio thô là một dãy số dao động rất nhanh (16.000 số mỗi giây). Whisper không "nghe" trực tiếp dãy số này mà chuyển nó thành một **bức ảnh nhiệt** cho biết mỗi khoảng 10 ms có năng lượng ở những dải tần nào — gọi là *mel spectrogram*. Thang "mel" mô phỏng cách tai người nhạy với tần số thấp hơn tần số cao. Xem thêm ở [Âm thanh số](/knowledge/digital-audio).
:::

::: technical
`log_mel_spectrogram` dùng STFT với `N_FFT = 400` (25 ms) và `HOP_LENGTH = 160` (10 ms) [ref:whisper-audio-py], chiếu lên 80 bộ lọc mel (128 với large-v3), lấy log và chuẩn hóa về khoảng xấp xỉ $[-1, 1]$ [ref:whisper-paper-html]. Đoạn mã cấp thấp trong README cho thấy đúng luồng này:

```python
import whisper

model = whisper.load_model("small")
audio = whisper.pad_or_trim(whisper.load_audio("audio.mp3"))   # pad/cắt về 30 s
mel = whisper.log_mel_spectrogram(audio, n_mels=model.dims.n_mels).to(model.device)
_, probs = model.detect_language(mel)                            # token ngôn ngữ
result = whisper.decode(model, mel, whisper.DecodingOptions(language="vi"))
print(result.text)
```

Đoạn mã dựa trên ví dụ của README [ref:whisper-repo]; tham số `language="vi"` được thêm để minh họa và không được chạy trong dự án.
:::

### Giải mã tự hồi quy {#autoregressive-decoding}

```mermaid
sequenceDiagram
  participant E as Encoder
  participant D as Decoder
  participant O as Đầu ra
  E->>D: 1500 trạng thái ẩn (chạy 1 lần)
  loop Cho đến khi gặp token kết thúc
    D->>D: self-attention trên token đã sinh (KV cache)
    D->>E: cross-attention đọc trạng thái audio
    D->>O: chọn token kế tiếp (greedy hoặc beam)
  end
```

::: technical
Mỗi bước decoder phải chạy **tuần tự**. KV cache giúp không phải tính lại các token cũ, nhưng không thể bỏ được vòng lặp. Với beam search kích thước $B$, mỗi bước xử lý $B$ giả thuyết song song nên khối lượng tính toán decoder xấp xỉ tăng $B$ lần (độ trễ tăng ít hơn nhờ tính song song trên GPU). Quá trình chép audio dài của Whisper dùng beam 5 và **temperature fallback**: bắt đầu ở nhiệt độ 0, tăng 0,2 mỗi lần cho tới 1,0 nếu log-prob trung bình dưới −1 hoặc tỉ lệ nén gzip vượt 2,4 [ref:whisper-paper-html]. Các giá trị mặc định này còn nguyên trong `transcribe.py`: `compression_ratio_threshold=2.4`, `logprob_threshold=-1.0`, `no_speech_threshold=0.6` [ref:whisper-transcribe-py].
:::

### Audio dài hơn 30 giây {#long-form}

Vì encoder chỉ nhận 30 s, audio dài phải được xử lý theo cửa sổ. Hàm `transcribe()` của Whisper trượt cửa sổ 30 s và dùng mốc thời gian dự đoán để biết cửa sổ tiếp theo bắt đầu từ đâu [ref:whisper-repo]. Hugging Face Transformers có thêm chế độ chia chunk chồng lấn rồi ghép lại; model card large-v3 ghi chunk 30 s là tối ưu cho large-v3 và chế độ tuần tự có thể chính xác hơn tới 0,5% WER [ref:whisper-large-v3].

### Mốc thời gian (timestamps) {#timestamps}

Whisper có hai loại mốc thời gian:

1. **Mốc cấp đoạn**: các timestamp token (bước 20 ms) mà decoder tự dự đoán [ref:whisper-paper-html].
2. **Mốc cấp từ**: `word_timestamps=True` dùng mẫu cross-attention và dynamic time warping để căn từng từ [ref:whisper-transcribe-py].

::: project Phát hiện của dự án: PhoWhisper phải tắt timestamp token
Khi yêu cầu PhoWhisper sinh mốc thời gian (`return_timestamps=True` trong Transformers), quá trình sinh **lặp đến độ dài tối đa** (lỗi "did not predict an ending timestamp") → rất chậm và sinh văn bản ảo. Trước khi sửa, provider "không dùng được"; sau khi tắt timestamp token, RTF đo được là 0,155 (mục 6 của `docs/BENCHMARK_REPORT.md`) [ref:bench-report].

Cách xử lý trong `whisper.py`: không dùng timestamp token; audio dài hơn 30 s được dự án tự chia thành các clip **≤ 25 s cắt tại khoảng lặng**; mốc thời gian của mỗi segment chính là biên của clip [ref:whisper-provider].
:::

::: unverified
Chú thích trong mã nguồn giải thích hiện tượng trên là do PhoWhisper được fine-tune **không có timestamp token**. Bài báo PhoWhisper không đề cập đến timestamp [ref:phowhisper-paper], nên đây là **suy luận của dự án** từ hành vi quan sát được, chưa được VinAI xác nhận.
:::

## Mô hình, framework, runtime và bản cài đặt tối ưu {#model-framework-runtime}

Bốn khái niệm này thường bị dùng lẫn lộn khi nói "chạy Whisper":

| Khái niệm | Định nghĩa | Ví dụ trong hệ sinh thái Whisper |
|---|---|---|
| **Mô hình (model)** | Kiến trúc + trọng số đã huấn luyện. Quyết định *chất lượng* (WER) | Whisper small, PhoWhisper-small, large-v3 |
| **Framework** | Thư viện để định nghĩa, huấn luyện và chạy mô hình, đa dụng | PyTorch, Hugging Face Transformers, NeMo |
| **Runtime / inference engine** | Phần mềm chuyên *chạy* mô hình đã huấn luyện, tối ưu cho tốc độ và bộ nhớ | CTranslate2 |
| **Bản cài đặt tối ưu** | Gói hoàn chỉnh dùng runtime đó cho một họ mô hình cụ thể, kèm tiền/hậu xử lý | faster-whisper (Whisper trên CTranslate2) |

```mermaid
flowchart TD
  M["Mô hình: trọng số PhoWhisper-small"] --> F1["Framework: PyTorch + Transformers"]
  M --> CV["Chuyển đổi: ct2-transformers-converter"]
  CV --> R["Runtime: CTranslate2, định dạng CT2, INT8/FP16"]
  R --> I["Bản cài đặt tối ưu: faster-whisper"]
  F1 --> L1["Dự án hiện dùng: pipeline ASR của Transformers"]
  I --> L2["Adapter có sẵn, chưa cài đặt"]
```

::: basic
Ví von: **mô hình** là công thức món ăn, **framework** là một căn bếp đa năng, **runtime** là dây chuyền nấu chuyên dụng chỉ làm vài món nhưng làm rất nhanh, còn **faster-whisper** là dây chuyền đó được lắp sẵn cho đúng món "Whisper". Đổi bếp không làm món ăn ngon hơn hay dở đi nhiều — nó chủ yếu thay đổi **tốc độ và lượng nguyên liệu (bộ nhớ)** cần dùng. Vì vậy, khi so sánh, phải ghi rõ *mô hình nào chạy trên runtime nào*.
:::

### faster-whisper và CTranslate2 {#faster-whisper-ctranslate2}

::: vendor Theo README của faster-whisper và CTranslate2 (mở ngày 2026-12-09)
- faster-whisper là bản cài đặt lại Whisper dùng CTranslate2, tự công bố **nhanh tới 4 lần** so với openai/whisper với cùng độ chính xác và ít bộ nhớ hơn; lượng tử hóa 8-bit tăng tốc thêm trên CPU và GPU [ref:faster-whisper].
- CTranslate2 là thư viện C++/Python suy luận Transformer, hỗ trợ Whisper trong nhóm mô hình encoder-decoder, với các tối ưu như layer fusion, loại bỏ padding, sắp xếp lại batch, thao tác in-place, caching allocator; backend CPU gồm Intel MKL, oneDNN, OpenBLAS, Ruy, Apple Accelerate; GPU qua CUDA; giấy phép MIT [ref:ct2-repo].
- Mô hình phải được **chuyển đổi** sang định dạng CTranslate2 trước. `ct2-transformers-converter` chuyển được cả mô hình Whisper **đã fine-tune** theo định dạng Transformers [ref:faster-whisper].
- GPU cần cuBLAS cho CUDA 12 và cuDNN 9; bản ctranslate2 mới nhất chỉ hỗ trợ CUDA 12 + cuDNN 9 [ref:faster-whisper].
- Có bộ lọc VAD dùng Silero (mặc định chỉ bỏ khoảng lặng dài hơn 2 s), word timestamps, và `BatchedInferencePipeline` [ref:faster-whisper].
:::

Một phần bảng benchmark của faster-whisper (13 phút audio, số liệu **của nhà phát triển**, không đo trong dự án) [ref:faster-whisper]:

| Cấu hình | Cài đặt | Precision | Thời gian | Bộ nhớ |
|---|---|---|---|---|
| large-v2, RTX 3070 Ti 8 GB, beam 5 | openai/whisper | fp16 | 2m23s | 4708 MB VRAM |
| | faster-whisper | fp16 | 1m03s | 4525 MB VRAM |
| | faster-whisper | int8 | 59s | 2926 MB VRAM |
| | faster-whisper, batch 8 | int8 | 16s | 4500 MB VRAM |
| small, i7-12700K 8 luồng, beam 5 | openai/whisper | fp32 | 6m58s | 2335 MB RAM |
| | faster-whisper | fp32 | 2m37s | 2257 MB RAM |
| | faster-whisper | int8 | 1m42s | 1477 MB RAM |

### Lượng tử hóa {#quantization}

::: technical
CTranslate2 cho chọn `quantization` khi chuyển đổi (`int8`, `int8_float32`, `int8_float16`, `int8_bfloat16`, `int16`, `float16`, `bfloat16`, `float32`) và `compute_type` khi nạp (thêm `default` và `auto`) [ref:ct2-quant].

- `int8_float16`: trọng số embedding và lớp tuyến tính lưu INT8, phần còn lại tính bằng float16. Nếu mô hình lưu ở float16 thì `int8` được hiểu là `int8_float16` [ref:ct2-quant].
- Kiểu lưu trữ và kiểu tính có thể khác nhau: chuyển đổi với `int8` vẫn chạy được ở `float32`; nếu backend không có đường tối ưu cho kiểu đã lưu thì runtime tự chuyển sang kiểu khác (ví dụ `int16` không được tối ưu trên GPU) [ref:ct2-quant].
- `auto` chọn kiểu tính nhanh nhất mà thiết bị hỗ trợ [ref:ct2-quant].

Adapter `FasterWhisperProvider` của dự án chọn `float16` trên CUDA và `int8` trên CPU [ref:whisper-provider]:

```python
def _load(self, device: str):
    from faster_whisper import WhisperModel
    compute = "float16" if device == "cuda" else "int8"
    return WhisperModel(self.model_name, device=device, compute_type=compute)
```

Lượng tử hóa thay đổi số học nên **có thể** thay đổi WER. Bài học từ chính dự án: với Parakeet, fp16 autocast vừa không nhanh hơn vừa tăng WER từ 5,76% lên 8,80% (run `984090bf`) [ref:bench-report]. Vì vậy mỗi precision phải được đo lại WER, không mặc định "INT8 cùng độ chính xác".
:::

## PhoWhisper: Whisper chuyên cho tiếng Việt {#phowhisper}

::: vendor Theo repo và bài báo PhoWhisper (mở ngày 2026-12-09)
- Tác giả: Thanh-Thien Le, Linh The Nguyen, Dat Quoc Nguyen (VinAI Research), ICLR 2024 Tiny Papers; giấy phép BSD-3-Clause [ref:phowhisper-repo].
- Khởi tạo từ checkpoint Whisper đa ngôn ngữ tương ứng, fine-tune bằng thư viện Transformers trên 8 GPU A100 40 GB, batch toàn cục 64, 48.000 bước (~5 epoch) [ref:phowhisper-paper].
- Dữ liệu huấn luyện **843,79 giờ**: CMV-Vi 3,04 h; **VIVOS 13,94 h (tập train)**; VLSP 2020 Task-1 240,91 h; **dữ liệu riêng 585,90 h** (26 nghìn người nói từ 63 tỉnh thành). Một nửa tập huấn luyện được trộn tiếng ồn môi trường [ref:phowhisper-paper].
:::

WER công bố (thấp hơn là tốt hơn) [ref:phowhisper-repo] [ref:phowhisper-paper]:

| Mô hình | Tham số | CMV-Vi | VIVOS | VLSP 2020 T1 | VLSP 2020 T2 |
|---|---|---|---|---|---|
| PhoWhisper-tiny | 39M | 19,05 | 10,41 | 20,74 | 49,85 |
| PhoWhisper-base | 74M | 16,19 | 8,46 | 19,70 | 43,01 |
| PhoWhisper-small | 244M | 11,08 | **6,33** | 15,93 | 32,96 |
| PhoWhisper-medium | 769M | 8,27 | 4,97 | 14,12 | 26,85 |
| PhoWhisper-large | 1,55B | 8,14 | 4,67 | 13,75 | 26,68 |

Để so sánh, bài báo Whisper báo cáo large-v2 có WER tiếng Việt 18,2 trên Common Voice 9 và 10,3 trên FLEURS [ref:whisper-paper-html] — cho thấy lợi ích của việc chuyên biệt hóa tiếng Việt, dù các tập kiểm tra không hoàn toàn giống nhau.

Sử dụng qua Transformers (đúng như README) [ref:phowhisper-repo]:

```python
from transformers import pipeline
transcriber = pipeline("automatic-speech-recognition", model="vinai/PhoWhisper-small")
output = transcriber(path_to_audio_with_sampling_rate_16kHz)["text"]
```

## Ví dụ thực tế {#example}

::: project Parakeet và PhoWhisper-small trên GPU, VIVOS-50 — run `fd902f58`
| Target | WER | CER | RTF | Latency trung bình (s) | VRAM peak |
|---|---|---|---|---|---|
| Parakeet CTC 0.6B fp32 | 5,76% | 2,78% | **0,031** | 0,134 | 2,37 GB |
| PhoWhisper-small fp16 | **0,64%** (*) | 0,45% | 0,155 | 0,662 | 0,77 GB |

Máy: RTX 3050 Ti Laptop 4 GB, Windows 11, chạy tuần tự [ref:bench-report]. (*) **Không dùng con số WER của PhoWhisper để kết luận** — xem [Rò rỉ dữ liệu](#data-leakage).
:::

Đọc bảng này đúng cách:

- **Tốc độ đáng tin**: VIVOS-50 dài 213,7 s cho 50 câu, trung bình khoảng 4,3 s/câu. PhoWhisper mất trung bình 0,662 s mỗi câu, Parakeet 0,134 s. Tỉ lệ RTF $0{,}155 / 0{,}031 = 5{,}0$ — PhoWhisper chậm hơn khoảng 5 lần, khớp với dự đoán từ kiến trúc tự hồi quy.
- **VRAM thấp hơn không có nghĩa là "nhẹ hơn về mọi mặt"**: PhoWhisper-small có 244M tham số chạy fp16, Parakeet có ~600M tham số chạy fp32 — hai cấu hình khác nhau về cả kích thước lẫn precision.
- **WER không đáng tin để xếp hạng**: 0,64% thấp hơn khoảng 10 lần so với 6,33% mà chính tác giả công bố cho PhoWhisper-small trên VIVOS.

Bạn có thể tự tính lại RTF và WER bằng máy tính bên dưới:

```calculator
rtf
```

```calculator
wer-cer
```

## Phân tích chuyên sâu {#deep-dive}

### Chi phí của giải mã tự hồi quy {#decoding-cost}

::: technical
Mô hình chi phí xấp xỉ cho một clip:

$$T_{\text{Whisper}} \approx T_{\text{mel}} + T_{\text{enc}}(30\,\text{s}) + \sum_{i=1}^{N} T_{\text{dec}}(i), \qquad T_{\text{CTC}} \approx T_{\text{feat}} + T_{\text{enc}}(L) + T_{\text{proj}}$$

- $T_{\text{enc}}(30\,\text{s})$ là **hằng số** cho mọi clip của Whisper vì đầu vào luôn được pad về 30 s, còn encoder CTC tỉ lệ với độ dài thật $L$.
- $N$ = số token đầu ra (cộng 3–4 token "lệnh" ở đầu). Câu nói càng dày chữ, $N$ càng lớn. Tiếng Việt có nhiều dấu thanh nên tokenizer byte-level có thể tách thành nhiều token hơn tiếng Anh cho cùng số âm tiết (chưa đo trong dự án).
- Mỗi $T_{\text{dec}}(i)$ nhỏ nhưng **không song song hóa được theo $i$**; trên GPU, mỗi bước còn chịu chi phí khởi chạy kernel cố định, nên GPU mạnh không rút ngắn được vòng lặp tương ứng.

Hệ quả thực tế:

1. **Câu ngắn bị thiệt**: clip 4 s vẫn tốn encoder 30 s. Gộp nhiều câu vào batch (dự án có `batch_size` trong Cài đặt nâng cao) giúp tận dụng GPU, nhưng không xóa được vòng lặp decoder.
2. **Độ trễ live tăng theo số chữ**: trong chế độ live (chunk 10 s mặc định), mỗi chunk phải chờ decoder sinh hết chữ. Đây là khác biệt cốt lõi với CTC. Xem [Nhận diện thời gian thực](/knowledge/realtime-speech).
3. **Giới hạn số token**: dự án đặt `max_new_tokens=220` cho PhoWhisper [ref:whisper-provider] để chặn trường hợp decoder lặp vô hạn.
:::

### Bộ nhớ {#memory}

::: technical
Bộ nhớ trọng số xấp xỉ $\text{params} \times \text{bytes/tham số}$ (GB = $10^9$ byte). Đây là **ước tính chỉ cho trọng số**, chưa gồm activation, KV cache, CUDA context và allocator:

| Mô hình | Tham số | FP32 | FP16 | INT8 |
|---|---|---|---|---|
| tiny | 39M | 0,16 GB | 0,08 GB | 0,04 GB |
| small | 244M | 0,98 GB | 0,49 GB | 0,24 GB |
| medium | 769M | 3,08 GB | 1,54 GB | 0,77 GB |
| turbo | 809M | 3,24 GB | 1,62 GB | 0,81 GB |
| large | 1550M | 6,20 GB | 3,10 GB | 1,55 GB |

Đối chiếu với số đo: PhoWhisper-small fp16 có trọng số ~0,49 GB, VRAM peak đo được 0,77 GB (run `fd902f58`) — phần chênh là activation, cache và overhead [ref:bench-report]. Với GPU 4 GB của máy phát triển, large fp16 (3,1 GB chỉ riêng trọng số) gần như chắc chắn quá chật; INT8 qua CTranslate2 có thể vừa — bảng benchmark của faster-whisper ghi large-v2 int8 dùng 2926 MB VRAM trên GPU 8 GB [ref:faster-whisper], nhưng **chưa thử trên máy dự án**.
:::

```calculator
model-memory
```

::: warning Một model local trên GPU tại một thời điểm
Khi Parakeet, PhoWhisper và Sortformer cùng nằm trên GPU 4 GB (3,9/4,0 GB), PhoWhisper chậm tới ~40 s/câu do tràn sang bộ nhớ chia sẻ. Dự án đã chuyển sang chính sách **1 model/GPU** (tự giải phóng model khác khi nạp) [ref:bench-report]. Xem [Phần cứng và hạ tầng](/knowledge/hardware-infrastructure).
:::

### CPU và GPU {#cpu-gpu}

- **PhoWhisper trong dự án**: fp16 trên CUDA, fp32 trên CPU (`torch_dtype` trong `_load`) [ref:whisper-provider]. Kết quả đo chính thức chỉ có trên GPU (run `fd902f58`); chưa có số đo PhoWhisper trên CPU trong `BENCHMARK_REPORT.md`.
- **faster-whisper trên CPU** là lựa chọn được nhà phát triển tối ưu nhiều nhất (INT8, nhiều backend BLAS) [ref:ct2-repo]; theo bảng của họ, Whisper small INT8 trên CPU 8 luồng xử lý 13 phút audio trong 1m42s [ref:faster-whisper], tương đương RTF khoảng $102/780 \approx 0{,}13$ — **đây là phép quy đổi từ số liệu nhà cung cấp**, không phải đo trong dự án.
- **Windows + CUDA**: faster-whisper cần thêm DLL cuBLAS 12 và cuDNN 9 [ref:faster-whisper] — một bước cài đặt dễ lỗi mà dự án ghi chú sẵn trong adapter [ref:whisper-provider].

### Ảo giác trên khoảng lặng {#hallucination}

::: basic
Vì Whisper được dạy để "luôn viết ra câu trôi chảy", khi nghe đoạn im lặng hay tiếng quạt, tiếng ồn lớp học, đôi khi nó vẫn "nghĩ ra" một câu nghe rất tự nhiên — chẳng hạn một câu chào hay câu cảm ơn không ai nói. Với lớp học có nhiều khoảng lặng (học sinh làm bài, giáo viên viết bảng), đây là rủi ro thực sự: transcript có thể chứa câu **không tồn tại**, và người đọc khó phát hiện vì câu đó trông hợp lý.
:::

::: technical
Bài báo Whisper liệt kê các lỗi khó trị: kẹt trong vòng lặp lặp lại, bỏ sót vài từ đầu/cuối, và "ảo giác hoàn toàn" — sinh transcript không liên quan đến audio [ref:whisper-paper-html]. Model card large-v3 cũng cảnh báo mô hình có thể sinh văn bản không được nói và hiện tượng này có thể nặng hơn với ngôn ngữ ít tài nguyên [ref:whisper-large-v3].

Các cơ chế giảm thiểu (không loại bỏ hoàn toàn):

| Cơ chế | Mặc định | Ý nghĩa |
|---|---|---|
| `no_speech_threshold` | 0,6 | Bỏ đoạn khi xác suất "no speech" cao và log-prob thấp [ref:whisper-transcribe-py] |
| `logprob_threshold` | −1,0 | Log-prob trung bình thấp → coi là giải mã hỏng, thử lại nhiệt độ cao hơn |
| `compression_ratio_threshold` | 2,4 | Văn bản quá dễ nén (lặp) → coi là hỏng |
| `condition_on_previous_text` | True | Tắt đi làm giảm nguy cơ kẹt vòng lặp, đổi lại mạch câu kém nhất quán hơn |
| `hallucination_silence_threshold` | None | Khi bật word timestamps, bỏ qua khoảng lặng dài hơn ngưỡng nếu nghi ảo giác |
| VAD trước khi giải mã | faster-whisper: `vad_filter` | Loại bỏ phần không có lời nói bằng Silero VAD [ref:faster-whisper] |

Trong dự án, adapter faster-whisper đặt `vad_filter=False` vì việc chia chunk do pipeline của lab đảm nhiệm [ref:whisper-provider]; PhoWhisper được chặn bằng `max_new_tokens=220` và cắt clip tại khoảng lặng. Không có phép đo riêng nào về tỉ lệ ảo giác trên khoảng lặng trong `BENCHMARK_REPORT.md`.
:::

### Rò rỉ dữ liệu (data leakage) {#data-leakage}

::: basic
Hãy tưởng tượng một kỳ thi mà học sinh **đã thấy trước đề**. Điểm 10 không chứng minh học sinh giỏi — chỉ chứng minh học sinh nhớ đề. Với AI cũng vậy: nếu câu dùng để kiểm tra đã nằm trong dữ liệu huấn luyện, mô hình có thể "nhớ" và đạt điểm gần hoàn hảo. Hiện tượng này gọi là **rò rỉ dữ liệu** hay **nhiễm bẩn tập kiểm tra (contamination)**.

Kết quả PhoWhisper 0,64% WER trong dự án có dấu hiệu đúng như vậy: tốt hơn khoảng 10 lần so với con số chính tác giả công bố. Một kết quả "quá tốt so với công bố" là tín hiệu cần nghi ngờ, không phải cần ăn mừng.
:::

:::: technical
**Bằng chứng và giả thuyết.**

1. **Sai lệch lớn so với công bố**: 0,64% (đo) so với 6,33% (bài báo, PhoWhisper-small, VIVOS test) [ref:bench-report] [ref:phowhisper-paper]. Trong cùng run và cùng cách chuẩn hóa văn bản, Parakeet cho 5,76% — khớp với số công bố 5,96% của NVIDIA [ref:hf-parakeet-vi]. Do đó pipeline đo và tập dữ liệu nhìn chung đáng tin; sai lệch tập trung ở PhoWhisper.
2. **Dữ liệu huấn luyện có liên quan VIVOS**: bài báo công bố dùng **tập train của VIVOS (13,94 h)** và giữ tập test (0,75 h) riêng [ref:phowhisper-paper]. Nếu chỉ như vậy thì tập test vẫn sạch về lý thuyết.
3. **Phần không kiểm chứng được**: 585,90 h dữ liệu riêng không công khai [ref:phowhisper-paper], và không có gì bảo đảm checkpoint phát hành trên Hugging Face được huấn luyện **đúng** trên tập dữ liệu mô tả trong bài báo.

::: unverified
Nguyên nhân chính xác của 0,64% **chưa được xác định**. Giả thuyết mạnh nhất là các câu VIVOS test (hoặc bản ghi gần trùng) có mặt trong dữ liệu huấn luyện của checkpoint — qua dữ liệu riêng hoặc qua một quá trình huấn luyện khác với bài báo. Các khả năng khác (khác biệt chuẩn hóa văn bản, khác biệt bản mirror VIVOS) khó giải thích mức chênh 10 lần khi Parakeet khớp công bố, nhưng cũng chưa bị loại trừ bằng thí nghiệm.
:::

**Vì sao không được dùng để xếp hạng.** Benchmark nhằm dự đoán chất lượng trên **dữ liệu tương lai chưa từng thấy** (lớp học thật). Một con số bị nhiễm bẩn đo khả năng ghi nhớ, không đo khả năng tổng quát hóa. Xếp PhoWhisper đứng đầu dựa trên 0,64% sẽ dẫn đến quyết định sai — và có thể đảo ngược hoàn toàn khi chạy trên audio lớp học.

Cũng cần nhớ chiều ngược lại: Parakeet được huấn luyện trên FLEURS, Common Voice, VLSP… [ref:hf-parakeet-vi], nên **các tập đó không được dùng làm thước đo chính** cho Parakeet [ref:model-research]. Nguyên tắc là như nhau cho mọi mô hình.
::::

### Thiết kế bài kiểm tra không rò rỉ {#leak-free-test}

```mermaid
flowchart LR
  A["Thu âm lớp học mới, có đồng ý"] --> B["Ghi ngày thu sau ngày phát hành mọi model"]
  B --> C["Người chép transcript theo hướng dẫn chung"]
  C --> D["Kiểm tra trùng lặp n-gram với dữ liệu công khai"]
  D --> E["Lưu riêng, không công bố, không dùng để tinh chỉnh"]
  E --> F["Chạy Benchmark trên mọi model cùng điều kiện"]
  F --> G["So với số công bố: chênh lệch bất thường thì điều tra"]
```

::: technical
Danh sách kiểm tra:

1. **Dữ liệu mới về thời gian**: thu âm sau ngày phát hành của mọi checkpoint được so sánh; không thể có trong dữ liệu huấn luyện của chúng.
2. **Dữ liệu riêng tư**: không đăng lên Internet, không chia sẻ với nhà cung cấp cloud dưới chế độ cho phép dùng dữ liệu để cải thiện sản phẩm (xem [Gemini và AI đa phương thức](/knowledge/gemini-multimodal#privacy)).
3. **Không tách ngẫu nhiên theo câu** khi tự fine-tune: tách theo người nói và theo buổi học, để cùng một giọng/nội dung không nằm ở cả train và test.
4. **Kiểm tra trùng lặp văn bản** giữa reference của tập test và các transcript công khai đã biết (đoạn mã dưới đây).
5. **Kiểm tra hợp lý**: chạy mỗi mô hình trên một tập công khai mà nó *không* huấn luyện, đối chiếu với số công bố. Sai lệch lớn theo bất kỳ chiều nào đều phải được giải thích trước khi dùng kết quả.
6. **Báo cáo kèm điều kiện**: dataset, số mẫu, chuẩn hóa văn bản, precision, run id.

```python
def ngrams(text: str, n: int = 5) -> set[tuple[str, ...]]:
    w = text.lower().split()
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}

def overlap_ratio(test_refs: list[str], known_texts: list[str], n: int = 5) -> float:
    """Tỉ lệ câu test có ít nhất một n-gram trùng với văn bản đã biết (ví dụ transcript công khai)."""
    known = set().union(*(ngrams(t, n) for t in known_texts))
    hit = sum(1 for r in test_refs if ngrams(r, n) & known)
    return hit / max(1, len(test_refs))
```

Đây là ví dụ minh họa phương pháp, không phải công cụ có sẵn trong ứng dụng. Kiểm tra trùng lặp văn bản chỉ phát hiện được rò rỉ khi bạn **có** dữ liệu huấn luyện để so; với dữ liệu riêng của nhà phát triển (như 585,90 h của PhoWhisper), cách duy nhất là dùng dữ liệu mới, riêng tư như bước 1–2.
:::

## Ưu điểm {#advantages}

- **Đa ngôn ngữ, đa nhiệm** trong một mô hình: nhận diện, dịch sang tiếng Anh, nhận dạng ngôn ngữ, mốc thời gian [ref:whisper-paper-html].
- **Giấy phép mở**: Whisper MIT [ref:whisper-repo], PhoWhisper BSD-3-Clause [ref:phowhisper-repo], CTranslate2 và faster-whisper MIT [ref:ct2-repo] [ref:faster-whisper].
- **Đầu ra có dấu câu, viết hoa** nhờ decoder có mô hình ngôn ngữ nội tại.
- **Nhiều kích thước**: từ 39M đến 1,55B tham số, dễ cân bằng giữa chất lượng và tài nguyên.
- **PhoWhisper chuyên tiếng Việt** với dữ liệu đa vùng miền và WER công bố tốt trên các tập tiếng Việt [ref:phowhisper-paper].
- **Hệ sinh thái runtime phong phú**: Transformers, CTranslate2/faster-whisper, whisper.cpp…; có thể chạy INT8 trên CPU.

## Hạn chế {#limitations}

- **Giải mã tự hồi quy chậm hơn CTC**: đo trong dự án, PhoWhisper-small chậm hơn Parakeet khoảng 5 lần trên GPU [ref:bench-report].
- **Cửa sổ cứng 30 s**: audio dài phải chia; câu ngắn vẫn trả chi phí encoder 30 s.
- **Ảo giác và vòng lặp**, nhất là trên khoảng lặng và ngôn ngữ ít tài nguyên [ref:whisper-large-v3].
- **Mốc thời gian không phải lúc nào cũng dùng được**: PhoWhisper trong dự án phải tắt timestamp token, chỉ còn mốc cấp clip [ref:whisper-provider].
- **Không phải streaming thực sự**: Whisper xử lý theo đoạn; trong dự án tất cả mô hình local đều chạy live theo chunk.
- **Rủi ro nhiễm bẩn khi đánh giá** trên tập công khai — như trường hợp VIVOS.
- **faster-whisper chưa được kiểm chứng** trong dự án; trên Windows còn cần DLL CUDA bổ sung.

## Hiểu nhầm phổ biến {#misconceptions}

| Hiểu nhầm | Thực tế |
|---|---|
| "faster-whisper là mô hình tốt hơn Whisper" | Nó là **runtime/bản cài đặt** khác cho cùng mô hình; chất lượng phụ thuộc trọng số và precision |
| "PhoWhisper 0,64% WER nên là tốt nhất" | Nghi nhiễm bẩn dữ liệu; tác giả công bố 6,33% cho bản small; không dùng để xếp hạng |
| "GPU mạnh sẽ làm Whisper nhanh như CTC" | Vòng lặp decoder tuần tự vẫn còn; GPU chỉ làm mỗi bước nhanh hơn |
| "INT8 luôn giữ nguyên độ chính xác" | Phải đo lại; dự án đã thấy fp16 autocast làm tăng WER của Parakeet |
| "VRAM thấp hơn = mô hình nhẹ hơn trong mọi trường hợp" | So sánh phải cùng precision và cùng loại tải (câu ngắn hay audio dài) |
| "Whisper nghe được cả audio dài một lần" | Encoder chỉ nhận 30 s; audio dài được chia cửa sổ |
| "WER 0,64% nghĩa là độ chính xác 99,36%" | WER không phải 100% trừ độ chính xác; WER có thể vượt 100% — xem [Đánh giá benchmark](/knowledge/benchmark-evaluation) |

## Ứng dụng trong Speech AI Benchmark Lab {#in-this-lab}

**Ở đâu trong ứng dụng.**

- [Quản lý mô hình AI](/models): xem trạng thái PhoWhisper (tải mô hình lần đầu từ Hugging Face, Nạp / Giải phóng) và faster-whisper (báo chưa cài đặt: "faster-whisper not installed").
- [Nhận diện file ghi âm](/file) và [So sánh hiệu năng](/benchmark): chọn PhoWhisper trong *Công nghệ nhận diện*; trong *Cài đặt nâng cao* chọn thiết bị và batch size. Thêm *Văn bản chuẩn* để có WER/CER.
- Cấu hình backend (`backend/.env`, xem `backend/.env.example`): biến `PHOWHISPER_MODEL` (mặc định `vinai/PhoWhisper-small`) và `FASTER_WHISPER_MODEL` (mặc định `small` trong adapter) [ref:whisper-provider].

**Cách provider PhoWhisper chạy** (`backend/app/providers/stt/whisper.py`) [ref:whisper-provider]:

```python
outs = self._model(inputs, batch_size=bs,
                   generate_kwargs={"language": "vi", "task": "transcribe", "max_new_tokens": 220})
```

- Ép ngôn ngữ `vi` và nhiệm vụ `transcribe` (không để mô hình tự đoán ngôn ngữ).
- Không timestamp token; audio > 30 s chia thành clip ≤ 25 s tại khoảng lặng (`plan_vad`).
- Nạp lười (lazy): mô hình chỉ được nạp khi dùng lần đầu, không nạp lúc khởi động.

**Nếu muốn thử faster-whisper** (chưa thực hiện trong dự án):

```powershell
cd backend
.venv/Scripts/python.exe -m pip install faster-whisper
```

Sau đó đặt `FASTER_WHISPER_MODEL` (ví dụ `small` hoặc đường dẫn tới thư mục CTranslate2 tự chuyển đổi). Để chạy PhoWhisper trên CTranslate2, cần chuyển đổi bằng `ct2-transformers-converter` — công cụ được tài liệu faster-whisper mô tả là hỗ trợ mô hình Whisper đã fine-tune [ref:faster-whisper]:

```bash
ct2-transformers-converter --model vinai/PhoWhisper-small --output_dir phowhisper-small-ct2 --quantization float16
```

::: unverified
Chưa kiểm chứng trong dự án: (1) cài đặt faster-whisper và DLL CUDA trên máy Windows phát triển; (2) chất lượng và tốc độ của PhoWhisper sau khi chuyển sang CTranslate2; (3) liệu PhoWhisper qua faster-whisper có gặp lại vấn đề timestamp token hay không — adapter hiện yêu cầu `word_timestamps=True`, nên cần kiểm tra trước khi dùng kết quả.
:::

**Khuyến nghị.** Trên dữ liệu hiện có, Parakeet là ứng viên self-host chính vì có số đo đáng tin và nhanh hơn nhiều. Muốn đánh giá công bằng PhoWhisper (và Whisper nói chung), hãy làm theo [thiết kế bài kiểm tra không rò rỉ](#leak-free-test) với audio lớp học thật, rồi so sánh trong [So sánh hiệu năng](/benchmark) cùng điều kiện. Kiến trúc Parakeet được trình bày ở [NVIDIA Parakeet](/knowledge/nvidia-parakeet); nền tảng ASR ở [Nhận diện giọng nói](/knowledge/speech-recognition).
