---
title: Đánh giá và so sánh AI Model
description: Cách đo chất lượng, tốc độ, tài nguyên và chi phí của mô hình nhận diện giọng nói một cách công bằng, có thể tái lập — WER, CER, DER, RTF, percentile, chi phí mỗi giờ audio và phân tích số liệu thật của dự án.
---

## Tổng quan {#overview}

Chọn một mô hình nhận diện giọng nói (ASR — Automatic Speech Recognition) không thể dựa vào cảm giác "nghe có vẻ đúng" hay vào con số quảng cáo của nhà cung cấp. Cần một **benchmark**: một quy trình đo lường có kiểm soát, trong đó nhiều mô hình xử lý **cùng một audio**, kết quả được so với **cùng một văn bản chuẩn** do con người viết, trong **cùng điều kiện phần cứng**, và mọi thứ được ghi lại để người khác chạy lại được.

Chương này trình bày bốn nhóm chỉ số mà Speech AI Benchmark Lab đo:

| Nhóm | Câu hỏi | Chỉ số chính |
|---|---|---|
| Chất lượng | Mô hình nghe đúng đến đâu? | WER, CER, S/D/I, DER (phân đoạn người nói) |
| Tốc độ | Nhanh đến đâu, người dùng chờ bao lâu? | RTF, latency, P50/P95/P99, throughput, cold start |
| Tài nguyên | Tốn bao nhiêu CPU, RAM, GPU, VRAM? | Process CPU %, RSS, VRAM peak |
| Chi phí | Mỗi giờ audio tốn bao nhiêu? | USD / giờ audio, chi phí tháng (API + hạ tầng) |

Cuối chương là phần phân tích số liệu đo thật của dự án (`docs/BENCHMARK_REPORT.md`) cùng toàn bộ các giới hạn của nó.

## Công nghệ giải quyết vấn đề gì? {#problem}

Bài toán thực tế của dự án: hệ thống Trí Đức giai đoạn 1 dùng Gemini với các đoạn audio cắt cứng 10 giây và chất lượng nhận diện tiếng Việt chưa tốt. Có nhiều lựa chọn thay thế — Parakeet tự host, Amazon Transcribe, đổi cách cắt đoạn — nhưng mỗi lựa chọn có chi phí, độ trễ và rủi ro khác nhau. Không có benchmark, cuộc thảo luận sẽ xoay quanh ý kiến cá nhân.

Benchmark giải quyết ba vấn đề:

1. **So sánh khách quan.** Cùng audio, cùng văn bản chuẩn, cùng cách chấm điểm thì con số mới so được với nhau.
2. **Phát hiện điều không ngờ.** Benchmark của dự án đã phát hiện cắt cứng 10 giây làm tăng lỗi rõ rệt so với cắt tại khoảng lặng, và chế độ fp16 làm mô hình kém chính xác hơn mà không nhanh hơn — những điều không ai đoán trước.
3. **Ra quyết định có căn cứ về chi phí.** Biết tốc độ thật (RTF) mới tính được một máy chủ phục vụ bao nhiêu lớp học, từ đó so với giá API cloud.

## Giải thích đơn giản {#simple}

::: basic
Hãy hình dung một cuộc thi chính tả. Cô giáo đọc một đoạn văn (đó là **audio**), ba học sinh cùng chép lại (đó là **ba mô hình AI**). Cô có sẵn bản gốc của đoạn văn (đó là **văn bản chuẩn — reference**). Để chấm công bằng, cô:

- Đọc **cùng một đoạn** cho cả ba bạn, không đọc cho bạn này chậm hơn bạn kia.
- So bài của từng bạn với **bản gốc**, không so bài bạn này với bài bạn kia.
- Đếm lỗi theo cùng một quy tắc: viết sai chữ, bỏ sót chữ, hay thêm chữ thừa đều là lỗi.
- Quyết định trước có trừ điểm viết hoa, dấu chấm phẩy hay không — và áp dụng giống nhau cho cả ba.

Benchmark AI làm đúng như vậy, chỉ khác là đo thêm thời gian làm bài (tốc độ), "sức lực" bỏ ra (CPU, bộ nhớ) và "học phí" (chi phí API hoặc máy chủ).

Một số từ cần biết:

- **WER (Word Error Rate — tỉ lệ lỗi từ)**: số chữ sai chia cho số chữ trong bản gốc. Càng thấp càng tốt. WER 5% nghĩa là trung bình cứ 100 chữ (âm tiết) trong bản gốc thì có khoảng 5 lỗi.
- **RTF (Real-Time Factor — hệ số thời gian thực)**: thời gian xử lý chia cho độ dài audio. RTF 0,1 nghĩa là 10 phút audio xử lý mất 1 phút. Càng nhỏ càng nhanh.
- **Latency (độ trễ)**: người dùng phải chờ bao lâu để thấy kết quả.
- **Chi phí mỗi giờ audio**: để so sánh dịch vụ cloud (tính tiền theo giây hoặc theo token) với máy chủ tự vận hành (tính tiền theo tháng).
:::

::: basic
Một lưu ý quan trọng cho PM và BA: **một con số đơn lẻ không bao giờ đủ**. "Mô hình A có WER 5%" chưa nói lên gì nếu không biết đo trên audio nào (đọc sách trong phòng yên tĩnh hay lớp học ồn ào), có chuẩn hoá chữ hoa và dấu câu không, và mô hình đã từng "nhìn thấy" audio đó khi huấn luyện chưa. Mỗi con số trong báo cáo cần đi kèm bối cảnh.
:::

## Kiến trúc của một benchmark {#architecture}

Một benchmark ASR đầy đủ gồm các khối sau. Trong lab, chúng được hiện thực bởi `backend/app/benchmark/runner.py` (động cơ chạy), `backend/app/benchmark/accuracy.py` (chấm điểm) và `backend/app/monitoring/system.py` (đo tài nguyên) [ref:project-runner].

```mermaid
flowchart LR
    A["Audio gốc"] --> B["Chuẩn hoá audio 16 kHz mono"]
    R["Văn bản chuẩn do con người viết"] --> N["Chuẩn hoá văn bản strict / normalized"]
    B --> T1["Mô hình A"]
    B --> T2["Mô hình B"]
    B --> T3["Mô hình C"]
    T1 --> H["Văn bản nhận diện"]
    T2 --> H
    T3 --> H
    H --> N
    N --> S["Căn chỉnh và đếm S, D, I"]
    S --> M["WER, CER"]
    T1 -.-> P["Đo thời gian và tài nguyên"]
    T2 -.-> P
    T3 -.-> P
    P --> K["RTF, latency, CPU, RAM, VRAM"]
    M --> O["Báo cáo kèm cấu hình máy và phiên bản thư viện"]
    K --> O
    C["Bảng giá có ngày xác minh"] --> O
```

