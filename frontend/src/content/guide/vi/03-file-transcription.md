---
title: Nhận diện file ghi âm
description: Tải lên file audio, chọn công nghệ và thiết bị, đọc kết quả, xuất TXT/SRT/JSON rồi tóm tắt hoặc phân đoạn người nói.
---

## Màn hình này dùng để làm gì? {#overview}

[Nhận diện file ghi âm](/file) chuyển một file ghi âm có sẵn (buổi họp, bài giảng, cuộc gọi…) thành văn bản có mốc thời gian. Bạn cũng có thể dùng lại một file đã tải lên trước đó hoặc một bản ghi từ [Nhận diện trực tiếp](/live).

## Định dạng và giới hạn được hỗ trợ {#formats}

| Hạng mục | Giá trị |
|---|---|
| Định dạng file | **MP3, WAV, M4A, FLAC, OGG, WEBM, OPUS** |
| Dung lượng tối đa mỗi file | **500 MB** (cấu hình `MAX_UPLOAD_MB`) |
| Thời lượng tối đa | **120 phút** (cấu hình `MAX_AUDIO_MINUTES`) |
| Tổng dung lượng lưu trữ của ứng dụng | 20 GB mặc định (cấu hình `STORAGE_LIMIT_GB`) |

Các giới hạn trên là giá trị mặc định trong mã nguồn [ref:config]; người quản trị có thể thay đổi trong file `backend/.env`. Giá trị đang dùng hiển thị ở nhóm **Nâng cao** trong [Cài đặt](/settings).

Khi tải lên, ứng dụng dùng FFmpeg (công cụ xử lý audio) để kiểm tra file có thật sự chứa âm thanh đọc được không, rồi tạo một bản chuyển đổi 16 kHz một kênh để mô hình xử lý. **File gốc của bạn được giữ nguyên** [ref:media-api].

## Các bước thực hiện {#steps}

### 1. Chọn file ghi âm {#step-upload}

1. Mở [Nhận diện file ghi âm](/file).
2. Ở bước **1) Chọn file ghi âm**, chọn một trong ba cách:
   - **Tải lên**: kéo thả file vào khung, hoặc bấm vào khung để chọn file từ máy (ví dụ một file MP3 hoặc WAV).
   - **File đã tải lên trước đó**: chọn trong danh sách, không cần tải lại.
   - **Bản ghi âm**: chọn một bản ghi đã hoàn thành ở màn hình Nhận diện trực tiếp.
3. Chờ thanh tiến độ tải lên chạy hết. Khi thành công, ứng dụng hiện thông tin file: tên, thời lượng, dung lượng, tần số lấy mẫu, số kênh và định dạng mã hóa.

Nếu file bị từ chối, xem [File bị từ chối](/guide/troubleshooting#upload-rejected).

### 2. Chọn công nghệ (mô hình) {#step-model}

1. Ở bước **2) Chọn công nghệ**, mở ô **Công nghệ nhận diện**.
2. Chọn công nghệ. Gợi ý:
   - **NVIDIA Parakeet**: lựa chọn mặc định, chạy trên máy, không gửi audio ra ngoài.
   - **PhoWhisper**: một mô hình local khác để đối chiếu (cần đã tải mô hình).
   - **Gemini / Amazon Transcribe**: dịch vụ cloud, chỉ chọn được khi đã cấu hình; ứng dụng sẽ hỏi xác nhận trước khi gửi audio.

Các công nghệ chưa cấu hình hiện mờ và không chọn được. Cách cấu hình: [Gemini](/guide/setup-gemini), [AWS](/guide/setup-aws).

### 3. Chọn thiết bị xử lý {#step-device}

Với công nghệ local, chọn **Thiết bị xử lý**:

- **GPU**: nhanh hơn nhiều nếu máy có GPU NVIDIA dùng được. Trên máy phát triển, audio 30 phút được Parakeet xử lý xong trong khoảng 15 giây trên GPU [ref:bench-report].
- **CPU**: dùng được trên mọi máy, chậm hơn. Cùng audio 30 phút mất khoảng 2 phút trên CPU 8 nhân [ref:bench-report].

