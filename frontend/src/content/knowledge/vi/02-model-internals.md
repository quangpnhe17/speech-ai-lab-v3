---
title: Bản chất và cơ chế hoạt động của AI Model
description: Tham số, trọng số, tensor, lớp, phép nhân ma trận, huấn luyện, checkpoint, forward pass, nạp model, cold start, batch size, FP32/FP16/BF16/INT8/INT4 và quantization — minh họa bằng số liệu đo được của Parakeet.
---

## Tổng quan {#overview}

[Chương trước](/knowledge/ai-fundamentals) mô tả AI model là "kiến trúc + tham số đã học". Chương này mở chiếc hộp đó ra. Bạn sẽ thấy một model như NVIDIA Parakeet CTC 0.6B Vietnamese, về mặt vật lý, là **khoảng 600 triệu con số** xếp thành các ma trận, cộng với bản mô tả cần làm phép tính gì với chúng. Mọi thứ còn lại — huấn luyện, fine-tuning, checkpoint, nạp model, cold start, batch size, FP16, quantization — đều xoay quanh việc các con số đó được tạo ra, lưu trữ, đưa vào bộ nhớ và nhân với nhau như thế nào.

Chương được xây quanh ba câu hỏi mà mọi kỹ sư triển khai model đều phải trả lời:

1. **Trong file có gì**, và cần bao nhiêu bộ nhớ?
2. **Khi chạy thì chuyện gì xảy ra** — từ lúc nạp file tới khi ra transcript?
3. **Có thể thay đổi gì** (precision, batch size, quantization) và cái giá phải trả về tốc độ, bộ nhớ và chất lượng nhận diện?

Ở đâu có thể, câu trả lời đều gắn với số đo của lab (`docs/BENCHMARK_REPORT.md`) và với chính file checkpoint Parakeet trên ổ đĩa.

## Công nghệ giải quyết vấn đề gì? {#problem}

Không hình dung được bên trong có gì, người ta dễ mắc những sai lầm tốn kém:

- Mua GPU không chứa nổi model, hoặc máy chủ có bộ nhớ thừa quá nhiều.
- Kỳ vọng request đầu tiên sau khi khởi động lại nhanh như request thứ một trăm, rồi báo chênh lệch đó là lỗi của model.
- Chuyển sang FP16 "vì nhanh hơn" và âm thầm mất độ chính xác — đúng điều đã xảy ra trong lab này (WER 5,76% → 8,80%).
- Cho rằng model nào cũng quantize được xuống INT8 hay INT4, hoặc runtime nào cũng hỗ trợ mọi định dạng số.
- Đo tốc độ với từng request một rồi kết luận máy chủ phục vụ được nhiều người dùng cùng lúc.

Hiểu tham số, precision và vòng đời nạp/suy luận biến những bất ngờ đó thành lựa chọn kỹ thuật có thể dự đoán được.

## Giải thích đơn giản {#simple}

::: basic
Hãy tưởng tượng một **bàn trộn âm thanh** khổng lồ với 600 triệu núm vặn. Âm thanh đi vào một đầu, đi qua từng hàng núm vặn, và ra ở đầu kia thành văn bản.

- Mỗi núm vặn là một **tham số** (parameter, còn gọi là **trọng số** — weight). Vị trí của nó chỉ là một con số, ví dụ 0,42 hay −1,3.
- **Huấn luyện** (training) là quá trình dài vặn từng núm một chút, trong khi nghe hàng nghìn giờ giọng nói đã có transcript, cho tới khi bàn trộn cho ra đúng văn bản trong phần lớn trường hợp.
- **Model đã huấn luyện sẵn** (pre-trained) là bàn trộn mà người khác (ở đây là NVIDIA) đã vặn sẵn các núm. **Fine-tuning** là vặn thêm chính các núm đó một chút cho phù hợp với loại audio của bạn.
- **Checkpoint** là tấm ảnh chụp vị trí mọi núm vặn, lưu thành file để sau này dựng lại bàn trộn. Checkpoint của Parakeet là một file 2,44 GB.
- **Suy luận** (inference) đơn giản là dùng bàn trộn: núm vặn giữ nguyên, audio vào, văn bản ra.
- **Nạp** model (loading) là đọc tấm ảnh và đặt lại cả 600 triệu núm vặn trong bộ nhớ trước lần dùng đầu tiên. Việc này mất vài giây đến vài chục giây — gọi là **cold start** (khởi động nguội). Sau đó mỗi bản ghi mới được xử lý nhanh — gọi là **warm inference** (suy luận khi đã "nóng máy").
:::

::: basic
Ghi vị trí mỗi núm vặn chính xác đến mức nào cũng quan trọng:

- **FP32** ghi mỗi số bằng 32 bit (4 byte): rất chính xác, nhưng 600 triệu × 4 byte ≈ 2,4 GB.
- **FP16** và **BF16** dùng 16 bit (2 byte): một nửa bộ nhớ, kém chính xác hơn một chút.
- **INT8** và **INT4** dùng số nguyên 8 hoặc 4 bit kèm một hệ số tỉ lệ: file nhỏ hơn nhiều, nhưng vị trí núm vặn bị làm tròn và kết quả có thể kém chính xác hơn.

Ghi số thô hơn như vậy gọi là **quantization** (lượng tử hóa). Đây là một đánh đổi, không phải tốc độ miễn phí: trong lab này, chạy Parakeet ở chế độ 16 bit **không nhanh hơn mà còn sai nhiều hơn**. Luôn phải đo.
:::

## Kiến trúc {#architecture}

### Tham số, trọng số và bias {#parameters}

**Tham số** là bất kỳ con số nào model học được. Bảng thuật ngữ của Google định nghĩa tham số là "the weights and biases that a model learns during training" [ref:google-ml-glossary].

- **Trọng số** (weight) nhân với đầu vào: nó cho biết một đầu vào ảnh hưởng mạnh tới đâu lên một đầu ra.
- **Bias** được cộng vào sau phép nhân. Bảng thuật ngữ gọi nó là "an intercept or offset from an origin" (hệ số chặn, độ dời khỏi gốc) [ref:google-ml-glossary]: nhờ bias, đầu ra có thể khác 0 ngay cả khi mọi đầu vào bằng 0.

"0.6B" trong tên Parakeet nghĩa là khoảng 0,6 tỷ con số như vậy; model card ghi "600 million model parameters" [ref:hf-parakeet-vi].

### Tensor {#tensor}

