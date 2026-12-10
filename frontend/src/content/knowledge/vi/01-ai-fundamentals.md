---
title: Nền tảng trí tuệ nhân tạo
description: AI, Machine Learning, Deep Learning, Generative AI, LLM, foundation model và sự khác nhau giữa model, engine, framework, runtime, service, managed service và self-hosted — đối chiếu với Parakeet, Gemini, Amazon Transcribe, NeMo và PyTorch.
---

## Tổng quan {#overview}

Chữ "AI" được dùng cho rất nhiều thứ khác nhau: một lĩnh vực nghiên cứu, một file số liệu nằm trên ổ cứng, một thư viện Python, một API trên cloud tính tiền theo giây, hay một tính năng trong sản phẩm. Khi nhóm dự án so sánh "Parakeet với Gemini với Amazon Transcribe", thực chất là đang so sánh **những thứ thuộc các loại khác nhau**: một model tải về được, một họ foundation model đa phương thức truy cập qua API, và một dịch vụ nhận diện giọng nói được quản lý hoàn toàn mà khách hàng không bao giờ nhìn thấy model bên trong.

Chương này cung cấp bộ từ vựng giúp tách bạch các tầng đó. Có hai nhóm khái niệm:

1. **Loại "trí tuệ" nào** — Artificial Intelligence, Machine Learning, Deep Learning, neural network, Generative AI, Large Language Model, multimodal AI, specialized model và foundation model.
2. **Trí tuệ đó được đóng gói và cung cấp ra sao** — AI model, AI engine, AI framework, AI runtime, AI service, managed AI service và self-hosted AI.

Mỗi khái niệm đều được gắn với một thứ cụ thể trong phòng lab này: NVIDIA Parakeet, Google Gemini, Amazon Transcribe, NVIDIA NeMo và PyTorch.

## Công nghệ giải quyết vấn đề gì? {#problem}

Dùng từ mơ hồ dẫn đến quyết định sai. Vài ví dụ thường gặp trong dự án thật:

- "Gemini miễn phí vì mình đã có tài khoản Google" — nhầm **model** với **service**, trong khi service có bảng giá và hạn mức riêng.
- "Parakeet không tốn đồng nào" — nhầm **không có phí API** với **không có chi phí vận hành**. Model self-host vẫn cần máy chủ, điện, lưu trữ và người vận hành.
- "Cứ quantize Transcribe cho nhanh" — Amazon Transcribe là **managed service**; bạn không thể đụng vào trọng số, độ chính xác số học hay phần cứng của nó.
- "NeMo là model" — NeMo là **framework/toolkit**; model là file checkpoint `.nemo` mà NeMo nạp vào.
- "LLM làm được nhận diện giọng nói nên chắc chắn tốt hơn model ASR chuyên dụng" — model tổng quát không tự động giỏi hơn ở một bài toán hẹp, và cách nó hoạt động cũng khác (sinh văn bản chứ không căn âm thanh với chữ).

Từ vựng rõ ràng giúp PM hỏi đúng câu ("ai chạy cái này, ai trả tiền GPU?"), giúp tester biết cái gì cấu hình được, và giúp developer biết cần debug ở tầng nào.

## Giải thích đơn giản {#simple}

::: basic
Hãy hình dung một **nhà hàng**.

- **AI (Artificial Intelligence — trí tuệ nhân tạo)** là toàn bộ ý tưởng "nấu ăn": làm cho máy làm được việc trông có vẻ thông minh.
- **Machine Learning (ML — học máy)** là học nấu từ rất nhiều ví dụ thay vì làm theo công thức viết tay. Bạn đưa cho hệ thống hàng nghìn món ăn kèm điểm đánh giá, và nó tự rút ra quy luật.
- **Deep Learning (DL — học sâu)** là một cách học từ ví dụ cụ thể: xếp chồng rất nhiều bước tính toán đơn giản (gọi là lớp — layer) để học được các mẫu phức tạp như giọng nói hay hình ảnh.
- **Neural network (mạng nơ-ron)** là "cách bố trí bếp" mà deep learning sử dụng: rất nhiều đơn vị nhỏ nối với nhau thành từng lớp.
- **Model (mô hình)** là kiến thức của đầu bếp đã được đào tạo, ghi lại thành một bảng số khổng lồ. Với Parakeet, đó là một file khoảng 2,4 GB.
- **Framework** (PyTorch, NeMo) là bộ dụng cụ bếp và định dạng sách công thức: công cụ để xây dựng và chạy model.
- **Runtime** là căn bếp đang bật lửa: chương trình và driver thực sự chạy model trên CPU (bộ xử lý trung tâm) hoặc GPU (bộ xử lý đồ họa).
- **Service (dịch vụ)** là quầy gọi món: bạn đặt món và nhận đồ ăn, không nhìn thấy bếp. Gemini API và Amazon Transcribe là các service.
- **Managed (được quản lý)** nghĩa là công ty khác sở hữu và vận hành bếp, bạn trả tiền theo từng món. **Self-hosted (tự triển khai)** nghĩa là bếp của bạn: không mất phí theo món, nhưng phải trả tiền thuê mặt bằng, điện và nhân viên.

