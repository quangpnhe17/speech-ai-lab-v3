---
title: Google Gemini và AI đa phương thức
description: Gemini xử lý audio thế nào, nhận diện bằng prompt khác ASR chuyên dụng ra sao, token audio, structured output, tóm tắt, ảo giác, rate limit, chi phí, vòng đời model và quyền riêng tư — kèm trạng thái chưa kiểm thử trong dự án.
---

## Tổng quan {#overview}

**Gemini** là họ mô hình ngôn ngữ lớn (LLM — Large Language Model) **đa phương thức** của Google: một mô hình nhận cùng lúc văn bản, hình ảnh, video, PDF và **audio**, rồi trả lời bằng văn bản. Trong Speech AI Benchmark Lab, Gemini được dùng cho hai việc:

1. **Nhận diện giọng nói bằng prompt**: gửi audio kèm lời dặn "hãy chép lại chính xác" và nhận về transcript.
2. **Tóm tắt nội dung**: gửi transcript và nhận về bản tóm tắt có cấu trúc (chủ đề, ý chính, kết luận…).

Model mặc định của dự án là `gemini-3.5-flash-lite` cho cả hai việc (`GEMINI_STT_MODEL`, `GEMINI_SUMMARY_MODEL`) [ref:config].

::: warning Trạng thái thật của tích hợp Gemini (2026-12-09)
Tích hợp Gemini **đã được viết nhưng chưa từng được kiểm thử với API thật**, vì dự án không có `GEMINI_API_KEY`. Trong `docs/BENCHMARK_REPORT.md`, các hạng mục Gemini (chunk 10 s kiểu Phase-1, full file, tóm tắt) đều ở trạng thái **BLOCKED** [ref:bench-report]. **Không có bất kỳ số đo WER, RTF, độ trễ hay chi phí thực tế nào của Gemini** trong dự án. Mọi con số Gemini trong bài này là thông tin nhà cung cấp hoặc ước tính có ghi rõ giả định.
:::

## Công nghệ giải quyết vấn đề gì? {#problem}

Một hệ thống ASR chuyên dụng (như Parakeet hay Amazon Transcribe) chỉ làm một việc: biến lời nói thành chữ. Muốn tóm tắt, dịch, trả lời câu hỏi về buổi học, bạn phải ghép thêm các mô hình khác.

LLM đa phương thức hứa hẹn **một mô hình cho nhiều việc**: cùng một lời gọi API có thể chép lời, tóm tắt, dịch, phân biệt người nói, nhận ra cảm xúc hay âm thanh không phải lời nói. Trang tài liệu audio của Gemini liệt kê: mô tả/tóm tắt/hỏi đáp về audio, chép lời và dịch, phân đoạn người nói, nhận diện cảm xúc, phân tích theo mốc thời gian, nhận ra âm thanh không phải lời nói [ref:gemini-audio].

Đổi lại, đầu ra là **văn bản do mô hình sinh ra** chứ không phải kết quả "đọc" từng âm thanh — và đó là gốc rễ của phần lớn rủi ro được phân tích trong chương này.

## Giải thích đơn giản {#simple}

::: basic
Hãy so sánh hai người:

- **Thư ký tốc ký** (ASR chuyên dụng): nghe đến đâu gõ đến đó, gõ đúng từng âm nghe được, ghi chính xác thời điểm. Không bình luận, không tóm tắt.
- **Trợ lý thông minh** (Gemini): nghe cả đoạn, *hiểu* nội dung, rồi làm theo yêu cầu của bạn — chép lại, tóm tắt, dịch, trả lời câu hỏi. Rất linh hoạt, nhưng đôi khi "viết lại cho hay hơn", bỏ những từ ấp úng, hoặc tệ hơn là **thêm câu không có thật**.

Khi bạn nhờ Gemini "chép lại chính xác", bạn đang **giao việc cho trợ lý bằng lời dặn** (prompt). Chất lượng phụ thuộc vào lời dặn đó và vào việc mô hình có làm đúng lời dặn hay không.

Một số khái niệm sẽ gặp:

- **Token**: đơn vị mà Gemini "đếm" khi đọc và viết. Mỗi giây audio được tính là 32 token. Bạn trả tiền theo số token.
- **Context window** (cửa sổ ngữ cảnh): lượng tối đa mô hình đọc được trong một lần.
- **Rate limit** (giới hạn tốc độ): số lần gọi / số token tối đa mỗi phút hoặc mỗi ngày.
- **Hallucination** (ảo giác): mô hình viết ra nội dung không có trong audio.
:::

## Kiến trúc {#architecture}

### LLM đa phương thức {#multimodal-llm}

```mermaid
flowchart LR
  A["Audio WAV 16 kHz"] --> B["Gemini API: downsample, gộp về mono"]
  B --> C["Token audio: 32 token mỗi giây"]
  P["Prompt văn bản"] --> D["Token văn bản"]
  C --> E["Một chuỗi ngữ cảnh chung"]
  D --> E
  E --> F["LLM sinh văn bản từng token"]
  F --> G["Transcript, tóm tắt hoặc JSON"]
```