Với mỗi "target" (một tổ hợp mô hình + thiết bị + độ chính xác số + cách cắt đoạn), runner chạy theo trình tự cố định:

```mermaid
sequenceDiagram
    participant R as Runner
    participant P as Provider
    participant S as ResourceSampler
    R->>P: unload (nếu bật đo cold start)
    R->>P: ensure_loaded(device) — đo load_s riêng
    loop warm-up (không tính thống kê)
        R->>P: transcribe(item)
    end
    loop repeats x items
        R->>S: bắt đầu lấy mẫu 0,5 s
        R->>P: transcribe(item)
        P-->>R: text, metrics, usage
        R->>S: dừng, lấy mẫu cuối
    end
    R->>R: tổng hợp WER/CER mức corpus, RTF, percentile, chi phí
```

## Cơ chế hoạt động {#how-it-works}

### Benchmark, dataset, reference và ground truth {#dataset-reference}

- **Benchmark**: quy trình đo có kiểm soát, gồm dữ liệu, cách chạy, cách chấm và cách báo cáo. Benchmark không phải là một con số.
- **Dataset (tập dữ liệu)**: tập các cặp (audio, văn bản chuẩn) kèm thông tin nguồn gốc và giấy phép. Lab lưu dataset dưới dạng `data/datasets/<name>/manifest.jsonl` — mỗi dòng có `id`, `audio_filepath`, `duration`, `text` [ref:project-plan].
- **Reference transcript (văn bản chuẩn)**: văn bản đúng của audio, do **con người** nghe và viết lại.
- **Ground truth (sự thật nền)**: khái niệm rộng hơn — giá trị đúng của bất kỳ thứ gì cần đo (văn bản, mốc thời gian người nói, số người nói). Với ASR, ground truth thường chính là reference transcript; với diarization, ground truth là file RTTM ghi ai nói từ giây nào đến giây nào.

::: warning Không bao giờ dùng output của mô hình làm văn bản chuẩn
Nếu dùng transcript của Gemini làm "chuẩn" để chấm Parakeet, bạn đang đo **mức độ giống Gemini**, không đo độ chính xác. Lab từ chối tính WER khi thiếu reference: `full_evaluation` trả về `available: false` với lý do "Model outputs are never used as ground truth" [ref:project-accuracy].
:::

### Train/test split và data leakage {#data-leakage}

Mô hình học từ **dữ liệu huấn luyện (train)**; chất lượng thật chỉ đo được trên **dữ liệu kiểm tra (test)** mà mô hình chưa từng thấy. Việc chia tách này gọi là **train/test split**.

**Data leakage (rò rỉ dữ liệu)** xảy ra khi thông tin không có sẵn lúc dự đoán thực tế lại lọt vào quá trình xây dựng mô hình, dẫn đến ước lượng hiệu năng lạc quan quá mức và hiệu năng kém hơn khi gặp dữ liệu mới thật sự [ref:sklearn-pitfalls]. Trong ASR, dạng phổ biến nhất là **data contamination**: các câu của tập test nằm trong dữ liệu huấn luyện của checkpoint.

::: project Dấu hiệu rò rỉ dữ liệu trong dự án (run `fd902f58`)
PhoWhisper-small đạt WER 0,64% trên VIVOS-50, trong khi paper PhoWhisper công bố 6,33% cho bản small trên VIVOS test — thấp hơn khoảng 10 lần. Báo cáo kết luận rất có thể các câu VIVOS nằm trong dữ liệu huấn luyện của checkpoint (danh sách 844 giờ dữ liệu huấn luyện chưa xác minh được). **Con số 0,64% không được dùng để xếp hạng.** Ngược lại, Parakeet đạt 5,76% trên cùng tập, phù hợp với số công bố 5,96% trên VIVOS test, và model card ghi VIVOS là blind test [ref:project-report].
:::

Bài học: khi một mô hình đột nhiên tốt hơn hẳn số công bố của chính nó, hãy nghi ngờ trước khi ăn mừng.

### WER — Word Error Rate {#wer}

WER được tính từ **khoảng cách chỉnh sửa tối thiểu** (Levenshtein) giữa chuỗi từ chuẩn và chuỗi từ nhận diện:

$$
\text{WER} = \frac{S + D + I}{N} = \frac{S + D + I}{S + D + H}
$$

- $S$ (substitutions): số từ bị **thay** bằng từ khác.
- $D$ (deletions): số từ chuẩn bị **bỏ sót**.
- $I$ (insertions): số từ **thừa** mà reference không có.
- $H$ (hits): số từ đúng.
- $N = S + D + H$: số từ trong **reference**.

JiWER — thư viện lab dùng — tính khoảng cách chỉnh sửa bằng RapidFuzz [ref:jiwer-docs].

**Vì sao WER có thể vượt 100%?** Vì $I$ nằm ở tử số nhưng không bị giới hạn bởi $N$. Reference "vâng" (1 từ), mô hình nhận ra "vâng ạ em hiểu rồi" (5 từ): $H = 1$, $I = 4$, WER $= 4/1 = 400\%$. Điều này xảy ra thật với mô hình sinh văn bản (LLM, Whisper) khi chúng "bịa" thêm câu trong đoạn im lặng hoặc lặp lại câu.

**Vì sao WER không phải là "1 − độ chính xác"?** Nếu định nghĩa độ chính xác là $H/N$ (tỉ lệ từ chuẩn được nhận đúng), thì $1 - H/N = (S + D)/N$ — **không có $I$**. Ví dụ trên có $H/N = 100\%$ nhưng WER $= 400\%$. Hai đại lượng đo hai thứ khác nhau; nói "WER 10% tức là chính xác 90%" là sai. Lab báo riêng chỉ số **completeness** $= (N - D)/N$ — tỉ lệ từ chuẩn không bị bỏ sót — và nói rõ đó không phải phần bù của WER [ref:project-accuracy].

::: technical
**WER mức corpus và WER trung bình.** Có hai cách gộp WER trên nhiều câu:

$$
\text{WER}_{\text{corpus}} = \frac{\sum_i (S_i + D_i + I_i)}{\sum_i N_i}
\qquad
\overline{\text{WER}} = \frac{1}{n}\sum_i \frac{S_i + D_i + I_i}{N_i}
$$

Hai cách cho kết quả rất khác nhau khi câu ngắn có tỉ lệ lỗi cao. Kiểm tra bằng jiwer 3.1.0 của dự án: hai cặp ("vâng" → "vâng ạ em hiểu rồi") và ("các em mở sách trang mười hai" → đúng hoàn toàn) cho WER corpus $= 4/8 = 50\%$ nhưng trung bình từng câu $= (400\% + 0\%)/2 = 200\%$. Runner của lab dùng **corpus-level** (`jiwer.process_words` nhận danh sách reference và danh sách hypothesis), là cách gộp tiêu chuẩn [ref:project-runner].

