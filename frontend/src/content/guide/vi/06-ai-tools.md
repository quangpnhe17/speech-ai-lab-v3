---
title: Công cụ AI — phân đoạn người nói, tóm tắt, chuyển văn bản thành giọng nói
description: Cách dùng ba công cụ AI bổ trợ và những điều cần biết về độ tin cậy, dữ liệu gửi ra cloud và chi phí.
---

## Tạm ẩn trong phiên bản V3 {#deferred-v3}

Theo phạm vi V3, ứng dụng chỉ tập trung vào chất lượng chuyển giọng nói thành văn bản. Tóm tắt, phân đoạn người nói và chuyển văn bản thành giọng nói **đã được tạm ẩn** khỏi thanh điều hướng; mã nguồn vẫn được giữ và chỉ bật lại khi cấu hình `ENABLE_DEFERRED_FEATURES=true` (backend) và `VITE_ENABLE_DEFERRED=1` (frontend). Nội dung dưới đây mô tả các chức năng đó để tham khảo.

## Tổng quan {#overview}

Nhóm **CÔNG CỤ AI** trên thanh bên gồm ba màn hình bổ trợ cho việc nhận diện giọng nói:

| Công cụ | Trả lời câu hỏi | Chạy ở đâu |
|---|---|---|
| [Phân đoạn người nói](/diarization) | Ai nói lúc nào? | Local (Sortformer, pyannote) hoặc cloud (Amazon Transcribe) |
| [Tóm tắt nội dung](/summary) | Cuộc nói chuyện có những ý chính nào? | Chỉ cloud (Gemini hoặc Amazon Bedrock) |
| [Chuyển văn bản thành giọng nói](/tts) | Đoạn văn bản này đọc lên nghe thế nào? | Chỉ cloud (Amazon Polly) |

Mọi thao tác dùng cloud đều hỏi xác nhận trước khi gửi dữ liệu và có thể phát sinh phí. Các dịch vụ cloud cần được cấu hình trước: [Gemini](/guide/setup-gemini), [AWS](/guide/setup-aws).

## Phân đoạn người nói {#diarization}

### Công cụ này làm gì? {#diarization-what}

Phân đoạn người nói (speaker diarization) chia audio thành các **lượt nói** và gán mỗi lượt cho một người nói. Kết quả kết hợp với transcript để bạn đọc được dạng hội thoại: "SPEAKER_1: … / SPEAKER_2: …".

Những điều quan trọng cần hiểu:

- **Nhãn là ẩn danh.** Ứng dụng chỉ biết "giọng thứ nhất", "giọng thứ hai"…, gán nhãn SPEAKER_1, SPEAKER_2. Nó **không nhận dạng danh tính** và không biết ai là thầy giáo, ai là học sinh.
- **Số người nói là ước đoán và có thể sai.** Mô hình tự ước lượng có bao nhiêu giọng. Trong thử nghiệm của dự án trên một cuộc gọi 5 phút có 2 người, Sortformer phát hiện 4 người nói, trong đó 2 nhãn thừa chỉ chiếm rất ít thời lượng [ref:bench-report].
- **Lượt nói đến từ mô hình âm thanh**, không phải do AI đoán từ nội dung chữ.

### Các engine có sẵn {#diarization-engines}

| Engine | Loại | Ghi chú |
|---|---|---|
| NVIDIA Streaming Sortformer | Local | Mặc định. Hỗ trợ **tối đa 4 người nói**. Đã được kiểm thử trong dự án |
| pyannote | Local, tùy chọn | Cần cài đặt và cấp quyền truy cập mô hình riêng; **chưa được kiểm chứng** trong dự án |
| Amazon Transcribe (nhãn người nói) | Cloud | Cần cấu hình AWS; hỏi xác nhận; có phí; chưa được kiểm thử thực tế |

### Các bước thực hiện {#diarization-steps}