Nếu lựa chọn GPU bị mờ, xem [Tùy chọn GPU bị vô hiệu](/guide/troubleshooting#gpu-disabled).

**Cài đặt nâng cao** (đã thu gọn sẵn) chứa các tùy chọn cho người đo đạc chuyên sâu:

| Tùy chọn | Ý nghĩa đơn giản | Nên dùng gì |
|---|---|---|
| Độ chính xác số (precision) | Cách lưu số khi tính toán trên GPU | Giữ **fp32**. Trong đo đạc của dự án, fp16 không nhanh hơn mà còn làm tăng lỗi [ref:bench-report] |
| Cách chia đoạn | Cả file, đoạn cố định, đoạn chồng lấn, hoặc cắt tại khoảng lặng | Giữ **cả file** cho sử dụng thường ngày. Các lựa chọn khác dùng để thử nghiệm |
| Kích thước lô (batch size) | Số đoạn xử lý cùng lúc | Giữ 1 trừ khi bạn đang đo hiệu năng |

### 4. Nhập văn bản chuẩn (không bắt buộc) {#step-reference}

Nếu bạn có **văn bản chuẩn** — bản chép tay chính xác những gì được nói trong file — hãy dán vào ô **Văn bản chuẩn**. Khi có văn bản chuẩn, ứng dụng tính được **tỉ lệ lỗi** (WER, CER). Không có văn bản chuẩn thì kết quả vẫn có transcript, chỉ không có tỉ lệ lỗi.

::: warning Văn bản chuẩn phải do con người kiểm tra
Đừng dùng kết quả của một mô hình AI khác làm văn bản chuẩn. Làm vậy chỉ đo được hai mô hình giống nhau đến đâu, không đo được mô hình nào đúng.
:::

### 5. Bắt đầu và theo dõi tiến độ {#step-progress}

1. Bấm **"Bắt đầu nhận diện"**.
2. Nếu là công nghệ cloud, xác nhận việc gửi audio ra ngoài.
3. Theo dõi khu vực tiến độ:
   - Trạng thái chuyển từ **đang chờ** sang **đang chạy** rồi **hoàn thành** (hoặc **thất bại**).
   - Khi chia đoạn, thanh phần trăm tăng dần theo số đoạn đã xử lý.
   - Ở chế độ **cả file**, ứng dụng không có tiến độ trung gian: bạn chỉ thấy "đang chạy" cho đến khi xong.
4. Muốn dừng giữa chừng, bấm **Hủy**.

Lần đầu dùng một mô hình local, thời gian chờ bao gồm cả việc nạp mô hình vào bộ nhớ (vài giây đến vài chục giây). Thời gian nạp này được ghi riêng và **không** tính vào tốc độ xử lý.

## Đọc kết quả {#reading-results}

Phần tóm tắt kết quả hiện các con số sau:

| Con số | Ý nghĩa bằng lời thường | Ví dụ |
|---|---|---|
| **Thời lượng audio** | File dài bao lâu | 30 phút |
| **Thời gian xử lý** | Mô hình mất bao lâu để chuyển audio thành chữ (không tính thời gian nạp mô hình) | 15 giây |
| **Tốc độ so với thời gian thực** | Xử lý nhanh gấp bao nhiêu lần so với việc nghe lại audio. Kỹ thuật gọi là RTF = thời gian xử lý ÷ thời lượng audio; RTF càng nhỏ càng nhanh, nhỏ hơn 1 nghĩa là nhanh hơn thời gian thực | RTF 0,0083 ≈ nhanh gấp khoảng 120 lần |
| **Tỉ lệ lỗi** | Chỉ có khi bạn nhập văn bản chuẩn. WER là tỉ lệ từ bị sai, thiếu hoặc thừa so với văn bản chuẩn; CER tính tương tự theo ký tự. Càng thấp càng tốt | WER 5,76% ≈ khoảng 6 từ sai trên 100 từ |
| **Chi phí API** | Phí ước tính trả cho nhà cung cấp cloud. Công nghệ local hiển thị 0 vì không có phí API | 0 USD |
| **Local / Cloud** | Audio được xử lý trên máy này hay gửi ra dịch vụ bên ngoài | Local |

Các ví dụ trên lấy từ kết quả đo của dự án (audio dài 30 phút trên GPU; VIVOS-50 cho WER) [ref:bench-report]. Kết quả trên audio của bạn sẽ khác.

::: note WER không phải "100% trừ độ chính xác"
WER có thể vượt 100% khi mô hình sinh ra nhiều từ thừa. Ứng dụng hiển thị cả WER **chuẩn hóa** (bỏ qua chữ hoa và dấu câu, dùng để so sánh) và WER **nghiêm ngặt**. Công thức và cách hiểu chi tiết: [Đánh giá benchmark](/knowledge/benchmark-evaluation). Bạn có thể tự thử với máy tính WER/CER trong [Công cụ tính](/knowledge/tools).
:::

Bên dưới là **transcript** chia theo đoạn có mốc thời gian. Bấm vào một đoạn để nghe đúng phần audio đó.

**Chi tiết kỹ thuật** (thu gọn sẵn) chứa: thời gian giải mã audio, thời gian tới đoạn chữ đầu tiên, số đoạn và số đoạn im lặng được bỏ qua, độ trễ từng đoạn, mức dùng CPU/RAM/GPU, số lần gọi API, số token (với Gemini), số từ thay thế/thiếu/thừa.

## Sao chép và xuất transcript {#export}

| Nút | Bạn nhận được | Dùng khi |
|---|---|---|
| **Sao chép** | Toàn bộ văn bản trong bộ nhớ tạm | Dán nhanh vào email, tài liệu |
| **TXT** | File văn bản thuần | Lưu trữ, đọc lại |
| **SRT** | File phụ đề có mốc thời gian | Gắn phụ đề cho video |
| **JSON** | Dữ liệu đầy đủ: đoạn, mốc thời gian, thông tin xử lý | Chuyển cho nhóm kỹ thuật hoặc công cụ khác |

Kết quả cũng được lưu trên máy chạy backend trong thư mục `data/transcriptions/`.

## Tóm tắt nội dung {#summarize}

1. Trong khu vực bước tiếp theo, bấm **"Tóm tắt nội dung"**.
2. Màn hình [Tóm tắt nội dung](/summary) mở ra với transcript vừa tạo được chọn sẵn.
3. Chọn Gemini hoặc Amazon Bedrock và xác nhận gửi văn bản lên cloud.

Tóm tắt luôn dùng dịch vụ cloud. Chi tiết: [Tóm tắt nội dung](/guide/ai-tools#summarization).

## Phân đoạn người nói {#diarize}

1. Bấm **"Phân đoạn người nói"**.
2. Màn hình [Phân đoạn người nói](/diarization) mở ra với file audio và transcript vừa tạo, nên không cần nhận diện lại.
3. Chọn engine (Sortformer chạy trên máy là mặc định) và bấm chạy.

Kết quả gán nhãn ẩn danh như SPEAKER_1, SPEAKER_2 cho từng lượt nói. Chi tiết: [Phân đoạn người nói](/guide/ai-tools#diarization).

## Mẹo để có kết quả tốt hơn {#tips}

- Audio rõ, ít tiếng ồn cho kết quả tốt hơn nhiều. Audio điện thoại (băng hẹp) cho chất lượng kém rõ rệt trong thử nghiệm của dự án [ref:bench-report].
- Với file dài, chọn GPU nếu có.
- Nếu cần so sánh nhiều công nghệ trên cùng file, dùng [So sánh hiệu năng](/guide/benchmark) thay vì chạy từng lần ở đây.
