---
title: Câu hỏi thường gặp
description: Câu trả lời ngắn, trực tiếp cho những thắc mắc phổ biến về mô hình, chi phí, dữ liệu và benchmark.
---

## Mô hình và thiết bị {#models-devices}

### Vì sao Parakeet không cần API Key? {#why-no-api-key}

Vì Parakeet **chạy ngay trên máy của bạn**, không gọi tới dịch vụ của ai cả. API key chỉ cần khi bạn dùng dịch vụ của một công ty khác qua Internet (như Gemini hay AWS) để họ biết ai đang dùng và tính phí. File mô hình Parakeet được tải về một lần từ Hugging Face; sau đó nhận diện chạy hoàn toàn offline [ref:readme].

Xem thêm: [Quản lý mô hình và Cài đặt](/guide/models-settings#local-model-vs-cloud), [NVIDIA Parakeet](/knowledge/nvidia-parakeet).

### Vì sao lần đầu chạy mô hình chậm hơn? {#why-first-run-slow}

Lần đầu, ứng dụng phải **nạp mô hình từ ổ đĩa vào bộ nhớ** (và khởi tạo thư viện AI, GPU). Việc này chỉ xảy ra một lần cho đến khi backend khởi động lại hoặc mô hình bị giải phóng. Trên máy phát triển, lần nạp đầu của Parakeet mất khoảng 11–51 giây tùy CPU/GPU, các lần sau 6–9 giây [ref:bench-report]. Thời gian nạp được ghi riêng và không tính vào tốc độ xử lý.

Mẹo: bấm **Nạp** trong [Quản lý mô hình AI](/models) trước khi cần dùng. Chi tiết: [Mô hình chưa được nạp](/guide/live-transcription#model-not-loaded).

### CPU hay GPU phù hợp hơn? {#cpu-or-gpu}

- Có GPU NVIDIA dùng được → **chọn GPU** cho file dài, benchmark và nhận diện trực tiếp nhiều người. Trong dự án, GPU nhanh hơn CPU khoảng 4,4 lần với cùng độ chính xác [ref:bench-report].
- Không có GPU, hoặc GPU đang bận → **CPU** vẫn dùng tốt: CPU 8 nhân của máy phát triển xử lý nhanh hơn thời gian thực khoảng 7 lần.

So sánh đầy đủ: [Chọn CPU hay GPU](/guide/models-settings#cpu-or-gpu).

### Vì sao GPU hết bộ nhớ? {#gpu-out-of-memory}

Bộ nhớ GPU (VRAM) thường nhỏ hơn nhiều so với RAM. Parakeet ở fp32 dùng khoảng 2,4 GB VRAM khi chạy [ref:bench-report]; trên GPU 4 GB, chỉ cần thêm một mô hình khác hoặc một ứng dụng khác dùng GPU (game, phần mềm đồ họa, trình duyệt có tăng tốc phần cứng) là có thể hết chỗ.

Ứng dụng đã giới hạn **một mô hình local trên GPU tại một thời điểm**. Nếu vẫn hết bộ nhớ: đóng ứng dụng khác dùng GPU, bấm **Giải phóng** các mô hình không dùng, giảm kích thước lô về 1, hoặc chuyển sang CPU. Xem [GPU hết bộ nhớ](/guide/troubleshooting#gpu-out-of-memory).

## Chất lượng nhận diện {#quality}

### Vì sao audio nhận diện sai? {#why-wrong-transcript}

Nguyên nhân thường gặp:

- **Chất lượng audio**: tiếng ồn, tiếng vọng, micro xa, audio điện thoại băng hẹp. Trong dự án, audio cuộc gọi cho kết quả kém rõ rệt so với giọng đọc sạch [ref:bench-report].
- **Cách nói**: nhiều người nói chồng lên nhau, nói nhanh, giọng địa phương mạnh, chen từ tiếng Anh, tên riêng hoặc thuật ngữ hiếm.
- **Cách chia đoạn**: cắt cứng giữa chừng một từ làm mất hoặc sai từ ở ranh giới. Trên audio dài 30 phút, cắt đoạn 10 giây tại khoảng lặng cho WER 7,84% so với 11,58% khi cắt cứng 10 giây [ref:bench-report].
- **Giới hạn của mô hình**: không mô hình nào hoàn hảo.

Cách cải thiện: thu âm gần micro, giảm ồn, mỗi lần một người nói; với file dài dùng chế độ cả file hoặc cắt tại khoảng lặng. Muốn biết công nghệ nào hợp với audio của bạn, chạy [So sánh hiệu năng](/guide/benchmark).

### Vì sao không có WER? {#why-no-wer}

Vì WER (tỉ lệ lỗi từ) **chỉ tính được khi có văn bản chuẩn** — bản chép tay chính xác do con người kiểm tra. Không có "đáp án" thì không chấm được điểm, nên ứng dụng hiển thị N/A thay vì đoán. Ứng dụng không bao giờ lấy đầu ra của một mô hình khác làm đáp án.

Cách có WER: dán văn bản chuẩn trước khi bấm bắt đầu ở [Nhận diện file ghi âm](/file) hoặc [So sánh hiệu năng](/benchmark), hoặc chọn một bộ dữ liệu có sẵn văn bản chuẩn. Xem [Văn bản chuẩn là gì?](/guide/benchmark#reference-transcript).

### Vì sao transcript trực tiếp bị chậm? {#why-live-slow}

Nhận diện trực tiếp chạy **theo từng đoạn** (mặc định 10 giây): ứng dụng phải chờ đủ một đoạn rồi mới nhận diện. Vì vậy chữ xuất hiện sau khoảng độ dài đoạn cộng thêm khoảng 1 giây xử lý [ref:bench-report]. Nếu độ trễ tăng dần, máy đang xử lý không kịp: chuyển sang GPU hoặc đóng tác vụ nặng khác. Chi tiết: [Transcript cập nhật chậm](/guide/live-transcription#slow-transcript).

## Cloud, dữ liệu và chi phí {#cloud-data-cost}

### Vì sao Gemini hoặc AWS chưa sử dụng được? {#why-cloud-unavailable}

Vì chưa được **cấu hình**. Gemini cần API key (`GEMINI_API_KEY`); AWS cần thông tin đăng nhập AWS, vùng (`AWS_REGION`) và với Transcribe dạng file còn cần một S3 bucket (`AWS_S3_BUCKET`) [ref:readme]. Khi thiếu, các công nghệ này hiện "Chưa cấu hình dịch vụ" và không chọn được, còn ứng dụng vẫn chạy bình thường với công nghệ local.

Người quản trị có thể cấu hình theo [Cấu hình Gemini](/guide/setup-gemini) và [Cấu hình AWS](/guide/setup-aws). Lưu ý: trong dự án, Gemini và AWS chưa được kiểm thử thực tế vì chưa có credentials [ref:bench-report].

### Dữ liệu ghi âm được lưu ở đâu? {#where-is-data-stored}

Trên **máy chạy backend**, trong thư mục `data/` của dự án [ref:readme]:

| Thư mục | Nội dung |
|---|---|
| `data/recordings/` | Bản ghi từ Nhận diện trực tiếp (file WAV và transcript) |
| `data/uploads/` | File bạn tải lên (file gốc và bản chuyển đổi 16 kHz) |
| `data/transcriptions/` | Kết quả nhận diện file |
| `data/benchmarks/` | Các lần chạy benchmark và báo cáo |
| `data/summaries/`, `data/diarizations/`, `data/tts/` | Kết quả của các công cụ AI |
| `data/datasets/` | Bộ dữ liệu benchmark đã chuẩn bị |

Người quản trị có thể đổi vị trí bằng cấu hình `DATA_DIR` [ref:config]. Dung lượng đang dùng xem trong [Cài đặt](/settings).

### Audio có được gửi ra cloud không? {#is-audio-sent-to-cloud}

**Không, trừ khi bạn chọn một công nghệ cloud và bấm xác nhận.** Với Parakeet, PhoWhisper và Sortformer, mọi thứ ở lại trên máy. Khi chọn Gemini hoặc dịch vụ AWS, ứng dụng luôn hiện hộp thoại cảnh báo; nếu bạn hủy, không có gì được gửi. Backend cũng từ chối mọi yêu cầu cloud thiếu xác nhận [ref:transcriptions-api]. Người quản trị có thể tắt hẳn cloud bằng cấu hình `ALLOW_CLOUD=false` [ref:config].

Xem [Audio có bị gửi ra bên ngoài không?](/guide/getting-started#is-audio-sent-outside).

### Sử dụng ứng dụng có mất tiền không? {#does-it-cost-money}

- **Công nghệ local**: không có phí API. Bạn vẫn tốn điện, hao mòn phần cứng, và nếu triển khai thật thì tốn máy chủ và công vận hành.
- **Công nghệ cloud**: **có**, mỗi lần bạn xác nhận gửi dữ liệu. Benchmark với nhiều lần lặp gửi cùng audio nhiều lần nên chi phí nhân lên; ứng dụng cho biết số lần gửi trước khi bạn xác nhận.

Bảng giá tham khảo (xác minh 2026-12-09): Amazon Transcribe dạng file khoảng 0,36 USD mỗi giờ audio, dạng streaming khoảng 0,60 USD; Gemini 3.5 Flash-Lite ước tính khoảng 0,09 USD mỗi giờ audio [ref:bench-report]. Giá có thể thay đổi; luôn kiểm tra trang giá chính thức của nhà cung cấp. Dùng tab **Ước tính chi phí** trong [So sánh hiệu năng](/benchmark) để tính theo nhu cầu của bạn.

## Benchmark và báo cáo {#benchmark-reports}

### Làm thế nào để chạy lại benchmark? {#how-to-rerun}

1. Mở [Lịch sử thử nghiệm](/history).
2. Ở dòng cần chạy lại, bấm **"Chạy lại"**.
3. Ứng dụng tạo một lần chạy mới với đúng cấu hình cũ; lần chạy cũ được giữ nguyên.

Audio gốc phải vẫn còn. Nếu lần chạy có công nghệ cloud, chạy lại sẽ phát sinh phí lần nữa. Chi tiết: [Chạy lại một lần chạy](/guide/benchmark-history#rerun).

### Làm thế nào để đọc và xuất báo cáo? {#how-to-read-export-report}

**Đọc**: mở lần chạy trong [Lịch sử thử nghiệm](/history). Bắt đầu từ bảng tổng quan: WER/CER thấp hơn là chính xác hơn, RTF thấp hơn là nhanh hơn. Sau đó xem phần so sánh transcript để hiểu loại lỗi. Hướng dẫn từng cột: [Đọc bảng kết quả](/guide/benchmark#reading-results).

**Xuất**: dùng các nút **JSON, CSV, MD, TXT** ở đầu trang kết quả hoặc hành động **Xuất** trong danh sách lịch sử. CSV mở được bằng Excel; MD hợp để dán vào tài liệu dự án. Chi tiết: [Xuất báo cáo](/guide/benchmark#export).

### Có thể tin hoàn toàn vào kết quả benchmark không? {#can-i-trust-results}

Chỉ trong phạm vi dữ liệu và máy đã đo. Một lần chạy là một mẫu; kết quả trên giọng đọc sạch lạc quan hơn audio thật; và một số kết quả có thể bị ảnh hưởng do mô hình đã "học" dữ liệu thử (như PhoWhisper trên VIVOS) [ref:bench-report]. Xem [Giới hạn của kết quả benchmark](/guide/benchmark#limitations).

## Giao diện {#interface}

### Đổi ngôn ngữ giao diện có đổi ngôn ngữ nhận diện không? {#interface-language}

Không. Nút VI / EN chỉ đổi chữ trên giao diện. Các mô hình nhận diện trong ứng dụng là mô hình tiếng Việt. Xem [Ngôn ngữ giao diện](/guide/models-settings#interface-language).