::: technical
Khác với Whisper — nơi decoder chỉ được huấn luyện để sinh transcript — một LLM đa phương thức đưa biểu diễn của audio vào **cùng chuỗi ngữ cảnh** với văn bản, rồi sinh câu trả lời tự hồi quy như với mọi câu hỏi văn bản khác. Vì vậy "chép lời" chỉ là **một trong vô số nhiệm vụ** mô hình có thể làm theo prompt; không có cơ chế nào buộc đầu ra phải căn chỉnh với từng frame âm thanh như CTC.

Tài liệu công khai mà dự án mở được mô tả **giao diện** (token audio, giới hạn, giá) chứ không mô tả kiến trúc bên trong của `gemini-3.5-flash-lite` (bộ mã hóa audio, số tham số, cách huấn luyện). Sơ đồ trên chỉ minh họa luồng dữ liệu ở mức khái niệm.
:::

### Token audio {#audio-tokens}

::: vendor Theo tài liệu Audio understanding (mở ngày 2026-12-09)
- Mỗi giây audio = **32 token** (1.920 token/phút) [ref:gemini-audio] [ref:gemini-tokens].
- Tối đa **9,5 giờ** audio trong một prompt [ref:gemini-audio].
- Request inline tối đa **20 MB** tổng cộng (prompt + mọi file); file lớn hơn hoặc dùng lại nhiều lần nên tải qua **Files API** [ref:gemini-audio].
- Định dạng hỗ trợ gồm WAV, MP3, AIFF, AAC, OGG, FLAC, M4A, Opus, WebM… [ref:gemini-audio].
- Audio được downsample về độ phân giải 16 Kbps và **audio nhiều kênh được gộp thành một kênh (mono)** [ref:gemini-audio].
- Có thể cắt đoạn bằng `start_offset` / `end_offset`; chỉ tính token cho phần được cắt [ref:gemini-audio].
:::

::: technical
Hệ quả cho bài toán của dự án:

$$\text{token}_{\text{audio}} = 32 \times t_{\text{giây}}$$

| Độ dài audio | Token audio | Ghi chú |
|---|---|---|
| Chunk 10 s (live mặc định) | 320 | Cộng thêm token prompt mỗi request |
| 1 phút | 1.920 | |
| 1 giờ | 115.200 | |
| 9,1 giờ | 1.048.576 | Bằng giới hạn input của `gemini-3.5-flash-lite` |
| 9,5 giờ | 1.094.400 | Giới hạn trên trang audio — **vượt** giới hạn input của model |

Hai giới hạn này không khớp nhau: theo trang model, input của `gemini-3.5-flash-lite` là 1.048.576 token [ref:gemini-flash-lite], tương đương khoảng 32.768 s ≈ 9,1 giờ audio (chưa tính prompt). Giới hạn nào thực sự áp dụng cho model này **chưa được kiểm chứng**; với audio lớp học (thường dưới 2 giờ) điều này không phải là vấn đề.

Việc **gộp về mono** có ý nghĩa thực tế: bản ghi hội thoại 2 người mỗi người một kênh stereo (như dữ liệu diarization B7 của dự án) sẽ mất thông tin tách kênh khi gửi nguyên file cho Gemini.
:::

### Context window và giới hạn đầu ra {#context-window}

::: vendor gemini-3.5-flash-lite (trang model, mở ngày 2026-12-09)
| Thuộc tính | Giá trị |
|---|---|
| Input | Văn bản, hình ảnh, video, audio, PDF |
| Output | Văn bản |
| Giới hạn token input | 1.048.576 |
| Giới hạn token output | 65.536 |
| Structured outputs / Thinking / Function calling / Caching / Batch API | Hỗ trợ |
| Live API / Sinh audio | Không hỗ trợ |
| Phiên bản | Stable `gemini-3.5-flash-lite`, cập nhật gần nhất tháng 7/2026 |

[ref:gemini-flash-lite]. Với các model Gemini 3 và 2.5, ngân sách input và output là riêng biệt [ref:gemini-tokens].
:::

:::: technical
Với nhận diện, giới hạn **output** quan trọng hơn input: transcript của cả file phải nằm gọn trong 65.536 token. Hàm `monthly_scenario` của dự án giả định khoảng 1 token output cho mỗi 0,15 s lời nói, tức ~24.000 token/giờ [ref:cost-service]. Theo giả định đó, một request chứa khoảng 2,7 giờ lời nói liên tục đã chạm giới hạn output. Nếu model có "thinking" thì token suy nghĩ cũng tiêu vào ngân sách output và được tính tiền như output [ref:gemini-pricing].

::: unverified
Tỉ lệ ~6,7 token output/giây lời nói là **giả định trong code** (`cost.py`), chưa đo trên tiếng Việt. Tài liệu Google chỉ nói một token xấp xỉ 4 ký tự với mô hình Gemini [ref:gemini-tokens] — quy tắc này được nêu chung, tiếng Việt có dấu có thể tách thành nhiều token hơn.
:::
::::

## Cơ chế hoạt động {#how-it-works}

### Nhận diện bằng prompt trong dự án {#prompt-transcription}

Toàn bộ logic nằm trong `backend/app/providers/stt/gemini.py` [ref:gemini-provider]. Prompt mặc định:

