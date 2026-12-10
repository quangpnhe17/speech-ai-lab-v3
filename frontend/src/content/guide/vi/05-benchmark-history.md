---
title: Lịch sử thử nghiệm
description: Tìm, mở, chạy lại, so sánh, xuất và xóa các lần chạy benchmark đã lưu.
---

## Màn hình này dùng để làm gì? {#overview}

Mỗi lần bạn bấm "Chạy so sánh" trên màn hình [So sánh hiệu năng](/benchmark), ứng dụng tạo một **lần chạy** (run) và lưu toàn bộ cấu hình, thông tin máy, số đo, transcript và báo cáo vào thư mục `data/benchmarks/` trên máy chạy backend. [Lịch sử thử nghiệm](/history) là nơi xem lại tất cả các lần chạy đó.

Lần chạy được lưu **vĩnh viễn cho đến khi bạn xóa**. Ứng dụng không tự xóa lần chạy nào, trừ khi bạn chủ động dùng chức năng dọn dẹp lưu trữ trong Cài đặt (xem [Xóa lần chạy](#delete)).

## Tìm một lần chạy cũ {#find}

Danh sách hiển thị các lần chạy với các cột:

| Cột | Ý nghĩa |
|---|---|
| File | Tên audio, tên bộ dữ liệu, hoặc tên bạn đặt cho lần chạy |
| Thời gian | Ngày giờ bắt đầu chạy |
| Thời lượng audio | Tổng thời lượng audio đã dùng |
| Công nghệ | Các công nghệ đã so sánh, kèm thiết bị (ví dụ Parakeet trên CPU và GPU) |
| Trạng thái | Xem bảng bên dưới |

Ý nghĩa các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| Đang chờ / Đang chạy | Lần chạy chưa xong; mở ra để xem tiến độ |
| Hoàn thành | Có đầy đủ kết quả và báo cáo |
| Đã hủy | Bạn đã bấm Hủy; phần kết quả đã có trước khi hủy vẫn được lưu |
| Thất bại | Có lỗi khiến lần chạy dừng; mở ra để xem thông báo lỗi |
| Bị gián đoạn | Backend bị tắt hoặc khởi động lại trong lúc đang chạy |

Mẹo: đặt **tên** cho lần chạy ở phần cài đặt nâng cao trước khi chạy (ví dụ "Họp tuần 12 — CPU vs GPU") để dễ tìm lại sau này.

## Mở một lần chạy {#open}

1. Mở [Lịch sử thử nghiệm](/history).
2. Ở dòng cần xem, bấm **"Xem kết quả"**.
3. Trang kết quả hiện ra giống như ngay sau khi chạy: bảng tổng quan, nhận xét, so sánh transcript, chi tiết kỹ thuật và các nút xuất báo cáo. Cách đọc từng phần: [Đọc bảng kết quả](/guide/benchmark#reading-results).

Nếu lần chạy vẫn đang chạy, trang hiển thị tiến độ và tự cập nhật cho đến khi xong.

## Chạy lại một lần chạy {#rerun}

"Chạy lại" tạo **một lần chạy mới** với **đúng cấu hình cũ**: cùng audio, cùng văn bản chuẩn, cùng danh sách công nghệ, số lần lặp và chế độ. Lần chạy cũ được giữ nguyên để bạn so sánh.

1. Mở [Lịch sử thử nghiệm](/history).
2. Ở dòng cần chạy lại, bấm **"Chạy lại"**.
3. Ứng dụng chuyển sang trang của lần chạy mới và hiển thị tiến độ.

Dùng chạy lại khi:

- Muốn kiểm tra kết quả có ổn định không (tốc độ thường dao động giữa các lần chạy).
- Vừa đổi phần cứng, driver hoặc cài đặt máy và muốn đo lại.
- Muốn chạy lại sau khi lần trước thất bại vì một lỗi đã được khắc phục.

::: warning Lưu ý khi chạy lại
- Audio gốc phải **vẫn còn**. Nếu file tải lên hoặc bản ghi đã bị xóa (ví dụ do dọn dẹp lưu trữ), lần chạy lại sẽ thất bại.
- Nếu lần chạy có **công nghệ cloud**, chạy lại sẽ gửi audio ra ngoài thêm lần nữa và **phát sinh phí thật**.
- Muốn đổi cấu hình (thêm công nghệ, đổi số lần lặp), hãy tạo lần chạy mới trên [So sánh hiệu năng](/benchmark) thay vì chạy lại.
:::

## So sánh nhiều lần chạy {#compare}

1. Mở [Lịch sử thử nghiệm](/history).
2. Đánh dấu ô chọn ở đầu **ít nhất hai** dòng.
3. Bấm **"So sánh"**.
4. Trang kết quả mở ra với tất cả công nghệ của các lần chạy đã chọn trong cùng một bảng và cùng các biểu đồ. Mỗi dòng ghi rõ thuộc lần chạy nào (mã 8 ký tự đầu).

Gợi ý sử dụng:

- So sánh lần chạy gốc và lần chạy lại để xem độ ổn định của tốc độ.
- So sánh cùng cấu hình trên hai bộ audio khác nhau (ví dụ giọng đọc sạch và hội thoại thật) để thấy chất lượng phụ thuộc dữ liệu thế nào.

::: note So sánh công bằng
Chỉ nên đặt các con số cạnh nhau khi các lần chạy dùng **cùng audio và cùng văn bản chuẩn**, hoặc khi bạn cố ý muốn thấy ảnh hưởng của dữ liệu. Tốc độ của hai lần chạy trên hai máy khác nhau không so sánh trực tiếp được; xem thông tin máy trong Chi tiết kỹ thuật.
:::

## Xuất báo cáo {#export}

Bạn có thể xuất báo cáo ở hai nơi:

- **Ngay trong danh sách**: dùng hành động **"Xuất"** ở từng dòng.
- **Trong trang kết quả**: bốn nút **JSON, CSV, MD, TXT** ở đầu trang.

Ý nghĩa từng định dạng: [Xuất báo cáo](/guide/benchmark#export). Báo cáo chỉ có khi lần chạy đã kết thúc; nếu bấm xuất khi lần chạy còn đang chạy, ứng dụng báo báo cáo chưa sẵn sàng (xem [Báo cáo chưa sẵn sàng](/guide/troubleshooting#report-not-ready)).

## Xóa lần chạy {#delete}

1. Mở [Lịch sử thử nghiệm](/history).
2. Ở dòng cần xóa, bấm **"Xóa"**.
3. Ứng dụng hỏi xác nhận. Bấm đồng ý để xóa, hoặc hủy để giữ lại.

Khi xóa, toàn bộ thư mục của lần chạy trong `data/benchmarks/` bị xóa và **không khôi phục được**. Hãy xuất báo cáo trước nếu bạn cần giữ số liệu. Không xóa được lần chạy đang chạy; hãy hủy nó trước.

Xóa một lần chạy **không** xóa file audio, bản ghi hay transcript dùng trong lần chạy đó.

### Dọn dẹp tự động có xảy ra không? {#automatic-cleanup}

**Không.** Ứng dụng không tự xóa dữ liệu theo thời gian. Cách duy nhất để xóa hàng loạt là chức năng dọn dẹp lưu trữ trong [Cài đặt](/settings): bạn chọn số ngày, và ứng dụng xóa các bản ghi, file tải lên, transcript, lần chạy benchmark, bản tóm tắt, kết quả phân đoạn người nói và audio chuyển văn bản thành giọng nói **cũ hơn số ngày đó**, sau khi bạn xác nhận. Xem [Lưu trữ và dọn dẹp](/guide/models-settings#storage-cleanup).

Khi tổng dung lượng chạm giới hạn (mặc định 20 GB), ứng dụng từ chối tải lên hoặc ghi âm mới cho đến khi bạn xóa bớt dữ liệu; nó không tự xóa lần chạy cũ để lấy chỗ.
