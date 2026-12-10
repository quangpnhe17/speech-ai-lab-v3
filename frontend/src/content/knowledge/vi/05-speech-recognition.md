---
title: Cơ chế nhận diện giọng nói
description: Từ sóng âm đến văn bản: pipeline ASR, CTC, RNN-T, TDT, attention, beam search, chuẩn hoá văn bản và những thách thức riêng của tiếng Việt.
---

## Tổng quan {#overview}

Nhận diện giọng nói tự động (Automatic Speech Recognition — ASR), còn gọi là Speech-to-Text (STT), là bài toán chuyển tín hiệu âm thanh thành văn bản. Mọi màn hình tạo ra transcript trong lab — Nhận diện trực tiếp, Nhận diện file ghi âm, So sánh hiệu năng — đều có một hệ thống ASR chạy bên dưới.

Chương này giải thích hệ thống đó hoạt động *như thế nào*: điều gì xảy ra giữa micro và câu chữ hiện trên màn hình, có những họ kiến trúc nào (CTC, RNN-T, TDT, encoder–decoder dùng attention, LLM đa phương thức), văn bản cuối cùng được chọn ra sao (greedy decoding, beam search, kết hợp mô hình ngôn ngữ), và vì sao máy vẫn nhận diện sai theo những kiểu có thể đoán trước — đặc biệt với tiếng Việt.

Chương nằm giữa [Âm thanh số](/knowledge/digital-audio) (âm thanh trở thành con số như thế nào) và các chương về mô hình ([NVIDIA Parakeet](/knowledge/nvidia-parakeet), [Whisper](/knowledge/whisper-ecosystem), [Gemini](/knowledge/gemini-multimodal)). Nội dung là kiến thức kỹ thuật chung, trừ khi được đánh dấu là thông tin nhà cung cấp hoặc số liệu đo trong project.

## Công nghệ giải quyết vấn đề gì? {#problem}

Nói là cách con người tạo ra ngôn ngữ nhanh nhất, nhưng phần mềm chỉ tìm kiếm, tóm tắt, dịch, làm phụ đề và lưu trữ tốt trên văn bản. ASR là cầu nối giữa hai thế giới đó.

Cái khó là lời nói **liên tục và không được phân đoạn**. Không ai ngừng giữa các từ; âm tiết này nối liền âm tiết kia; cùng một từ nghe khác nhau tuỳ người nói, micro, phòng và cảm xúc. Một câu dài 10 giây ở 16 kHz là 160.000 con số, trong khi kết quả cần ra có thể chỉ khoảng 25 âm tiết. Hệ thống ASR phải quyết định *nói cái gì* và ngầm định *ở đâu*, mà không ai đánh dấu ranh giới cho nó.

| Đầu vào | Đầu ra |
|---|---|
| Chuỗi mẫu rất dài (16.000 mẫu mỗi giây) | Chuỗi token ngắn (vài token mỗi giây) |
| Không có ranh giới từ | Các từ cách nhau bằng dấu cách, tốt nhất có dấu câu và chữ hoa |
| Tiếng ồn, giọng vùng miền, nói chồng, ảnh hưởng của kênh truyền | Một câu sạch, dễ đọc |

::: basic
Hãy hình dung một thư ký toà án nghe cuộc trao đổi và ghi lại. Họ không nghe thấy "từng chữ cái"; họ nghe một dòng âm liên tục và dùng hiểu biết về ngôn ngữ để đoán người ta đã nói những từ nào. Mô hình ASR được huấn luyện để làm đúng việc đó, từ hàng nghìn giờ ghi âm đi kèm bản ghi chép chuẩn.
:::

## Giải thích đơn giản {#simple}

::: basic
Một hệ thống ASR làm việc qua vài bước:

1. **Nghe từng lát nhỏ.** Âm thanh được cắt thành những cửa sổ rất ngắn chồng lên nhau (mỗi cửa sổ khoảng 25 mili giây, cứ 10 ms lại có một cửa sổ mới). Với mỗi lát, hệ thống đo năng lượng ở từng vùng cao độ. Kết quả trông như một bức ảnh của âm thanh, gọi là *spectrogram* (xem [Âm thanh số](/knowledge/digital-audio)).
2. **Nhận ra mẫu âm thanh.** Một mạng nơ-ron (gọi là *mô hình âm học* hay *encoder*) đọc bức ảnh này và, với từng khoảnh khắc ngắn, ước lượng mẩu chữ nào có khả năng đang được nói.
3. **Chọn ra câu hợp lý nhất.** Một *bộ giải mã* (decoder) biến các phỏng đoán theo từng khoảnh khắc thành một câu hoàn chỉnh. Cách làm có thể đơn giản (luôn chọn phỏng đoán tốt nhất) hoặc thông minh hơn (giữ nhiều câu ứng viên và đối chiếu với hiểu biết về ngôn ngữ).
4. **Làm sạch cho người đọc.** Thêm dấu câu, chữ hoa, và nếu cần thì đổi "hai mươi lăm phần trăm" thành "25%".

**Vì sao đôi khi sai.** Mô hình chỉ biết những gì nó đã nghe trong quá trình huấn luyện. Giọng địa phương đậm, lớp học ồn, một họ tên hiếm, thuật ngữ tiếng Anh chen giữa câu tiếng Việt, hai người nói cùng lúc, hay đoạn âm thanh bị cắt ngang giữa từ — tất cả đều đẩy đầu vào xa khỏi những gì mô hình từng gặp.

**WER** (Word Error Rate — tỉ lệ lỗi từ) là thước đo phổ biến: số từ sai, thiếu và thừa chia cho số từ trong bản chuẩn. Càng thấp càng tốt; 5% nghĩa là khoảng 20 từ sai một từ. WER không phải "100% trừ độ chính xác" và có thể vượt 100%. Chi tiết ở [Benchmark và đánh giá](/knowledge/benchmark-evaluation).
:::

::: technical
Về hình thức, ASR tìm chuỗi token $Y = (y_1,\dots,y_U)$ giải thích tốt nhất quan sát âm học $X = (x_1,\dots,x_T)$, với $T \gg U$:

$$
\hat{Y} = \arg\max_{Y} \; P(Y \mid X)
$$

Hệ thống cổ điển dùng định lý Bayes để tách thành mô hình âm học $P(X \mid Y)$, từ điển phát âm và mô hình ngôn ngữ $P(Y)$, ghép lại bằng HMM và weighted finite-state transducer. Hệ thống **end-to-end** hiện đại mô hình hoá trực tiếp $P(Y \mid X)$ (hoặc dạng đã lấy tổng qua mọi cách căn chỉnh) bằng một mạng nơ-ron duy nhất, và tuỳ chọn đưa mô hình ngôn ngữ trở lại lúc giải mã (*LM fusion*). Phần còn lại của chương xoay quanh ba câu hỏi mà mọi thiết kế end-to-end phải trả lời:

1. **Biểu diễn** — mạng đọc đặc trưng gì, và rút ngắn trục thời gian bao nhiêu lần?
2. **Căn chỉnh (alignment)** — mô hình xử lý ánh xạ chưa biết giữa $T$ khung và $U$ token như thế nào (CTC, transducer, attention)?
3. **Tìm kiếm** — trên thực tế $\hat{Y}$ được tìm ra sao (greedy, beam, LM fusion)?
:::

## Kiến trúc {#architecture}

### Pipeline ASR {#asr-pipeline}

```mermaid
flowchart LR
  A["File audio hoặc micro"] --> B["Giải mã và resample: mono 16 kHz float32"]
  B --> C["Trích xuất đặc trưng: log-mel spectrogram, bước 10 ms"]
  C --> D["Encoder: mô hình âm học, subsampling"]
  D --> E["Decoder: CTC / RNN-T / TDT / attention"]
  E --> F["Tìm kiếm: greedy hoặc beam, LM tuỳ chọn"]
  F --> G["Hậu xử lý: dấu câu, chữ hoa, ITN"]
  G --> H["Transcript + timestamp"]
```

| Bước | Làm gì | Lỗi điển hình nếu làm sai |
|---|---|---|
| Giải mã / resample | Chuyển MP3, M4A, WEBM… thành PCM mono đúng sample rate của mô hình | Sai sample rate → với mô hình, giọng nói như bị tua nhanh hoặc chậm → kết quả vô nghĩa |
| Trích xuất đặc trưng | Biến đổi Fourier thời gian ngắn → bộ lọc mel → log | Âm bị clipping hoặc quá nhỏ làm đặc trưng "phẳng" |
| Encoder | Mạng sâu biến đặc trưng thành vector khung mức cao | Audio khác miền (điện thoại băng hẹp, micro xa) làm hỏng mọi bước sau |
| Decoder | Ánh xạ khung encoder thành xác suất token, xử lý căn chỉnh | Chọn sai thiết kế so với mục tiêu độ trễ (ví dụ decoder tự hồi quy cho live độ trễ thấp) |
| Tìm kiếm | Chọn chuỗi token cuối cùng | Greedy không sửa được lỗi cục bộ; beam với trọng số LM tồi sẽ chèn hoặc xoá từ |
| Hậu xử lý | Dấu câu và chữ hoa (PnC), chuẩn hoá ngược (ITN) | Bản chuẩn và kết quả viết theo quy ước khác nhau làm WER phình to |

### Đặc trưng âm học {#acoustic-features}

Hầu hết encoder ASR hiện nay đọc **đặc trưng log-mel filterbank**: sóng âm được cắt thành các cửa sổ ~25 ms, cách nhau 10 ms; mỗi cửa sổ qua biến đổi Fourier; phổ năng lượng được gộp vào một số dải tần theo thang mel (thang mel chia dải giống tai người: dày ở tần số thấp, thưa ở tần số cao); cuối cùng lấy logarit để nén dải động. Vì vậy một giây âm thanh thành khoảng 100 vector đặc trưng. Độ dài cửa sổ, bước nhảy và số dải mel là một phần cấu hình preprocessor của từng mô hình và phải được tái tạo chính xác khi suy luận. Chương [Âm thanh số](/knowledge/digital-audio) trình bày kỹ sample rate, spectrogram và thang mel.

::: technical
Bước nhảy 10 ms ảnh hưởng mọi thứ phía sau. Chi phí self-attention tăng theo bình phương độ dài chuỗi, nên encoder **subsample** (giảm mẫu) trục thời gian. Encoder kiểu Conformer thường giảm 4× (40 ms mỗi khung encoder); FastConformer của NVIDIA giảm 8× — từ 10 ms lên 80 ms — bằng các lớp tích chập depthwise-separable [ref:fastconformer-2023]. Với 80 ms mỗi khung, 30 giây audio chỉ còn 375 khung encoder. Subsampling cũng giới hạn tốc độ đầu ra: mô hình CTC không thể phát nhiều token hơn số khung (chính xác hơn: hai token giống nhau liền nhau cần một blank ở giữa), đây là một lý do dùng token subword thay vì từng ký tự khi subsampling mạnh.
:::

### Mô hình âm học và mô hình ngôn ngữ {#acoustic-model-language-model}

- **Mô hình âm học** trả lời câu hỏi "lúc này đang có âm gì?". Trong hệ thống end-to-end, đó là encoder (cùng phần đầu decoder) và đầu ra là xác suất trên các token văn bản, không phải âm vị.
- **Mô hình ngôn ngữ (Language Model — LM)** trả lời câu hỏi "đây có phải một câu hợp lý trong ngôn ngữ này không?". Nó biết "học sinh" phổ biến hơn "hộc sinh" rất nhiều, kể cả khi âm thanh mơ hồ.

Mô hình end-to-end tự học được một phần kiến thức ngôn ngữ từ transcript huấn luyện, nhưng một LM huấn luyện riêng — trên lượng văn bản lớn hơn rất nhiều so với lượng audio có transcript — vẫn có thể giúp với từ hiếm, tên riêng và thuật ngữ chuyên ngành. Ví dụ, model card Parakeet tiếng Việt công bố một KenLM 4-gram tuỳ chọn, huấn luyện trên Wikipedia tiếng Việt cùng một từ điển và danh sách tên riêng, địa danh [ref:hf-parakeet-vi].

### Encoder và decoder {#encoder-decoder}