```python
BASELINE_PROMPT = (
    "Bạn là hệ thống chuyển giọng nói thành văn bản tiếng Việt. Hãy chép lại CHÍNH XÁC nội dung "
    "được nói trong đoạn audio, giữ nguyên từ ngữ (kể cả từ tiếng Anh xen kẽ), có dấu câu. "
    "Không tóm tắt, không giải thích, không thêm nội dung không có trong audio. "
    "Nếu audio không có lời nói, trả về chuỗi rỗng."
)
```

::: note Prompt là bản dựng lại
Chú thích đầu file ghi rõ: prompt và model gốc của Phase-1 (Trí Đức) **không có trong workspace**, nên prompt trên là bản dựng lại và kết quả phải được gắn nhãn "approximate baseline", không phải tái hiện chính xác Phase-1 [ref:gemini-provider].
:::

Luồng một request:

```mermaid
sequenceDiagram
  participant L as Lab backend
  participant G as Gemini API
  L->>L: float_to_wav_bytes: PCM16 mono WAV
  alt Audio nhỏ hơn hoặc bằng 9 phút
    L->>G: generate_content(prompt, audio inline)
  else Audio dài hơn 9 phút
    L->>G: files.upload(wav)
    L->>G: generate_content(prompt, file)
    L->>G: files.delete (luôn chạy, kể cả khi lỗi)
  end
  alt 408, 429, 5xx hoặc timeout
    G-->>L: lỗi
    L->>L: chờ min(30, 2^n + ngẫu nhiên) giây, thử lại tối đa GEMINI_MAX_RETRIES lần
  end
  G-->>L: text + usage_metadata
  L->>L: _to_result: text, segments, usage, retries
```

::: technical
**Chọn inline hay Files API.** `transcription.py` chuyển sang Files API khi audio dài hơn 9 phút [ref:transcription-service]; trong provider còn một chốt an toàn 19 MB [ref:gemini-provider]. Kiểm tra bằng số: WAV PCM16 mono 16 kHz là $16000 \times 2 = 32.000$ byte/giây, nên 9 phút ≈ 17,3 MB, và 19 MiB ≈ 622 s — dưới giới hạn 20 MB của request inline [ref:gemini-audio].

**Cấu hình sinh.** `temperature=0.0` để giảm tính ngẫu nhiên. "Thinking" chỉ bị tắt (`thinking_budget=0`) khi tên model chứa `2.5-flash`; với `gemini-3.5-flash-lite` mặc định, code **không** đặt cấu hình thinking [ref:gemini-provider]. Model này hỗ trợ thinking [ref:gemini-flash-lite]; nó có "suy nghĩ" theo mặc định hay không và tốn bao nhiêu token thì chưa đo — nhưng `usage` đã ghi `thinking_tokens` nên một lần benchmark thật sẽ trả lời được.

**Phân tích kết quả** (`_to_result`):

```python
text = (getattr(resp, "text", None) or "").strip()
if json_mode and text:
    try:
        data = json.loads(text)
        segments = [{"start": float(s["start"]), "end": float(s["end"]), "text": s["text"].strip(),
                     "timestamp_source": "llm_estimate"} for s in data.get("segments", [])]
        text = " ".join(s["text"] for s in segments)
    except (ValueError, KeyError, TypeError):
        segments = []
```

- Chế độ mặc định: lấy nguyên văn bản; timestamp là biên của chunk (chính xác theo chunk).
- Chế độ `llm_timestamps`: yêu cầu JSON có `segments[start, end, text]`; mốc thời gian được gắn nhãn `llm_estimate` vì đó là **ước lượng của LLM**, không phải căn chỉnh âm học.
- JSON hỏng thì không làm sập request: giữ văn bản thô, bỏ segments.
- `usage` ghi `api_calls = 1 + retries`, `audio_seconds`, và các trường token từ `usage_metadata` (input, output, thinking, total, và token theo từng modality) [ref:gemini-provider].
:::

### Structured output {#structured-output}

::: vendor Theo trang Structured output (mở ngày 2026-12-09)
- Cung cấp một JSON Schema (hỗ trợ một tập con: `string`, `number`, `integer`, `boolean`, `object`, `array`, `null`; `properties`, `required`, `enum`, `minimum`/`maximum`, `items`, `minItems`/`maxItems`, `$ref`…) và model trả về JSON đúng cú pháp [ref:gemini-structured].
- Một số từ khóa bị **lặng lẽ bỏ qua** (ví dụ `minLength`, `maxLength`, `uniqueItems`); schema quá phức tạp có thể bị từ chối với `400 INVALID_ARGUMENT` [ref:gemini-structured].
- Đầu ra đúng schema vẫn có thể **sai về ngữ nghĩa** — tài liệu khuyên luôn kiểm tra giá trị trong ứng dụng, ví dụ bằng Pydantic `model_validate_json()` [ref:gemini-structured].
:::

