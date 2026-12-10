---
title: Bắt đầu sử dụng
description: Ứng dụng làm được gì, công nghệ nào dùng được ngay, khi nào audio được gửi ra ngoài và một vòng làm quen trong 5 phút.
---

## Ứng dụng này là gì? {#what-is-it}

**Speech AI Benchmark Lab** là một "phòng thí nghiệm" chạy trên máy tính của bạn để thử, đo và so sánh các công nghệ **nhận diện giọng nói tiếng Việt** (Speech-to-Text, viết tắt STT: chuyển lời nói thành văn bản).

Bạn không cần biết lập trình hay hiểu sâu về AI. Ứng dụng có giao diện web, mở bằng trình duyệt, và mọi thao tác đều có nút bấm rõ ràng. Hướng dẫn này giải thích từng bước bằng ngôn ngữ thông thường; khi bạn muốn hiểu sâu hơn "vì sao", các liên kết sẽ dẫn sang [Kiến thức AI](/knowledge).

## Ứng dụng giải quyết vấn đề gì? {#problem}

Khi một nhóm dự án cần chọn công nghệ nhận diện giọng nói, những câu hỏi thường gặp là:

- Công nghệ nào nhận diện tiếng Việt **đúng hơn** với loại audio của chúng ta?
- Công nghệ nào **nhanh hơn**, và cần máy tính mạnh đến đâu?
- Dùng dịch vụ cloud thì **tốn bao nhiêu tiền**, tự chạy trên máy riêng thì sao?
- Audio có phải **gửi ra bên ngoài** không?

Thay vì tin vào quảng cáo hay số liệu của người khác, ứng dụng cho phép bạn chạy các công nghệ trên **chính audio của mình**, đo kết quả bằng cùng một cách và lưu lại để so sánh. Số liệu đo trên máy phát triển của dự án được tổng hợp trong `docs/BENCHMARK_REPORT.md` [ref:bench-report].

## Bạn có thể làm gì? {#what-you-can-do}

Các chức năng được chia thành ba nhóm theo mục đích:

| Mục đích | Màn hình | Bạn làm được gì |
|---|---|---|
| **Trải nghiệm** | [Nhận diện trực tiếp](/live), [Nhận diện file ghi âm](/file) | Nói vào micro và xem chữ xuất hiện; tải lên file ghi âm và nhận transcript (bản chữ) có mốc thời gian |
| **Đánh giá** | [So sánh hiệu năng](/benchmark), [Lịch sử thử nghiệm](/history) | Chạy nhiều công nghệ trên cùng một audio, xem bảng so sánh độ chính xác, tốc độ, tài nguyên và chi phí; xuất báo cáo |
| **Học hỏi** | [Kiến thức AI](/knowledge), [Hướng dẫn sử dụng](/guide) | Tìm hiểu cách các mô hình hoạt động, ý nghĩa của từng chỉ số, và cách dùng ứng dụng |

Ngoài ra còn có nhóm **Công cụ AI**: [Phân đoạn người nói](/diarization) (ai nói lúc nào), [Tóm tắt nội dung](/summary) và [Chuyển văn bản thành giọng nói](/tts). Xem [Công cụ AI](/guide/ai-tools).

## Công nghệ nào dùng được ngay? {#ready-technologies}

Ứng dụng phân biệt **AI chạy trên máy (local)** và **dịch vụ AI trên cloud**. Bảng dưới đây mô tả trạng thái trên máy phát triển của dự án tại thời điểm 2026-12-09:

| Công nghệ | Loại | Dùng được ngay? | Ghi chú |
|---|---|---|---|
| NVIDIA Parakeet CTC 0.6B Vietnamese | Local | **Có** | Mô hình nhận diện chính. Chạy trên CPU hoặc GPU; tự nạp vào bộ nhớ khi dùng lần đầu |
| VinAI PhoWhisper-small | Local | Có, **nếu mô hình đã được tải về** | Kiểm tra trong [Quản lý mô hình AI](/models) |
| NVIDIA Sortformer (phân đoạn người nói) | Local | **Có** | Tối đa 4 người nói |
| Google Gemini | Cloud | **Cần cấu hình** API key | Xem [Cấu hình Gemini](/guide/setup-gemini) |
| Amazon Transcribe, Amazon Bedrock, Amazon Polly | Cloud | **Cần cấu hình** tài khoản AWS | Xem [Cấu hình AWS](/guide/setup-aws) |

::: note Trạng thái kiểm thử
Các tích hợp Gemini và AWS đã được viết trong ứng dụng nhưng **chưa được kiểm thử thực tế** trong dự án vì chưa có thông tin đăng nhập (credentials) [ref:bench-report]. Khi chưa cấu hình, ứng dụng vẫn chạy bình thường; các công nghệ này chỉ hiện trạng thái "Chưa cấu hình dịch vụ" và không chọn được.
:::