Mọi con số trong model — đầu vào, trọng số, kết quả trung gian — đều nằm trong **tensor**. PyTorch định nghĩa tensor là "a multi-dimensional matrix containing elements of a single data type" (ma trận nhiều chiều chứa các phần tử cùng một kiểu dữ liệu) [ref:pytorch-tensors]. Số vô hướng là tensor 0 chiều, vector 1 chiều, ma trận 2 chiều; một batch đặc trưng audio thường là 3 chiều: *(batch, đặc trưng, thời gian)*.

Mỗi tensor có ba thuộc tính quan trọng khi triển khai:

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| `shape` | Kích thước từng chiều | `(1, 80, 1000)`: 1 đoạn audio, 80 đặc trưng mel, 1.000 khung 10 ms |
| `dtype` | Định dạng số của mọi phần tử | `torch.float32`, `torch.float16`, `torch.int8` |
| `device` | Bộ nhớ nằm ở đâu | `cpu` (RAM) hoặc `cuda:0` (VRAM của GPU) |

Bộ nhớ của một tensor = số phần tử × số byte mỗi phần tử. PyTorch cung cấp giá trị sau qua `element_size()`, "the size in bytes of an individual element" [ref:pytorch-tensors].

### Lớp và hàm kích hoạt {#layers}

**Lớp** (layer) là "a set of neurons in a neural network" [ref:google-ml-glossary]; trong code, nó là một hàm có tham số riêng. Lớp cơ bản nhất là lớp tuyến tính (fully connected). `nn.Linear` của PyTorch "applies an affine linear transformation to the incoming data" [ref:pytorch-linear]:

$$
y = xW^{\top} + b
$$

với ma trận trọng số $W$ có shape *(out_features, in_features)* và bias $b$ có shape *(out_features)* [ref:pytorch-linear].

Một chồng chỉ gồm lớp tuyến tính, dù sâu đến đâu, vẫn gộp lại thành một hàm tuyến tính duy nhất. Vì vậy sau mỗi lớp là một **hàm kích hoạt** (activation function) phi tuyến, "a function that enables neural networks to learn nonlinear (complex) relationships between features and the label" [ref:google-ml-glossary]. Đơn giản nhất là ReLU: $\mathrm{ReLU}(z) = \max(0, z)$.

```mermaid
flowchart LR
  X["Đầu vào x (vector)"] --> L1["Linear: x nhân W1 cộng b1"]
  L1 --> A1["Kích hoạt (ví dụ ReLU)"]
  A1 --> L2["Linear: nhân W2 cộng b2"]
  L2 --> A2["Kích hoạt"]
  A2 --> O["Điểm số đầu ra"]
  P1[("Tham số W1, b1")] -.-> L1
  P2[("Tham số W2, b2")] -.-> L2
```

Model thật có thêm các loại lớp khác — tích chập (convolution), attention, chuẩn hóa (normalization) — nhưng cốt lõi của tất cả vẫn là tensor tham số kết hợp với phép nhân ma trận và các hàm tính trên từng phần tử.

### Bên trong Parakeet {#parakeet-architecture}

Checkpoint trong lab có file `model_config.yaml` mô tả chính xác kiến trúc. Các giá trị liên quan (đọc ngày 2026-12-09):

```mermaid
flowchart LR
  A["Audio 16 kHz mono"] --> M["Đặc trưng log-mel: 80 mỗi khung 10 ms"]
  M --> S["Subsampling tích chập x8 (80 ms mỗi khung)"]
  S --> E["24 lớp Conformer, d_model 1024, 8 attention head"]
  E --> D["Decoder CTC: điểm cho 1024 token BPE + blank"]
  D --> G["Giải mã CTC greedy"]
  G --> T["Văn bản + timestamp theo từ"]
```

| Khóa cấu hình | Giá trị | Ý nghĩa |
|---|---|---|
| `preprocessor.features` | 80 | 80 đặc trưng tần số mel mỗi khung |
| `preprocessor.window_stride` | 0.01 | Mỗi 10 ms một khung (100 khung mỗi giây) |
| `encoder.subsampling_factor` | 8 | Encoder chạy ở 1/8 tốc độ khung: 12,5 khung mỗi giây |
| `encoder.n_layers` / `d_model` / `n_heads` | 24 / 1024 / 8 | Độ sâu, độ rộng và số attention head của encoder |
| `encoder.ff_expansion_factor` | 4 | Khối feed-forward mở rộng 1024 → 4096 → 1024 |
| `decoder.num_classes` | 1024 | Kích thước bộ từ vựng token đầu ra |
| `tokenizer.type` | `bpe` | Tokenizer SentencePiece BPE đóng gói trong `.nemo` |
| `decoding.strategy` | `greedy_batch` | Giải mã mặc định: chọn token tốt nhất mỗi khung rồi gộp |

Model card mô tả đây là FastConformer-CTC với "8x depthwise-separable convolutional downsampling" [ref:hf-parakeet-vi]. Bài báo FastConformer cho biết cách downsampling mới giúp model "2.8x faster than the original Conformer" [ref:fastconformer-paper]. Chương [NVIDIA Parakeet](/knowledge/nvidia-parakeet) phân tích kiến trúc này sâu hơn.

## Cơ chế hoạt động {#how-it-works}

### Nhân ma trận bằng tay {#matmul}

Lấy một lớp tí hon có 2 đầu vào và 2 đầu ra. Nó có 2 × 2 = 4 trọng số và 2 bias, tức **6 tham số**.

$$
x = \begin{bmatrix} 1 & 2 \end{bmatrix},\quad
W = \begin{bmatrix} 0.5 & -1 \\ 2 & 0.25 \end{bmatrix},\quad
b = \begin{bmatrix} 0.1 & -0.5 \end{bmatrix}
$$

Mỗi đầu ra là tích vô hướng của đầu vào với một hàng của $W$, cộng bias:

$$
y_1 = 1 \cdot 0.5 + 2 \cdot (-1) + 0.1 = -1.4
$$

$$
y_2 = 1 \cdot 2 + 2 \cdot 0.25 - 0.5 = 2.0
$$

Qua ReLU, $\max(0, y)$ cho $\begin{bmatrix} 0 & 2.0 \end{bmatrix}$. Toàn bộ cơ chế chỉ có vậy; model thật lặp lại phép này với ma trận hàng nghìn hàng, hàng nghìn cột, hàng triệu lần mỗi giây.