**Căn chỉnh không duy nhất.** Khi nhiều cách chỉnh sửa có cùng chi phí, số S/D/I có thể khác nhau dù tổng lỗi bằng nhau. Ví dụ "hôm nay lớp mình học bài mới" → "hôm nay lớp minh học mới nhé": jiwer cho S=3, D=0, I=0 (thay "bài mới" bằng "mới nhé"), trong khi một người chấm có thể đếm S=1, D=1, I=1. Tổng vẫn là 3 và WER vẫn là 3/7. Vì vậy hãy so sánh **WER** giữa các mô hình; phân bố S/D/I chỉ dùng để chẩn đoán xu hướng (ví dụ deletions tăng vọt ở ranh giới chunk).
:::

### Substitution, insertion, deletion — ví dụ căn chỉnh {#sdi-alignment}

Reference (7 âm tiết): `các em mở sách trang mười hai`
Hypothesis: `em mở sạch trang mười hai nhé`

| Reference | các | em | mở | sách | trang | mười | hai | — |
|---|---|---|---|---|---|---|---|---|
| Hypothesis | — | em | mở | sạch | trang | mười | hai | nhé |
| Phép | **D** | đúng | đúng | **S** | đúng | đúng | đúng | **I** |

$S = 1$, $D = 1$, $I = 1$, $H = 5$, $N = 7$ → WER $= 3/7 = 42{,}86\%$. Kết quả này đã được kiểm tra bằng `jiwer.process_words` (jiwer 3.1.0 trong môi trường của dự án); jiwer trả về các đoạn căn chỉnh loại `delete`, `equal`, `substitute`, `equal`, `insert` [ref:jiwer-process].

Chú ý "sách" → "sạch" chỉ khác **một dấu thanh**, nhưng ở mức từ vẫn là một lỗi thay thế trọn vẹn. Với tiếng Việt, dấu thanh mang nghĩa, nên lab **không bao giờ bỏ dấu** khi chấm.

### CER — Character Error Rate {#cer}

CER dùng cùng công thức nhưng trên đơn vị **ký tự**:

$$
\text{CER} = \frac{S_c + D_c + I_c}{N_c}
$$

Với ví dụ trên, reference có 29 ký tự (tính cả khoảng trắng). Mất "các " (4 ký tự: c, á, c, khoảng trắng), thay "á" bằng "ạ" (1 ký tự), thêm " nhé" (4 ký tự): CER $= (1 + 4 + 4)/29 = 31{,}03\%$. CER thấp hơn WER vì lỗi sai một dấu thanh chỉ tốn 1 ký tự.

CER hữu ích để phân biệt mô hình "sai nhẹ" (sai dấu, sai một chữ cái) với mô hình "sai nặng" (sai hẳn từ). Trong lab, CER được tính trên chuỗi **đã chuẩn hoá**, khoảng trắng được giữ như một ký tự [ref:project-accuracy].

::: note Ký tự Unicode và NFC
Chữ "à" có thể được lưu thành 1 code point (dạng dựng sẵn, NFC) hoặc 2 code point ("a" + dấu huyền kết hợp, NFD). Nếu reference là NFC còn hypothesis là NFD, chữ "hoà" bị chấm là sai dù hiển thị giống hệt — chạy thử với jiwer: WER 100% trước chuẩn hoá, 0% sau NFC. Lab chuẩn hoá NFC cho cả hai phía trước khi chấm.
:::

### Chuẩn hoá văn bản: strict và normalized {#normalization}

Cùng một câu nói, reference có thể viết "Hôm nay, lớp mình học bài mới." còn mô hình xuất "hôm nay lớp mình học bài mới". Có tính chữ hoa và dấu câu là lỗi hay không? Lab tính **cả hai** và ghi rõ phương pháp trong mọi báo cáo [ref:project-accuracy]:

| Bước | `strict` | `normalized` |
|---|---|---|
| Unicode NFC | Có | Có |
| Chữ hoa/thường | Giữ — "Hôm" khác "hôm" | Chuyển hết sang chữ thường |
| Dấu câu | Tách thành **token riêng**: `. , ! ? ; : … " “ ” ( )` | **Xoá**: dấu câu, ngoặc kép, ngoặc, `/`, `\`; gạch nối chỉ bị xoá khi đứng riêng (không nằm giữa hai ký tự chữ/số, nên "2-3" được giữ) |
| Dấu thanh tiếng Việt | **Luôn giữ** | **Luôn giữ** |
| Khoảng trắng | Gộp nhiều khoảng trắng thành một | Gộp nhiều khoảng trắng thành một |
| Tách token | Theo khoảng trắng (1 token = 1 âm tiết) | Theo khoảng trắng (1 token = 1 âm tiết) |

Ví dụ đã chạy thật với `accuracy.evaluate`:

| Chế độ | Reference sau chuẩn hoá | Hypothesis | Kết quả |
|---|---|---|---|
| strict | `Hôm nay , lớp mình học bài mới .` (9 token) | `hôm nay lớp mình học bài mới` | S=1, D=2 → WER 33,33% |
| normalized | `hôm nay lớp mình học bài mới` (7 token) | giống hệt | WER 0% |

Cùng một kết quả nhận diện, hai con số khác nhau hoàn toàn — vì vậy **phải ghi rõ chế độ chuẩn hoá** khi báo cáo WER.

::: technical
Chi tiết hiện thực trong `normalize_text(s, mode)`:

- `strict`: `re.sub(r"([\.,!\?;:…\"“”\(\)])", r" \1 ", s)` chèn khoảng trắng quanh dấu câu để mỗi dấu thành một token. Dấu nháy đơn và gạch ngang không nằm trong danh sách này nên chỉ tách khi bản thân chúng đã đứng riêng.
- `normalized`: `s.lower()` rồi thay `_PUNCT_RE` bằng khoảng trắng. `_PUNCT_RE` bắt các dấu `. , ! ? ; : … " ' “ ” ‘ ’ ( ) [ ] { } « » / \` và gạch nối `- – —` chỉ khi đứng ở ranh giới (lookbehind/lookahead `\w`).
- Cả hai: `\s+` → một khoảng trắng, `strip()`.

