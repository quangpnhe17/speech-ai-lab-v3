---
title: Bộ dữ liệu kiểm thử và văn bản chuẩn
description: Tạo bộ dữ liệu, thêm audio, nhập và xác minh văn bản chuẩn có phiên bản, dùng trong benchmark.
---

## Bộ dữ liệu kiểm thử dùng để làm gì? {#overview}

Muốn biết một cách xử lý có thực sự tốt hơn, phải chạy nó **nhiều lần trên cùng một tập audio** và so với **văn bản chuẩn** do người kiểm tra. Màn [Bộ dữ liệu kiểm thử](/datasets) lưu các mẫu audio đó cùng thông tin mô tả, để mọi lần benchmark sau dùng lại đúng dữ liệu cũ.

Lab có sẵn ba bộ: VIVOS-50 (50 câu đọc), VIVOS-long (30 phút ghép), VIVOS-50 nối liền (4 phút có dấu câu) và một cuộc gọi hai người không có văn bản chuẩn. Đây là giọng đọc trong phòng yên tĩnh — chưa đại diện cho lớp học thật.

## Tạo bộ dữ liệu {#create}

1. Bấm **Tạo bộ dữ liệu**.
2. Nhập tên thư mục (chữ thường, số, dấu gạch), tên hiển thị và loại dữ liệu (ví dụ “Thảo luận”, “Giọng miền Nam”).
3. Ghi rõ **nguồn** và **sự đồng ý sử dụng** của người nói. Không thu thập dữ liệu học sinh khi chưa được phép.

## Thêm mẫu audio {#add-items}

Chọn bộ dữ liệu, bấm **Thêm mẫu audio**, chọn một file đã tải lên hoặc một bản ghi âm. Audio được **sao chép** vào bộ dữ liệu; bản gốc không đổi. Lab tự đo thời lượng, định dạng, tần số lấy mẫu, số kênh và mã SHA-256 (để biết chắc hai lần benchmark dùng cùng một file). Giọng, số người nói và điều kiện ghi do bạn nhập — lab không đoán.

Bạn cũng có thể lưu thẳng từ màn [Nhận diện trực tiếp](/live) hoặc sau khi dừng Benchmark trực tiếp bằng nút **Lưu bản ghi vào bộ dữ liệu**.

## Văn bản chuẩn và phiên bản {#reference-versions}

- Mỗi lần sửa văn bản chuẩn tạo **một phiên bản mới**; phiên bản cũ không bị ghi đè.
- Trạng thái: **Đã xác minh** (có người nghe lại và kiểm tra), **Chưa xác minh** (mới gõ), **Bản nháp AI** (do máy tạo).
- Bản nháp AI **không bao giờ** được dùng để tính WER. Muốn dùng, hãy sửa lại và lưu thành phiên bản do người nhập, rồi đánh dấu đã xác minh.
- Benchmark ghi lại phiên bản và trạng thái văn bản chuẩn đã dùng, nên kết quả cũ vẫn giải thích được khi văn bản chuẩn thay đổi.

## Cách nhập văn bản chuẩn tốt {#good-reference}

Nghe lại từng câu, gõ **đúng những gì được nói** (kể cả từ tiếng Anh, từ lặp, từ đệm nếu muốn đánh giá bản nguyên văn). Có dấu câu nếu muốn đo dấu câu và ranh giới câu. Không chép kết quả của AI rồi sửa qua loa — sai sót của AI sẽ trở thành “đáp án”.

## Dùng trong benchmark {#use-in-benchmark}

Bấm **Benchmark bộ dữ liệu này** hoặc chọn tab *Bộ dữ liệu* ở bước 1 của [Benchmark chất lượng](/benchmark). Mọi cấu hình chạy trên toàn bộ mẫu; WER được tính gộp (tổng lỗi / tổng số từ chuẩn).

## Xóa mẫu {#delete}

Xóa một mẫu cần xác nhận; audio và các phiên bản văn bản chuẩn của mẫu bị xóa. Các kết quả benchmark cũ vẫn giữ transcript và mã hash của audio. Bộ dữ liệu có sẵn chỉ đọc.
