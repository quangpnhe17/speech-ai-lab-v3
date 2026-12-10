---
title: Quản lý mô hình và Cài đặt
description: Ý nghĩa các trạng thái mô hình, tải/nạp/giải phóng, chọn CPU hay GPU, các nhóm cài đặt, ngôn ngữ giao diện và dọn dẹp dữ liệu.
---

## Mô hình local và dịch vụ cloud {#local-model-vs-cloud}

Trong [Quản lý mô hình AI](/models), mỗi dòng là một mô hình hoặc một dịch vụ:

- **Mô hình local** (ví dụ Parakeet, PhoWhisper, Sortformer) là một file lớn nằm trên ổ đĩa của máy chạy backend. Muốn dùng, ứng dụng phải **tải file về** một lần, rồi **nạp vào bộ nhớ** (RAM hoặc bộ nhớ GPU) mỗi khi backend khởi động và cần đến mô hình. Sau khi tải về, mô hình chạy được mà không cần Internet.
- **Dịch vụ cloud** (Gemini, Amazon Transcribe, Bedrock, Polly) không có gì để tải hay nạp. Chỉ cần **cấu hình** thông tin đăng nhập; việc xử lý diễn ra trên máy chủ của nhà cung cấp.

Ví dụ: file mô hình Parakeet nặng khoảng 2,44 GB [ref:bench-report].

## Ý nghĩa các trạng thái {#model-statuses}