Ngoài WER/CER, lab tính **punctuation precision/recall/F1** chỉ khi reference **có** dấu câu, bằng cách căn chỉnh riêng chuỗi các dấu `. , ! ? ; : …` — đây là proxy không xét vị trí. Với reference kiểu VIVOS (không dấu câu), chỉ số này trả về `available: false`. Chuỗi mô tả phương pháp (`METHOD`) — kèm phiên bản jiwer — được lưu vào mọi kết quả benchmark để người đọc biết con số được tính thế nào.
:::

### Tách từ tiếng Việt {#vietnamese-tokenization}

Tiếng Việt viết cách nhau theo **âm tiết**, không theo từ: "học sinh" là một từ ghép gồm hai âm tiết. Có hai cách định nghĩa "word" trong WER:

| Cách | Đơn vị | Ưu điểm | Nhược điểm |
|---|---|---|---|
| Tách theo khoảng trắng | Âm tiết ("học", "sinh") | Đơn giản, xác định, không phụ thuộc công cụ; là quy ước của VIVOS/VLSP | Sai một âm tiết của từ ghép chỉ tính 1 lỗi |
| Tách từ (word segmentation) | Từ ("học_sinh") | Gần ngữ nghĩa hơn | Kết quả phụ thuộc công cụ tách từ và phiên bản của nó; công cụ có thể tách khác nhau trên reference và hypothesis bị lỗi |

Lab chọn **tách theo khoảng trắng** (1 token = 1 âm tiết) và **không** dùng tách từ, vì tách từ làm WER phụ thuộc vào một mô hình thứ ba [ref:project-plan]. Hệ quả: WER tiếng Việt theo âm tiết **không so trực tiếp được** với WER tiếng Anh theo từ, cũng không so được với một báo cáo dùng tách từ.

### DER — Diarization Error Rate {#der}

Diarization trả lời câu hỏi "ai nói khi nào". DER đo theo **thời lượng**, không theo từ. Theo pyannote.metrics [ref:pyannote-metrics]:

$$
\text{DER} = \frac{\text{false alarm} + \text{missed detection} + \text{confusion}}{\text{total}}
$$

- **False alarm**: thời lượng không có tiếng nói nhưng bị gán là có người nói.
- **Missed detection**: thời lượng có người nói nhưng bị bỏ sót.
- **Confusion**: thời lượng có người nói nhưng gán **nhầm người**.
- **Total**: tổng thời lượng nói trong reference, cộng trên tất cả người nói.

**Collar** là vùng đệm quanh mỗi ranh giới lượt nói trong reference, bị loại khỏi phép chấm — vì ranh giới do con người đánh dấu vốn không chính xác đến từng mili giây. Trong pyannote.metrics, `collar` là **tổng độ rộng** vùng bỏ qua: giá trị 0,5 s (thiết lập phổ biến trong nghiên cứu) loại 250 ms trước và 250 ms sau mỗi ranh giới; mặc định là 0. Tham số `skip_overlap` quyết định có chấm vùng nhiều người nói chồng lên nhau hay không (mặc định: có chấm) [ref:pyannote-metrics].

::: project DER của dự án (diarization `8d9ae82b`)
Hội thoại 2 người, 5 phút, Sortformer + Parakeet trên GPU: DER **8,9%** = (miss 16,0 s + false alarm 3,1 s + confusion 1,9 s) / 236,4 s. Lab gọi `DiarizationErrorRate(collar=0.25, skip_overlap=False)`, tức theo định nghĩa của pyannote là bỏ qua 0,125 s mỗi bên ranh giới. Reference RTTM ở đây **suy ra từ VAD của từng kênh stereo**, chỉ là gần đúng; mô hình phát hiện 4 người nói trong khi thực tế là 2 (hai nhãn thừa chiếm rất ít thời lượng) [ref:project-report].
:::

### Latency, RTF và throughput {#latency-rtf}

**RTF (Real-Time Factor)**:

$$
\text{RTF} = \frac{\text{thời gian xử lý}}{\text{độ dài audio}}
\qquad
\text{nhanh hơn thời gian thực} = \frac{1}{\text{RTF}}\ \text{lần}
$$

RTF < 1 nghĩa là xử lý nhanh hơn thời gian thực. RTF 0,034 → nhanh hơn thời gian thực khoảng $1/0{,}034 \approx 29$ lần. Trong lab, RTF của một target là **tổng thời gian xử lý / tổng độ dài audio** của mọi lần đo thành công, **không gồm** thời gian nạp mô hình [ref:project-runner].

**Latency (độ trễ)** là thời gian của từng yêu cầu — một file hoặc một chunk. Lab ghi nhiều loại: thời gian xử lý mỗi request, thời gian end-to-end (gồm tiền xử lý), thời gian đến transcript đầu tiên (TTFT). **RTF không phải latency live**: trong chế độ live chia chunk 10 giây, chữ cuối của một chunk chỉ xuất hiện sau khi chunk kết thúc *cộng* thời gian xử lý — tức khoảng 10 + 1 giây sau khi người nói bắt đầu chunk đó, dù RTF rất nhỏ.

**Throughput (thông lượng)** là lượng audio xử lý được trên một giây thời gian thực:

$$
\text{throughput} = \frac{\sum \text{độ dài audio}}{\sum \text{thời gian xử lý}} \ \ (\text{giây audio / giây})
$$

Ở chế độ tuần tự, throughput $= 1/\text{RTF}$. Ở chế độ concurrency, lab đo thêm requests/s và giây audio / giây đồng hồ thực của cả đợt.

### Percentile P50/P95/P99 {#percentiles}

Trung bình che giấu "đuôi" chậm. Sách SRE của Google cảnh báo: một dịch vụ có latency trung bình 100 ms vẫn có thể có 1% request mất 5 giây, và percentile 99 của một backend có thể trở thành trung vị của frontend khi frontend gọi nhiều backend [ref:sre-monitoring].

- **P50 (trung vị)**: một nửa số request nhanh hơn giá trị này.
- **P95**: 95% request nhanh hơn; 5% chậm nhất nằm trên.
- **P99**: 1% chậm nhất nằm trên.

Lab tính percentile bằng **nội suy tuyến tính** giữa hai giá trị liền kề trong mẫu đã sắp xếp: vị trí $k = (n-1)\,p$, giá trị $= s_{\lfloor k \rfloor} + (s_{\lceil k \rceil} - s_{\lfloor k \rfloor})(k - \lfloor k \rfloor)$ [ref:project-latency].

**Vì sao chỉ hiện P95 khi có ít nhất 20 mẫu?** Với $n$ mẫu, P95 mô tả "5% chậm nhất" — tức $0{,}05\,n$ mẫu. Với 20 mẫu, đó mới là **một** mẫu; ít hơn 20 thì P95 thực chất là nội suy giữa hai mẫu chậm nhất và gần như là giá trị lớn nhất, không phản ánh một phân phối. Tương tự P99 cần ít nhất 100 mẫu. Ngưỡng trong code: P50 cần ≥ 2, P95 cần ≥ 20, P99 cần ≥ 100 mẫu; luôn báo số mẫu `count`. Ví dụ phiên live B6 chỉ có 3 chunk nên báo "p95: N/A, chưa đủ 20 mẫu" [ref:project-report].