Trong phòng lab này, **Parakeet** là đầu bếp bạn thuê về nấu trong bếp nhà mình (self-hosted, chạy local). **Gemini** và **Amazon Transcribe** là nhà hàng bạn gọi món mang về (cloud, managed).
:::

::: basic
Một số từ khác bạn sẽ gặp:

- **Generative AI (AI tạo sinh)** tạo ra nội dung mới (văn bản, hình ảnh, âm thanh) thay vì chỉ chọn giữa các đáp án cố định.
- **Large Language Model (LLM — mô hình ngôn ngữ lớn)** là model tạo sinh được huấn luyện trên lượng văn bản khổng lồ để dự đoán phần văn bản tiếp theo. Các trợ lý chat đều được xây trên LLM.
- **Multimodal AI (AI đa phương thức)** nhận được nhiều loại dữ liệu — ví dụ văn bản, âm thanh, hình ảnh — trong cùng một yêu cầu. Gemini là model đa phương thức: bạn đưa file âm thanh và yêu cầu nó chép lời hoặc tóm tắt.
- **Foundation model (mô hình nền tảng)** là model lớn, tổng quát, có thể điều chỉnh cho rất nhiều việc. **Specialized model (mô hình chuyên dụng)** được huấn luyện cho một việc. Parakeet tiếng Việt là model chuyên dụng: nó chỉ chuyển giọng nói tiếng Việt thành văn bản.
:::

## Kiến trúc {#architecture}

### Bản đồ khái niệm: loại trí tuệ nào {#concept-map}

Nhóm khái niệm thứ nhất lồng vào nhau, còn generative AI, foundation model và specialized model là *các cách sử dụng* deep learning chứ không phải thêm một tầng mới trong phân cấp.

```mermaid
flowchart TD
  AI["Artificial Intelligence (lĩnh vực)"] --> ML["Machine Learning (học từ dữ liệu)"]
  ML --> DL["Deep Learning (mạng nơ-ron nhiều lớp)"]
  DL --> NN["Neural network (họ mô hình)"]
  DL --> FM["Foundation model (dữ liệu rộng, nhiều tác vụ)"]
  DL --> SM["Specialized model (một tác vụ)"]
  FM --> GEN["Generative AI"]
  GEN --> LLM["Large Language Model"]
  LLM --> MM["Multimodal model (văn bản + âm thanh + ảnh)"]
  MM --> GEM["Gemini"]
  SM --> PAR["Parakeet CTC 0.6B Vietnamese (ASR)"]
  SM --> PHO["PhoWhisper-small (ASR)"]
```

Đọc từ trên xuống theo nghĩa "là một loại của". Sơ đồ đã được đơn giản hóa để dạy học: hệ thống thực tế chồng lấn nhau (ví dụ model đa phương thức không phải lúc nào cũng xây trên một LLM, và có những model chuyên dụng được tạo ra bằng cách fine-tune một foundation model).

### Ngăn xếp: trí tuệ được đóng gói và cung cấp ra sao {#delivery-stack}

Nhóm khái niệm thứ hai tạo thành một **ngăn xếp (stack)**. Mỗi tầng phụ thuộc vào tầng bên dưới.

```mermaid
flowchart TD
  APP["Ứng dụng: Speech AI Benchmark Lab (Vue + FastAPI)"] --> SVC["AI service: API nhận audio, trả văn bản"]
  SVC --> ENG["AI engine: tiền xử lý + model + giải mã + chia chunk"]
  ENG --> MOD["AI model: kiến trúc + trọng số đã huấn luyện (file .nemo)"]
  MOD --> FW["AI framework: NeMo toolkit chạy trên PyTorch"]
  FW --> RT["AI runtime: PyTorch thực thi + thư viện CUDA"]
  RT --> HW["Phần cứng: CPU (Ryzen 7 5800H) hoặc GPU (RTX 3050 Ti 4 GB)"]
```

Khi self-host, **bạn sở hữu mọi tầng** từ service xuống tới phần cứng. Với managed service, nhà cung cấp sở hữu mọi thứ bên dưới API; bạn chỉ thấy tầng trên cùng.

### Bảng so sánh {#comparison-table}