Cách nhanh nhất để biết công nghệ nào sẵn sàng trên máy của bạn là mở [Quản lý mô hình AI](/models) và xem cột trạng thái. Ý nghĩa từng trạng thái có trong [Quản lý mô hình và Cài đặt](/guide/models-settings#model-statuses).

## Local AI và Cloud AI khác nhau thế nào khi sử dụng? {#local-vs-cloud}

Từ góc nhìn người dùng, khác biệt nằm ở bốn điểm:

| | AI chạy trên máy (local) | Dịch vụ AI trên cloud |
|---|---|---|
| **Audio đi đâu** | Ở lại trên máy tính đang chạy ứng dụng | Được gửi qua Internet tới nhà cung cấp (Google, Amazon) |
| **Cần gì để chạy** | Mô hình đã tải về và đủ RAM; GPU là tùy chọn | API key hoặc tài khoản AWS, kết nối Internet |
| **Chi phí** | Không có phí API; vẫn tốn điện, phần cứng, công vận hành | Trả phí theo lượng audio hoặc lượng văn bản xử lý |
| **Lần chạy đầu** | Chậm hơn vì phải nạp mô hình vào bộ nhớ | Không cần nạp mô hình trên máy |

Khi chọn một công nghệ local, bạn sẽ thấy thêm lựa chọn **Thiết bị xử lý** (CPU hoặc GPU). Với công nghệ cloud, lựa chọn này không xuất hiện vì việc xử lý diễn ra trên máy chủ của nhà cung cấp.

## Audio có bị gửi ra bên ngoài không? {#is-audio-sent-outside}

**Chỉ khi bạn chủ động chọn một công nghệ cloud và bấm xác nhận.**

- Khi dùng Parakeet, PhoWhisper hoặc Sortformer, audio và kết quả chỉ nằm trên máy chạy ứng dụng, trong thư mục `data/`.
- Khi chọn Gemini hoặc một dịch vụ AWS, ứng dụng luôn hiện hộp thoại cảnh báo rằng dữ liệu sẽ được gửi tới dịch vụ cloud và có thể phát sinh chi phí. Nếu bạn bấm hủy, không có gì được gửi đi.
- Phía máy chủ ứng dụng cũng từ chối mọi yêu cầu cloud không kèm xác nhận, nên không thể "lỡ tay" gửi audio ra ngoài [ref:readme].

::: warning Dữ liệu nhạy cảm
Không gửi ghi âm của học sinh, khách hàng hay dữ liệu nội bộ lên cloud khi chưa có sự cho phép phù hợp. Khi không chắc chắn, hãy dùng công nghệ local.
:::

## Những chi phí nào có thể phát sinh? {#costs}

| Loại chi phí | Khi nào phát sinh |
|---|---|
| Phí API của nhà cung cấp cloud | Mỗi lần bạn xác nhận gửi audio hoặc văn bản tới Gemini, Amazon Transcribe, Bedrock hoặc Polly. Benchmark với nhiều lần lặp sẽ gửi cùng một audio nhiều lần |
| Điện năng và hao mòn phần cứng | Khi chạy mô hình local, đặc biệt trên GPU hoặc với audio dài |
| Máy chủ và công vận hành | Nếu sau này triển khai mô hình local cho nhiều người dùng |

"Không có phí API" **không có nghĩa là miễn phí**: chạy local vẫn cần máy, điện và người vận hành. Tab **Ước tính chi phí** trong [So sánh hiệu năng](/benchmark) giúp bạn so sánh hai hướng theo số giờ audio mỗi tháng. Bảng giá tham khảo đã được xác minh ngày 2026-12-09 nằm trong báo cáo benchmark [ref:bench-report].

## Vòng làm quen trong 5 phút {#first-tour}

Trước khi bắt đầu, người cài đặt cần khởi động backend và frontend (lệnh có trong [Khắc phục sự cố](/guide/troubleshooting#start-commands)). Sau đó mở trình duyệt tại `http://localhost:5173`.

1. **Kiểm tra kết nối.** Nhìn lên thanh tiêu đề: trạng thái backend phải báo đang hoạt động. Nếu báo mất kết nối, xem [Backend không hoạt động](/guide/troubleshooting#backend-offline).
2. **Xem công nghệ sẵn sàng.** Mở [Quản lý mô hình AI](/models). Parakeet nên ở trạng thái "Sẵn sàng sử dụng" hoặc "Đã nạp vào bộ nhớ".
3. **Thử nói.** Mở [Nhận diện trực tiếp](/live), bấm "Kiểm tra quyền micro", cho phép trình duyệt dùng micro, rồi bấm "Bắt đầu ghi âm". Nói vài câu tiếng Việt khoảng 20–30 giây. Lần đầu có thể phải chờ mô hình nạp.
4. **Kết thúc và nghe lại.** Bấm "Kết thúc". Phát lại audio, đọc transcript và thử "Tải transcript".
5. **Thử với file.** Mở [Nhận diện file ghi âm](/file), tải lên một file MP3 hoặc WAV ngắn, giữ công nghệ Parakeet, bấm "Bắt đầu nhận diện" và đọc phần tóm tắt kết quả.
6. **Đổi ngôn ngữ giao diện.** Bấm VI / EN trên thanh tiêu đề. Việc này chỉ đổi ngôn ngữ hiển thị, không đổi ngôn ngữ nhận diện.

Khi đã quen, hãy đọc [So sánh hiệu năng](/guide/benchmark) để tự đánh giá các công nghệ trên audio của bạn.

## Đọc tiếp {#next-steps}

- [Nhận diện trực tiếp](/guide/live-transcription) và [Nhận diện file ghi âm](/guide/file-transcription) cho thao tác hằng ngày.
- [Câu hỏi thường gặp](/guide/faq) cho các thắc mắc nhanh.
- [Nền tảng AI](/knowledge/ai-fundamentals) nếu bạn muốn hiểu mô hình AI là gì.