```python
import numpy as np

x = np.array([1.0, 2.0], dtype=np.float32)          # đầu vào
W = np.array([[0.5, -1.0],
              [2.0, 0.25]], dtype=np.float32)       # trọng số (out, in)
b = np.array([0.1, -0.5], dtype=np.float32)         # bias (out,)

z = x @ W.T + b          # cùng công thức với torch.nn.Linear
y = np.maximum(z, 0)     # hàm kích hoạt ReLU
print(z, y)              # [-1.4  2. ] [0. 2.]
```

::: technical
**Phóng to lên cỡ Parakeet.** Một lớp linear trong khối feed-forward của encoder ánh xạ 1024 → 4096 đặc trưng: ma trận trọng số có 1024 × 4096 = 4.194.304 trọng số, cộng 4.096 bias. Một đoạn audio 10 giây thành 1.000 khung mel, sau subsampling 8× còn khoảng 125 khung encoder. Nhân ma trận activation *(125 × 1024)* với ma trận trọng số *(1024 × 4096)* cần 125 × 1024 × 4096 ≈ 524 triệu phép nhân-cộng — chỉ cho **một** trong nhiều lớp linear của **một** trong 24 lớp Conformer. Đó là lý do suy luận bị chi phối bởi phép nhân ma trận, vì sao GPU (hàng nghìn đơn vị tính song song) nhanh hơn CPU nhiều ở việc này, và vì sao định dạng số của các phép nhân (FP32, FP16, INT8) lại quan trọng đến vậy.
:::

### Forward pass {#forward-pass}

**Forward pass** (lượt truyền xuôi) là một lần tính model từ đầu vào tới đầu ra: tensor đầu vào chảy qua từng lớp theo thứ tự, mỗi lớp áp dụng tham số của nó. Với Parakeet: mẫu audio → đặc trưng mel → subsampling → 24 lớp encoder → điểm CTC. Không tham số nào thay đổi trong forward pass.

### Huấn luyện {#training}

Huấn luyện là vòng lặp *đặt giá trị* cho tham số:

1. **Forward pass** trên một batch ví dụ → dự đoán.
2. **Loss** (hàm mất mát): "a measure of how far a model's prediction is from its label" [ref:google-ml-glossary]. Parakeet được huấn luyện với CTC loss.
3. **Backward pass** (lan truyền ngược): tính gradient của loss theo từng tham số.
4. **Cập nhật**: dịch mỗi tham số một bước nhỏ ngược chiều gradient (gradient descent, "a mathematical technique to minimize loss" [ref:google-ml-glossary]).

Lặp lại trên hàng nghìn giờ audio, nhiều lượt. Huấn luyện cần nhiều bộ nhớ hơn suy luận rất nhiều: ngoài trọng số, nó phải giữ mọi activation trung gian cho backward pass, một gradient cho mỗi tham số, và trạng thái của optimizer.

::: technical
Khi huấn luyện, cấu hình Parakeet còn bật các kỹ thuật regularization bị tắt khi suy luận: `dropout: 0.1` trong encoder và SpecAugment (`freq_masks: 2`, `time_masks: 10`) trên spectrogram. Gọi `model.eval()` — provider của lab gọi ngay sau khi nạp — đưa các lớp như dropout và batch normalization về hành vi suy luận. Quên `eval()` là lỗi kinh điển khiến kết quả ngẫu nhiên và kém đi.

Hướng dẫn mixed precision của NVIDIA mô tả quy trình chuẩn để huấn luyện bằng FP16: "Maintain a primary copy of weights in FP32", chạy forward và backward bằng FP16, và nhân loss với một hệ số (loss scaling) để gradient nhỏ không bị làm tròn về 0 [ref:nvidia-mixed-precision]. Đây là kỹ thuật cho *huấn luyện*; nó khác với việc chạy suy luận bằng FP16.
:::

### Model đã huấn luyện sẵn và fine-tuning {#pretrained-finetuning}

**Pre-trained model** là model mà tham số đã được người khác học, thường trên tập dữ liệu lớn với phần cứng đắt tiền. Parakeet tiếng Việt được NVIDIA huấn luyện trên khoảng 2.000 giờ tiếng Việt từ mười bộ dữ liệu công khai [ref:hf-parakeet-vi]. Tải model về là bạn nhận được kết quả của quá trình huấn luyện đó mà không tốn chi phí huấn luyện (trong phạm vi license cho phép).

**Fine-tuning** là "a second, task-specific training pass performed on a pre-trained model to refine its parameters for a specific use case" [ref:google-ml-glossary]. Ví dụ, huấn luyện tiếp Parakeet trên audio lớp học có transcript đã kiểm tra có thể giúp model thích nghi với từ vựng của giáo viên và âm học của phòng học. Fine-tuning cần ít dữ liệu và tài nguyên hơn nhiều so với huấn luyện từ đầu, nhưng vẫn là huấn luyện: cần dữ liệu có nhãn, GPU đủ bộ nhớ cho gradient và trạng thái optimizer, và một tập đánh giá tử tế để chắc rằng model không tệ đi.

::: note Chưa làm trong lab
Lab này chỉ chạy suy luận. Chưa model nào được fine-tune, và không có nhận định nào về mức cải thiện của fine-tuning đối với Parakeet trên audio lớp học.
:::

### Checkpoint {#checkpoint}

**Checkpoint** là "data that captures the state of a model's parameters either during training or after training is completed" [ref:google-ml-glossary]. NeMo đóng gói checkpoint thành file `.nemo`: "a tar file that bundles the model configurations (specified inside a YAML file)" cùng với trọng số và các file phụ như tokenizer [ref:nemo-checkpoints].

::: project
Đã kiểm tra ngày 2026-12-09 bằng cách liệt kê checkpoint của lab với `tar -tvf`: `parakeet-ctc-0.6b-vi.nemo` là một POSIX tar archive 2.436.157.440 byte, gồm:

| Thành phần | Kích thước | Nội dung |
|---|---|---|
| `model_config.yaml` | 17.460 byte | Kiến trúc, tiền xử lý, tokenizer và thiết lập giải mã |
| `model_weights.ckpt` | 2.435.852.259 byte | Toàn bộ tham số đã học |
| `…_tokenizer.model` | 252.904 byte | Model SentencePiece BPE |
| `…_tokenizer.vocab`, `…_vocab.txt` | 12.025 / 5.873 byte | Danh sách từ vựng |

2.435.852.259 byte ÷ 4 byte mỗi số FP32 ≈ 609 triệu giá trị — khớp với "600 million parameters" lưu ở FP32 (phần dư nhỏ gồm các buffer không phải tham số học như thống kê chuẩn hóa và metadata của file).
:::

### Tokenization {#tokenization}