| Khái niệm | Định nghĩa một dòng | Ví dụ trong lab | Ai kiểm soát |
|---|---|---|---|
| AI model | Kiến trúc + tham số đã học, ánh xạ đầu vào thành đầu ra | `parakeet-ctc-0.6b-vi.nemo` (2,44 GB) | Người giữ file |
| AI framework | Thư viện để định nghĩa, huấn luyện và nạp model | PyTorch; NVIDIA NeMo | Các dự án mã nguồn mở |
| AI runtime | Phần mềm thực sự thực thi phép tính trên phần cứng | PyTorch eager + CUDA trên GPU, kernel CPU trên Ryzen | Bạn (self-host) / nhà cung cấp (managed) |
| AI engine | Mọi thứ cần để biến yêu cầu thành kết quả: tiền xử lý, model, giải mã, hậu xử lý | Provider Parakeet: resample 16 kHz, chia chunk theo khoảng lặng, gọi `transcribe()` của NeMo, ghép từ | Bạn (self-host) / nhà cung cấp (managed) |
| AI service | Engine được mở ra qua API mạng | Backend FastAPI của lab; Gemini API; Amazon Transcribe API | Chủ dịch vụ |
| Managed AI service | Service mà model, phần cứng, scale và cập nhật do nhà cung cấp vận hành | Amazon Transcribe, Gemini API, Amazon Bedrock | Nhà cung cấp |
| Self-hosted AI | Bạn chạy model trên phần cứng do mình kiểm soát | Parakeet và PhoWhisper trên CPU/GPU của laptop | Bạn |

## Cơ chế hoạt động {#how-it-works}

### Artificial Intelligence {#ai}

Trí tuệ nhân tạo là lĩnh vực rộng nhằm làm cho máy tính thực hiện những việc ta gắn với trí thông minh: hiểu lời nói, nhận diện hình ảnh, lập kế hoạch, trả lời câu hỏi. Đây là một **lĩnh vực**, không phải một sản phẩm. Các hệ AI đời cũ thường là luật viết tay ("nếu từ chứa X thì làm Y"); AI hiện đại chủ yếu là các hệ thống học từ dữ liệu.

### Machine Learning {#ml}

Machine Learning là phần của AI trong đó hành vi được **học từ ví dụ** thay vì lập trình từng luật. Model có các con số điều chỉnh được — bảng thuật ngữ của Google định nghĩa tham số là "the weights and biases that a model learns during training" (trọng số và bias mà model học được trong quá trình huấn luyện) [ref:google-ml-glossary]. Huấn luyện là điều chỉnh các con số này sao cho đầu ra của model khớp với đầu ra mong muốn (nhãn) trên tập huấn luyện. Với nhận diện giọng nói, mỗi ví dụ là một cặp *(audio, transcript)*.

::: technical
Về hình thức, học có giám sát tìm bộ tham số $\theta$ làm cực tiểu hàm mất mát trung bình trên tập dữ liệu:

$$
\theta^{*} = \arg\min_{\theta} \frac{1}{N}\sum_{i=1}^{N} \mathcal{L}\big(f_\theta(x_i),\, y_i\big)
$$

$f_\theta$ là model, $x_i$ là đầu vào (với ASR: đặc trưng của một đoạn audio), $y_i$ là đích (transcript) và $\mathcal{L}$ là hàm loss. Với Parakeet, loss là CTC (Connectionist Temporal Classification), cho phép huấn luyện khi ta biết *nội dung* câu nói nhưng không biết *khung thời gian nào* ứng với token nào. Việc cực tiểu hóa dùng gradient descent — "a mathematical technique to minimize loss" [ref:google-ml-glossary]. Chương [Bản chất và cơ chế hoạt động của AI Model](/knowledge/model-internals) giải thích chi tiết huấn luyện, tham số và suy luận.
:::

### Deep Learning và neural network {#dl}

Deep Learning là Machine Learning dùng **mạng nơ-ron có nhiều lớp**. Bảng thuật ngữ của Google gọi deep model là "a neural network containing more than one hidden layer" [ref:google-ml-glossary]. Mạng nơ-ron được ghép từ các lớp; mỗi lớp nhân đầu vào với một ma trận trọng số, cộng bias rồi áp dụng một hàm kích hoạt phi tuyến. Xếp chồng nhiều lớp như vậy giúp mạng học biểu diễn từng bước: với giọng nói, các lớp đầu phản ứng với mẫu âm học ngắn, các lớp sau với âm vị, âm tiết và từ.

::: technical
Cấu hình của Parakeet (đọc từ `model_config.yaml` bên trong file `.nemo` của lab) cho thấy một mạng sâu điển hình: khối tiền xử lý tạo 80 đặc trưng log-mel mỗi 10 ms, tầng subsampling tích chập hệ số 8, rồi `ConformerEncoder` với `n_layers: 24` và `d_model: 1024`, cuối cùng là bộ giải mã CTC (`ConvASRDecoder`) với `num_classes: 1024` token BPE. Model card mô tả kiến trúc là FastConformer-CTC, "an optimized version of Conformer model with 8x depthwise-separable convolutional downsampling with CTC loss", khoảng 600 triệu tham số [ref:hf-parakeet-vi].
:::

### Generative AI {#genai}