### Cold start và warm inference {#cold-warm}

- **Cold start**: lần chạy đầu tiên phải import thư viện, đọc checkpoint từ đĩa, chuyển trọng số lên GPU, khởi tạo CUDA. Rất chậm và chỉ xảy ra một lần mỗi lần nạp.
- **Warm inference**: các lần chạy sau khi mô hình đã nằm trong bộ nhớ.

Lab tách ba giai đoạn: **cold start** đo riêng (`load_s`, có thể bật "đo cold start" để unload rồi nạp lại), **warm-up runs** chạy nhưng không tính thống kê, và **lần đo** thật. Trộn cold start vào RTF sẽ làm mô hình lớn trông chậm vô lý với audio ngắn.

::: project Cold start đo được (run `984090bf`)
CPU fp32: 50,9 s — lần nạp đầu tiên trong process, gồm import NeMo (~10–30 s); các lần nạp sau 6–9 s. GPU fp32: 11,4 s (gồm CUDA warm-up). Báo cáo cũng ghi lần inference CUDA đầu tiên từng cấp phát ~4,7 GB trên GPU 4 GB, tràn sang RAM chia sẻ (WDDM) — sau khi thêm warm-up và `empty_cache` khi nạp, RTF audio dài giảm từ 0,054 xuống 0,0083 [ref:project-report].
:::

### Giám sát tài nguyên {#resource-monitoring}

`ResourceSampler` lấy mẫu mỗi 0,5 s bằng psutil và NVML, cộng một **mẫu cuối** khi dừng (psutil trả về trung bình kể từ lần gọi trước, nên run ngắn hơn 0,5 s vẫn có số liệu). VRAM peak lấy từ `torch.cuda.max_memory_allocated` [ref:project-runner].

| Chỉ số | Ý nghĩa | Cách đọc |
|---|---|---|
| Process CPU % | CPU mà **process backend** dùng | **100% = một logical core**; máy 16 luồng có thể lên tới 1600%. 764% ≈ 7,6 core |
| System CPU % | Toàn máy, 0–100% | Cho biết có tiến trình khác tranh tài nguyên không |
| RSS peak | RAM vật lý process đang giữ | Gồm trọng số mô hình nếu chạy CPU |
| VRAM peak (torch) | Bộ nhớ GPU PyTorch cấp phát tối đa | Không gồm overhead của CUDA context |
| GPU util | % thời gian GPU bận (NVML) | Không phải % năng lực tính toán |

::: warning Tài nguyên của provider cloud
Với Gemini hay Amazon Transcribe, CPU/RAM đo được chỉ là **client cục bộ** gửi request và chờ kết quả — không phải tài nguyên inference phía nhà cung cấp. Mỗi kết quả trong lab có trường `scope` ghi rõ điều này. Đừng kết luận "Gemini chỉ tốn 2% CPU".
:::

### Concurrency {#concurrency}

Concurrency là số yêu cầu được gửi **đồng thời**. Một instance mô hình xử lý tuần tự giống một quầy thu ngân: nhiều khách đến cùng lúc không làm quầy tính tiền nhanh hơn, chỉ làm hàng dài thêm. Muốn tăng throughput cần **batching** (gộp nhiều yêu cầu vào một lần chạy mô hình) hoặc **nhiều instance** (nhiều quầy).

Runner có ba chế độ: `sequential` (mặc định, các target chạy lần lượt — số tốc độ sạch nhất), `parallel` (mọi target chạy cùng lúc — đo **tranh chấp tài nguyên**, kết quả có cảnh báo `contention_warning` và không so được với tuần tự) và `concurrency` (mỗi target nhận N request đồng thời — đo throughput và hàng đợi) [ref:project-runner].

### Chi phí trên mỗi giờ audio {#cost}

Đơn vị chung để so sánh là **USD trên một giờ audio**.

**Cloud API** tính theo mức dùng:

$$
C_{\text{cloud/tháng}} = \text{giá mỗi giờ audio} \times \text{số giờ audio mỗi tháng}
$$

**Tự host** tính theo thời gian sở hữu hạ tầng, bất kể có dùng hay không:

$$
C_{\text{self/giờ audio}} = \frac{C_{\text{máy chủ/tháng}} + C_{\text{vận hành/tháng}}}{\text{số giờ audio xử lý mỗi tháng}}
$$

Năng lực tối đa của một worker tuần tự là $720 \text{ giờ/tháng} \times u / \text{RTF}$ giờ audio, với $u$ là mức sử dụng (utilization) thực tế. Chi phí tự host trên mỗi giờ audio giảm khi dùng nhiều — ngược với cloud, nơi đơn giá gần như cố định.

::: vendor Đơn giá cloud (xác minh 2026-12-09)
- **Amazon Transcribe** (ap-southeast-1, standard, theo `pricing.json` của dự án): batch 0,0001 USD/giây = **0,36 USD/giờ audio**; streaming 0,0001667 USD/giây ≈ **0,60 USD/giờ**. Tính theo bước 1 giây, không có mức tối thiểu; free tier 60 phút/tháng trong 12 tháng [ref:aws-transcribe-pricing] [ref:project-cost].
- **Gemini 3.5 Flash-Lite** (paid tier, standard): input (gồm audio) 0,30 USD / 1 triệu token, output (gồm thinking token) 2,50 USD / 1 triệu token [ref:gemini-pricing]; audio tính **32 token mỗi giây** (1 phút = 1.920 token) [ref:gemini-audio].

Giá thay đổi theo thời gian và khu vực — luôn kiểm tra lại trước khi đưa vào đề xuất.
:::

::: warning Tự host không có nghĩa là miễn phí
Parakeet không có phí API, nhưng vẫn tốn máy chủ (mua hoặc thuê), điện, giám sát, cập nhật bảo mật, sao lưu và thời gian kỹ sư. `cost.py` không bao giờ báo chi phí tự host bằng 0: nó tách "phí API = 0" khỏi "chi phí hạ tầng = do người dùng nhập" [ref:project-cost].
:::

## Ví dụ thực tế {#example}

### Tính WER/CER bằng tay và bằng công cụ {#example-wer}

Thử lại ví dụ ở trên với công cụ tính WER/CER: nhập reference `các em mở sách trang mười hai` và hypothesis `em mở sạch trang mười hai nhé`, kết quả phải là S=1, D=1, I=1, WER 42,86%.