::: unverified
Trang tài liệu hiện tại mô tả structured output qua **Interactions API** (tham số `response_format`). Dự án dùng `generate_content` của SDK `google-genai` với `response_mime_type="application/json"` và `response_schema` — tham số này **không được mô tả** trên trang đã mở, giống như ghi chú trong `docs/AI_MODEL_RESEARCH.md` [ref:model-research]. Vì chưa có API key nên cũng chưa chạy thử. Tương tự, tên trường `usage_metadata` mà code đọc (`prompt_token_count`, `candidates_token_count`…) khác tên trường trên trang token hiện tại [ref:gemini-tokens].
:::

### Tóm tắt nội dung {#summarization}

```mermaid
flowchart TD
  T["Transcript"] --> C{"Dài hơn 60.000 ký tự?"}
  C -->|"Không"| D["Gọi trực tiếp: structured call"]
  C -->|"Có"| S["Chia đoạn khoảng 20.000 ký tự theo câu"]
  S --> M["Map: mỗi đoạn thành ghi chú gạch đầu dòng"]
  M --> R["Reduce: gộp ghi chú thành structured call"]
  D --> V["Kiểm tra bằng Pydantic MeetingSummary"]
  R --> V
  V -->|"Hợp lệ"| O["Lưu summary + prompt + model + usage + latency"]
  V -->|"Không hợp lệ"| X["Lỗi invalid_model_output, HTTP 502"]
```

::: technical
`summarizers.py` định nghĩa schema bằng Pydantic [ref:summarizers]:

```python
class MeetingSummary(BaseModel):
    topic: str
    overview: str
    key_points: list[str] = Field(default_factory=list)
    differing_opinions: list[str] = Field(default_factory=list)
    agreements: list[str] = Field(default_factory=list)
    conclusion: str = Field(default="")
    next_actions: list[str] = Field(default_factory=list)
    open_issues: list[str] = Field(default_factory=list)
```

(Rút gọn: bỏ phần `description` của từng `Field`.) Quy trình kiểm tra có **hai lớp**:

1. Truyền chính class `MeetingSummary` làm `response_schema`, `temperature=0.2`, kèm system prompt "Chỉ sử dụng thông tin CÓ TRONG transcript… Nếu một mục không có trong transcript thì để danh sách rỗng hoặc chuỗi rỗng… không sửa nghĩa của câu" [ref:summarizers].
2. Nếu SDK trả về `resp.parsed` là một `MeetingSummary` thì dùng luôn; nếu không, `_parse_summary` tìm khối `{...}` đầu tiên trong văn bản, `json.loads` rồi `MeetingSummary.model_validate`. Thất bại ở bất kỳ bước nào → `AppError` mã `invalid_model_output` (HTTP 502) kèm 500 ký tự đầu của đầu ra thô để điều tra [ref:summarizers].

Transcript gốc **không bao giờ bị sửa**; bản tóm tắt được lưu riêng cùng prompt, model, độ trễ, token và chi phí. Lưu ý quan trọng: schema chỉ bảo đảm **hình dạng** dữ liệu. Một mục `agreements` hợp lệ về kiểu vẫn có thể chứa một "thỏa thuận" mà không ai nói ra — đó là lý do system prompt nhấn mạnh "không suy đoán" và người dùng vẫn phải đọc lại.
:::

## Ví dụ thực tế {#example}

### Ước tính chi phí một giờ audio {#cost-example}

::: vendor Giá gemini-3.5-flash-lite, paid tier, Standard (trang Pricing, mở ngày 2026-12-09)
| Hạng mục | Giá trên 1 triệu token |
|---|---|
| Input (văn bản, hình ảnh, video, audio) | 0,30 USD |
| Output (bao gồm thinking) | 2,50 USD |
| Batch: input / output | 0,15 USD / 1,25 USD |
| Context caching | 0,03 USD + 1,00 USD / 1 triệu token / giờ lưu trữ |

Free tier: input và output "Free of charge"; dữ liệu free tier **được dùng để cải thiện sản phẩm**, paid tier thì không [ref:gemini-pricing]. Giá có thể thay đổi — kiểm tra lại trước khi đưa vào đề xuất.
:::

Tính cho 1 giờ audio, chế độ chunk 10 s:

| Thành phần | Cách tính | Chi phí |
|---|---|---|
| Token audio | $3600 \times 32 = 115.200$ token × 0,30 USD / 1M | 0,0346 USD |
| Token output | Giả định của `cost.py`: $3600 / 0{,}15 = 24.000$ token × 2,50 USD / 1M | 0,0600 USD |
| **Tổng theo `cost.py`** | | **≈ 0,095 USD / giờ** |
| Token prompt (không có trong `monthly_scenario`) | 360 request × ~100 token (giả định) × 0,30 USD / 1M | ≈ 0,011 USD |
| Thinking (nếu có) | Tính như output | Chưa biết |

Con số ~0,09 USD/giờ trong mục 4 của `BENCHMARK_REPORT.md` chính là phép tính này; báo cáo ghi rõ đây chỉ là **ước tính** vì token output thực tế chưa đo được [ref:bench-report]. Đối chiếu với Amazon Transcribe batch 0,36 USD/giờ trong cùng bảng — lưu ý so sánh giá chỉ có ý nghĩa khi đã biết chất lượng của từng lựa chọn trên audio thật.

```calculator
cost
```