Model tính toán với số, nên văn bản phải được chuyển thành dãy ID nguyên: đó là **tokenization** (tách token). Model hiện đại dùng token **subword** (đơn vị nhỏ hơn từ). SentencePiece, thư viện mà tokenizer của Parakeet sử dụng, tự mô tả là "a fast, lightweight, and unsupervised text tokenizer and detokenizer" và "implements subword units" như Byte-Pair-Encoding, với kích thước từ vựng "fixed prior to training" [ref:sentencepiece].

::: project
Tách token một câu bằng tokenizer đóng gói trong file `.nemo` của lab (kiểm tra ngày 2026-12-09, kích thước từ vựng 1.024):

```text
"Hôm nay chúng ta học về trí tuệ nhân tạo."
pieces: ▁H | ôm | ▁nay | ▁chúng | ▁ta | ▁học | ▁về | ▁trí | ▁tu | ệ | ▁nhân | ▁tạo | .
ids:    139  405  322    168     110   278    136   667    414  908  282     537    884
```

Ký hiệu `▁` đánh dấu đầu một từ. Âm tiết phổ biến (`▁chúng`, `▁học`) là một token; âm tiết ít gặp hơn bị tách (`▁tu` + `ệ`).
:::

Với model ASR như Parakeet, tokenization liên quan tới **đầu ra**: ở mỗi khung encoder, decoder CTC chấm điểm 1.024 token cộng một ký hiệu đặc biệt "blank", và bước giải mã biến dãy ID tốt nhất trở lại thành văn bản. Đầu vào audio không bị tách token; nó được biến thành đặc trưng mel. Trong một LLM đa phương thức như Gemini, chính audio được chuyển thành token — Google công bố 32 token cho mỗi giây audio (xem [Nền tảng trí tuệ nhân tạo](/knowledge/ai-fundamentals#multimodal)).

### Suy luận {#inference}

**Suy luận** (inference) là "the process of making predictions by applying a trained model to unlabeled examples" [ref:google-ml-glossary] — trên thực tế là một hoặc nhiều forward pass với tham số cố định, cộng bước giải mã. Vì không học gì, gradient là không cần thiết. `torch.no_grad` của PyTorch "disables gradient calculation" và "will reduce memory consumption", "useful for inference" [ref:pytorch-no-grad]; provider của lab dùng `torch.inference_mode()`, chế độ chặt hơn cho cùng mục đích.

### Nạp model {#loading}

Trước lần suy luận đầu tiên, model phải được **nạp**:

```mermaid
sequenceDiagram
  participant D as SSD
  participant C as CPU + RAM
  participant G as VRAM của GPU
  Note over C: Import torch và NeMo (module Python)
  C->>D: Đọc archive .nemo (2,44 GB)
  D-->>C: Config, tokenizer, trọng số
  Note over C: Dựng các lớp từ config, chép trọng số vào tensor
  C->>G: model.to(cuda) chép tham số sang VRAM
  Note over G: Lần suy luận CUDA đầu: context, kernel, memory pool
  G-->>C: Model sẵn sàng (đã nóng)
```

Trong lab, đó là `ASRModel.restore_from(path, map_location=device)`, rồi `model.eval()` và `model.to(device)` (`backend/app/providers/stt/parakeet.py`) [ref:project-parakeet-provider].

### Cold start và warm inference {#cold-start}

- **Cold start** = mọi việc xảy ra trước kết quả hữu ích đầu tiên: import thư viện, đọc checkpoint, dựng model, chuyển trọng số sang thiết bị, và các khởi tạo một lần của runtime.
- **Warm inference** = request được phục vụ bởi model đã nạp và khởi tạo xong.

::: project
Đo trong run `984090bf` (B1, VIVOS-50) [ref:project-benchmark-report]:

| | CPU fp32 | GPU fp32 |
|---|---|---|
| Nạp nguội (cold load) | 50,9 s (lần nạp đầu trong process, gồm import NeMo ~10–30 s; các lần sau 6–9 s) | 11,4 s (gồm CUDA warm-up) |
| Độ trễ khi đã nóng, mỗi câu (mean / p50 / p95) | 0,644 / 0,594 / 0,968 s | 0,147 / 0,140 / 0,158 s |

Cold start tốn ngang khoảng 80 lần suy luận một câu khi đã nóng, trên cả CPU (50,9 / 0,644) lẫn GPU (11,4 / 0,147). Một service nạp model cho mỗi request sẽ không dùng được; lab giữ một model thường trú và báo cáo cold start riêng (tùy chọn "đo cold start" trong Benchmark).
:::

::: technical
**Lần suy luận CUDA đầu tiên rất đặc biệt.** Lab phát hiện lần suy luận đầu tiên sau khi nạp cấp phát một vùng làm việc lớn một lần: đỉnh bộ nhớ PyTorch lên 4,69 GB trên RTX 3050 Ti 4 GB. Trên Windows (WDDM), phần dư tràn sang bộ nhớ hệ thống dùng chung, và caching allocator của PyTorch tiếp tục dùng lại các khối đã tràn đó, khiến mọi lần gọi sau đều chậm: RTF 0,054 thay vì 0,008 với 30 phút audio. Cách sửa trong `_cuda_warmup()` là chạy một lượt suy luận giả ngắn lúc nạp, rồi gọi `torch.cuda.empty_cache()`; sau đó RTF audio dài còn **0,0083** với VRAM peak 2,49 GB (mục 6 của báo cáo). Thời gian warm-up được tính vào thời gian nạp, không bao giờ vào RTF. Bài học: "nóng" là thuộc tính của cả runtime (allocator, kernel, cache), không chỉ là việc trọng số đã nằm trong bộ nhớ.
:::

### Batch size {#batch-size}

**Batch size** là "the number of examples in a batch" [ref:google-ml-glossary] — bao nhiêu đầu vào cùng đi qua một forward pass. Batch biến nhiều phép nhân ma trận–vector thành một phép nhân ma trận–ma trận lớn hơn, giúp các đơn vị song song của GPU bận rộn hơn, nên tổng thông lượng thường tăng. Cái giá: bộ nhớ activation tăng gần tuyến tính theo batch size, các đoạn ngắn phải được đệm (padding) bằng đoạn dài nhất trong batch, và mọi request trong batch phải chờ đoạn chậm nhất.

::: project
Trong lab, *Batch size* (Cài đặt nâng cao) quy định Parakeet giải mã bao nhiêu chunk (cắt tại khoảng lặng) của một bản ghi dài trong một lần gọi. Riêng run B8 (các run `b5605240`, `92b1074b`) gửi 4 request đồng thời tới một instance model trên CPU: đầu ra giống hệt khi chạy tuần tự, thông lượng vẫn khoảng 7,6–8,3 giây audio mỗi giây, còn độ trễ trung bình tăng lên 1,84–2,02 s, vì một instance xử lý request lần lượt [ref:project-benchmark-report]. **Đồng thời (concurrency) không phải là batching.** Chưa có phép đo riêng quét các giá trị batch size.
:::

## Ví dụ thực tế {#example}

Trọng số của Parakeet cần bao nhiêu bộ nhớ ở mỗi định dạng số? Bộ nhớ trọng số đơn giản là:

$$
\text{bytes} = N_{\text{params}} \times \frac{\text{bits per parameter}}{8}
$$

| Định dạng | Bit | Byte / tham số | Cấu trúc bit | Trọng số cho 0,6 tỷ tham số | Trọng số cho LLM 8 tỷ tham số |
|---|---|---|---|---|---|
| FP32 | 32 | 4 | 1 dấu, 8 mũ, 23 phần định trị | 2,4 GB | 32 GB |
| FP16 | 16 | 2 | 1-5-10 [ref:pytorch-dtypes] | 1,2 GB | 16 GB |
| BF16 | 16 | 2 | 1-8-7 [ref:pytorch-dtypes] | 1,2 GB | 16 GB |
| INT8 | 8 | 1 | số nguyên −128…127 + hệ số tỉ lệ | 0,6 GB + hệ số | 8 GB + hệ số |
| INT4 | 4 | 0,5 | 16 mức, 2 giá trị nén trong 1 byte | 0,3 GB + hệ số | 4 GB + hệ số |

(GB = 10⁹ byte. Cột 8 tỷ khớp với số liệu của Hugging Face: "about 16GB for its weights in bf16, about 8GB at 8 bits, and about 4–5GB at 4 bits" [ref:hf-quantization-overview].)

Tự thử:

```calculator
model-memory
```

::: warning Trọng số chưa phải toàn bộ bộ nhớ
Công cụ tính chỉ cho **bộ nhớ trọng số**. Model đang chạy còn cần activation (tăng theo độ dài audio và batch size), chi phí của framework và CUDA context, phần dự trữ của caching allocator, và bản thân process Python. Đo trong run `984090bf`: GPU fp32 có VRAM peak 2,37 GB nhưng RSS peak của process là 4,9 GB; CPU fp32 có RSS peak 4,4 GB — cho 2,4 GB trọng số [ref:project-benchmark-report].
:::

```python
def weight_memory_gb(n_params: float, bits: int) -> float:
    """Chỉ trọng số - không gồm activation, không gồm chi phí runtime."""
    return n_params * bits / 8 / 1e9

for name, bits in [("FP32", 32), ("FP16", 16), ("BF16", 16), ("INT8", 8), ("INT4", 4)]:
    print(f"{name}: {weight_memory_gb(0.6e9, bits):.1f} GB")
# FP32: 2.4 GB, FP16: 1.2 GB, BF16: 1.2 GB, INT8: 0.6 GB, INT4: 0.3 GB
```

Với model đã nạp, trạng thái backend của provider Parakeet báo giá trị thật: `parameters` (tổng `numel()` trên mọi tensor tham số) và `param_memory_bytes` (tổng `numel() × element_size()`).

## Phân tích chuyên sâu {#deep-dive}

### Định dạng số: phạm vi và độ chính xác {#precision-formats}

::: technical
Một số dấu phẩy động lưu dấu, phần mũ (phạm vi: lớn hay nhỏ tới đâu) và phần định trị (độ chính xác: bao nhiêu chữ số có nghĩa). FP16 và BF16 cùng dùng 16 bit nhưng chia khác nhau [ref:pytorch-dtypes]:

- **FP16** (1-5-10): nhiều bit định trị hơn, phạm vi hẹp. Hướng dẫn của NVIDIA cho giá trị chuẩn lớn nhất là 65.504 [ref:nvidia-mixed-precision]; số quá nhỏ bị làm tròn về 0 (underflow).
- **BF16** (1-8-7): cùng 8 bit mũ như FP32, nên cùng phạm vi (tối đa ≈ 3,39 × 10³⁸), nhưng chỉ khoảng 2–3 chữ số thập phân có nghĩa.

```python
import torch

for v in [1/3, 70000.0]:
    print(v,
          torch.tensor(v, dtype=torch.float16).item(),
          torch.tensor(v, dtype=torch.bfloat16).item())
# 0.333... -> fp16 0.333251953125  | bf16 0.333984375   (bf16 kém chính xác hơn)
# 70000.0  -> fp16 inf (tràn số)   | bf16 70144.0       (bf16 giữ được phạm vi)

print(torch.finfo(torch.float16).max)    # 65504.0
for dt in [torch.float32, torch.float16, torch.bfloat16, torch.int8]:
    print(dt, torch.empty(1, dtype=dt).element_size(), "bytes")
# 4, 2, 2, 1 bytes
```

Các kết quả này đã được kiểm tra bằng torch 2.8.0 của lab ngày 2026-12-09. INT8 và INT4 hoàn toàn không phải số dấu phẩy động: chúng là các số nguyên cách đều nhau và chỉ có nghĩa khi đi kèm hệ số tỉ lệ (mục sau). PyTorch còn liệt kê các dtype FP8 và FP4 nén, trong đó có loại là dtype "shell" với hỗ trợ toán tử hạn chế [ref:pytorch-dtypes] — thêm một lời nhắc rằng dtype tồn tại không có nghĩa mọi phép toán, mọi model hay mọi GPU đều hỗ trợ nó.
:::

### Mixed precision (autocast) không phải quantization {#autocast}

::: technical
Có hai cách rất khác nhau để "dùng FP16":

1. **Autocast (mixed precision).** Trọng số vẫn ở FP32. Trong vùng autocast, "ops run in an op-specific dtype chosen by autocast" [ref:pytorch-amp]: trên CUDA, các phép như `linear`, `matmul`, `mm`, `addmm` và `conv2d` chạy bằng float16, còn các phép nhạy về số học như `softmax`, `log_softmax`, `layer_norm`, `exp` và `sum` chạy bằng float32 [ref:pytorch-amp]. Tài liệu PyTorch ghi rằng bạn "should not call half() or bfloat16() on your model(s) or inputs when using autocasting" [ref:pytorch-amp]. Bộ nhớ trọng số không giảm; các bản sao độ chính xác thấp được tạo ra khi tính.
2. **Chuyển đổi / quantize chính trọng số.** Tham số được lưu trực tiếp ở FP16, INT8 hoặc INT4. Bộ nhớ trọng số giảm; model phải chịu được sai số làm tròn.

```python
import torch

lin = torch.nn.Linear(1024, 4096).cuda()           # tham số ở float32
x = torch.randn(125, 1024, device="cuda")
with torch.inference_mode(), torch.autocast("cuda", dtype=torch.float16):
    y = lin(x)
print(lin.weight.dtype, y.dtype)   # torch.float32 torch.float16
```

Provider của lab cài đặt tùy chọn *Precision* đúng như vậy: `torch.autocast("cuda", dtype=torch.float16 / torch.bfloat16)` bao quanh `model.transcribe(...)`, chỉ trên CUDA; CPU luôn chạy FP32. Ghi chú năng lực của nó viết: "fp16/bf16 = torch.autocast on CUDA, not weight quantization" [ref:project-parakeet-provider].
:::

::: project
Run `984090bf` (B1, VIVOS-50, 150 mẫu mỗi target) [ref:project-benchmark-report]:

| Target | WER | CER | RTF | Độ trễ mean / p95 | VRAM peak (torch) |
|---|---|---|---|---|---|
| GPU fp32 | 5,76% | 2,78% | 0,034 | 0,147 / 0,158 s | 2,37 GB |
| GPU fp16 (autocast) | 8,80% | 6,23% | 0,037 | 0,157 / 0,219 s | 2,34 GB |

FP16 autocast **không nhanh hơn** (chậm hơn một chút) và **kém chính xác hơn**: số lỗi xóa (deletion) tăng từ 21 lên 78. VRAM gần như không đổi — đúng như dự đoán, vì autocast giữ trọng số FP32. Khuyến nghị của báo cáo: không dùng fp16 autocast cho Parakeet. BF16 autocast có trong giao diện khi chạy CUDA nhưng **chưa được đo**.
:::

::: unverified Vì sao FP16 làm giảm độ chính xác ở đây?
Dự án chưa chẩn đoán nguyên nhân. Các giả thuyết hợp lý: một số giá trị trung gian trong encoder vượt phạm vi hẹp hoặc mất độ chính xác ở FP16, hoặc phân phối đầu ra CTC bị lệch đủ để làm rơi các token có độ tin cậy thấp (phù hợp với việc số lỗi xóa tăng). Về tốc độ, model 0,6 tỷ tham số với câu ngắn có thể bị giới hạn bởi các chi phí khác ngoài phép nhân ma trận, nên phép nhân rẻ hơn không thể hiện ra. Không điều nào trong số này đã được kiểm chứng; model card không mô tả hành vi suy luận ở FP16 hay BF16.
:::

### Quantization {#quantization}

**Quantization** lưu trọng số — đôi khi cả activation — "in fewer bits so the model needs less memory" [ref:hf-quantization-overview]. Một số đã quantize chỉ nhận được vài giá trị, "256 for int8 and 16 for int4, so every quantization method introduces rounding error" [ref:hf-quantization-concepts].

::: technical
**Ánh xạ affine.** Với hệ số tỉ lệ (scale) $S$ và điểm không (zero point) $Z$ [ref:hf-quantization-concepts]:

$$
q = \mathrm{round}\!\left(\frac{x}{S} + Z\right), \qquad x \approx S\,(q - Z)
$$

Quantization **đối xứng** cố định $Z = 0$ và chọn $S = \max|x| / 127$ cho INT8. Ví dụ với bốn trọng số:

```python
import numpy as np

w = np.array([0.42, -1.30, 0.031, 0.88], dtype=np.float32)
S = np.abs(w).max() / 127              # 0.010236
q = np.round(w / S).astype(np.int8)    # [ 41 -127   3  86]  -> mỗi số 1 byte
w_hat = q * S                          # [ 0.41969 -1.3  0.03071  0.88031]
print(np.abs(w_hat - w).max())         # sai số làm tròn ~0.0003
```

4 byte mỗi trọng số thành 1 byte cộng một hệ số tỉ lệ dùng chung. Sai số trông rất nhỏ, nhưng nó áp lên hàng trăm triệu trọng số và cộng dồn qua 24 lớp.

**Độ mịn (granularity).** Một hệ số cho cả tensor thì rẻ nhưng một giá trị ngoại lai sẽ kéo giãn phạm vi cho tất cả; theo kênh (mỗi hàng một hệ số) và theo nhóm (ví dụ mỗi 128 trọng số một hệ số) giữ được độ chính xác tốt hơn với chi phí lưu trữ nhỏ [ref:hf-quantization-concepts].

**Quantize cái gì.** Phương pháp *chỉ trọng số* (weight-only) lưu trọng số bit thấp và giải lượng tử trước mỗi phép nhân; chúng "save memory but don't always run faster". Phương pháp *trọng số và activation* (ví dụ W8A8) chạy chính phép nhân ở độ chính xác thấp, điều này "needs hardware that supports the low-precision matmul" [ref:hf-quantization-concepts].

**Khi nào.** *Post-training quantization* (PTQ) quantize model đã huấn luyện xong, có hoặc không có dữ liệu hiệu chỉnh; *quantization-aware training* (QAT) mô phỏng việc làm tròn trong lúc huấn luyện để model học cách chịu được nó [ref:hf-quantization-concepts].
:::

::: vendor
Tính đến 2026-12-09, model card của Parakeet không mô tả cấu hình suy luận đã quantize, FP16 hay BF16 nào [ref:hf-parakeet-vi]. Vì vậy lab chạy Parakeet với trọng số FP32, autocast là tùy chọn trên CUDA.
:::

::: unverified Các biến thể quantize của bên thứ ba
Mục "model tree" trên trang Hugging Face của Parakeet liệt kê các biến thể quantize do người dùng khác tạo. Nguồn gốc, phương pháp, yêu cầu runtime và độ chính xác trên tiếng Việt của chúng chưa được kiểm tra; lab không dùng và không khuyến nghị biến thể nào.
:::

### Tối ưu model: hộp công cụ {#optimization}

::: technical
| Kỹ thuật | Thay đổi gì | Lợi ích điển hình | Chi phí / rủi ro điển hình | Trạng thái trong lab |
|---|---|---|---|---|
| Chạy trên GPU thay vì CPU | Phần cứng làm phép nhân ma trận | Parakeet: RTF 0,151 → 0,034 (≈ 4,4×) | Cần VRAM, bộ CUDA | Đã đo (B1) |
| Inference mode / no grad | Bỏ phần theo dõi gradient | Ít bộ nhớ, ít overhead | Không có với suy luận | Provider đang dùng |
| Giữ model thường trú + warm-up | Tránh cold start lặp lại | Bỏ 6–50 s mỗi request | Chiếm RAM/VRAM thường xuyên | Đang dùng; một model local trên GPU |
| Batching | Nhiều đầu vào mỗi forward pass | Thông lượng cao hơn | Độ trễ, padding, bộ nhớ | Có tùy chọn; chưa quét |
| Mixed precision (autocast) | Dtype của phép toán lúc chạy | Nhanh hơn với một số GPU/model | Có thể mất độ chính xác | Đã đo: không nhanh hơn, WER tăng |
| Quantize trọng số (INT8/INT4) | Định dạng lưu trọng số | Trọng số nhỏ hơn 2–8× | Sai số làm tròn, cần kernel hỗ trợ | Không có cho Parakeet ở đây |
| Export sang runtime khác (ONNX Runtime, TensorRT) | Đồ thị được biên dịch cho đích | Gộp kernel, giảm overhead | Công chuyển đổi, độ phủ toán tử | Chưa làm |
| Thiết lập engine tốt hơn (chunking) | Cách cắt audio | Parakeet WER 11,58% → 7,84% (B5) | Không đáng kể | Đã đo (B5) |

Để ý dòng cuối: mức cải thiện độ chính xác lớn nhất đo được trong lab đến từ **thiết lập engine**, không phải từ việc thay đổi các con số của model.
:::

### So sánh với Java/JVM cho developer {#java-analogy}

::: technical
Nếu bạn quen tư duy Java, phần lớn chương này tương ứng với những khái niệm bạn đã dùng:

| Khái niệm AI | Tương tự trong Java / JVM | Chỗ phép so sánh không còn đúng |
|---|---|---|
| Checkpoint `.nemo` (tar gồm config + trọng số + tokenizer) | File `.jar` (zip gồm class + resource) | `.nemo` chứa **dữ liệu** (các con số), không chứa bytecode thực thi; code nằm trong NeMo/PyTorch |
| `model_config.yaml` | Định nghĩa class: có những field nào, cấu trúc ra sao | Config được NeMo diễn giải để dựng module |
| Trọng số trong `model_weights.ckpt` | Một object graph đã serialize: giá trị field của một object bất biến khổng lồ | 600 triệu số float nguyên thủy, không phải object |
| `restore_from()` + `to("cuda")` | Nạp class + deserialize thành object trên heap | VRAM của GPU là bộ nhớ thiết bị riêng — gần với `ByteBuffer.allocateDirect` (off-heap) hơn là Java heap |
| `model.eval()` + `inference_mode()` | Dùng object ở chế độ chỉ đọc; `forward()` như một hàm thuần | Huấn luyện giống "sửa mọi field cùng lúc" |
| `float` / `double` | FP32 / FP64 | Java thuần không có phép tính FP16/BF16/INT4 gốc |
| Trọng số INT8 + scale | `BigDecimal`: số nguyên chưa chia tỉ lệ + scale | Hệ số tỉ lệ trong quantization được cả một nhóm trọng số dùng chung |
| Cold start | JVM khởi động + nạp class + chạy thông dịch trước khi JIT | Còn gồm đọc 2,4 GB từ đĩa và chép sang VRAM |
| Warm inference | Đường chạy nóng đã được JIT biên dịch | PyTorch eager không JIT model của bạn; "nóng" nghĩa là thư viện, kernel và memory pool đã khởi tạo |
| Caching allocator của PyTorch giữ VRAM đã giải phóng | Heap JVM không trả bộ nhớ lại cho hệ điều hành | `torch.cuda.empty_cache()` trả lại các khối đang cache |
| Batch đầu vào | JDBC batch insert so với gọi `executeUpdate` từng dòng | Batching còn thay đổi bộ nhớ và padding |

Tài liệu của Oracle mô tả trình biên dịch thích ứng của HotSpot JVM: "When the application runs, the code is analyzed to detect performance bottlenecks, or hot spots", và VM "compiles the performance-critical portions of the code for a boost in performance" [ref:oracle-hotspot]. Bài học thực tế giống nhau ở cả hai thế giới: **đừng bao giờ benchmark lần gọi đầu tiên**. Hãy dùng warm-up (màn hình Benchmark có tùy chọn *số lần warm-up*) và báo cáo cold start riêng.

Bản thân lab viết bằng Python (FastAPI); một ứng dụng Java sẽ giao tiếp với nó qua HTTP như với mọi service khác — xem [Thiết kế hệ thống](/knowledge/system-design).
:::

### Đánh đổi: tốc độ, bộ nhớ, chất lượng {#tradeoffs}

```mermaid
flowchart TD
  Q["Cần: nhanh hơn hay nhỏ hơn?"] --> M{"Nút thắt ở đâu?"}
  M -->|"Không vừa VRAM"| MEM["Giảm bộ nhớ trọng số: model nhỏ hơn hoặc trọng số quantize"]
  M -->|"Mỗi request quá chậm"| SPD["GPU, model thường trú đã nóng, runtime tốt hơn"]
  M -->|"Quá nhiều người dùng"| THR["Batching hoặc thêm instance model"]
  MEM --> V["Đo lại WER/CER trên dữ liệu của bạn"]
  SPD --> V
  THR --> V
  V --> D{"Chất lượng còn chấp nhận được?"}
  D -->|"Có"| OK["Áp dụng và ghi lại"]
  D -->|"Không"| BACK["Quay lại: precision không miễn phí"]
```

::: technical
- **Tốc độ và chất lượng**: precision thấp có thể tăng tốc các lớp bị giới hạn bởi phép tính — NVIDIA nêu "up to 8x more half precision arithmetic throughput" trên GPU của họ [ref:nvidia-mixed-precision] — nhưng chỉ khi model chịu được và tải thực sự bị giới hạn ở các lớp đó. Với Parakeet trong lab, nó không nhanh hơn cũng không chính xác bằng.
- **Bộ nhớ và chất lượng**: INT8/INT4 giảm bộ nhớ trọng số 4–8× so với FP32, đổi lại là sai số làm tròn; hệ số tỉ lệ theo nhóm và hiệu chỉnh làm giảm, nhưng không xóa được, mức suy giảm.
- **Độ trễ và thông lượng**: batch lớn hơn tăng thông lượng và tăng độ trễ mỗi request; đồng thời mà không batching chỉ thêm thời gian xếp hàng (B8).
- **Cold start và chi phí tài nguyên**: giữ model thường trú loại bỏ cold start nhưng chiếm 2–5 GB RAM/VRAM ngay cả khi rảnh; trên GPU 4 GB, đó là lý do lab chỉ cho một model local nằm trên GPU tại một thời điểm (`LOCAL_GPU_EXCLUSIVE`).
- **Ma trận hỗ trợ**: một precision chỉ dùng được khi model đã được kiểm chứng ở precision đó, framework cài đặt nó, runtime có kernel cho nó, và phần cứng tăng tốc nó. Đừng bao giờ mặc định đủ cả bốn.
:::

## Ưu điểm {#advantages}

Hiểu bên trong model giúp bạn:

- **Ước lượng năng lực từ nguyên lý**: số tham số × số byte mỗi tham số cho cận dưới của bộ nhớ trước cả khi tải model.
- **Benchmark đúng**: cold start, warm-up và trạng thái ổn định được đo và báo cáo riêng.
- **Tối ưu có cơ sở**: biết núm nào (thiết bị, precision, batch, chunking, quantization) giải quyết nút thắt nào, và mỗi thay đổi phải được kiểm chứng lại bằng WER/CER.
- **Trao đổi rõ ràng với nhà cung cấp và đồng nghiệp**: "0,6 tỷ tham số ở FP32" hay "INT4 chỉ trọng số" là những phát biểu chính xác mà bạn tính được hệ quả.

## Hạn chế {#limitations}

- **Bộ nhớ trọng số chỉ là cận dưới.** Bộ nhớ thực gồm activation, context của runtime và cache của allocator; chỉ đo mới biết con số thật.
- **Số tham số không phải chất lượng.** Model lớn hơn không tự động chính xác hơn trên dữ liệu của bạn, và ước lượng số phép tính không dự đoán chính xác độ trễ (băng thông bộ nhớ, chi phí khởi chạy kernel và truyền dữ liệu CPU/GPU cũng ảnh hưởng).
- **Hỗ trợ precision phụ thuộc model, framework và phần cứng.** Parakeet được mô tả và dùng ở đây với FP32; autocast FP16 làm nó kém đi; BF16 và INT8/INT4 chưa được đo.
- **Managed service ẩn tất cả những điều này.** Với Gemini hay Amazon Transcribe, bạn không xem hay đổi được tham số, precision hay batch size; chỉ đo được hành vi đầu-cuối.

## Hiểu nhầm phổ biến {#misconceptions}

| Hiểu nhầm | Thực tế |
|---|---|
| "File model chứa code để chạy." | Nó chứa các con số và cấu hình. Code nằm trong framework và runtime. |
| "File 2,4 GB → cần 2,4 GB bộ nhớ." | Trọng số chỉ là cận dưới; RSS đo được của process là 4,4–4,9 GB. |
| "FP16 luôn nhanh gấp đôi." | Chỉ khi model chịu được và phép tính chiếm ưu thế. Parakeet fp16 autocast: RTF 0,037 so với 0,034, WER 8,80% so với 5,76%. |
| "Autocast FP16 giảm một nửa VRAM." | Autocast giữ trọng số FP32; VRAM peak đo được 2,34 GB so với 2,37 GB. |
| "BF16 chỉ là FP16 đổi tên." | Cùng kích thước, chia bit khác: BF16 giữ phạm vi của FP32 với ít chữ số có nghĩa hơn. |
| "Model nào cũng quantize xuống INT4 mà không mất gì." | Quantization luôn tạo sai số làm tròn; phương pháp, kernel và phần cứng hỗ trợ đều khác nhau. |
| "Request đầu chậm = model chậm." | Đó là cold start. Hãy đo độ trễ khi đã nóng riêng. |
| "Nhiều request đồng thời hơn = thông lượng cao hơn." | Một instance xử lý tuần tự; muốn tăng thông lượng cần batching hoặc thêm instance (B8). |
| "Tokenization chỉ dành cho chatbot." | Model ASR cũng xuất token; Parakeet dự đoán ID trong bộ từ vựng BPE 1.024 token. |

## Ứng dụng trong Speech AI Benchmark Lab {#in-this-lab}

- **[Quản lý mô hình AI](/models)**: *Tải mô hình* tải checkpoint `.nemo` 2,44 GB; *Nạp* chạy `restore_from`, `eval()`, `to(device)` và, trên GPU, lượt CUDA warm-up; *Giải phóng* trả lại RAM/VRAM. Với model đã nạp, trạng thái backend còn báo số tham số và bộ nhớ tham số. Mỗi lúc chỉ giữ một model local trên GPU.
- **[Nhận diện file ghi âm](/file)** → *Cài đặt nâng cao*: *Thiết bị xử lý* (CPU / GPU), *precision* (fp32; fp16/bf16 autocast chỉ trên CUDA), *chunking*, *batch size*. Phần *Chi tiết kỹ thuật* hiển thị RTF, độ trễ, CPU/RAM/GPU/VRAM.
- **[So sánh hiệu năng](/benchmark)** → *Cài đặt nâng cao*: *số lần lặp*, *số lần warm-up*, *đo cold start* — dùng chúng để tách hành vi nguội và nóng, và so sánh fp32 với fp16 với bf16 trên audio có văn bản chuẩn của chính bạn trước khi đổi precision.
- **[Công cụ tính](/knowledge/tools)**: `model-memory` tính bộ nhớ trọng số ở từng precision.
- Biến môi trường `TORCH_NUM_THREADS` đặt số luồng CPU mà PyTorch dùng khi suy luận trên CPU; `LOCAL_GPU_EXCLUSIVE` giữ một model local trên GPU. Xem [Quản lý mô hình và cài đặt](/guide/models-settings).

::: project
Tóm tắt những gì lab đã đo về bên trong Parakeet (`docs/BENCHMARK_REPORT.md`, 2026-12-09): FP32 trên GPU là cấu hình khuyến nghị (WER 5,76%, RTF 0,034 trên VIVOS-50; RTF 0,0083 với 30 phút); không khuyến nghị FP16 autocast (không nhanh hơn, WER 8,80%); cần CUDA warm-up lúc nạp trên GPU laptop 4 GB; ảnh hưởng của BF16, INT8/INT4 và batch size chưa được đo.
:::

Tiếp theo: [Phần cứng và hạ tầng AI](/knowledge/hardware-infrastructure) giải thích các tensor này nằm ở đâu về mặt vật lý (RAM, VRAM, PCIe) và vì sao GPU nhân ma trận nhanh hơn CPU nhiều đến vậy.