```calculator
wer-cer
```

Đoạn Python tương đương, dùng jiwer (API `process_words` / `process_characters` của jiwer 3.x và 4.x [ref:jiwer-process]):

```python
import unicodedata
import jiwer

def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)

ref = nfc("các em mở sách trang mười hai")
hyp = nfc("em mở sạch trang mười hai nhé")

w = jiwer.process_words(ref, hyp)
c = jiwer.process_characters(ref, hyp)
print(f"S={w.substitutions} D={w.deletions} I={w.insertions} H={w.hits}")
print(f"WER={w.wer:.4f}  CER={c.cer:.4f}")   # WER=0.4286  CER=0.3103

# Từng đoạn căn chỉnh: equal / substitute / insert / delete
for chunk in w.alignments[0]:
    r = w.references[0][chunk.ref_start_idx:chunk.ref_end_idx]
    h = w.hypotheses[0][chunk.hyp_start_idx:chunk.hyp_end_idx]
    print(chunk.type, r, h)

# Bản trực quan dạng văn bản (visualize_alignment)
print(jiwer.visualize_alignment(w))

# WER mức corpus: truyền danh sách
refs = ["vâng", "các em mở sách trang mười hai"]
hyps = ["vâng ạ em hiểu rồi", "các em mở sách trang mười hai"]
print(jiwer.process_words(refs, hyps).wer)  # 0.5, không phải trung bình 2.0
```

::: note Khác biệt phiên bản jiwer
Dự án dùng jiwer 3.1.0. Từ jiwer 4.0, reference rỗng được chấp nhận với hành vi xác định (mọi từ của hypothesis là insertion); ở bản 3.x reference rỗng gây lỗi — `accuracy.py` tự kiểm tra trước và trả về N/A [ref:jiwer-docs]. Mặc định `wer_default` của jiwer chỉ gộp khoảng trắng, `strip` và tách theo khoảng trắng — **không** chuyển chữ thường hay bỏ dấu câu [ref:jiwer-transformations]; lab tự chuẩn hoá trước khi gọi jiwer.
:::

### Tính RTF và "nhanh hơn thời gian thực" {#example-rtf}

Số liệu B4 (run `200595e8`): audio VIVOS-long 1804,9 s.

| Target | Thời gian xử lý | RTF | Nhanh hơn thời gian thực |
|---|---|---|---|
| GPU fp32 | 15,0 s | $15{,}0 / 1804{,}9 \approx 0{,}0083$ | $\approx 120$ lần |
| CPU fp32 | 123,2 s | $123{,}2 / 1804{,}9 \approx 0{,}068$ | $\approx 14{,}7$ lần |

Nhập các giá trị này vào công cụ RTF để kiểm tra:

```calculator
rtf
```

### Tính chi phí mỗi giờ audio {#example-cost}

**Amazon Transcribe batch**: $0{,}0001 \times 3600 = 0{,}36$ USD/giờ; 100 giờ/tháng → 36 USD.

**Gemini 3.5 Flash-Lite (ước tính)**:

- Audio input: $3600 \times 32 = 115.200$ token → $115.200 / 10^6 \times 0{,}30 \approx 0{,}0346$ USD.
- Output: chưa đo được. `cost.py` giả định 1 token output cho mỗi 0,15 giây lời nói → $24.000$ token → $24.000/10^6 \times 2{,}50 = 0{,}06$ USD.
- Tổng ≈ 0,09–0,095 USD/giờ — khớp con số "~0,09 USD" trong báo cáo.

::: unverified Giới hạn của ước tính Gemini
Con số trên **chưa gồm** token văn bản của prompt gửi kèm mỗi request (chia chunk 10 giây → 360 request mỗi giờ audio), thinking token, và mật độ token output thật của tiếng Việt. Gemini chưa được chạy trong lab (không có API key), nên đây chỉ là ước tính.
:::

**Tự host**: chi phí phụ thuộc giá máy chủ của bạn. Công cụ dưới đây không có giá dựng sẵn — bạn nhập số giờ audio/tháng, đơn giá cloud, chi phí hạ tầng và mức sử dụng để thấy điểm hoà vốn. Điểm hoà vốn so với Transcribe batch là $C_{\text{hạ tầng/tháng}} / 0{,}36$ giờ audio mỗi tháng.

```calculator
cost
```

## Phân tích chuyên sâu {#deep-dive}

### Benchmark có thể tái lập {#reproducible}

Một benchmark có giá trị khi người khác chạy lại và ra kết quả tương đương. Lab lưu mỗi run trong `data/benchmarks/<run id>/` [ref:project-runner]:

| File | Nội dung |
|---|---|
| `configuration.json` | Targets, nguồn audio, số lần lặp, warm-up, chế độ, concurrency |
| `system-info.json` | CPU, số core, RAM, GPU, phiên bản thư viện (torch, NeMo, transformers, jiwer…) |
| `providers/<key>/runs.json` | Từng lần chạy: text, thời gian, tài nguyên, usage, chi phí |
| `results.json`, `metrics.csv`, `report.md` | Kết quả tổng hợp, bảng CSV, báo cáo Markdown kèm mục Method |

::: technical
Danh sách kiểm tra tái lập:

1. **Warm-up**: ít nhất 1 lần chạy không tính, để loại cold start, JIT, khởi tạo CUDA kernel, cache đĩa.
2. **Repeats**: nhiều lần đo trên cùng item để có phân phối latency (B1 dùng 3 repeats × 50 câu = 150 mẫu/target → đủ cho P95).
3. **Sequential**: một target tại một thời điểm, `MAX_INFERENCE_WORKERS=1`, chính sách một mô hình local trên GPU (`LOCAL_GPU_EXCLUSIVE=true`) — tránh hai mô hình chia nhau VRAM 4 GB khiến WDDM phân trang âm thầm.
4. **Đồng hồ đúng**: `time.perf_counter()`; với CUDA phải `synchronize()` trước khi dừng đồng hồ vì kernel GPU chạy bất đồng bộ.
5. **Ghi phiên bản**: driver GPU, torch/CUDA, thư viện mô hình, checkpoint, jiwer. Đổi jiwer từ 3.x sang 4.x có thể đổi hành vi với reference rỗng.
6. **Mô hình xác định**: với Parakeet (CTC greedy), các lần lặp cho cùng văn bản, nên WER tính trên mọi repeat bằng WER một lần. Mô hình LLM cloud có thể cho kết quả khác nhau mỗi lần; runner chấm **mọi** repeat để lộ ra độ dao động.
:::

### Thiết kế benchmark công bằng {#fair-design}