Bạn có thể nhập đơn giá theo giờ audio (ví dụ 0,095) vào máy tính trên để xem chi phí hàng tháng; máy tính không có giá dựng sẵn.

### Gửi chunk 10 giây {#chunk-example}

Một chunk 10 s WAV PCM16 mono 16 kHz nặng $10 \times 32.000 = 320.000$ byte ≈ 0,32 MB, tương ứng 320 token audio. Dùng máy tính dưới đây để kiểm tra kích thước với các cấu hình khác:

```calculator
audio-size
```

## Phân tích chuyên sâu {#deep-dive}

### Ảo giác khi chép lời {#hallucination}

::: basic
Với ASR chuyên dụng, lỗi thường "nhìn thấy được": một từ sai âm, một từ bị mất. Với LLM, lỗi có thể **trông như văn bản hoàn hảo**: câu trôi chảy, đúng ngữ pháp — nhưng khác với điều người nói. Với biên bản lớp học hay cuộc họp, một câu "kết luận" bị thêm vào có thể nguy hiểm hơn mười lỗi chính tả.
:::

::: technical
Các dạng lỗi đặc thù khi dùng LLM làm ASR (rủi ro chung của mô hình sinh, chưa đo trên Gemini trong dự án):

| Dạng lỗi | Ví dụ | Ảnh hưởng tới WER |
|---|---|---|
| Diễn đạt lại (paraphrase) | Gom câu ấp úng thành câu gọn | Tăng S/D, nhưng văn bản "đẹp" |
| Chuẩn hóa | "hai mươi" thành "20" | Tăng lỗi nếu reference viết bằng chữ |
| Dịch nhầm | Từ tiếng Anh xen kẽ bị dịch sang tiếng Việt | Tăng S |
| Ảo giác trên khoảng lặng/ồn | Sinh câu khi không có lời | Tăng I |
| Bình luận thừa | "Đây là nội dung đoạn audio: …" | Tăng I |
| Bỏ sót | Bỏ đoạn lặp lại hoặc khó nghe | Tăng D |
| Cắt cụt | Chạm giới hạn output với file dài | Tăng D ở cuối |
| Timestamp ước lượng | Mốc thời gian JSON lệch so với audio | Không thuộc WER, nhưng sai SRT |

Biện pháp trong code: `temperature=0.0`; prompt cấm tóm tắt/giải thích/thêm nội dung và yêu cầu chuỗi rỗng khi không có lời nói; timestamp mặc định là biên chunk; timestamp LLM được gắn nhãn `llm_estimate`; capability của provider ghi rõ "Output is generative: may paraphrase/hallucinate" [ref:gemini-provider]. Không biện pháp nào trong số này **bảo đảm** đầu ra trung thực; chỉ benchmark với reference mới đo được mức độ.
:::

### Độ trễ API {#latency}

::: technical
Độ trễ của một request cloud gồm nhiều thành phần mà mô hình local không có:

$$T_{\text{request}} = T_{\text{upload}} + T_{\text{hàng đợi}} + T_{\text{xử lý input}} + N_{\text{out}} \times T_{\text{token}} + T_{\text{mạng}}$$

- $T_{\text{upload}}$: 0,32 MB mỗi chunk 10 s; với Files API còn thêm một lời gọi upload và một lời gọi delete (code cộng thêm 2 vào `api_calls`) [ref:gemini-provider].
- $N_{\text{out}} \times T_{\text{token}}$: đầu ra sinh tuần tự, giống decoder của Whisper — transcript càng dài càng chậm.
- Timeout của mỗi lần gọi: `GEMINI_TIMEOUT_SECONDS` = 120 s [ref:config].

Ở chế độ live chunk 10 s, chữ của mỗi chunk xuất hiện sau khoảng `chunk_seconds` + $T_{\text{request}}$. Dự án **chưa đo** $T_{\text{request}}$ của Gemini. `gemini-3.5-flash-lite` không hỗ trợ Live API [ref:gemini-flash-lite]; trang audio hướng người cần chép lời thời gian thực sang Live API hoặc Google Cloud Speech-to-Text [ref:gemini-audio].
:::

### Rate limit và retry {#rate-limits}

::: vendor Theo trang Rate limits (mở ngày 2026-12-09)
- Ba chiều giới hạn: **RPM** (request/phút), **TPM** (token input/phút), **RPD** (request/ngày); vượt bất kỳ chiều nào đều bị lỗi rate limit [ref:gemini-rate-limits].
- Giới hạn tính **theo project**, không theo API key: nhiều key trong cùng project dùng chung hạn mức [ref:gemini-rate-limits].
- Hạn mức theo tier (Free, Tier 1, 2, 3), tự nâng khi đủ điều kiện thanh toán; RPD reset lúc nửa đêm giờ Thái Bình Dương [ref:gemini-rate-limits].
- Trang **không liệt kê** RPM/TPM/RPD cụ thể của `gemini-3.5-flash-lite` cho Free và Tier 1 — phải xem trong AI Studio [ref:gemini-rate-limits].
:::