Generative AI tạo ra **nội dung mới** — văn bản, hình ảnh, âm thanh, mã nguồn — thay vì chỉ gán nhãn. Bảng thuật ngữ của Google ghi rằng đây là "an emerging transformative field with no formal definition" (một lĩnh vực mới, chưa có định nghĩa chính thức) [ref:google-ml-glossary], nên hãy xem nó là một họ năng lực hơn là một lớp kỹ thuật chính xác.

Nhận diện giọng nói nằm ở ranh giới. Parakeet *xuất ra* văn bản nhưng không "bịa" nội dung: model CTC chấm điểm cho từng khung audio ngắn xem token nào có khả năng nhất, rồi bộ giải mã gộp các điểm đó thành transcript. Ngược lại, Gemini *sinh* transcript từng token một như mọi câu trả lời văn bản khác. Khác biệt này có ý nghĩa thực tế: model tạo sinh có thể viết ra câu trôi chảy nhưng không ai nói (hiện tượng "hallucination" — ảo giác), còn model CTC thường sai theo kiểu mất từ hoặc viết sai chính tả.

### Large Language Model {#llm}

Large Language Model tối thiểu là "a language model having a very high number of parameters" (mô hình ngôn ngữ có số tham số rất lớn) [ref:google-ml-glossary]. Nó được huấn luyện trên kho văn bản khổng lồ để dự đoán token tiếp theo, sau đó thường được tinh chỉnh thêm để làm theo chỉ dẫn. LLM vừa tạo sinh vừa tổng quát: cùng một model có thể tóm tắt, dịch, phân loại, trả lời câu hỏi và viết mã.

Trong lab này, LLM được dùng cho **tóm tắt** (Gemini hoặc Amazon Bedrock ở màn hình [Tóm tắt nội dung](/summary)), không phải cho benchmark ASR tiếng Việt cốt lõi của Parakeet.

### Multimodal AI {#multimodal}

Model đa phương thức nhận — và đôi khi tạo ra — nhiều loại dữ liệu trong một yêu cầu. Tài liệu audio của Google viết rằng Gemini "can analyze and understand audio input and generate text responses", bao gồm "transcription and translation (speech to text)" và "describe, summarize, or answer questions about audio content" [ref:gemini-audio].

::: vendor
Tính đến 2026-12-09, tài liệu audio của Gemini ghi rằng audio được biểu diễn với "32 tokens per second of audio (1 minute = 1,920 tokens)" và một prompt chứa được tối đa "9.5 hours of audio" [ref:gemini-audio]. Trang danh sách model mô tả `gemini-3.5-flash-lite` là "our fastest, most cost-effective 3.5 model for high-throughput execution" [ref:gemini-models]; đây là giá trị mặc định của `GEMINI_STT_MODEL` trong lab.
:::

Tốc độ token quan trọng cho cả chi phí lẫn độ dài ngữ cảnh: một bản ghi 30 phút tương đương 30 × 1.920 = 57.600 token đầu vào, chưa tính phần chỉ dẫn.

### Specialized model và foundation model {#specialized-vs-foundation}

**Foundation model** là model "trained on broad data at scale" và "adaptable to a wide range of downstream tasks" — định nghĩa do Bommasani và cộng sự đưa ra năm 2021 [ref:bommasani-foundation]. Gemini và các model cung cấp qua Amazon Bedrock là foundation model.

**Specialized model** được huấn luyện cho một tác vụ và một miền dữ liệu. Parakeet CTC 0.6B Vietnamese chỉ làm chuyển giọng nói tiếng Việt thành văn bản. Model card ghi model được huấn luyện trên khoảng 2.000 giờ tiếng Việt từ mười bộ dữ liệu công khai [ref:hf-parakeet-vi].

| | Model chuyên dụng (Parakeet) | Foundation model (Gemini) |
|---|---|---|
| Tác vụ | Một: ASR tiếng Việt | Nhiều: chép lời, dịch, tóm tắt, hỏi đáp… |
| Kích thước | ~0,6 tỷ tham số, chạy trên GPU laptop 4 GB | Không công bố; chạy trên hạ tầng nhà cung cấp |
| Đầu ra | Token căn theo thời gian, có timestamp | Văn bản được sinh ra (định dạng theo prompt) |
| Lỗi điển hình | Sai chính tả, mất từ | Văn bản trôi chảy nhưng bịa hoặc diễn đạt lại |
| Mức kiểm soát | Đầy đủ (precision, thiết bị, chunking, batch) | Prompt, chọn model, một số tham số |

Không bên nào "tốt hơn" một cách chung chung. Model chuyên dụng thường rẻ hơn, nhanh hơn và dễ đoán hơn trong phạm vi hẹp của nó; foundation model linh hoạt hơn và có thể gộp nhiều bước (ví dụ vừa chép lời vừa tóm tắt trong một lần gọi).

### AI model {#model}

AI model là **sản phẩm sau huấn luyện**: một kiến trúc (lớp nào, theo thứ tự nào) cộng với các tham số đã học. Trên ổ đĩa, nó là một file checkpoint. Tài liệu NVIDIA mô tả checkpoint `.nemo` là "a tar file that bundles the model configurations (specified inside a YAML file)" cùng với trọng số và các file phụ như tokenizer [ref:nemo-checkpoints].