| Nguyên tắc | Vì sao |
|---|---|
| Cùng file audio đã chuẩn hoá 16 kHz mono cho mọi provider | Khác sample rate/codec là khác đầu vào |
| Cùng reference, cùng chế độ chuẩn hoá | Strict và normalized cho số khác nhau hoàn toàn |
| Dữ liệu chắc chắn chưa nằm trong tập huấn luyện | Tránh data contamination (bài học PhoWhisper) |
| Dữ liệu giống bài toán thật | VIVOS là giọng đọc sạch, lạc quan hơn lớp học |
| Tách cold start, warm-up, lần đo | Không phạt mô hình lớn vì thời gian nạp |
| Chạy tuần tự khi đo tốc độ | Chế độ parallel đo tranh chấp, không đo tốc độ sạch |
| Cùng chiến lược chunk khi so mô hình; đổi chunk khi so chiến lược | Một lần chỉ thay đổi một biến |
| Báo cáo số mẫu, phương pháp, phiên bản | Người đọc biết độ tin cậy |
| Báo cả thất bại | Request lỗi (429, timeout) là một phần chất lượng dịch vụ |

### Đánh giá nhiều mô hình trên cùng một audio {#same-audio}

Trên màn hình [So sánh hiệu năng](/benchmark), quy trình là: chọn **một** nguồn (file upload, bản ghi âm, hoặc dataset), dán **Văn bản chuẩn**, thêm nhiều công nghệ bằng "Thêm công nghệ", rồi "Chạy so sánh". Kết quả hiển thị bảng tổng quan và **so sánh transcript** với lỗi được tô màu theo căn chỉnh từ (`alignment_html_safe` trả về các đoạn `equal/substitute/insert/delete` ở chế độ normalized). Khi phân tích ngoài ứng dụng, `jiwer.visualize_alignment` và `jiwer.collect_error_counts` cho bản căn chỉnh dạng văn bản và thống kê từ hay bị thay, thêm, bỏ nhất [ref:jiwer-alignment].

Cách đọc bảng kết quả theo thứ tự:

1. **Status, successful/failed**: target nào lỗi? Lỗi gì?
2. **WER normalized** (so sánh chính), rồi **WER strict** (nếu sản phẩm cần chữ hoa/dấu câu).
3. **S/D/I**: deletions cao → mất chữ (thường ở ranh giới chunk); insertions cao → mô hình "bịa" hoặc ghép chunk bị lặp.
4. **RTF** và **latency p50/p95** kèm số mẫu.
5. **Tài nguyên**: VRAM peak có vừa GPU dự kiến? Process CPU bao nhiêu core?
6. **Chi phí / giờ audio**: cloud theo usage thật; tự host xem tab "Ước tính chi phí".

### Phân tích dữ liệu thực tế của dự án {#project-data}

Mọi số dưới đây lấy nguyên văn từ `docs/BENCHMARK_REPORT.md` (đo ngày 2026-12-09, laptop Ryzen 7 5800H 8C/16T, RAM 27,9 GB, RTX 3050 Ti Laptop 4 GB, Windows 11, chế độ sequential, 1 inference worker) [ref:project-report].

::: project B1 — Parakeet CPU vs GPU và precision (VIVOS-50, 3 repeats + 1 warm-up, 150 mẫu/target, run `984090bf`)
| Target | WER | CER | RTF | Latency mean / p50 / p95 (s) | CPU process avg | VRAM peak |
|---|---|---|---|---|---|---|
| CPU fp32 | 5,76% | 2,78% | 0,151 | 0,644 / 0,594 / 0,968 | 764% | — |
| GPU fp32 | 5,76% | 2,78% | 0,034 | 0,147 / 0,140 / 0,158 | 771% | 2,37 GB |
| GPU fp16 (autocast) | 8,80% | 6,23% | 0,037 | 0,157 / 0,141 / 0,219 | 754% | 2,34 GB |
:::

Đọc bảng:

- **CPU và GPU fp32 cho cùng WER** (5,76%) — đúng như kỳ vọng với cùng trọng số fp32 và giải mã greedy; chỉ tốc độ khác. GPU nhanh hơn CPU khoảng 4,4 lần theo RTF.
- **fp16 autocast vừa không nhanh hơn vừa tệ hơn**: WER 5,76% → 8,80%, deletions 21 → 78. Khoảng cách p95 rộng hơn (0,219 so với 0,158 s). Khuyến nghị: không dùng fp16 autocast cho Parakeet.
- **Process CPU vẫn ~7,6 core ở chế độ GPU**. Báo cáo không phân tích nguyên nhân; đừng suy ra GPU "rảnh". Đây là ví dụ vì sao cần đo tài nguyên thay vì giả định.
- P95 được tính vì có 150 mẫu ≥ 20.

::: project B5 — Chiến lược chia chunk (VIVOS-long 30 phút, GPU, run `833a2770`)
| Chunking | WER | S / D / I | RTF |
|---|---|---|---|
| Fixed 10 s (kiểu Phase-1 Trí Đức) | 11,58% | 307 / 188 / 56 | 0,013 |
| Overlap 10 s / 2 s | 9,96% | 282 / 146 / 46 | 0,017 |
| VAD 10 s (cắt tại khoảng lặng) | 7,84% | 249 / 80 / 44 | 0,016 |
| Full file (provider tự chia ~30 s theo lặng) | 9,18% | 292 / 85 / 60 | 0,008 |
:::

Đây là phát hiện quan trọng nhất cho Trí Đức: **cùng mô hình, chỉ đổi cách cắt**, WER giảm từ 11,58% xuống 7,84% (~48% tương đối so với cắt cứng). Phân rã S/D/I chỉ ra nguyên nhân: deletions giảm từ 188 xuống 80 — cắt cứng làm mất chữ ở ranh giới chunk. Giới hạn: VIVOS-long có khoảng lặng 0,4 s nhân tạo giữa các câu nên VAD có lợi thế; hội thoại tự nhiên ít khoảng lặng rõ ràng hơn. Ngoài ra WER của VIVOS-long (9,18% full file) cao hơn VIVOS-50 (5,76%) vì là tập câu khác và audio được ghép dài — không so trực tiếp hai con số này.

::: project B8 — Concurrency (VIVOS-20, CPU, 4 request đồng thời, runs `b5605240`, `92b1074b`)
Throughput 8,30 và 7,59 giây audio/giây; latency mỗi request mean 1,84 / 2,02 s, p95 2,31 / 2,50 s; 80/80 output giống hệt chạy tuần tự (WER 10,61% trên 20 câu đầu — tập khác VIVOS-50). Báo cáo so với throughput tuần tự ≈ 6,6 giây audio/giây (từ RTF 0,151 của B1).
:::