::: technical
Ước lượng tải (minh họa, prompt giả định ~100 token): mỗi phòng học ghi âm live với chunk 10 s tạo **6 request/phút** và khoảng $6 \times (320 + 100) = 2.520$ token input/phút. 20 phòng đồng thời → 120 RPM, ~50.400 TPM, và 172.800 request/ngày nếu chạy liên tục 24 giờ (thực tế ít hơn nhiều). Các con số này cần đối chiếu với hạn mức thật của project trước khi triển khai.

Chính sách retry của dự án (`call_with_retry`) [ref:gemini-provider]:

```python
retryable = code in (408, 429, 500, 502, 503, 504) or "timed out" in str(e).lower() \
    or "timeout" in type(e).__name__.lower()
...
delay = min(30.0, (2 ** attempt) + random.random())
```

- Chỉ retry lỗi tạm thời (timeout, 429, 5xx); lỗi 400/401/403 trả về ngay.
- `GEMINI_MAX_RETRIES` = 3 → tối đa **4 lần gọi**; thời gian chờ lần lượt khoảng 1–2 s, 2–3 s, 4–5 s (exponential backoff + jitter), tổng chờ không quá ~10 s [ref:config].
- Trường hợp xấu nhất về thời gian: 4 lần × 120 s timeout + ~10 s chờ ≈ 8 phút cho một request.
- Hết lượt mà vẫn 429 → lỗi `rate_limited` (HTTP 429); lỗi khác → `provider_error` (HTTP 502). Retry dừng ngay nếu người dùng hủy.
- Số lần retry được ghi vào `usage.retries` và `api_calls`, nên hiện ra trong Chi tiết kỹ thuật của kết quả.

Code không đọc header gợi ý thời gian chờ từ server mà dùng backoff cố định. Với nhiều phòng học đồng thời, `MAX_CLOUD_WORKERS` (mặc định 4) giới hạn số request cloud chạy song song phía lab.
:::

### Vòng đời và ngừng hỗ trợ model {#model-lifecycle}

::: vendor Theo trang Models và Deprecations (mở ngày 2026-12-09)
- **Stable**: model cụ thể, thường không thay đổi — phù hợp cho production. **Preview**: dùng được cho production nhưng có thể bị ngừng với ít nhất 2 tuần báo trước. **Latest**: alias trỏ tới bản mới nhất, được đổi khi có bản mới (báo trước 2 tuần qua email). **Experimental**: không phù hợp production [ref:gemini-models].
- `gemini-2.5-flash`: ngừng **2026-12-01**; request được **tự động chuyển** sang `gemini-3.5-flash-lite` và tính giá của 3.5 Flash-Lite [ref:gemini-deprecations].
- `gemini-2.0-flash`: ngừng **2026-06-01**, không tự chuyển [ref:gemini-deprecations].
- `gemini-3.5-flash-lite`: chưa có ngày ngừng được công bố; ngày ngừng trên trang là ngày *sớm nhất có thể* [ref:gemini-deprecations].
:::

::: technical
Ý nghĩa đối với benchmark:

1. **Không tái hiện được quá khứ**: nếu Phase-1 dùng 2.0 hoặc 2.5 Flash, kết quả đó không thể chạy lại đúng model nữa [ref:model-research]. Kết quả mới chỉ là "approximate baseline".
2. **Tự chuyển model là thay đổi âm thầm**: code vẫn gửi `gemini-2.5-flash` nhưng nhận kết quả (và hóa đơn) của model khác. Luôn lưu tên model thực tế trong kết quả — dự án lưu `model` trong `STTResult` và bản tóm tắt.
3. **Ghim phiên bản stable**, tránh alias "latest" trong benchmark.
4. **Chạy lại benchmark khi đổi model**: WER của LLM có thể thay đổi giữa các phiên bản, kể cả khi tên gọi giống nhau.
5. **Giá đi theo model**: `pricing.json` có `verified_at` và mỗi mục ghi nguồn; `cost.py` chỉ dùng giá đã được đánh dấu `verified` [ref:pricing-json] [ref:cost-service].
:::

### Quyền riêng tư khi gửi audio lớp học {#privacy}

::: vendor Theo Gemini API Additional Terms of Service (hiệu lực 2026-03-23, mở ngày 2026-12-09)
- **Dịch vụ không trả phí** (Free tier, AI Studio không gắn billing): Google dùng nội dung gửi lên để cung cấp, cải thiện và phát triển sản phẩm; người đánh giá có thể đọc, chú thích dữ liệu (sau khi tách khỏi tài khoản/API key). Điều khoản nói rõ: không gửi thông tin nhạy cảm, bí mật hoặc cá nhân vào dịch vụ không trả phí [ref:gemini-terms].
- **Dịch vụ trả phí**: Google không dùng prompt/response để cải thiện sản phẩm; prompt và response được ghi log trong một khoảng thời gian giới hạn để phát hiện vi phạm chính sách và đáp ứng yêu cầu pháp lý; dữ liệu có thể được lưu tạm ở bất kỳ quốc gia nào Google có hạ tầng [ref:gemini-terms].
- Người dùng API phải **từ 18 tuổi**, và không được dùng dịch vụ trong ứng dụng hướng tới hoặc có khả năng được người dưới 18 tuổi truy cập [ref:gemini-terms].
- Nếu cung cấp ứng dụng cho người dùng ở EEA, Anh, Thụy Sĩ thì chỉ được dùng dịch vụ trả phí [ref:gemini-terms].
:::