::: project
Đã kiểm tra trong lab ngày 2026-12-09 bằng cách liệt kê nội dung archive: `parakeet-ctc-0.6b-vi.nemo` (2.436.157.440 byte) là một POSIX tar archive gồm `model_config.yaml` (17 KB), `model_weights.ckpt` (2.435.852.259 byte) và ba file tokenizer (`tokenizer.model`, `tokenizer.vocab`, `vocab.txt`). Gần như toàn bộ file là trọng số: khoảng 0,6 tỷ số × 4 byte (FP32) ≈ 2,4 GB.
:::

Bản thân file model không làm gì cả. Nó cần framework để nạp, runtime để thực thi, và thường cần một engine bao quanh để chuẩn bị đầu vào và diễn giải đầu ra.

### AI framework {#framework}

Framework là **thư viện dùng để định nghĩa, huấn luyện và nạp model**. PyTorch tự mô tả là "an optimized tensor library for deep learning using GPUs and CPUs" [ref:pytorch-docs]. NVIDIA NeMo là toolkit cấp cao hơn nằm trên PyTorch: README của NeMo ghi rằng nó "built for researchers and PyTorch developers working on Speech models" và "works with the Python, PyTorch, and CUDA versions of your choosing" [ref:nemo-github]. NeMo cung cấp sẵn các khối ASR (bộ tiền xử lý mel-spectrogram, encoder Conformer, decoder CTC, hàm `transcribe()`), và nạp checkpoint đã huấn luyện, ví dụ bằng `ASRModel.from_pretrained()` [ref:nemo-asr-docs].

Quan hệ trong lab: **NeMo (framework) dùng PyTorch (framework + thư viện tensor) để dựng model Parakeet (sản phẩm)**.

### AI runtime {#runtime}

Runtime là **phần mềm thực sự thực thi phép tính của model** trên một phần cứng cụ thể: cấp phát bộ nhớ, lập lịch các phép toán và gọi các kernel đã tối ưu. Trong lab, runtime là bộ thực thi của PyTorch với kernel CPU trên bộ xử lý Ryzen và kernel CUDA (từ bản build CUDA 12.6 của torch 2.8.0) trên RTX 3050 Ti. Một số runtime phổ biến khác, không dùng trong lab, là ONNX Runtime và NVIDIA TensorRT; muốn chạy trên đó, model phải được export hoặc chuyển đổi.

::: note Framework khác runtime thế nào
Ranh giới này mờ với PyTorch vì nó đóng cả hai vai: bạn định nghĩa model bằng PyTorch (framework) và cũng chính thư viện đó chạy model (runtime). Sự khác biệt trở nên rõ khi bạn export model sang một runtime khác: lúc đó framework chỉ cần ở giai đoạn build.
:::

### AI engine {#engine}

"AI engine" **không có định nghĩa chuẩn**; các nhà cung cấp dùng khá tùy tiện. Trong cẩm nang này, engine nghĩa là **mọi thứ cần thiết để biến một yêu cầu thành kết quả dùng được** xung quanh một hoặc nhiều model. Với nhận diện giọng nói, engine gồm giải mã và resample audio, chia chunk, lượt forward của model, thuật toán giải mã (greedy CTC, beam search), timestamp theo từ và hậu xử lý văn bản.

::: technical
Trong lab, engine của Parakeet là class `ParakeetProvider` (`backend/app/providers/stt/parakeet.py`) [ref:project-parakeet-provider]. Nó từ chối audio không phải 16 kHz, giữ nguyên đoạn ngắn, chia audio dài thành các chunk khoảng 30 giây cắt tại khoảng lặng bằng `plan_vad`, giải mã theo batch qua `model.transcribe(...)` của NeMo bên trong `torch.inference_mode()`, rồi ghép từ của các chunk thành một transcript (`merge_chunk_words`). Nó cũng quản lý vòng đời model: tải về, nạp lên CPU hoặc CUDA, chạy một lượt warm-up CUDA, giải phóng. Vì vậy hai engine dùng **cùng một file model** vẫn có thể cho kết quả khác nhau — benchmark chia chunk B5 của dự án cho WER từ 7,84% đến 12,88% chỉ do cách cắt audio [ref:project-benchmark-report].
:::

### AI service {#service}

Service là **engine được mở ra qua API** để chương trình khác dùng qua mạng: HTTP/REST, WebSocket hoặc gRPC, kèm xác thực, hạn mức và xử lý lỗi. Backend FastAPI của lab là một AI service nhỏ phục vụ frontend Vue. Gemini API, Amazon Transcribe và Amazon Bedrock là các AI service thương mại.

### Managed AI service {#managed}