Cách đọc cẩn thận: throughput đồng thời (7,6–8,3) chỉ cao hơn một chút so với ~6,6 tuần tự, trong khi latency mỗi request tăng lên ~1,8–2,0 s so với 0,644 s trung bình ở B1. Hai con số tuần tự và đồng thời đến từ **tập câu khác nhau** (VIVOS-50 và VIVOS-20), nên chênh lệch nhỏ về throughput không đủ để kết luận có tăng tốc thật. Kết luận của báo cáo vẫn đứng vững: một instance mô hình chủ yếu xếp hàng các request; muốn tăng throughput cần batching hoặc nhiều instance.

::: warning Những gì chưa đo
Gemini và Amazon Transcribe **chưa được benchmark** (không có credentials) — mọi so sánh chất lượng với chúng đều chưa có. PhoWhisper 0,64% nghi rò rỉ dữ liệu, không dùng để xếp hạng. VIVOS là giọng đọc sạch, một người nói — kết quả lạc quan so với lớp học thật. Strict WER (~22–27%) cao chủ yếu vì reference VIVOS không có chữ hoa và dấu câu; dùng normalized WER để so sánh. Audio 60 phút, nhiều phiên live song song, Docker và WSL2 chưa được kiểm chứng [ref:project-report].
:::

## Ưu điểm {#advantages}

- **Khách quan và so sánh được**: cùng audio, cùng reference, cùng cách chấm — con số có ý nghĩa khi đặt cạnh nhau.
- **Chẩn đoán được nguyên nhân**: S/D/I, percentile, tài nguyên chỉ ra *vì sao* một cấu hình tệ hơn (ví dụ deletions ở ranh giới chunk).
- **Gắn chất lượng với chi phí**: RTF đo được → năng lực máy chủ → chi phí mỗi giờ audio → so sánh với cloud.
- **Tái lập và kiểm toán được**: cấu hình, phiên bản, dữ liệu thô được lưu theo run ID.

## Hạn chế {#limitations}

- **WER coi mọi lỗi như nhau**: sai "không" thành "có" (đổi nghĩa) bị tính giống sai "ạ" thành "à". WER không đo được mức độ ảnh hưởng ngữ nghĩa.
- **Phụ thuộc chất lượng reference**: reference sai hoặc thiếu nhất quán (viết số "12" hay "mười hai") làm WER sai lệch.
- **Dataset không đại diện**: tập đọc sạch cho kết quả lạc quan; cần dữ liệu lớp học thật (nhiều người, ồn, xen tiếng Anh) có đồng ý của người nói.
- **Tốc độ phụ thuộc máy**: RTF trên laptop RTX 3050 Ti không chuyển thẳng sang GPU máy chủ.
- **DER phụ thuộc collar và RTTM**: không có RTTM do người đánh dấu thì DER chỉ là gần đúng.
- **Cloud có độ biến thiên**: mô hình LLM không xác định, rate limit và mạng làm kết quả mỗi lần chạy khác nhau.

## Hiểu nhầm phổ biến {#misconceptions}

| Hiểu nhầm | Thực tế |
|---|---|
| "WER 10% nghĩa là chính xác 90%" | WER gồm insertions; $1 - \text{WER}$ không phải độ chính xác và có thể âm |
| "WER không thể quá 100%" | Insertions không bị giới hạn; WER 400% là có thể |
| "RTF thấp nghĩa là live có độ trễ thấp" | Live chia chunk phải chờ hết chunk; độ trễ ≈ độ dài chunk + thời gian xử lý |
| "Tự host là miễn phí" | Không có phí API nhưng có máy chủ, điện, vận hành |
| "Mô hình đạt WER thấp hơn số công bố là mô hình tốt" | Có thể là data contamination |
| "Chạy song song các mô hình để benchmark nhanh hơn" | Chế độ parallel đo tranh chấp, số tốc độ không so được |
| "Trung bình latency là đủ" | Người dùng cảm nhận đuôi chậm; cần P95/P99 với đủ mẫu |
| "Cloud chỉ tốn 2% CPU" | Đó là CPU của client cục bộ, không phải của nhà cung cấp |

### Những lỗi benchmark phổ biến {#common-mistakes}

1. So WER strict của mô hình này với WER normalized của mô hình khác.
2. Dùng output của một mô hình làm reference.
3. Tính cold start vào RTF, hoặc không có warm-up.
4. Báo P95 từ 5 mẫu.
5. Gộp WER bằng trung bình từng câu thay vì mức corpus mà không nói rõ.
6. Chạy benchmark khi trình duyệt, IDE hay mô hình khác đang chiếm GPU.
7. Không ghi phiên bản thư viện, driver, checkpoint.
8. Thay đổi nhiều biến cùng lúc (mô hình *và* cách cắt chunk) rồi quy kết quả cho một biến.
9. Bỏ qua các request lỗi khi tính chất lượng dịch vụ cloud.
10. Gửi audio học sinh lên cloud để benchmark khi chưa có sự đồng ý.

## Ứng dụng trong Speech AI Benchmark Lab {#in-this-lab}

- **[So sánh hiệu năng](/benchmark)**: bốn bước Dữ liệu đầu vào → Văn bản chuẩn → Công nghệ cần so sánh → Cài đặt nâng cao (repeats, warm-up runs, chế độ sequential/parallel/concurrency, đo cold start). Nút "+ Trí Đức Phase-1 style (Gemini, 10 s chunks)" thêm target Gemini cắt cứng 10 giây để tái tạo gần đúng baseline giai đoạn 1. Target cloud luôn yêu cầu xác nhận chi phí trước khi chạy.
- **Chi tiết kỹ thuật** trên kết quả: WER/CER strict và normalized, S/D/I, RTF, latency kèm số mẫu, CPU/RAM/GPU/VRAM, cold start.
- **Tab "Ước tính chi phí"**: so sánh chi phí tháng giữa cloud và tự host từ RTF đo được.
- **[Lịch sử thử nghiệm](/history)**: chọn từ 2 run trở lên để so sánh, export JSON/CSV/MD/TXT.
- **[Nhận diện file ghi âm](/file)**: dán văn bản chuẩn tuỳ chọn để có WER/CER cho một file.
- **[Phân đoạn người nói](/diarization)**: DER khi có RTTM tham chiếu.
- **[Công cụ tính toán](/knowledge/tools)**: `wer-cer`, `rtf`, `cost`, `concurrency`.

Đọc tiếp: [Thiết kế hệ thống AI thực tế](/knowledge/system-design) dùng các số đo trong chương này để phân tích lựa chọn kiến trúc cho Trí Đức; [Nhận diện thời gian thực](/knowledge/realtime-speech) giải thích chunk, VAD và độ trễ live; hướng dẫn thao tác chi tiết ở [User Guide — Benchmark](/guide/benchmark).
