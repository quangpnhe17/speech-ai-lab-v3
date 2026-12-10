---
title: Cấu hình Google Gemini
description: Tạo API key Gemini từ Google AI Studio, cấu hình backend, kiểm tra mô hình và kết nối, chạy thử an toàn, hiểu chi phí, giới hạn tốc độ và quyền riêng tư.
---

## Tổng quan {#overview}

Google Gemini là một mô hình ngôn ngữ lớn (LLM) đa phương thức: có thể "nghe" audio và viết lại những gì nghe được. Trong phòng lab, Gemini được dùng ở hai nơi:

| Nơi dùng | Gemini làm gì | Thiết lập chọn mô hình |
|---|---|---|
| Công nghệ nhận diện ở Trực tiếp, File và Benchmark | Chuyển giọng nói thành văn bản: audio được gửi theo từng đoạn (hoặc cả file với audio dài) kèm một câu lệnh (prompt) yêu cầu chép lại | `GEMINI_STT_MODEL` |
| [Tóm tắt nội dung](/summary) | Tạo bản tóm tắt có cấu trúc từ transcript (JSON được kiểm tra theo schema) [ref:summarizers-code] | `GEMINI_SUMMARY_MODEL` |

Cả hai dùng chung một API key là `GEMINI_API_KEY`, và key này **chỉ được backend đọc** [ref:config].

::: warning Chưa được kiểm thử trong dự án
Tích hợp Gemini đã được viết nhưng **chưa từng chạy với API thật** trong dự án này vì chưa có API key. Trong `docs/BENCHMARK_REPORT.md` không có số liệu nào về độ chính xác, tốc độ hay chi phí của Gemini [ref:bench-report]. Hãy coi lần chạy đầu tiên của bạn là lần kiểm thử thật đầu tiên: bắt đầu bằng một đoạn ngắn, không nhạy cảm, rồi kiểm tra kết quả và hóa đơn.
:::

Tóm tắt các bước:

1. Tạo API key trong Google AI Studio.
2. Đặt key vào `backend/.env` với tên `GEMINI_API_KEY`.
3. Tùy chọn: chỉnh mô hình và thời gian chờ.
4. Khởi động lại backend.
5. Bấm **Kiểm tra (Check)** trong [Quản lý mô hình AI](/models).
6. Chạy thử thật với một đoạn ngắn và xem lượng token đã dùng.

## Luồng xử lý một yêu cầu {#how-it-works}

```mermaid
sequenceDiagram
    participant UI as Trình duyệt (frontend)
    participant BE as Backend của lab
    participant G as Gemini API
    UI->>BE: Bắt đầu nhận diện (đã xác nhận gửi cloud)
    Note over UI,BE: Trình duyệt không bao giờ thấy API key
    BE->>G: generate_content(prompt + đoạn audio) kèm GEMINI_API_KEY
    G-->>BE: văn bản + thông tin sử dụng (token)
    BE-->>UI: transcript, số token, chi phí ước tính
```

- Trình duyệt chỉ nói chuyện với backend của lab. Backend gắn key khi gọi sang Google, thông qua SDK chính thức `google-genai` [ref:gemini-code].
- Mọi lần gọi cloud đều cần thao tác rõ ràng của người dùng và xác nhận rằng audio sẽ rời khỏi máy; nếu thiếu xác nhận, backend trả lỗi `cloud_confirmation_required`, và khi `ALLOW_CLOUD=false` thì mọi dịch vụ cloud đều bị từ chối (`cloud_disabled`).
- Audio dài tới khoảng 9 phút được gửi **trực tiếp trong yêu cầu** (inline; Google giới hạn tổng kích thước yêu cầu ở 20 MB [ref:gemini-audio]). File dài hơn được tải lên bằng **Files API**, nhận diện, rồi bị backend xóa ngay sau khi xong [ref:gemini-code]. Google cũng tự xóa file đã tải lên sau 48 giờ [ref:gemini-files].

## Bước 1 — Tạo API key {#create-key}

Chỉ dùng trang chính thức. Tại thời điểm 2026-12-09, các bước như sau [ref:gemini-api-key]:

1. Đăng nhập bằng tài khoản Google và mở **Google AI Studio** tại [aistudio.google.com/apikey](https://aistudio.google.com/apikey) (trang API Keys cũng có tại [aistudio.google.com/api-keys](https://aistudio.google.com/api-keys)).
2. Chấp nhận Điều khoản dịch vụ nếu được hỏi. Người dùng mới sẽ tự động có một Google Cloud project mặc định và một key.
3. Nếu bạn đã có sẵn Google Cloud project, hãy nhập project muốn dùng trước: **Dashboard → Projects → Import projects**, rồi tạo key trong project đó ở trang API Keys.
4. Sao chép key một lần và lưu vào trình quản lý mật khẩu. Không dán key vào chat, ticket, ảnh chụp màn hình hay file mã nguồn.

::: vendor Thông tin do Google công bố (tài liệu Google AI Studio, mở ngày 2026-12-09)
Từ ngày 28/05/2026, key mới tạo trong AI Studio được tạo dưới dạng "auth key". Các key chuẩn không có giới hạn (unrestricted) phải được bảo vệ, nếu không Gemini API sẽ từ chối; cách đơn giản nhất là chọn **Add restrictions → Restrict to Gemini API only** cho key trong AI Studio [ref:gemini-api-key].
:::

Free Tier hay Paid Tier? Project mới bắt đầu ở **Free Tier** (miễn phí). Để chuyển lên **Paid Tier** (trả phí), bấm **Set up billing** cho project trong AI Studio, liên kết tài khoản thanh toán và nạp tiền trước [ref:gemini-billing]. Lựa chọn này ảnh hưởng tới chi phí, giới hạn tốc độ và quyền riêng tư — hãy đọc mục [Chi phí](#costs) và [Quyền riêng tư](#privacy) trước khi gửi bất kỳ bản ghi âm thật nào.

## Bước 2 — Đặt key vào backend/.env {#configure-env}

1. Nếu chưa có `backend/.env`, tạo từ file mẫu:

```powershell
cd backend
copy .env.example .env
```

2. Mở `backend/.env` bằng trình soạn thảo và đặt key trên một dòng riêng (file mẫu có sẵn dòng chú thích `# GEMINI_API_KEY=`):

```text
GEMINI_API_KEY=dan-key-cua-ban-vao-day
```

3. Lưu file. `.env` tuyệt đối không được commit lên Git; dòng đầu tiên của file mẫu đã ghi rõ điều này [ref:env-example].

::: warning Không bao giờ đặt key ở frontend
Không đặt key trong bất kỳ file nào dưới `frontend/`, trong biến `VITE_...`, hay trong trình duyệt. Mọi thứ gửi xuống trình duyệt đều có thể bị người mở trang đọc được. Hướng dẫn của Google ghi rõ không hardcode API key trong ứng dụng web hoặc di động, và nên gọi API từ backend [ref:gemini-api-key]. Phòng lab được thiết kế đúng như vậy: màn hình [Cài đặt](/settings) chỉ hiển thị key ở dạng **đã đặt / chưa đặt** và backend không bao giờ trả về giá trị key.
:::

::: tip Biến môi trường hay file .env?
Backend đọc thiết lập từ biến môi trường và từ `backend/.env`. Nếu Windows cũng có biến môi trường `GEMINI_API_KEY`, biến này được ưu tiên hơn file — hãy xóa nó nếu bạn muốn `.env` là nguồn duy nhất. Ứng dụng truyền key cho SDK một cách tường minh, nên biến `GOOGLE_API_KEY` trên máy (nếu có) không được phòng lab sử dụng.
:::

## Bước 3 — Các thiết lập tùy chọn {#optional-settings}

Các khóa dưới đây có trong `backend/app/core/config.py`; ngoài chúng ra, không có khóa nào khác được đọc cho Gemini [ref:config].

| Khóa | Mặc định | Tác dụng |
|---|---|---|
| `GEMINI_API_KEY` | chưa đặt | Bật Gemini. Bắt buộc |
| `GEMINI_STT_MODEL` | `gemini-3.5-flash-lite` | Mô hình dùng để chuyển giọng nói thành văn bản |
| `GEMINI_SUMMARY_MODEL` | `gemini-3.5-flash-lite` | Mô hình dùng để tóm tắt |
| `GEMINI_TIMEOUT_SECONDS` | `120` | Thời gian chờ tối đa của một yêu cầu HTTP tới Gemini |
| `GEMINI_MAX_RETRIES` | `3` | Số lần thử lại khi yêu cầu lỗi (chỉ với lỗi 408, 429, 500, 502, 503, 504 và hết thời gian chờ) |

::: vendor Trạng thái mô hình (tài liệu Google AI Studio, mở ngày 2026-12-09)
`gemini-3.5-flash-lite` được liệt kê là **Stable**, nhận đầu vào văn bản, ảnh, video, audio và PDF, giới hạn đầu vào 1.048.576 token và đầu ra 65.536 token [ref:gemini-model-card]. `gemini-2.5-flash` đã bị ngừng (deprecated) và các yêu cầu gửi tới nó được chuyển sang `gemini-3.5-flash-lite` [ref:gemini-models]. Tên mô hình thay đổi theo thời gian: luôn xác nhận mã mô hình trên trang models trước khi đổi `GEMINI_STT_MODEL`.
:::

::: technical Cơ chế thử lại và thời gian chờ
`call_with_retry` chỉ thử lại các lỗi có thể thử lại (HTTP 408, 429, 5xx, hết thời gian chờ) với thời gian chờ tăng theo cấp số nhân cộng thêm nhiễu ngẫu nhiên: khoảng 1–2 s, 2–3 s, 4–5 s…, tối đa 30 s. Sau `GEMINI_MAX_RETRIES` lần thất bại, lỗi 429 trở thành lỗi ứng dụng `rate_limited`; các lỗi khác thành `provider_error`. Mỗi lần thử lại là một yêu cầu mới, vì vậy phần usage của một lần chạy có `retries` và `api_calls`. `GEMINI_TIMEOUT_SECONDS` được truyền vào SDK làm timeout HTTP. Với mô hình có tên chứa `2.5-flash`, mã nguồn đặt thinking budget bằng 0; với mô hình khác, cấu hình mặc định của mô hình được giữ nguyên [ref:gemini-code].
:::

## Bước 4 — Khởi động lại backend {#restart}

Thiết lập chỉ được đọc một lần khi tiến trình backend khởi động, nên key hoặc tên mô hình mới chỉ có hiệu lực sau khi khởi động lại:

```powershell
cd backend
.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Hãy dừng backend đang chạy trước (Ctrl+C trong cửa sổ terminal của nó). Chỉ tải lại trang trình duyệt là không đủ.

## Bước 5 — Kiểm tra mô hình có khả dụng {#check-availability}

1. Mở [Quản lý mô hình AI](/models).
2. Tìm dòng **Google Gemini (LLM transcription)** (id `gemini`). Khi chưa có key, dòng này hiển thị **Chưa cấu hình dịch vụ** kèm lý do `GEMINI_API_KEY not set`.
3. Sau khi khởi động lại, bấm **Kiểm tra (Check)**.

Những gì backend thực sự làm khi kiểm tra [ref:gemini-code] [ref:models-api]:

- xác nhận đã cài gói `google-genai` và đã đặt key;
- gọi `models.get` cho mô hình trong `GEMINI_STT_MODEL`. Endpoint này trả về metadata — tên, phiên bản, giới hạn token, các phương thức sinh nội dung được hỗ trợ — và không sinh nội dung [ref:gemini-models-api];
- trả về `model available: models/...` kèm `input_token_limit` và `output_token_limit`, hoặc nội dung lỗi.

Một lần kiểm tra chứng minh được ba điều: key được chấp nhận, đường mạng tới Google hoạt động, và tên mô hình tồn tại với key của bạn. Thao tác này **không** chạy nhận diện, nên không tiêu tốn token audio hay token đầu ra.

::: note Dòng tóm tắt
Dòng **Google Gemini** thuộc nhóm tóm tắt (id `summary-gemini`) dùng cách kiểm tra nhẹ hơn: chỉ xác nhận `GEMINI_API_KEY` đã được đặt, không gọi tới Google [ref:models-api]. Hãy dùng nút **Kiểm tra** của dòng nhận diện giọng nói để kiểm tra chính key. Nếu bạn đặt `GEMINI_SUMMARY_MODEL` khác, tên mô hình đó chỉ được xác thực ở lần tóm tắt thật đầu tiên.
:::

Bạn có thể gọi cùng phép kiểm tra từ PowerShell khi backend đang chạy:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/models/gemini/health-check
```

## Bước 6 — Kiểm tra kết nối từ đầu đến cuối {#test-connection}

Phép kiểm tra ở trên đã là một lần gọi thật có xác thực. Nếu thất bại, đọc nội dung `detail` và dùng bảng ở mục [Xử lý sự cố](#troubleshooting). Nếu cần kiểm tra bên ngoài ứng dụng (ví dụ để loại trừ lỗi của backend), lệnh một dòng sau, chạy từ thư mục `backend`, lặp lại đúng lần gọi metadata đó và chỉ in ra tên mô hình — lệnh đọc key từ `.env` và không bao giờ in key ra:

```powershell
cd backend
.venv/Scripts/python.exe -c "from app.core.config import get_settings as g; from google import genai; c=genai.Client(api_key=g().gemini_api_key); print(c.models.get(model=g().gemini_stt_model).name)"
```

## Bước 7 — Chạy thử một lần nhận diện thật {#first-inference}

Dùng một đoạn **ngắn, không nhạy cảm**: 10–30 giây giọng của chính bạn đọc một câu trung tính, hoặc một mẫu công khai. Không dùng bản ghi của học sinh, khách hàng hay cuộc họp nội bộ cho lần thử đầu tiên.

1. Mở [Nhận diện file ghi âm](/file) và tải đoạn audio lên.
2. Chọn **Google Gemini** ở **Công nghệ nhận diện**.
3. Bấm **Bắt đầu nhận diện** và xác nhận hộp thoại gửi cloud.
4. Đọc phần tóm tắt kết quả: thời gian xử lý, **chi phí API** và nơi xử lý là "cloud".
5. Mở **Chi tiết kỹ thuật** và xem usage: `input_tokens`, `output_tokens`, `thinking_tokens` (nếu có), `api_calls` và `retries`.
6. So sánh transcript với những gì bạn thực sự đã nói. Gemini là mô hình sinh (generative): có thể diễn đạt lại, chuẩn hóa câu chữ, hoặc tự "bịa" ra chữ khi gặp đoạn im lặng hay nhiễu. Mốc thời gian của Gemini tính theo đoạn, không theo từng từ [ref:gemini-code].

Để thử tóm tắt, dán một đoạn văn ngắn vào [Tóm tắt nội dung](/summary), chọn Gemini và xác nhận.

## Chi phí {#costs}

Gemini tính phí theo **token**. Audio được quy đổi ra token theo một tỉ lệ cố định, còn transcript trả về là token đầu ra.

::: vendor Giá do Google công bố (Gemini Developer API pricing, mở ngày 2026-12-09)
`gemini-3.5-flash-lite`, **Paid Tier** tiêu chuẩn, trên mỗi 1 triệu token: đầu vào (văn bản / ảnh / video / audio) **0,30 USD**, đầu ra kể cả thinking token **2,50 USD**. **Free Tier**: đầu vào và đầu ra miễn phí [ref:gemini-pricing]. Audio được tính là **32 token mỗi giây** (1 phút = 1.920 token) [ref:gemini-audio]. Giá có thể thay đổi; Google ghi chú giá tính thực tế có thể khác giá niêm yết — luôn kiểm tra lại trang giá.
:::

Danh mục giá riêng của phòng lab, `backend/configs/pricing.json`, chứa đúng các con số trên cho `gemini-3.5-flash-lite` với `verified_at` là 2026-12-09; đây là nguồn mà ô **Chi phí API** và tab [Ước tính chi phí](/benchmark) sử dụng [ref:pricing-json].

### Ví dụ tính toán {#cost-example}

$$
\text{chi phí} = \frac{\text{token đầu vào}}{10^6}\times 0{,}30 + \frac{\text{token đầu ra}}{10^6}\times 2{,}50 \quad\text{(USD, paid tier)}
$$

| Audio | Token audio (32/s) | Chi phí đầu vào cho audio | Chi phí đầu ra |
|---|---|---|---|
| Đoạn thử 30 s | 960 | 0,000288 USD | tùy số token đầu ra |
| 1 giờ | 115.200 | 0,03456 USD | xem giả định bên dưới |

Với một giờ audio, **giả sử** transcript dài 15.000 token đầu ra (con số này là giả định để minh họa, không phải số đo): 0,015 × 2,50 = 0,0375 USD, tức khoảng 0,072 USD cho mỗi giờ audio, cộng thêm phần prompt. Ở chế độ chia đoạn, prompt nhận diện được gửi lại với mỗi đoạn, nên token prompt tăng theo số đoạn. Hãy dùng `input_tokens` / `output_tokens` thật từ lần chạy thử đầu tiên để thay giả định, và dùng máy tính `cost` cho khối lượng hằng tháng:

```calculator
cost
```

::: unverified Chưa được đo
Chưa có lần chạy Gemini nào bị tính phí trong dự án, nên số token đầu ra và thinking token thực tế cho transcript tiếng Việt vẫn chưa biết. Chưa kiểm tra liệu `gemini-3.5-flash-lite` có sinh thinking token với cấu hình mặc định hay không; trường usage `thinking_tokens` sẽ cho biết điều này.
:::

Các công cụ giúp kiểm soát chi phí:

- Trong AI Studio có thể đặt **giới hạn chi tiêu hằng tháng cho từng project** (thử nghiệm); việc tính phí có độ trễ khoảng 10 phút nên vẫn có thể vượt một chút [ref:gemini-billing].
- Phòng lab chỉ gọi Gemini sau thao tác rõ ràng và xác nhận của người dùng; benchmark có công nghệ cloud sẽ hỏi xác nhận về chi phí.

## Giới hạn tốc độ {#rate-limits}

::: vendor Thông tin do Google công bố (Rate limits, mở ngày 2026-12-09)
Giới hạn được đo theo số yêu cầu mỗi phút (RPM), số token đầu vào mỗi phút (TPM) và số yêu cầu mỗi ngày (RPD); vượt bất kỳ giới hạn nào cũng gây lỗi giới hạn tốc độ. Giới hạn áp dụng **theo project, không theo API key**. RPD được đặt lại vào nửa đêm theo giờ Thái Bình Dương (Pacific). Giới hạn phụ thuộc mô hình và hạng sử dụng (usage tier), và giới hạn đang áp dụng được hiển thị trong Google AI Studio. Các paid tier 1–3 còn có giới hạn chi tiêu trượt trong 10 phút, trả về `429 RESOURCE_EXHAUSTED` [ref:gemini-rate-limits].
:::

Ý nghĩa trong phòng lab:

- Nhận diện trực tiếp gửi một yêu cầu cho mỗi đoạn (mặc định 10 giây), nên một phiên ghi âm tạo khoảng 6 yêu cầu mỗi phút; nhiều phiên cùng lúc hoặc benchmark có lặp lại sẽ nhân con số này lên.
- Khi gặp lỗi 429, backend chờ và thử lại tối đa `GEMINI_MAX_RETRIES` lần, sau đó báo lỗi giới hạn tốc độ. Tạo thêm key trong cùng project không làm tăng giới hạn.
- Giữ `MAX_CLOUD_WORKERS` (mặc định 4) ở mức thấp khi benchmark trên Free Tier.

## Quyền riêng tư {#privacy}

::: vendor Việc sử dụng dữ liệu (Gemini Developer API pricing, mở ngày 2026-12-09)
Trong bảng giá, dòng "Used to improve our products" (dùng để cải thiện sản phẩm) là **Yes** với Free Tier và **No** với Paid Tier [ref:gemini-pricing]. Hãy đọc điều khoản được liên kết để biết chính xác câu chữ trước khi quyết định.
:::

Quy tắc thực tế cho phòng lab:

1. Chỉ dùng Free Tier với audio mà bạn sẵn sàng công khai: câu thử của chính bạn hoặc bộ dữ liệu công khai.
2. Không gửi bản ghi của học sinh, khách hàng hay nội bộ lên bất kỳ dịch vụ cloud nào khi chưa có sự cho phép phù hợp — README của dự án cũng nêu đúng quy tắc này.
3. File tải lên cho audio dài bị phòng lab xóa ngay sau khi dùng, và bị Google xóa chậm nhất sau 48 giờ [ref:gemini-files].
4. Transcript và bản tóm tắt được lưu cục bộ trong `data/`; xóa chúng ở [Lịch sử thử nghiệm](/history) không xóa gì phía Google.

## Giữ an toàn cho key {#security}

- Chỉ lưu key trong `backend/.env` (hoặc trình quản lý bí mật trên server). Không bao giờ commit; không bao giờ đặt ở frontend [ref:gemini-api-key].
- Giới hạn key chỉ dùng cho Gemini API trong AI Studio, và đặt cảnh báo thanh toán hoặc giới hạn chi tiêu.
- Nếu key bị lộ: tạo key mới, cập nhật `backend/.env`, khởi động lại backend, kiểm tra nút **Kiểm tra** thành công, sau đó vô hiệu hóa key cũ và rà soát lịch sử sử dụng [ref:gemini-api-key].

## Xử lý sự cố {#troubleshooting}

| Bạn thấy gì | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| **Chưa cấu hình dịch vụ**, `GEMINI_API_KEY not set` | Thiếu key, hoặc chưa khởi động lại backend | Kiểm tra `backend/.env`, rồi [khởi động lại](#restart) |
| `google-genai not installed` | Chưa cài nhóm thư viện cloud | Từ thư mục `backend`: `py -m uv pip install --python .venv/Scripts/python.exe -e ".[cloud]"` |
| Kiểm tra lỗi 400 / 401 / 403 / "API key not valid" | Sai key, key bị vô hiệu hóa, hoặc key không giới hạn mà Google hiện từ chối | Sao chép lại key; giới hạn key cho Gemini API [ref:gemini-api-key] |
| Kiểm tra lỗi 404 / không tìm thấy mô hình | `GEMINI_STT_MODEL` sai tên hoặc mô hình đã ngừng | Xác nhận mã mô hình trên trang models [ref:gemini-models] |
| `rate_limited` (429) | Chạm giới hạn RPM / TPM / RPD hoặc giới hạn chi tiêu | Chờ, giảm việc chạy song song, xem giới hạn trong AI Studio [ref:gemini-rate-limits] |
| Hết thời gian chờ với đoạn dài | Mạng chậm hoặc yêu cầu lớn | Tăng `GEMINI_TIMEOUT_SECONDS`, dùng đoạn ngắn hơn |
| `payload_too_large` (413) | Audio inline vượt giới hạn yêu cầu | Dùng chia đoạn, hoặc để chế độ file tải audio dài lên |
| `cloud_confirmation_required` (412) | Chưa xác nhận gửi cloud | Xác nhận hộp thoại |
| `cloud_disabled` (403) | `ALLOW_CLOUD=false` trong `backend/.env` | Đặt `ALLOW_CLOUD=true` và khởi động lại, nếu việc dùng cloud được cho phép |

## Danh sách kiểm tra {#checklist}

- [ ] Đã tạo key trong Google AI Studio và giới hạn cho Gemini API
- [ ] Đã chọn billing tier có cân nhắc (dữ liệu Free Tier có thể được dùng để cải thiện sản phẩm của Google)
- [ ] `GEMINI_API_KEY` chỉ được đặt trong `backend/.env`
- [ ] Đã khởi động lại backend
- [ ] **Kiểm tra** trả về `model available: ...`
- [ ] Đã nhận diện thử một đoạn 10–30 giây không nhạy cảm, đã xem token và chi phí
- [ ] Đã đặt giới hạn chi tiêu hoặc cảnh báo thanh toán