Managed AI service là service mà **nhà cung cấp vận hành mọi thứ**: model, phần cứng, scale, cập nhật và tính sẵn sàng. AWS mô tả Amazon Transcribe là "fully managed, automatic speech recognition (ASR) service" [ref:aws-transcribe-product], và developer guide ghi rằng nó "uses machine learning models to convert audio to text", theo thời gian thực (streaming) hoặc cho file nằm trong Amazon S3 (batch) [ref:aws-transcribe-what-is]. Bạn không bao giờ thấy các model đó; bạn gửi audio và nhận transcript. Amazon Bedrock "gives you access to hundreds of foundation models from leading AI companies" qua một endpoint [ref:aws-bedrock-product].

::: vendor
Tính đến 2026-12-09, developer guide của Amazon Transcribe ghi dịch vụ là "pay-as-you-go", giá "is based on seconds of transcribed audio", tính theo bước 1 giây, không có thời lượng tối thiểu [ref:aws-transcribe-what-is]. Hỗ trợ theo region khác nhau giữa batch và streaming (ví dụ ap-southeast-1 Singapore có cả hai) [ref:aws-transcribe-what-is].
:::

### Self-hosted AI {#self-hosted}

Self-hosted AI nghĩa là **bạn chạy model trên hạ tầng do mình kiểm soát**: laptop, máy chủ tại chỗ hoặc VM cloud của riêng bạn. Bạn tải trọng số một lần, sau đó suy luận diễn ra mà không gửi dữ liệu cho bên thứ ba và không có phí API theo yêu cầu. Đổi lại, bạn chịu trách nhiệm chọn cấu hình phần cứng, cài đặt (Python, PyTorch, driver CUDA, NeMo), cập nhật model, giám sát, bảo mật và mở rộng.

Model card của Parakeet ghi model phát hành theo NVIDIA Open Model License và "ready for commercial/non-commercial use" [ref:hf-parakeet-vi]. Hãy luôn đọc chính văn bản license trước khi đưa vào production; "tải về được" không tự động có nghĩa là "dùng cho mọi mục đích".

## Ví dụ thực tế {#example}

Hãy theo một bản ghi tiếng Việt dài 10 giây đi qua hai hình thức cung cấp có trong lab.

```mermaid
sequenceDiagram
  participant U as Người dùng (trình duyệt)
  participant B as Backend lab (FastAPI)
  participant P as Engine Parakeet (local)
  participant G as Gemini API (managed)
  U->>B: Tải audio lên, chọn công nghệ
  alt Self-hosted: Parakeet
    B->>B: Giải mã + resample 16 kHz mono
    B->>P: transcribe(audio) trên CPU hoặc GPU
    P-->>B: Văn bản + timestamp theo từ
  else Managed: Gemini
    B->>G: Audio + chỉ dẫn chép lời (API key, qua mạng)
    G-->>B: Văn bản được sinh ra
  end
  B-->>U: Transcript, thời gian, chi phí, chi tiết kỹ thuật
```

| Câu hỏi | Parakeet (self-hosted) | Gemini (managed) | Amazon Transcribe (managed) |
|---|---|---|---|
| Loại model | Model ASR chuyên dụng | Foundation model đa phương thức | Không công bố (service ẩn model) |
| Suy luận chạy ở đâu? | Ngay trên laptop (CPU hoặc GPU) | Hạ tầng Google | Hạ tầng AWS |
| Cấu hình được gì? | Thiết bị, precision, chunking, batch size | Tên model, prompt, timeout, số lần thử lại | Ngôn ngữ, region, tính năng (ví dụ nhãn người nói) |
| Phí theo yêu cầu | Không | Có (theo token) | Có (theo giây audio) |
| Chi phí cố định | Phần cứng, điện, vận hành | Không tốn khi không dùng | Không tốn khi không dùng |
| Dữ liệu rời khỏi máy? | Không | Có | Có (qua S3 với batch) |
| Đã kiểm thử trong lab? | Có (B1–B8) | Chưa — không có API key | Chưa — không có credentials |

::: project
Theo `docs/BENCHMARK_REPORT.md`, run `984090bf` (VIVOS-50, 3 lần lặp + 1 lần warm-up): Parakeet fp32 đạt WER 5,76% trên cả CPU và GPU, RTF 0,151 trên CPU và 0,034 trên GPU [ref:project-benchmark-report]. VIVOS là giọng đọc sạch, nên audio lớp học thật sẽ khó hơn. Gemini và Amazon Transcribe **chưa** được đo vì không có credentials.
:::

## Phân tích chuyên sâu {#deep-dive}

::: technical
**1. Mỗi sản phẩm nằm ở đâu trong ngăn xếp.** Bảng dưới tách rõ model, framework, runtime, engine và service cho từng công nghệ mà lab nhắc tới.