Hệ quả cho audio lớp học:

- **Không dùng free tier** cho audio thật của lớp học — giọng nói, tên học sinh, nội dung trao đổi đều là dữ liệu cá nhân.
- **Xin đồng ý** của người được ghi âm trước khi gửi lên cloud; lưu bằng chứng đồng ý.
- **Học sinh dưới 18 tuổi**: điều khoản về độ tuổi cần được bộ phận pháp lý của tổ chức xem xét trước khi đưa Gemini vào sản phẩm có học sinh sử dụng hoặc truy cập.
- **Giảm thiểu dữ liệu**: chỉ gửi phần cần thiết; dự án xóa file đã tải lên Files API ngay sau request (khối `finally`) [ref:gemini-provider], và mỗi thao tác cloud trong giao diện đều yêu cầu xác nhận.
- **Tập kiểm tra riêng tư** dùng cho benchmark (xem [Whisper — bài kiểm tra không rò rỉ](/knowledge/whisper-ecosystem#leak-free-test)) không bao giờ được gửi qua kênh cho phép nhà cung cấp dùng để huấn luyện.

Bài viết này không phải tư vấn pháp lý.

## Gemini API khác gì dịch vụ ASR chuyên dụng? {#gemini-vs-asr}

| Tiêu chí | Gemini API (LLM, ví dụ 3.5 Flash-Lite) | ASR chuyên dụng (Parakeet local, Amazon Transcribe, Google Cloud Speech-to-Text…) |
|---|---|---|
| Cách giao việc | Prompt bằng ngôn ngữ tự nhiên | API có tham số cố định (ngôn ngữ, định dạng…) |
| Bản chất đầu ra | Văn bản do LLM sinh, có thể diễn đạt lại | Kết quả giải mã âm học, bám sát âm thanh |
| Mốc thời gian | Không có timestamp âm học; chỉ cấp chunk hoặc LLM ước lượng [ref:model-research] | Thường có timestamp cấp từ |
| Streaming | 3.5 Flash-Lite không hỗ trợ Live API [ref:gemini-flash-lite] | Nhiều dịch vụ có streaming; Parakeet trong lab chạy theo chunk |
| Đơn vị tính tiền | Token (input + output + thinking) | Thường theo giây audio (cloud) hoặc chi phí hạ tầng (local) |
| Tính tất định | Phụ thuộc phiên bản model, prompt, nhiệt độ | Ổn định hơn với cùng phiên bản |
| Đa nhiệm | Chép lời + tóm tắt + dịch + hỏi đáp trong một lời gọi | Chỉ chép lời (và các tính năng riêng của dịch vụ) |
| Rủi ro chính | Ảo giác trôi chảy, khó phát hiện | Lỗi âm học, dễ thấy hơn |

Bản thân Google cũng tách hai hướng này: trang model liệt kê `gemini-3.5-transcribe` như một model **speech-to-text độ trễ thấp có phân đoạn người nói và timestamp cấp từ** [ref:gemini-models], với giá riêng (input 2,00 USD / 1M token hoặc 0,003 USD/phút audio; output 12,00 USD / 1M token hoặc 0,002 USD/phút) [ref:gemini-pricing]. Dự án có giá của model này trong `pricing.json` nhưng **chưa tích hợp và chưa thử** nó như một provider riêng. Chi tiết dịch vụ AWS ở [AWS cho Speech và GenAI](/knowledge/aws-speech-genai).

::: tip Khi nào cân nhắc Gemini
Gemini hợp khi bạn cần **hiểu nội dung** (tóm tắt, trích ý chính, hỏi đáp) hơn là bản chép lời từng chữ, hoặc cần thử nhanh mà không có GPU. Khi cần transcript trung thực có mốc thời gian (biên bản, phụ đề, đánh giá WER), ASR chuyên dụng là lựa chọn mặc định an toàn hơn; có thể kết hợp: ASR chép lời → Gemini tóm tắt.
:::

## Ưu điểm {#advantages}

- **Một API cho nhiều nhiệm vụ**: chép lời, tóm tắt, dịch, hỏi đáp, phân tích âm thanh [ref:gemini-audio].
- **Không cần GPU, không cần quản lý model**: phù hợp để thử nhanh và cho khối lượng nhỏ.
- **Context rất lớn**: input 1.048.576 token cho phép tóm tắt transcript dài trong một lần [ref:gemini-flash-lite].
- **Structured output** giúp nhận kết quả JSON theo schema, dễ tích hợp [ref:gemini-structured].
- **Chi phí audio thấp trên lý thuyết**: ~0,035 USD cho phần audio của 1 giờ với 3.5 Flash-Lite (chưa tính output) [ref:gemini-pricing]; Batch API giảm một nửa đơn giá cho việc không gấp.
- **Linh hoạt bằng prompt**: có thể yêu cầu giữ từ tiếng Anh xen kẽ, thêm dấu câu, định dạng riêng.

## Hạn chế {#limitations}

- **Chưa được kiểm thử trong dự án** — không có số liệu chất lượng, tốc độ hay chi phí thực tế [ref:bench-report].
- **Ảo giác trôi chảy** và diễn đạt lại; không có timestamp âm học.
- **Độ trễ phụ thuộc mạng và hàng đợi**, không kiểm soát được; không có Live API với 3.5 Flash-Lite.
- **Rate limit theo project**, có thể trở thành nút thắt khi nhiều phòng học chạy song song.
- **Vòng đời model ngắn**: model có thể bị ngừng hoặc tự chuyển, làm kết quả benchmark lỗi thời.
- **Chi phí khó dự đoán** vì phụ thuộc token output và thinking.
- **Quyền riêng tư và điều khoản** (độ tuổi, free tier) đòi hỏi xem xét pháp lý trước khi dùng với audio lớp học.
- Audio nhiều kênh bị gộp mono [ref:gemini-audio].

## Hiểu nhầm phổ biến {#misconceptions}

| Hiểu nhầm | Thực tế |
|---|---|
| "Tích hợp Gemini trong lab đã chạy tốt" | Code đã viết, **chưa kiểm thử**: không có API key, không có số liệu |
| "Structured output nghĩa là nội dung đúng" | Chỉ bảo đảm JSON đúng cú pháp/schema; nội dung vẫn có thể sai [ref:gemini-structured] |
| "Gemini rẻ hơn Transcribe nên chọn Gemini" | Chỉ là ước tính chi phí; chưa biết chất lượng trên audio thật; giá phụ thuộc token output |
| "Temperature 0 thì không có ảo giác" | Giảm ngẫu nhiên, không loại bỏ ảo giác |
| "Timestamp trong JSON của Gemini là chính xác" | Là ước lượng của LLM, dự án gắn nhãn `llm_estimate` |
| "Nhiều API key thì có nhiều hạn mức" | Rate limit tính theo project [ref:gemini-rate-limits] |
| "Tên model không đổi thì kết quả không đổi" | Model có thể bị tự chuyển sang model khác khi ngừng hỗ trợ [ref:gemini-deprecations] |
| "Free tier dùng thử với audio thật cũng không sao" | Dữ liệu free tier được dùng để cải thiện sản phẩm [ref:gemini-terms] |

## Ứng dụng trong Speech AI Benchmark Lab {#in-this-lab}

**Cấu hình** (`backend/.env`; hướng dẫn chi tiết ở [Cấu hình Gemini](/guide/setup-gemini)) [ref:config]:

| Biến | Mặc định | Vai trò |
|---|---|---|
| `GEMINI_API_KEY` | (trống) | Thiếu thì provider báo "GEMINI_API_KEY not set" |
| `GEMINI_STT_MODEL` | `gemini-3.5-flash-lite` | Model nhận diện |
| `GEMINI_SUMMARY_MODEL` | `gemini-3.5-flash-lite` | Model tóm tắt |
| `GEMINI_TIMEOUT_SECONDS` | 120 | Timeout mỗi lần gọi |
| `GEMINI_MAX_RETRIES` | 3 | Số lần thử lại tối đa |
| `ALLOW_CLOUD` | true | Cho phép gọi dịch vụ cloud |

**Ở đâu trong ứng dụng.**

- [Quản lý mô hình AI](/models): Gemini hiện "Chưa cấu hình dịch vụ" khi chưa có key. Nút *Kiểm tra* chỉ gọi API lấy thông tin model (`models.get`), không chạy suy luận tính phí [ref:gemini-provider].
- [Nhận diện file ghi âm](/file), [Nhận diện trực tiếp](/live), [So sánh hiệu năng](/benchmark): chọn Gemini trong *Công nghệ nhận diện*; ứng dụng yêu cầu xác nhận vì có chi phí. Tab *Ước tính chi phí* dùng `pricing.json`.
- [Tóm tắt nội dung](/summary): chọn Gemini làm provider; kết quả gồm chủ đề, tổng quan, ý chính, ý kiến khác nhau, điểm thống nhất, việc tiếp theo, vấn đề còn mở, kết luận.

**Kế hoạch đo khi có API key** (các hạng mục BLOCKED trong báo cáo) [ref:bench-report]:

1. Chạy benchmark Parakeet vs Gemini trên VIVOS-50 với *Văn bản chuẩn*, chunk 10 s kiểu Phase-1 và chế độ cả file.
2. Ghi lại WER/CER, độ trễ mỗi request, `input_audio_tokens`, `output_tokens`, `thinking_tokens`, số retry — để thay giả định 6,7 token/s trong `cost.py` bằng số đo.
3. Thử chunk cắt tại khoảng lặng thay vì cắt cứng 10 s — cách cải thiện lớn nhất đã đo được với Parakeet (mục B5) và theo báo cáo cũng áp dụng được cho Gemini.
4. Quan trọng nhất: đo trên audio lớp học thật có transcript và có sự đồng ý của người được ghi âm.

Các chương liên quan: [Bên trong mô hình AI](/knowledge/model-internals) (token, transformer), [Đánh giá benchmark](/knowledge/benchmark-evaluation) (WER, chi phí), [Thiết kế hệ thống](/knowledge/system-design) (kiến trúc local/cloud).