**Encoder** là phần lớn nhất của mạng (các khối tích chập và self-attention xếp chồng, ví dụ Conformer/FastConformer, hoặc Transformer trong Whisper). Nó biến chuỗi đặc trưng thành chuỗi vector ngắn hơn, giàu ngữ cảnh $h_1,\dots,h_{T'}$.

**Decoder** biến các vector đó thành token. Bốn họ decoder liên quan đến lab:

```mermaid
flowchart TD
  ENC["Khung encoder h1 ... hT"] --> CTC["Đầu CTC: một softmax mỗi khung, có blank"]
  ENC --> RNNT["Joint transducer: khung x token trước đó, có blank"]
  ENC --> TDT["Joint TDT: token + thời lượng, nhảy được khung"]
  ENC --> AED["Decoder attention: tự hồi quy, cross-attention trên mọi khung"]
  CTC --> OUT1["Song song, nhanh nhất, không phụ thuộc đầu ra"]
  RNNT --> OUT2["Hợp streaming, mô hình hoá phụ thuộc đầu ra"]
  TDT --> OUT3["Độ chính xác transducer, ít bước giải mã hơn"]
  AED --> OUT4["Giải mã mạnh như LM, chậm hơn, có thể bịa"]
```

| Họ | Phụ thuộc giữa các token đầu ra | Căn chỉnh đơn điệu sẵn có | Chi phí giải mã | Ví dụ |
|---|---|---|---|---|
| CTC | Không (các khung độc lập khi biết audio) | Có | Một lượt, song song theo khung | Parakeet-CTC (mô hình chính của lab) |
| RNN-T | Có (prediction network) | Có | Tuần tự theo khung và token | Parakeet-RNNT |
| TDT | Có | Có, kèm nhảy khung | Ít bước hơn RNN-T | Parakeet-TDT |
| Encoder–decoder attention (AED) | Có (decoder tự hồi quy đầy đủ) | Không (học qua attention) | Tuần tự, từng token một | Whisper, PhoWhisper, Canary |

Tên họ Parakeet bao gồm các encoder FastConformer đi với decoder CTC, RNN-T hoặc TDT [ref:nemo-asr-models]; xem [NVIDIA Parakeet](/knowledge/nvidia-parakeet#parakeet-family).

## Cơ chế hoạt động {#how-it-works}

### CTC — Connectionist Temporal Classification {#ctc}

::: basic
CTC giải một vấn đề nghe có vẻ đơn giản: mô hình đưa ra một phỏng đoán mỗi vài chục mili giây, nhưng một âm tiết kéo dài lâu hơn thế nhiều. Vì vậy cùng một token bị đoán lặp lại nhiều lần liên tiếp, và giữa các từ có những khoảnh khắc không có gì để viết.

CTC thêm một ký hiệu đặc biệt nghĩa là "không có gì", gọi là **blank** (bên dưới viết là `_`). Mô hình viết một ký hiệu cho mỗi khoảnh khắc, rồi hai quy tắc tạo ra văn bản:

1. **Gộp** các ký hiệu giống nhau đứng liền nhau.
2. **Xoá** mọi blank.

`x x _ i n n _ _ ch ào ào` → gộp → `x _ i n _ ch ào` → xoá blank → `xin chào`.

Blank cũng cho phép mô hình cố ý viết *cùng một* token hai lần: để ra "ba ba" (con ba ba), nó viết `ba _ ba`. Nếu không có blank, `ba ba` sẽ bị gộp thành một chữ "ba".
:::

::: technical
CTC được Graves và cộng sự giới thiệu năm 2006 để huấn luyện mạng hồi quy trên chuỗi không phân đoạn [ref:graves-ctc-2006]. Tại mỗi khung $t$, mạng xuất một softmax $y^t$ trên bộ từ vựng token mở rộng thêm blank $\varnothing$. Một *đường đi* $\pi \in L'^{T}$ là một ký hiệu cho mỗi khung; xác suất của nó giả định các khung độc lập có điều kiện:

$$
p(\pi \mid X) = \prod_{t=1}^{T} y^{t}_{\pi_t}
$$

Ánh xạ nhiều-về-một $\mathcal{B}$ xoá nhãn lặp trước, rồi xoá blank. Ví dụ trong chính bài báo: $\mathcal{B}(a\varnothing ab\varnothing) = \mathcal{B}(\varnothing aa\varnothing\varnothing abb) = aab$ [ref:graves-ctc-2006]. Xác suất của một chuỗi nhãn là tổng trên mọi đường đi thu gọn về nó:

$$
P(Y \mid X) = \sum_{\pi \in \mathcal{B}^{-1}(Y)} \prod_{t=1}^{T} y^{t}_{\pi_t}
$$

Tổng này được tính hiệu quả bằng quy hoạch động forward–backward trên chuỗi nhãn mở rộng (chèn blank giữa các nhãn và ở hai đầu, độ dài $2U+1$); hàm mất mát huấn luyện là $-\log P(Y \mid X)$. Không bao giờ cần căn chỉnh mức khung.

Hai hệ quả quan trọng trong thực tế:

- **Độc lập có điều kiện.** Đầu ra mỗi khung độc lập với khung khác khi đã biết audio, nên CTC không có sẵn mô hình về ngôn ngữ đầu ra; nó nhanh và song song nhưng hưởng lợi từ LM bên ngoài [ref:distill-ctc].
- **Đầu ra dạng "gai nhọn" (peaky).** Mô hình CTC đã huấn luyện phát blank ở phần lớn khung và "bắn" token trong một hai khung. Vì vậy timestamp từ CTC chỉ gần đúng — nó đánh dấu chỗ token được bắn ra, không phải chỗ âm bắt đầu và kết thúc. Lab đo được ranh giới CTC lệch khoảng 0,1–0,3 s ở biên chunk [ref:project-benchmark-report].
:::

### Ví dụ minh hoạ quy tắc thu gọn {#ctc-worked-example}

Giả sử encoder tạo 12 khung cho cụm "xin chào ba ba" và bộ từ vựng dùng token subword, trong đó `▁` đánh dấu đầu từ (giống các tokenizer BPE kiểu SentencePiece).

| Khung | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Argmax | ▁xin | ▁xin | _ | ▁ch | ào | ào | _ | ▁ba | ▁ba | _ | ▁ba | _ |
| Sau khi gộp lặp | ▁xin | | _ | ▁ch | ào | | _ | ▁ba | | _ | ▁ba | _ |
| Sau khi xoá blank | ▁xin | | | ▁ch | ào | | | ▁ba | | | ▁ba | |

Kết quả: `▁xin ▁ch ào ▁ba ▁ba` → "xin chào ba ba". Nếu khung 10 là `▁ba` thay vì blank, các khung 8–11 sẽ gộp thành một `▁ba` và đầu ra mất một từ — tức một lỗi **xoá (deletion)** theo cách tính WER. Đây chính là loại lỗi mà chỉ một khung nhầm lẫn cũng có thể gây ra.

### RNN-T — transducer {#rnnt}

::: basic
CTC đoán từng khoảnh khắc độc lập, như thể quên mất những gì đã viết. **Transducer** (RNN-T) bổ sung một "trí nhớ" nhỏ về phần văn bản đã viết. Trước khi viết mẩu tiếp theo, nó nhìn cả âm thanh lẫn các từ trước đó. Nhờ vậy câu đầu ra mạch lạc hơn, trong khi vẫn đọc âm thanh đúng thứ tự từ trái sang phải — rất hợp cho streaming.
:::

::: technical
Graves (2012) định nghĩa RNN transducer gồm hai mạng: **transcription network** $F$ quét đầu vào và sinh vector $f_1..f_T$, và **prediction network** $G$ quét chuỗi đầu ra và sinh $g_0..g_U$ [ref:graves-rnnt-2012]. Một joint network kết hợp chúng tại mỗi điểm lưới $(t,u)$:

$$
P(k \mid t,u) = \operatorname{softmax}\big(J(f_t, g_u)\big)_k, \quad k \in V \cup \{\varnothing\}
$$

Phát $\varnothing$ ("không xuất gì") thì chuyển sang khung $t+1$; phát một token thì tăng $u$ lên $u+1$ trên cùng khung. Hàm mất mát lấy tổng trên mọi đường đi đơn điệu qua lưới $T \times U$ bằng thuật toán forward–backward. Trong hệ thống hiện đại, $F$ là encoder Conformer/FastConformer, còn $G$ là một LSTM nhỏ hoặc mạng embedding không trạng thái.

So với CTC: transducer mô hình hoá phụ thuộc giữa các token đầu ra (thường chính xác hơn khi không có LM, nhất là với tên riêng và ngữ pháp) và tự nhiên hợp streaming; đổi lại, bộ nhớ huấn luyện của joint là $O(T \cdot U \cdot |V|)$ và greedy decoding là một vòng lặp tuần tự, khó song song hoá hơn argmax từng khung của CTC.
:::

### TDT — Token-and-Duration Transducer {#tdt}

::: technical
TDT (Xu và cộng sự, 2023) mở rộng transducer để mỗi lần dự đoán gồm **một token và một thời lượng** — token đó phủ bao nhiêu khung encoder. Joint network có hai đầu ra chuẩn hoá độc lập, một trên token và một trên thời lượng. Khi suy luận, decoder có thể **nhảy qua các khung** theo thời lượng dự đoán thay vì duyệt từng khung; nhóm tác giả báo cáo tốc độ suy luận nhanh hơn tới 2,82 lần so với transducer thông thường, đồng thời chính xác hơn trên các benchmark ASR của họ [ref:tdt-2023]. Các checkpoint Parakeet-TDT dùng decoder này [ref:nemo-asr-models]. Checkpoint tiếng Việt dùng trong lab là **CTC**, không phải TDT.
:::

::: basic
TDT là một transducer nhanh hơn: ngoài "viết gì", nó còn dự đoán "kéo dài bao lâu", nên có thể nhảy qua những khoảnh khắc không có gì mới thay vì kiểm tra từng cái.
:::

### Attention {#attention}

Attention cho phép mỗi vị trí trong chuỗi nhìn vào mọi vị trí khác và quyết định đâu là thông tin liên quan. Trong ASR nó xuất hiện ở hai chỗ:

- **Self-attention bên trong encoder** (Transformer, Conformer, FastConformer): mỗi khung âm thanh lấy ngữ cảnh từ cả câu — hữu ích để phân biệt một âm tiết nhờ các âm tiết lân cận.
- **Cross-attention trong encoder–decoder** (Whisper, PhoWhisper, Canary): khi sinh token thứ $u$, decoder văn bản "chú ý" trên mọi khung encoder để tìm chỗ cần "nghe". Không có quy tắc căn chỉnh tường minh; căn chỉnh được học.

::: technical
Scaled dot-product attention:

$$
\operatorname{Attention}(Q,K,V) = \operatorname{softmax}\!\left(\frac{QK^{\top}}{\sqrt{d_k}}\right)V
$$

Ma trận $QK^{\top}$ có $T'^2$ phần tử cho mỗi head ở mỗi lớp, nên bộ nhớ và tính toán tăng theo bình phương số khung encoder. Minh hoạ thô (không phải số đo): 30 phút audio ở 80 ms/khung là 22.500 khung; một ma trận attention đầy đủ chứa khoảng $5 \times 10^8$ điểm số — cỡ 2 GB ở fp32 cho chỉ một head của một lớp nếu tạo ra trọn vẹn. Đó là lý do audio dài hoặc phải chia chunk, hoặc xử lý bằng **attention ngữ cảnh giới hạn (local attention)** — bài báo FastConformer dùng cách này để phiên âm tới 11 giờ trong một lượt sau khi fine-tune thêm một global token [ref:fastconformer-2023]. Tài liệu NeMo mô tả việc chuyển mô hình tương thích sang local attention bằng `change_attention_model("rel_pos_local_attn", ...)` [ref:nemo-asr-inference]; lab thì chọn cách chia audio dài thành chunk ~30 s cắt tại khoảng lặng.

Decoder dựa trên attention là tự hồi quy: sinh 25 token cần 25 bước decoder tuần tự, mỗi bước attention trên toàn bộ đầu ra encoder. Điều này giải thích vì sao lab đo được PhoWhisper-small chậm hơn Parakeet-CTC khoảng 5 lần trên cùng GPU (run `fd902f58`) [ref:project-benchmark-report]. Decoder tự hồi quy cũng có thể **bịa (hallucinate)** — tiếp tục sinh văn bản trôi chảy nhưng không có trong audio, hoặc lặp vòng — vì không có gì buộc nó tiến đơn điệu qua các khung.
:::

### Greedy decoding và beam search {#greedy-vs-beam}

::: basic
- **Greedy decoding** chọn phỏng đoán tốt nhất ở mỗi khoảnh khắc. Nhanh và đơn giản, nhưng nếu chọn sai sớm thì không quay lại được.
- **Beam search** giữ *N* câu dở dang triển vọng nhất (gọi là "beam") và mở rộng tất cả, loại bỏ câu yếu ở mỗi bước. Chậm hơn, nhưng có thể sửa được một lỗi "hấp dẫn" cục bộ — và đây là nơi mô hình ngôn ngữ có thể tham gia bỏ phiếu.
:::

::: technical
Với CTC, greedy (best-path) decoding lấy $\arg\max$ mỗi khung rồi thu gọn. Nó trả về *đường đi* có xác suất cao nhất, không phải *chuỗi nhãn* có xác suất cao nhất: nhiều đường đi xác suất vừa phải cùng thu gọn về một $Y$ có thể cộng lại vượt một đường đi mạnh [ref:distill-ctc]. **CTC prefix beam search** theo dõi các tiền tố nhãn và giữ hai điểm số cho mỗi tiền tố (kết thúc bằng blank / không blank) để cộng dồn xác suất mọi đường đi ánh xạ về tiền tố đó.

| | Greedy | Beam search |
|---|---|---|
| Độ phức tạp mỗi khung | $O(\lvert V \rvert)$ | $O(B \cdot \lvert V \rvert)$, có cắt tỉa |
| Dùng LM bên ngoài | Không | Có (shallow fusion) |
| Song song theo batch trên GPU | Rất dễ | Khó hơn; thường bị giới hạn bởi CPU |
| Dùng điển hình | Mặc định cho CTC/transducer | Khi có LM chuyên ngành hoặc hotword |

Với Parakeet-CTC, cách giải mã mặc định của NeMo là greedy; model card mô tả tuỳ chọn beam search với KenLM và decoder Flashlight [ref:hf-parakeet-vi]. Lab chỉ dùng greedy; KenLM beam search được ghi là **chưa xác minh** trong báo cáo benchmark.
:::

### Kết hợp mô hình ngôn ngữ (LM fusion) {#lm-fusion}

::: technical
**Shallow fusion** cộng tuyến tính (theo log) điểm của ASR và điểm của LM bên ngoài ngay trong beam search:

$$
\hat{Y} = \arg\max_{Y} \; \log P_{\text{ASR}}(Y \mid X) + \alpha \log P_{\text{LM}}(Y) + \beta \, |Y|
$$

$\alpha$ quyết định mức tin LM, $\beta$ là điểm thưởng độ dài để bù xu hướng ưa câu ngắn của LM (mỗi từ thêm vào đều làm $\log P_{\text{LM}}$ giảm). Tài liệu NeMo viết công thức là `final_score = acoustic_score + beam_alpha*lm_score + beam_beta*seq_length` và lưu ý beta âm sẽ ưu tiên đầu ra ngắn hơn [ref:nemo-ngram-lm]. $\alpha$ và $\beta$ được tinh chỉnh trên tập phát triển (grid search); NeMo cung cấp script `eval_beamsearch_ngram_ctc.py` cho việc này. Các engine giải mã được nêu là `beam` dựa trên OpenSeq2Seq (CPU), `flashlight` (C++, lexicon tuỳ chọn) và `pyctcdecode` (hỗ trợ word boosting); KenLM và các decoder này không được cài sẵn [ref:nemo-ngram-lm].

**Lexicon** giới hạn beam search vào các từ có trong danh sách (mỗi từ được viết dưới dạng chuỗi token). Nó loại được "từ không tồn tại" nhưng cũng chặn luôn những từ đúng mà không có trong lexicon — tên riêng, thuật ngữ mới — trừ khi được bổ sung.

Còn các dạng fusion khác (deep fusion, cold fusion, trừ internal LM); chúng đòi hỏi thay đổi khi huấn luyện và nằm ngoài phạm vi lab.
:::

::: unverified
Việc KenLM của Parakeet tiếng Việt có cải thiện WER trên VIVOS hay audio lớp học hay không chưa được đo trong lab, và bảng WER trên model card không nói rõ số liệu được tính bằng greedy decoding hay có LM. Hãy coi mọi mức cải thiện là chưa biết cho đến khi đo.
:::

### Timestamp {#timestamps}

Timestamp cho biết một từ hoặc một đoạn được nói *khi nào*. Chúng cần thiết cho phụ đề (SRT), để ghép kết quả ASR với phân đoạn người nói, và để ghép các chunk chồng lấn.

::: technical
- **CTC / transducer**: timestamp đến từ chính căn chỉnh — chỉ số khung nơi token được bắn ra, nhân với thời lượng khung (80 ms với encoder subsample 8× và bước 10 ms). NeMo cung cấp timestamp mức từ, đoạn và ký tự cho các mô hình Parakeet qua `transcribe(..., timestamps=True)` và tính offset bằng `time_stride = 8 * window_stride` [ref:nemo-asr-inference].
- **Decoder attention** không có căn chỉnh tường minh; Whisper dự đoán các token timestamp đặc biệt, và chỉ chạy đúng nếu checkpoint được huấn luyện với chúng (lab đã gặp PhoWhisper sinh lặp khi bị yêu cầu token timestamp — xem bảng lỗi trong báo cáo) [ref:project-benchmark-report].
- **LLM đa phương thức** sinh văn bản; mọi timestamp nó viết ra là phỏng đoán được sinh, không phải căn chỉnh âm học.

Độ chính xác bị giới hạn bởi thời lượng khung và tính "peaky" của CTC: một từ được bắn ra ở đâu đó bên trong âm của nó, nên thời điểm bắt đầu/kết thúc chỉ gần đúng.
:::

### Dấu câu và chữ hoa {#punctuation-capitalization}

Trước đây đầu ra ASR thường là chữ thường, không dấu câu. Mô hình hiện đại thường được huấn luyện trên transcript đã có dấu câu và chữ hoa (Punctuation and Capitalization — PnC), nên xuất luôn PnC. Model card Parakeet tiếng Việt cho biết phần lớn transcript huấn luyện có PnC do một LLM (Qwen3) sinh ra, và WER công bố không tính lỗi PnC [ref:hf-parakeet-vi].

Điều này quan trọng khi đánh giá: bản chuẩn VIVOS không có chữ hoa hay dấu câu, nên so với đầu ra có PnC ở chế độ "strict" thì mỗi dấu phẩy, mỗi chữ hoa đều bị tính là lỗi. Đó là lý do lab báo cáo **normalized WER** (NFC, chữ thường, bỏ dấu câu), và vì sao strict WER trên VIVOS khoảng 22–27% trong khi normalized WER là 5,76% [ref:project-benchmark-report].

### Chuẩn hoá văn bản và chuẩn hoá ngược {#text-normalization}

- **Text normalization (TN)** chuyển dạng viết sang dạng nói: "25%" → "hai mươi lăm phần trăm". Dùng để chuẩn bị transcript huấn luyện và cho TTS.
- **Inverse text normalization (ITN)** làm ngược lại trên đầu ra ASR: "ngày hai mươi tháng mười một" → "ngày 20/11". Thường dựa trên luật (ngữ pháp finite-state có trọng số). Repository NeMo-text-processing của NVIDIA có thư mục ngữ pháp chuẩn hoá ngược cho tiếng Việt (`vi`) [ref:nemo-text-processing]; lab không áp dụng ITN.

::: warning Chuẩn hoá làm thay đổi WER
Nếu bản chuẩn ghi "20/11" còn mô hình ghi "hai mươi tháng mười một", strict WER tính 1 lỗi thay thế cộng 3 lỗi chèn dù cả hai đều "đúng". Luôn chuẩn hoá bản chuẩn và kết quả bằng cùng một bộ quy tắc trước khi so sánh, và ghi lại các quy tắc đó.
:::

## Ví dụ thực tế {#example}

### CTC greedy decoding bằng Python {#ctc-python}

Hàm dưới đây cài đặt CTC best-path decoding trên ma trận log-xác suất (số khung × từ vựng). Đoạn code độc lập (chỉ cần NumPy) và tái hiện đúng ví dụ ở trên.

```python
import numpy as np

BLANK = 0
VOCAB = ["<blank>", "▁xin", "▁ch", "ào", "▁ba"]


def ctc_greedy_decode(log_probs: np.ndarray, vocab: list[str], blank: int = BLANK) -> tuple[str, list[int]]:
    """CTC best-path decoding.

    log_probs: mảng (T, V) chứa điểm log-softmax của từng khung.
    Trả về văn bản đã giải mã và chỉ số khung nơi mỗi token được giữ lại "bắn" ra.
    """
    best = log_probs.argmax(axis=-1)          # ký hiệu khả dĩ nhất mỗi khung, shape (T,)
    tokens, fired_at, prev = [], [], None
    for t, k in enumerate(best):
        if k != prev and k != blank:          # quy tắc 1: gộp lặp, quy tắc 2: bỏ blank
            tokens.append(vocab[k])
            fired_at.append(t)
        prev = k                              # blank "reset" prev, nên "ba _ ba" giữ được cả hai
    text = "".join(tokens).replace("▁", " ").strip()
    return text, fired_at


# Tạo ma trận đồ chơi (T=12, V=5) có argmax đúng như ví dụ minh hoạ.
path = [1, 1, 0, 2, 3, 3, 0, 4, 4, 0, 4, 0]
log_probs = np.full((len(path), len(VOCAB)), np.log(0.02))
for t, k in enumerate(path):
    log_probs[t, k] = np.log(0.92)

text, frames = ctc_greedy_decode(log_probs, VOCAB)
print(text)        # xin chào ba ba
print(frames)      # [0, 3, 4, 7, 10]

# Thời điểm bắt đầu gần đúng với encoder subsample 8x, bước 10 ms (80 ms mỗi khung):
print([round(f * 0.08, 2) for f in frames])   # [0.0, 0.24, 0.32, 0.56, 0.8]
```

Điều cần để ý:

- Sau argmax, vòng lặp chỉ là $O(T)$ — CTC greedy decoding gần như không tốn gì so với encoder.
- Đổi `path[9]` từ `0` (blank) thành `4` thì đầu ra thành "xin chào ba": một blank quyết định một từ có tồn tại hay không.
- Timestamp là vị trí khung nơi token được *bắn ra*, vì vậy ranh giới từ của CTC chỉ gần đúng.

Trong mô hình thật, `log_probs` đến từ encoder + đầu CTC. Với NeMo bạn không phải tự viết vòng lặp này: `model.transcribe(...)` chạy preprocessor, encoder và chiến lược giải mã đã cấu hình. Xem [NVIDIA Parakeet](/knowledge/nvidia-parakeet#code-examples) để biết code lab thực sự dùng.

### Đọc một tỉ lệ lỗi {#reading-wer}

Hãy thử máy tính WER/CER với bản chuẩn `xin chào ba ba` và kết quả `xin chào ba`: một lỗi xoá trên bốn token chuẩn cho WER 25%. Với tiếng Việt, lab tách token theo khoảng trắng, nên **một token là một âm tiết** [ref:project-accuracy] — "WER" ở đây thực chất là tỉ lệ lỗi âm tiết.

```calculator
wer-cer
```

## Phân tích chuyên sâu {#deep-dive}

### Mô hình ASR chuyên dụng và LLM đa phương thức {#dedicated-vs-llm}

Hai loại hệ thống rất khác nhau đều có thể tạo transcript:

| Khía cạnh | Mô hình ASR chuyên dụng (Parakeet, Whisper, Amazon Transcribe) | LLM đa phương thức đọc audio (ví dụ Gemini) |
|---|---|---|
| Mục tiêu huấn luyện | Ánh xạ audio thành transcript nguyên văn | Làm theo chỉ dẫn tổng quát trên văn bản, ảnh, audio |
| Kiểm soát đầu ra | Cố định: transcript (+ timestamp) | Theo prompt: transcript, tóm tắt, bản dịch, JSON… |
| Căn chỉnh | CTC/transducer: đơn điệu, timestamp âm học | Không có; văn bản được sinh, timestamp (nếu có) cũng được sinh |
| Kiểu lỗi | Thay thế ở từ hiếm, xoá ở ranh giới | Văn bản hợp lý nhưng không ai nói, diễn đạt lại, bỏ qua đoạn, lệch định dạng |
| Tính tất định | Cùng đầu vào → cùng đầu ra (greedy) | Lấy mẫu và cập nhật mô hình có thể đổi kết quả |
| Mô hình chi phí | Local: phần cứng; dịch vụ ASR: theo giây audio | Theo token đầu vào/đầu ra |
| Thế mạnh | Trung thành nguyên văn, tốc độ, chạy offline | Hiểu ngữ cảnh, làm theo chỉ dẫn, phiên âm kèm tóm tắt |

::: technical
LLM đa phương thức mã hoá audio thành embedding xen kẽ với token văn bản, rồi một mô hình ngôn ngữ decoder-only sinh câu trả lời theo kiểu tự hồi quy. Vì decoder được tối ưu để tạo *văn bản khả dĩ theo prompt*, nó có thể "sửa" những chỗ nói vấp, chuẩn hoá số, hay lấp chỗ trống — có ích khi ghi chú, có hại khi đánh giá nguyên văn. Vì vậy WER so với bản chuẩn nguyên văn phần nào đo cả mức tuân thủ prompt. Trong lab, tích hợp Gemini và AWS đã có nhưng **chưa được kiểm thử** (không có credentials), nên chưa có số liệu so sánh; xem [Gemini đa phương thức](/knowledge/gemini-multimodal) và [AWS speech & GenAI](/knowledge/aws-speech-genai).
:::

### Code-switching {#code-switching}

Code-switching là trộn ngôn ngữ trong một cuộc hội thoại hay ngay trong một câu: "Chiều nay mình review cái pull request rồi deploy lên staging nhé." Đây là thực tế hằng ngày trong lớp học và văn phòng kỹ thuật ở Việt Nam.

Khó khăn: từ tiếng Anh được phát âm theo âm vị học tiếng Việt ("đi-ploi"); tokenizer có thể thiếu subword tiếng Anh nếu dữ liệu huấn luyện đơn ngữ; bản chuẩn có thể viết cùng một khái niệm bằng cả hai thứ tiếng ("triển khai" hay "deploy").

::: vendor
Checkpoint `nvidia/parakeet-ctc-0.6b-Vietnamese` có tiêu đề "Parakeet-CTC-0.6B Unified Vietnamese–English CS", và KenLM tuỳ chọn được xây dựng với từ điển Việt–Anh. Model card không công bố kết quả đánh giá code-switching nào (tính đến 2026-12-09) [ref:hf-parakeet-vi].
:::

### Thách thức của nhận diện tiếng Việt {#vietnamese-challenges}

| Thách thức | Vì sao khó | Ảnh hưởng tới ASR / đánh giá |
|---|---|---|
| **Sáu thanh điệu** (ngang, huyền, sắc, hỏi, ngã, nặng theo chuẩn miền Bắc) | Thanh điệu mang nghĩa: "ma, mà, má, mả, mã, mạ" là sáu từ khác nhau. Thanh thể hiện qua đường nét cao độ và chất giọng trên cả âm tiết | Sai thanh là một lỗi thay thế trọn vẹn. Giọng miền Nam thường không phân biệt hỏi/ngã, nên mô hình phải dựa ngữ cảnh để chọn một trong hai cách viết |
| **Chữ viết đơn âm tiết** | Mỗi âm tiết viết rời; một từ có thể gồm nhiều âm tiết ("học sinh", "trí tuệ nhân tạo") | WER tính theo khoảng trắng thực chất là tỉ lệ lỗi âm tiết, không so trực tiếp được với WER tiếng Anh |
| **Tách từ** | Dấu cách không đánh dấu ranh giới từ, nên LM hoặc lexicon phải chọn làm việc theo âm tiết hay theo từ đã tách | LM huấn luyện trên từ đã tách và mô hình xuất âm tiết cần thống nhất quy ước |
| **Phương ngữ** | Giọng Bắc, Trung, Nam khác về thanh, phụ âm đầu (tr/ch, s/x, r/d/gi) và vần cuối (-n/-ng, -t/-c) | Dữ liệu huấn luyện lệch về một giọng làm tăng lỗi ở giọng khác |
| **Dấu và Unicode** | Cùng một chữ nhìn giống nhau có thể ở dạng dựng sẵn hoặc tổ hợp; vị trí dấu thanh khác nhau ("hoà" và "hòa") | Hai chuỗi trông y hệt có thể không bằng nhau; lab chuẩn hoá Unicode NFC và không bao giờ xoá dấu [ref:project-accuracy] |
| **Từ mượn và thuật ngữ tiếng Anh** | "email", "laptop", "deadline", tên thương hiệu, từ viết tắt đọc từng chữ | Lỗi ngoài từ vựng, cách viết không thống nhất trong bản chuẩn |

::: unverified
Tên file LM của Parakeet có chuỗi "newStyleTone", gợi ý một quy ước đặt dấu thanh nhất định; model card không giải thích điều này. Chuẩn hoá NFC của lab không hợp nhất "hoà" và "hòa" (ngay cả sau NFC chúng vẫn là hai chuỗi code point khác nhau). Ảnh hưởng tới WER đo được chưa được định lượng.
:::

### Vì sao nhận diện sai {#why-errors}

::: basic
| Tình huống | Mô hình "gặp" điều gì | Kết quả thường thấy |
|---|---|---|
| Giọng vùng miền đậm | Mẫu âm ít gặp trong dữ liệu huấn luyện | Sai thanh hoặc sai phụ âm đầu |
| Tiếng ồn (quạt, xe cộ, lớp học xì xào) | Đặc trưng giọng nói bị che một phần | Thiếu từ, tự thêm những từ ngắn |
| Tên riêng | Từ chưa từng hoặc hiếm khi gặp | Bị thay bằng từ phổ biến nghe na ná |
| Thuật ngữ chuyên ngành / tiếng Anh | Từ vựng ngoài miền | Viết phiên âm kiểu Việt, tách sai từ |
| Nhiều người nói | Giọng, khoảng cách, âm lượng khác nhau | Người nói nhỏ bị mất một phần |
| Nói chồng lên nhau | Hai tín hiệu trộn trong một kênh | Chỉ ghi được giọng át, hoặc lẫn lộn |
| Audio bị cắt giữa từ | Nửa âm tiết ở cuối chunk này, nửa ở đầu chunk sau | Cả hai nửa bị nhận sai hoặc mất |
| Audio điện thoại / băng hẹp | Thiếu dải tần cao | Rất nhiều lỗi, kể cả với mô hình mạnh |
:::

::: technical
Các tình huống trên quy về ba nguồn lỗi: **lệch âm học** (giọng, ồn, kênh — encoder gặp đặc trưng ngoài phân phối), **lệch từ vựng** (tên riêng, thuật ngữ — chuỗi token có xác suất tiên nghiệm thấp, không có LM/hotword thì mô hình ưu tiên phương án phổ biến), và **lỗi do phân đoạn** (chia chunk, nói chồng — mô hình thấy ngữ cảnh không đầy đủ). Nói chồng là bài toán tách nguồn mà mô hình ASR một người nói không được huấn luyện để giải; phân đoạn người nói (xem [Công cụ AI](/guide/ai-tools)) gán nhãn lượt nói chứ không tách audio đã trộn. Trong lab, chất lượng ASR trên một cuộc gọi điện thoại thật giữa 2 người kém rõ rệt so với VIVOS (nhiều từ dính, sai), nhưng vì không có bản chuẩn nên không tính được WER (diarization `8d9ae82b`) [ref:project-benchmark-report].
:::

### Audio bị cắt giữa từ {#chunk-boundary}

Chia chunk cố định cắt audio cứ mỗi *N* giây bất kể người ta đang nói. Một nhát cắt rơi vào giữa âm tiết làm hỏng hai chunk cùng lúc, và mô hình CTC đặc biệt dễ **xoá** token bị cụt. Lab đã đo trực tiếp trên 30 phút audio VIVOS với cùng mô hình và cùng GPU:

::: project
Benchmark B5, run `833a2770` (VIVOS-long, 1804,9 s, Parakeet CTC trên GPU) [ref:project-benchmark-report]:

| Cách chia chunk | WER | S / D / I |
|---|---|---|
| Cố định 10 s | 11,58% | 307 / 188 / 56 |
| Overlap 10 s / 2 s (ghép theo căn chỉnh từ) | 9,96% | 282 / 146 / 46 |
| VAD 10 s (cắt tại khoảng lặng) | **7,84%** | 249 / **80** / 44 |
| Cả file (provider tự chia ~30 s theo khoảng lặng) | 9,18% | 292 / 85 / 60 |

Cắt tại khoảng lặng thay vì cứ 10 s cắt một lần đã giảm WER từ 11,58% xuống 7,84% (cắt cứng làm WER tăng ~48% tương đối), chủ yếu nhờ loại bỏ lỗi xoá ở ranh giới chunk (188 → 80). Lưu ý từ báo cáo: VIVOS-long có khoảng lặng 0,4 s giữa các câu nên cắt theo khoảng lặng có lợi thế; hội thoại tự nhiên ít khoảng lặng rõ ràng hơn.
:::

```mermaid
flowchart LR
  subgraph FIXED["Cắt cứng 10 s"]
    F1["chunk 1: ... hôm nay chúng ta học về trí tu"] --> F2["chunk 2: ệ nhân tạo ..."]
  end
  subgraph VAD["Cắt tại khoảng lặng"]
    V1["chunk 1: ... hôm nay chúng ta học về"] --> V2["chunk 2: trí tuệ nhân tạo ..."]
  end
```

Đây là lý do màn hình Nhận diện trực tiếp của lab không cắt mù quáng: phiên live cắt mỗi chunk tại điểm yên lặng nhất trong 2 giây cuối của nó [ref:project-live-session], và màn hình Nhận diện file ghi âm có tuỳ chọn chia chunk theo khoảng lặng. Xem [Nhận diện thời gian thực](/knowledge/realtime-speech) để hiểu các đánh đổi về độ trễ.

## Ưu điểm {#advantages}

- **Mô hình end-to-end triển khai đơn giản hơn** pipeline HMM cổ điển: một mạng, một checkpoint, không bắt buộc từ điển phát âm riêng.
- **CTC nhanh và song song**: giải mã chỉ là argmax từng khung; chi phí chủ yếu nằm ở encoder, chạy hiệu quả trên GPU và chấp nhận được trên CPU.
- **Căn chỉnh đơn điệu (CTC, RNN-T, TDT) cho timestamp thật** và không "bịa" văn bản xa rời audio như decoder tự hồi quy không ràng buộc có thể làm.
- **Mô hình chuyên biệt cho một ngôn ngữ** học được thanh điệu, phương ngữ và quy ước chính tả tiếng Việt từ dữ liệu có chủ đích.
- **LM fusion tuỳ chọn** cho phép thêm văn bản chuyên ngành (từ vựng môn học, tên riêng) mà không cần huấn luyện lại mô hình âm học.

## Hạn chế {#limitations}

- **Lệch miền (domain shift)** vẫn là nguồn lỗi lớn nhất: benchmark giọng đọc (VIVOS) đánh giá quá cao chất lượng với lời nói tự nhiên trong lớp học.
- **Giả định độc lập của CTC** hạn chế tính nhất quán ngữ pháp khi không có LM; đầu ra peaky làm timestamp chỉ gần đúng.
- **Self-attention đầy đủ tăng theo bình phương** độ dài audio, nên bản ghi dài cần chia chunk hoặc local attention.
- **Không mô hình ASR nào tự tách được người nói chồng lên nhau.**
- **WER phụ thuộc quy ước** (chữ hoa, dấu câu, số, vị trí dấu thanh); không chuẩn hoá thì không so sánh được số liệu giữa các hệ thống hay bài báo.

## Hiểu nhầm phổ biến {#misconceptions}

| Hiểu nhầm | Thực tế |
|---|---|
| "WER 5% nghĩa là chính xác 95%." | WER đếm lỗi thay thế, xoá và chèn so với độ dài bản chuẩn; lỗi chèn có thể đẩy WER vượt 100%. |
| "Mô hình có WER thấp hơn trên VIVOS sẽ tốt hơn trong lớp học của tôi." | VIVOS là giọng đọc sạch, mỗi câu một người nói. Chỉ xếp hạng trên dữ liệu giống bài toán của bạn. |
| "LLM phiên âm trôi chảy nên chắc là đúng." | Trôi chảy không có nghĩa là trung thành; LLM đa phương thức có thể diễn đạt lại hoặc thêm điều chưa ai nói. |
| "Chế độ live là streaming nên độ trễ chính là RTF." | RTF đo tốc độ xử lý trên cả file; ở chế độ live chia chunk, kết quả xuất hiện sau khoảng một độ dài chunk cộng thời gian xử lý. |
| "Beam search lúc nào cũng tốt hơn." | Không có LM tốt hoặc α/β chỉnh sai thì có thể chèn/xoá từ; nó cũng tốn CPU hơn. |
| "Timestamp CTC là ranh giới từ chính xác." | Nó đánh dấu chỗ token được bắn ra, thường lệch vài khung (mỗi khung 80 ms) so với vị trí thật. |
| "Lỗi dấu câu là lỗi ASR." | Tuỳ định nghĩa thước đo; lab báo cáo normalized WER để tách riêng hai loại. |

## Ứng dụng trong Speech AI Benchmark Lab {#in-this-lab}

- Ô chọn **Công nghệ nhận diện** (Nhận diện file ghi âm, Nhận diện trực tiếp, So sánh hiệu năng) cho phép chọn giữa CTC (Parakeet), encoder–decoder attention (PhoWhisper; faster-whisper chưa cài) và dịch vụ cloud (Gemini, Amazon Transcribe — đã tích hợp nhưng chưa kiểm thử).
- **Văn bản chuẩn** bật tính WER/CER. Lab chuẩn hoá cả hai phía bằng Unicode NFC, tách token theo khoảng trắng (mỗi token một âm tiết tiếng Việt) và báo cáo cả bản strict lẫn normalized [ref:project-accuracy].
- **Cài đặt nâng cao → chia chunk** giúp bạn tự tái hiện benchmark B5: so sánh chia *cố định*, *overlap* và *theo khoảng lặng* trên bản ghi của chính bạn ở màn hình [So sánh hiệu năng](/benchmark).
- **Chi tiết kỹ thuật** hiển thị số lỗi S/D/I — số lỗi xoá cao sau khi chia chunk là dấu hiệu của các nhát cắt giữa từ.
- **Timestamp**: timestamp mức từ từ CTC của Parakeet được dùng cho xuất SRT và được ghép với lượt nói của Sortformer ở màn hình [Phân đoạn người nói](/diarization).

::: project
Một số mốc đo trên máy phát triển (BENCHMARK_REPORT, 2026-12-09): Parakeet CTC 0.6B có normalized WER **5,76%** trên VIVOS-50 (run `984090bf`), so với 5,96% nhà cung cấp công bố trên VIVOS test; RTF trên GPU là 0,034 với câu ngắn và 0,0083 với audio 30 phút (run `200595e8`). WER 0,64% của PhoWhisper-small (run `fd902f58`) bị nghi do rò rỉ dữ liệu huấn luyện và không được dùng để xếp hạng [ref:project-benchmark-report].
:::

Đọc tiếp [NVIDIA Parakeet](/knowledge/nvidia-parakeet) để tìm hiểu mô hình lab chạy local, hoặc [Benchmark và đánh giá](/knowledge/benchmark-evaluation) để biết cách đo tất cả những điều trên cho đúng.