| Sản phẩm | Model | Framework | Runtime | Engine | Service | Hình thức |
|---|---|---|---|---|---|---|
| Parakeet CTC 0.6B vi | FastConformer-CTC, ~600 triệu tham số, `.nemo` | NeMo + PyTorch | PyTorch CPU / CUDA | `ParakeetProvider` (mã của lab) | Backend FastAPI của lab | Self-hosted |
| PhoWhisper-small | Encoder-decoder kiểu Whisper | Hugging Face Transformers + PyTorch | PyTorch | Provider của lab | Backend của lab | Self-hosted |
| Gemini | Foundation model đa phương thức (không công bố kích thước) | Không công bố | Không công bố | Google | Gemini API | Managed |
| Amazon Transcribe | Không công bố | Không công bố | Không công bố | AWS | API Transcribe batch / streaming | Managed |
| Amazon Bedrock | Nhiều foundation model (ví dụ mặc định của lab `apac.amazon.nova-lite-v1:0`) | Không công bố | Không công bố | AWS | Bedrock API | Managed |
| NeMo | — (nó nạp model) | Toolkit trên PyTorch | Dùng PyTorch | Cung cấp các mảnh của pipeline `transcribe()` | — | Thư viện |
| PyTorch | — | Thư viện tensor + autograd | Thực thi eager, kernel CPU/CUDA | — | — | Thư viện |

"Không công bố" là sự thật về tài liệu của nhà cung cấp, không phải phỏng đoán về bên trong.

**2. Trách nhiệm dịch chuyển theo hình thức triển khai.** Self-host chuyển trách nhiệm từ nhà cung cấp sang bạn; đó mới là đánh đổi thật đằng sau "miễn phí hay trả phí".

| Trách nhiệm | Self-hosted | Managed |
|---|---|---|
| Chọn model và cố định phiên bản | Bạn (đúng checkpoint, tái lập được) | Nhà cung cấp (model có thể đổi sau cùng một tên) |
| Precision, batch size, chunking | Bạn | Nhà cung cấp (phần lớn bị ẩn) |
| Cấu hình phần cứng, bộ nhớ GPU, cold start | Bạn | Nhà cung cấp |
| Mở rộng cho nhiều người dùng | Bạn (thêm instance, batching, hàng đợi) | Nhà cung cấp (trong giới hạn quota) |
| Quyền riêng tư dữ liệu | Dữ liệu nằm tại chỗ | Dữ liệu gửi cho nhà cung cấp theo điều khoản của họ |
| Mô hình chi phí | Cố định (máy chủ, điện, nhân sự) | Biến đổi (theo giây / theo token) |
| Kiểu lỗi | Hết bộ nhớ (OOM), lỗi driver, CPU chậm | Lỗi mạng, giới hạn tốc độ, quota, sự cố dịch vụ |

**3. Model ≠ engine ≠ service — có số đo.** Các benchmark của dự án cho thấy vì sao phải tách các tầng:

- Cùng model, cùng phần cứng, khác **thiết lập engine**: chunk cứng 10 s cho WER 11,58%, chunk 10 s cắt tại khoảng lặng cho 7,84% (B5, run `833a2770`).
- Cùng model, cùng engine, khác **precision của runtime**: fp16 autocast làm WER tăng từ 5,76% lên 8,80% và không nhanh hơn (B1, run `984090bf`).
- Cùng model, cùng engine, khác **tải của service**: bốn request đồng thời trên một instance CPU cho transcript giống hệt nhưng độ trễ cao hơn, vì một instance model xử lý tuần tự (B8).

Vì vậy kết quả benchmark là thuộc tính của **cả ngăn xếp** (model + engine + runtime + phần cứng + dữ liệu), không bao giờ chỉ của tên model.

**4. Trôi phiên bản.** Checkpoint self-host là bất biến: cùng file cho cùng đầu ra trên cùng ngăn xếp. Managed service có thể cập nhật model; vì thế benchmark một managed service chỉ là ảnh chụp tại một thời điểm và phải ghi kèm ngày đo và định danh model.
:::

## Ưu điểm {#advantages}

Có từ vựng chính xác mang lại lợi ích cụ thể:

- **So sánh đúng**: so sánh cùng loại (model chuyên dụng trên phần cứng của bạn với managed service có bảng giá), và báo cáo rõ đã thay đổi tầng nào.
- **Debug nhanh hơn**: chép lời chậm có thể do model (kích thước), runtime (chạy CPU thay vì GPU, sai precision), engine (chia chunk kém) hay service (xếp hàng). Gọi đúng tên tầng giúp thu hẹp phạm vi tìm lỗi.
- **Bàn về chi phí trung thực**: cả "không phí API" lẫn "trả theo giây" đều hiện rõ, nên chi phí vận hành của self-host không bị bỏ quên.
- **Phân định trách nhiệm**: managed service chuyển phần vận hành sang nhà cung cấp; self-host cho quyền kiểm soát và riêng tư. Lựa chọn trở nên minh bạch.

## Hạn chế {#limitations}