1. Mở [Phân đoạn người nói](/diarization). Nếu bạn đến từ nút "Phân đoạn người nói" ở màn hình nhận diện, audio và transcript đã được chọn sẵn.
2. Chọn **audio**: tải lên, chọn file đã tải lên, bản ghi âm, hoặc bộ dữ liệu.
3. Chọn **engine**. Với Sortformer hoặc pyannote, chọn thêm **Thiết bị xử lý** (CPU hoặc GPU).
4. Chọn **công nghệ nhận diện dùng để ghép chữ** (ví dụ Parakeet). Bước này tạo transcript có mốc thời gian để ghép vào các lượt nói. Nếu đã có transcript từ màn hình Nhận diện file ghi âm, ứng dụng dùng lại transcript đó và bỏ qua bước nhận diện.
5. (Tùy chọn) Nhập **số người nói tối đa** nếu bạn biết trước. Không phải engine nào cũng dùng giá trị này.
6. Bấm chạy. Nếu chọn Amazon Transcribe hoặc một công nghệ nhận diện cloud, xác nhận việc gửi audio ra ngoài.
7. Chờ thanh tiến độ: ứng dụng nhận diện chữ (nếu cần), rồi phân đoạn người nói.

### Đọc kết quả {#diarization-results}

- **Dòng thời gian**: mỗi người nói một hàng, các khối màu cho biết họ nói lúc nào. Nhìn vào đây để thấy nhanh ai nói nhiều, ai nói ít, và có nhãn "thừa" chỉ xuất hiện vài giây hay không.
- **Transcript theo lượt nói**: mỗi lượt có mốc thời gian, nhãn người nói và nội dung. Bấm vào một lượt để nghe lại.
- **Bật/tắt nhãn người nói**: ẩn nhãn nếu bạn chỉ cần văn bản liền mạch.
- **Xuất TXT**: tải transcript theo lượt nói (có hoặc không có nhãn, theo lựa chọn hiện tại).
- **Tóm tắt nội dung**: chuyển transcript có nhãn người nói sang [Tóm tắt nội dung](#summarization), giúp bản tóm tắt phân biệt được các ý kiến khác nhau.
- **Kết quả trước đó**: danh sách các lần phân đoạn đã chạy, bấm để mở lại.

::: tip Khi kết quả trông không đúng
- Nếu thấy một nhãn chỉ xuất hiện vài giây, rất có thể đó là nhãn thừa (tiếng ồn, tiếng cười, người nói đổi giọng).
- Hai người có giọng giống nhau có thể bị gộp làm một.
- Nói chồng lên nhau, tiếng ồn lớn và audio điện thoại làm kết quả kém đi.
- Sortformer chỉ phân biệt tối đa 4 người; cuộc họp đông người hơn sẽ bị gộp nhãn.
:::

Kết quả được lưu trong `data/diarizations/`.

## Tóm tắt nội dung {#summarization}

### Công cụ này làm gì? {#summarization-what}

Tóm tắt nội dung gửi transcript tới một mô hình ngôn ngữ lớn trên cloud (**Gemini** hoặc **Amazon Bedrock**) và nhận về bản tóm tắt có cấu trúc. Không có lựa chọn tóm tắt local trong ứng dụng.

Những điều quan trọng:

- **Luôn dùng cloud, luôn hỏi xác nhận.** Hộp thoại nhắc rằng transcript sẽ được gửi tới dịch vụ cloud, có thể phát sinh phí, và không nên gửi dữ liệu học sinh hoặc dữ liệu nội bộ khi chưa được phép.
- **Transcript gốc không bao giờ bị sửa.** Bản tóm tắt được lưu riêng; transcript vẫn hiển thị nguyên văn bên cạnh để bạn đối chiếu.
- Mô hình được hướng dẫn **chỉ dùng thông tin có trong transcript**, không suy đoán; mục nào không có trong transcript sẽ để trống [ref:summarizers]. Tuy vậy, AI vẫn có thể hiểu sai, nhất là khi transcript có lỗi nhận diện. Luôn đọc lại trước khi dùng.

### Các bước thực hiện {#summarization-steps}

1. Mở [Tóm tắt nội dung](/summary).
2. Chọn **đầu vào**:
   - **Transcript** từ một lần nhận diện file.
   - **Bản ghi âm** từ Nhận diện trực tiếp (dùng transcript của bản ghi).
   - **Kết quả phân đoạn người nói** (transcript có nhãn người nói).
   - **Dán văn bản** trực tiếp.
3. Kiểm tra transcript gốc hiển thị đúng nội dung bạn muốn tóm tắt.
4. Chọn **nhà cung cấp**: Gemini hoặc Amazon Bedrock. Nếu nhà cung cấp chưa được cấu hình, ứng dụng hiển thị lý do.
5. (Tùy chọn) Để trống ô mô hình để dùng mô hình mặc định của backend, hoặc nhập **hướng dẫn bổ sung** (ví dụ "nhấn mạnh các quyết định về lịch học").
6. Bấm tạo tóm tắt và **xác nhận** gửi văn bản lên cloud.
7. Khi xong, đọc bản tóm tắt và dùng **Sao chép** hoặc **Xuất Markdown** để lưu lại.

### Ý nghĩa các mục trong bản tóm tắt {#summary-sections}

| Mục | Nội dung |
|---|---|
| **Chủ đề** | Cuộc nói chuyện xoay quanh vấn đề gì |
| **Tổng quan** | Vài câu tóm lược toàn bộ nội dung |
| **Nội dung chính** | Danh sách các ý quan trọng được nói đến |
| **Ý kiến khác nhau** | Những điểm mà người tham gia có quan điểm khác nhau |
| **Nội dung đã thống nhất** | Những điểm mọi người đồng ý |
| **Công việc tiếp theo** | Việc cần làm sau buổi nói chuyện, nếu được nhắc đến |
| **Vấn đề chưa giải quyết** | Câu hỏi hoặc vấn đề còn bỏ ngỏ |
| **Kết luận** | Kết luận được nói ra; để trống nếu buổi nói chuyện không có kết luận |

Mục nào trống nghĩa là mô hình không tìm thấy thông tin đó trong transcript, không phải lỗi.

Mỗi bản tóm tắt cũng lưu mô hình đã dùng, thời gian xử lý, số token và **chi phí ước tính**. Các bản tóm tắt trước đó nằm trong danh sách lịch sử trên cùng màn hình và trong thư mục `data/summaries/`.

## Chuyển văn bản thành giọng nói {#text-to-speech}

### Công cụ này làm gì? {#tts-what}

[Chuyển văn bản thành giọng nói](/tts) (Text to Speech, TTS) dùng **Amazon Polly** để đọc một đoạn văn bản thành file audio. Đây là module thử nghiệm riêng, **không** thuộc benchmark nhận diện giọng nói.

::: warning Không có giọng tiếng Việt
Amazon Polly **không hỗ trợ tiếng Việt**: danh sách ngôn ngữ chính thức của Polly không có vi-VN (kiểm tra ngày 2026-12-09) [ref:polly-langs]. Bạn chỉ dùng được các ngôn ngữ khác như tiếng Anh. Ứng dụng hiển thị rõ "có giọng tiếng Việt trong vùng này hay không" dựa trên danh sách giọng lấy trực tiếp từ AWS.
:::

### Các bước thực hiện {#tts-steps}

1. Cấu hình AWS trước (xem [Cấu hình AWS](/guide/setup-aws)). Khi chưa cấu hình, màn hình báo lỗi và không có giọng nào để chọn.
2. Mở [Chuyển văn bản thành giọng nói](/tts).
3. Chọn **ngôn ngữ**, rồi chọn **giọng đọc**. Danh sách giọng được lấy trực tiếp từ AWS nên luôn phản ánh những giọng hiện có.
4. Chọn **engine** giọng đọc mà giọng đó hỗ trợ.
5. Nhập văn bản, tối đa **3.000 ký tự** [ref:polly-code].
6. Bấm tạo audio và **xác nhận**: Polly tính phí theo số ký tự.
7. Nghe lại trên trình phát và tải file audio nếu cần. File được lưu trong `data/tts/`.

## Đọc thêm {#read-more}

- [AWS cho Speech và GenAI](/knowledge/aws-speech-genai): Transcribe, Bedrock và Polly hoạt động thế nào.
- [Gemini đa phương thức](/knowledge/gemini-multimodal): mô hình Gemini xử lý audio và văn bản ra sao.