| Trạng thái | Nghĩa là gì | Bạn cần làm gì |
|---|---|---|
| **Sẵn sàng sử dụng** | Mô hình đã có trên máy (hoặc dịch vụ đã cấu hình), dùng được ngay | Không cần làm gì; mô hình sẽ tự nạp khi bạn dùng |
| **Cần tải mô hình** | File mô hình chưa có trên máy | Bấm **Tải mô hình**, hoặc cứ dùng: lần nạp đầu sẽ tự tải (cần Internet) |
| **Đang tải** | Ứng dụng đang tải file mô hình về | Chờ; file lớn có thể mất nhiều phút tùy tốc độ mạng |
| **Đã nạp vào bộ nhớ** | Mô hình đang nằm trong RAM hoặc GPU, phản hồi nhanh nhất | Không cần làm gì. Bấm **Giải phóng** nếu cần lấy lại bộ nhớ |
| **Chưa cấu hình dịch vụ** | Dịch vụ cloud chưa có API key hoặc thông tin AWS | Xem [Cấu hình Gemini](/guide/setup-gemini) hoặc [Cấu hình AWS](/guide/setup-aws) |
| **Không khả dụng** | Thiếu thư viện, lỗi khi nạp, hoặc thiết bị không hỗ trợ | Mở rộng dòng để đọc lý do; xem [Khắc phục sự cố](/guide/troubleshooting#model-load-failed) |

Bấm vào mũi tên ở đầu dòng để xem chi tiết: tên mô hình, giấy phép, lý do cấu hình, khả năng (ví dụ có hỗ trợ GPU không), đường dẫn file, thời gian nạp gần nhất và thông báo lỗi nếu có.

## Tải, nạp, giải phóng {#download-load-unload}

### Mô hình nạp khi cần {#load-on-demand}

Bạn **không bắt buộc** phải vào màn hình này trước khi dùng. Khi bạn chọn một mô hình local trên màn hình nhận diện và bấm bắt đầu, ứng dụng tự nạp mô hình nếu nó chưa có trong bộ nhớ. Ứng dụng không bao giờ nạp tất cả mô hình cùng lúc.

Nạp trước bằng tay hữu ích khi bạn sắp có buổi ghi âm trực tiếp và không muốn người nói phải chờ.

### Các nút thao tác {#model-actions}

| Nút | Tác dụng |
|---|---|
| **Tải mô hình** | Tải file mô hình về ổ đĩa. Chỉ cần làm một lần |
| **Nạp** | Nạp mô hình vào bộ nhớ trên thiết bị đang chọn (CPU hoặc GPU) |
| **Nạp lại** | Giải phóng rồi nạp lại, ví dụ để chuyển từ CPU sang GPU hoặc sau khi gặp lỗi |
| **Giải phóng** | Gỡ mô hình khỏi bộ nhớ để lấy lại RAM/GPU. File trên ổ đĩa vẫn còn |
| **Kiểm tra** | Kiểm tra cấu hình và kết nối. Với dịch vụ cloud, bước kiểm tra **không bao giờ** chạy nhận diện có tính phí |

Các bước nạp Parakeet lên GPU:

1. Mở [Quản lý mô hình AI](/models).
2. Ở dòng NVIDIA Parakeet, chọn thiết bị **GPU** trong ô thiết bị.
3. Bấm **Nạp**.
4. Chờ thông báo thành công; trạng thái chuyển thành **Đã nạp vào bộ nhớ** kèm thiết bị đang dùng.

Lần nạp đầu tiên sau khi khởi động backend chậm hơn các lần sau. Trên máy phát triển, lần đầu mất khoảng 11–51 giây, các lần sau 6–9 giây [ref:bench-report].

### Một mô hình local trên GPU tại một thời điểm {#one-model-on-gpu}

Để tránh tràn bộ nhớ GPU, ứng dụng chỉ giữ **một mô hình local trên GPU** cùng lúc. Khi bạn nạp mô hình khác lên GPU (ví dụ chuyển từ Parakeet sang PhoWhisper), mô hình cũ sẽ được tự động giải phóng khỏi GPU [ref:registry]. Lần dùng lại mô hình cũ sẽ phải nạp lại.

Hành vi này do cấu hình `LOCAL_GPU_EXCLUSIVE` (mặc định bật). Trong dự án, khi ba mô hình cùng nằm trên GPU 4 GB, PhoWhisper chậm đến khoảng 40 giây mỗi câu; chính sách một mô hình trên GPU đã khắc phục vấn đề này [ref:bench-report].

## Chọn CPU hay GPU? {#cpu-or-gpu}

| | CPU | GPU |
|---|---|---|
| Có sẵn trên | Mọi máy | Máy có GPU NVIDIA được hỗ trợ |
| Tốc độ (Parakeet, đo trong dự án) | Nhanh hơn thời gian thực khoảng 7 lần với câu ngắn | Nhanh hơn CPU khoảng 4,4 lần với câu ngắn |
| Audio 30 phút | Khoảng 123 giây | Khoảng 15 giây |
| Độ chính xác | Như nhau (WER 5,76% trên VIVOS-50 ở fp32) | Như nhau |
| Khi nào nên dùng | Không có GPU; GPU đang bận việc khác | File dài, benchmark, nhiều phiên trực tiếp |

Số liệu trên lấy từ báo cáo benchmark (run `984090bf` và `200595e8`) [ref:bench-report]. Máy của bạn sẽ cho con số khác.

Lựa chọn GPU bị mờ khi máy không có GPU NVIDIA dùng được, khi PyTorch được cài bản chỉ hỗ trợ CPU, hoặc khi mô hình không hỗ trợ GPU. Xem [Tùy chọn GPU bị vô hiệu](/guide/troubleshooting#gpu-disabled). Giải thích sâu hơn về CPU, GPU và VRAM: [Phần cứng và hạ tầng](/knowledge/hardware-infrastructure).

## Cài đặt {#settings}

[Cài đặt](/settings) lưu các giá trị mặc định dùng trên các màn hình. Bấm **Lưu** sau khi thay đổi. Các nhóm cài đặt:

| Nhóm | Bạn thay đổi được gì |
|---|---|
| **Ngôn ngữ** | Ngôn ngữ giao diện tiếng Việt hoặc tiếng Anh |
| **Ghi âm** | Độ dài đoạn mặc định cho nhận diện trực tiếp, bật/tắt kết quả tạm thời |
| **Công nghệ AI** | Công nghệ nhận diện mặc định và thiết bị xử lý mặc định (CPU/GPU) |
| **So sánh hiệu năng** | Số lần lặp và số lần chạy khởi động mặc định |
| **Chi phí** | Số giờ audio mỗi tháng, chi phí máy chủ và vận hành mỗi tháng (USD), vùng AWS dùng để hiển thị giá |
| **Lưu trữ** | Dung lượng đang dùng và dọn dẹp dữ liệu cũ |
| **Cài đặt nâng cao** | Địa chỉ API backend (để trống nếu frontend và backend chạy cùng máy theo cách cài đặt chuẩn; lưu trên trình duyệt), số tác vụ đồng thời tối đa, cấu hình backend ở chế độ chỉ đọc |

Các giá trị trong Cài đặt được lưu tại `data/settings.json` trên máy chạy backend (riêng ngôn ngữ giao diện và địa chỉ API backend được lưu trên trình duyệt).

### Ngôn ngữ giao diện {#interface-language}

Chuyển ngôn ngữ bằng nút **VI / EN** trên thanh tiêu đề hoặc trong nhóm Ngôn ngữ.

::: note Ngôn ngữ giao diện không đổi ngôn ngữ nhận diện
Đổi sang tiếng Anh chỉ đổi chữ trên giao diện và tài liệu hướng dẫn. Ngôn ngữ nhận diện phụ thuộc vào mô hình: Parakeet CTC 0.6B Vietnamese và PhoWhisper là mô hình dành cho tiếng Việt, dù giao diện đang ở ngôn ngữ nào.
:::

### Thông tin bí mật {#secrets}

API key và thông tin đăng nhập cloud **không bao giờ hiển thị** trên giao diện. Nhóm Nâng cao chỉ cho biết chúng **đã đặt** hay **chưa đặt**. Muốn thay đổi, người quản trị sửa file `backend/.env` rồi khởi động lại backend. Xem [Cấu hình Gemini](/guide/setup-gemini) và [Cấu hình AWS](/guide/setup-aws).

### Lưu trữ và dọn dẹp {#storage-cleanup}

Nhóm **Lưu trữ** cho biết:

- Dung lượng theo từng loại dữ liệu: bản ghi, file tải lên, transcript, benchmark, tóm tắt, phân đoạn người nói, audio TTS và dữ liệu tác vụ nội bộ.
- Tổng dung lượng so với giới hạn (mặc định 20 GB, cấu hình `STORAGE_LIMIT_GB`).
- Dung lượng ổ đĩa còn trống.

Khi chạm giới hạn, ứng dụng từ chối tải lên và ghi âm mới cho đến khi bạn giải phóng chỗ.

Các bước dọn dẹp dữ liệu cũ:

1. Mở [Cài đặt](/settings), nhóm **Lưu trữ**.
2. Nhập số ngày, ví dụ 30.
3. Bấm nút dọn dẹp.
4. Đọc hộp thoại xác nhận: ứng dụng sẽ xóa bản ghi, file tải lên, transcript, lần chạy benchmark, bản tóm tắt, kết quả phân đoạn người nói và audio TTS **cũ hơn số ngày đã nhập**.
5. Bấm đồng ý để xóa, hoặc hủy để giữ nguyên.

::: warning Dữ liệu đã xóa không khôi phục được
Hãy xuất các báo cáo benchmark và transcript cần giữ trước khi dọn dẹp. Dọn dẹp chỉ chạy khi bạn bấm và xác nhận; ứng dụng không tự xóa dữ liệu theo lịch. Mô hình đã tải về không bị ảnh hưởng.
:::

Muốn xóa từng lần chạy benchmark, dùng [Lịch sử thử nghiệm](/guide/benchmark-history#delete).