- **Thuật ngữ chồng lấn.** "Engine", "platform" và "service" được các hãng dùng không thống nhất. Cẩm nang này cố định một nghĩa cho mỗi từ, nhưng tài liệu khác có thể dùng khác.
- **Các nhóm không loại trừ nhau.** Foundation model có thể được fine-tune thành model chuyên dụng; model đa phương thức cũng có thể được gọi là LLM; PyTorch vừa là framework vừa là runtime.
- **Managed service là hộp đen.** Kiến trúc, kích thước và precision không được công bố, nên chỉ đo được hành vi đầu-cuối — và trong lab, Gemini và AWS chưa được đo.
- **Định nghĩa không dự đoán được chất lượng.** Biết Gemini là foundation model không cho bạn biết WER của nó trên audio lớp học tiếng Việt. Chỉ benchmark trên dữ liệu đại diện mới trả lời được.

## Hiểu nhầm phổ biến {#misconceptions}

| Hiểu nhầm | Thực tế |
|---|---|
| "AI, ML và deep learning là một." | Chúng lồng nhau: deep learning ⊂ machine learning ⊂ AI. |
| "NeMo là một model." | NeMo là framework/toolkit. Parakeet là model; file `.nemo` là checkpoint của nó. |
| "Self-host là miễn phí." | Không phí API ≠ không chi phí. Máy chủ, điện, lưu trữ và người vận hành đều tốn tiền. |
| "Model lớn, tổng quát luôn chính xác hơn." | Với tác vụ hẹp, model chuyên dụng có thể chính xác hơn, nhanh hơn và rẻ hơn. Phải đo mới biết. |
| "Managed service cho tôi chọn precision hoặc GPU." | Bạn chỉ chọn các tùy chọn API mà nhà cung cấp mở ra; phần cứng và precision bị ẩn. |
| "Đầu ra của LLM chính là chép lời." | LLM sinh văn bản; nó có thể diễn đạt lại, thêm dấu câu hoặc bịa từ. Model CTC căn âm thanh với token. |
| "Cùng model thì cùng kết quả." | Thiết lập engine (chunking, giải mã), precision của runtime và dữ liệu đều làm thay đổi kết quả. |
| "Tải được model = mã nguồn mở = dùng thế nào cũng được." | Phải kiểm tra license. Parakeet dùng NVIDIA Open Model License, không phải license mã nguồn mở thông thường. |

## Ứng dụng trong Speech AI Benchmark Lab {#in-this-lab}

Bạn gặp các khái niệm này ở đâu trong ứng dụng:

- **[Quản lý mô hình AI](/models)** hiển thị từng công nghệ với loại (local hay cloud) và vòng đời: *Tải mô hình* tải sản phẩm model về; *Nạp* để framework và runtime đưa model vào RAM hoặc VRAM; *Giải phóng* trả lại bộ nhớ. Dịch vụ cloud hiển thị *Chưa cấu hình dịch vụ* cho tới khi có credentials; *Kiểm tra* không bao giờ chạy suy luận tính phí.
- **[Nhận diện file ghi âm](/file)** và **[Nhận diện trực tiếp](/live)**: ô *Công nghệ nhận diện* chọn giữa model self-host (Parakeet, PhoWhisper) và managed service (Gemini, Amazon Transcribe). *Cài đặt nâng cao* (thiết bị, precision, chunking, batch size) chỉ có ý nghĩa với model self-host — đó là thiết lập của engine và runtime.
- **[So sánh hiệu năng](/benchmark)** so sánh cả ngăn xếp. Phần tóm tắt kết quả ghi rõ local hay cloud và chi phí API; tab *Ước tính chi phí* tách phí API khỏi chi phí hạ tầng.
- **[Tóm tắt nội dung](/summary)** dùng managed service dựa trên LLM (Gemini, Amazon Bedrock) — generative AI áp dụng lên transcript.
- **[Chuyển văn bản thành giọng nói](/tts)** dùng Amazon Polly, một managed service TTS. Đây là đầu ra giọng nói tạo sinh và không bao giờ thuộc benchmark ASR.

::: project
Các khóa cấu hình của lab phản ánh những lựa chọn này (từ `backend/.env.example`): `MODELS_DIR` (nơi lưu model self-host), `LOCAL_GPU_EXCLUSIVE` (mỗi lúc chỉ một model local trên GPU), `ALLOW_CLOUD` (có cho gọi managed service hay không), `GEMINI_STT_MODEL` (mặc định `gemini-3.5-flash-lite`), `BEDROCK_MODEL_ID` (mặc định `apac.amazon.nova-lite-v1:0`), `AWS_REGION` (mặc định `ap-southeast-1`). Xem [Quản lý mô hình và cài đặt](/guide/models-settings).
:::

Đọc tiếp [Bản chất và cơ chế hoạt động của AI Model](/knowledge/model-internals) để xem bên trong file model 2,4 GB có gì và điều gì xảy ra khi model được nạp và chạy, và [Phần cứng và hạ tầng AI](/knowledge/hardware-infrastructure) cho phía CPU/GPU của runtime.
