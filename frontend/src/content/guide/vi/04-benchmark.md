---
title: So sánh hiệu năng (Benchmark)
description: Chạy nhiều công nghệ trên cùng một audio, đọc bảng kết quả, cân nhắc chất lượng và tốc độ, xuất báo cáo và hiểu giới hạn của kết quả.
---

## Benchmark là gì? {#what-is-benchmark}

**Benchmark** là một phép thử có kiểm soát: cho nhiều công nghệ cùng xử lý **cùng một audio**, đo kết quả **theo cùng một cách**, rồi đặt cạnh nhau để so sánh. Màn hình [So sánh hiệu năng](/benchmark) làm việc này tự động và lưu mọi lần chạy vào [Lịch sử thử nghiệm](/history).

Một lần benchmark trả lời các câu hỏi như:

- Parakeet trên CPU và trên GPU khác nhau bao nhiêu về tốc độ? Có khác về độ chính xác không?
- Parakeet và PhoWhisper, mô hình nào sai ít hơn trên audio của chúng ta?
- Cách chia đoạn audio ảnh hưởng thế nào đến tỉ lệ lỗi?

## Ba chế độ benchmark {#three-modes}

| Chế độ | Audio đến từ | Dùng để |
|---|---|---|
| **Micro trực tiếp** | Bạn nói ngay trên màn Benchmark; chỉ mở một micro, mọi cấu hình nhận cùng một luồng audio | So sánh trực quan trong lúc nói, các kết quả hiện song song |
| **File ghi âm** | File, bản ghi hoặc bộ dữ liệu, xử lý nhanh nhất có thể | So sánh chất lượng có kiểm soát, lặp lại nhiều lần |
| **Phát lại theo thời gian thực** | Audio có sẵn được phát vào luồng nhận diện trực tiếp đúng nhịp gốc, từng cấu hình một | Đo độ trễ, độ ổn định của kết quả tạm thời, tái lập cùng một tình huống |

File Benchmark **không** giống Phát lại: File có thể chạy nhanh hơn thời gian thực và dùng cách chia audio cho file; Phát lại dùng đúng luồng nhận diện trực tiếp. Sau Benchmark trực tiếp, hãy nghe lại, nhập văn bản chuẩn rồi bấm **Lưu thành kết quả benchmark**; chạy lại một lần benchmark trực tiếp sẽ phát lại audio đã ghi.

Mỗi cấu hình là một **pipeline**: công nghệ, thiết bị, tiền xử lý, cách chia audio, cách ghép và xử lý văn bản. Dùng **Mẫu thí nghiệm** để có sẵn các cấu hình chỉ khác nhau một yếu tố. Kiến thức nền: [Phân đoạn audio và chất lượng transcript](/knowledge/segmentation-quality).

## Vì sao phải dùng cùng một audio? {#same-audio}

Kết quả nhận diện phụ thuộc rất nhiều vào audio: giọng đọc sạch trong phòng yên tĩnh cho tỉ lệ lỗi thấp hơn hẳn cuộc gọi điện thoại ồn ào. Nếu mỗi công nghệ được thử trên một audio khác nhau, bạn không biết sự khác biệt đến từ công nghệ hay từ audio.

Dùng chung audio và chung văn bản chuẩn giúp loại bỏ yếu tố đó. Vì lý do tương tự, ứng dụng mặc định chạy **tuần tự** từng công nghệ để chúng không tranh nhau CPU/GPU và làm sai lệch số đo tốc độ.

## Văn bản chuẩn là gì? {#reference-transcript}

**Văn bản chuẩn** (reference transcript) là bản chép lại **chính xác** những gì được nói trong audio, do **con người** viết hoặc kiểm tra. Đây là "đáp án" để chấm điểm từng công nghệ.

- **Có văn bản chuẩn** → ứng dụng tính được tỉ lệ lỗi WER và CER cho mỗi công nghệ.
- **Không có văn bản chuẩn** → vẫn so sánh được tốc độ, tài nguyên và chi phí, nhưng cột độ chính xác hiển thị N/A.

::: warning Không dùng kết quả của AI làm văn bản chuẩn
Ứng dụng không bao giờ lấy đầu ra của một mô hình làm đáp án. Nếu bạn tự làm như vậy, bạn chỉ đo được mức giống nhau giữa hai mô hình, không đo được mô hình nào đúng.
:::

Cách soạn văn bản chuẩn tốt:

1. Nghe lại audio và gõ đúng từng từ được nói, kể cả từ lặp, từ đệm nếu chúng thực sự được nói.
2. Không sửa câu cho "hay hơn", không tóm tắt.
3. Kiểm tra lại dấu thanh tiếng Việt: thiếu hoặc sai dấu được tính là lỗi.

## Chạy benchmark {#how-to-run}

1. Mở [So sánh hiệu năng](/benchmark).
2. **Bước 1 — Dữ liệu đầu vào.** Chọn một trong ba nguồn:
   - **Tải lên** một file mới hoặc chọn file đã tải lên trước đó.
   - **Bản ghi âm** từ [Nhận diện trực tiếp](/live) (nút "So sánh với công nghệ khác" sau khi ghi âm sẽ chọn sẵn bản ghi).
   - **Bộ dữ liệu (dataset)**: các bộ dữ liệu công khai đã có văn bản chuẩn, ví dụ VIVOS. Bộ dữ liệu phải được người cài đặt chuẩn bị trước bằng script `prepare_datasets.py` [ref:readme]; nếu danh sách trống, nhờ người quản trị chạy script này.
3. **Bước 2 — Văn bản chuẩn.** Dán văn bản chuẩn của audio. Bỏ qua bước này nếu bạn chọn dataset (dataset đã có sẵn văn bản chuẩn).
4. **Bước 3 — Công nghệ cần so sánh.** Bấm **"Thêm công nghệ"** cho mỗi cấu hình muốn thử, rồi chọn công nghệ, thiết bị (CPU/GPU) và cách chia đoạn cho từng dòng. Xem [Chọn công nghệ](#choosing-technologies).
5. **Bước 4 — Cài đặt nâng cao** (không bắt buộc):
   - **Số lần lặp**: chạy lại mỗi công nghệ nhiều lần để số đo tốc độ ổn định hơn.
   - **Số lần chạy khởi động (warm-up)**: các lần chạy đầu không được tính, để loại bỏ độ chậm của lần đầu.
   - **Chế độ**: **tuần tự** (khuyến nghị, số đo sạch), **song song** (mọi công nghệ cùng lúc; số đo tốc độ không so sánh được với nhau) hoặc **đồng thời** (nhiều yêu cầu cùng lúc tới một công nghệ, để đo khả năng chịu tải).
   - **Đo thời gian khởi động lạnh**: giải phóng mô hình trước khi chạy để đo cả thời gian nạp mô hình.
6. Bấm **"Chạy so sánh"**.
7. Nếu có công nghệ cloud, ứng dụng cho biết audio sẽ được gửi bao nhiêu lần (số lần lặp + số lần warm-up, nhân với số yêu cầu đồng thời nếu có) và hỏi xác nhận vì sẽ phát sinh phí thật.
8. Theo dõi tiến độ: thanh phần trăm và trạng thái của từng công nghệ. Bấm **Hủy** nếu muốn dừng; phần kết quả đã có vẫn được lưu.
9. Khi hoàn thành, trang kết quả tự mở ra.

## Chọn công nghệ để so sánh {#choosing-technologies}

Một "công nghệ" trong benchmark là một tổ hợp: **mô hình × thiết bị × độ chính xác số × cách chia đoạn**. Một số cách kết hợp hữu ích:

| Câu hỏi bạn muốn trả lời | Thêm các dòng sau |
|---|---|
| GPU nhanh hơn CPU bao nhiêu? | Parakeet / CPU và Parakeet / GPU, cùng cách chia đoạn |
| Mô hình nào chính xác hơn? | Parakeet / GPU và PhoWhisper / GPU, cùng cách chia đoạn |
| Chia đoạn ảnh hưởng ra sao? | Parakeet / GPU với chia đoạn "cả file", "cố định 10 s", "cắt tại khoảng lặng 10 s" |
| Local hay cloud? | Parakeet / GPU và Gemini hoặc Amazon Transcribe (cần cấu hình, có phí) |

Lưu ý:

- Công nghệ chưa cấu hình không chọn được. Thiết bị GPU chỉ chọn được khi máy và mô hình hỗ trợ.
- Chỉ một mô hình local nằm trên GPU tại một thời điểm; khi chuyển sang mô hình khác, ứng dụng tự giải phóng mô hình trước. Vì vậy chạy tuần tự là lựa chọn an toàn.
- Amazon Polly là công nghệ chuyển văn bản thành giọng nói, **không** nằm trong benchmark nhận diện.

## Đọc bảng kết quả {#reading-results}

Trang kết quả gồm các phần sau.

### Bảng tổng quan {#overview-table}

Mỗi dòng là một công nghệ. Các cột chính:

| Cột | Ý nghĩa | Tốt hơn khi |
|---|---|---|
| Công nghệ | Mô hình, thiết bị, cách chia đoạn; kèm số lần chạy thành công | — |
| WER (chuẩn hóa) | Tỉ lệ từ sai/thiếu/thừa so với văn bản chuẩn, bỏ qua chữ hoa và dấu câu | Thấp hơn |
| CER (chuẩn hóa) | Như WER nhưng tính theo ký tự | Thấp hơn |
| WER (nghiêm ngặt) | Tính cả chữ hoa và dấu câu | Thấp hơn |
| S / D / I | Số từ bị thay thế (sai) / bị thiếu / bị thừa | Thấp hơn |
| RTF | Thời gian xử lý ÷ thời lượng audio. Nhỏ hơn 1 là nhanh hơn thời gian thực | Thấp hơn |
| Độ trễ (trung bình / p50 / p95) | Thời gian chờ mỗi yêu cầu; p95 chỉ hiện khi có từ 20 mẫu trở lên | Thấp hơn |
| Nạp mô hình | Thời gian nạp lạnh, hoặc "warm" nếu mô hình đã có trong bộ nhớ | Thấp hơn |
| CPU / RAM / GPU / VRAM | Tài nguyên máy đã dùng | Thấp hơn |
| Chi phí / giờ audio | Phí API ước tính cho một giờ audio; local không có phí API | Thấp hơn |

Với các công nghệ cloud, CPU/RAM chỉ là của máy bạn (phần gửi và nhận dữ liệu), không phải tài nguyên của nhà cung cấp.

### Nhận xét dựa trên dữ liệu {#observations}

Phần nhận xét tóm tắt bằng lời những điểm nổi bật từ chính số đo (công nghệ nào sai ít nhất, nhanh nhất…). Nhận xét chỉ dựa trên lần chạy này; hãy đọc kèm [giới hạn của kết quả](#limitations).

### So sánh transcript {#transcript-comparison}

Văn bản của từng công nghệ được đặt cạnh văn bản chuẩn, các chỗ khác biệt được tô màu: từ sai, từ bị thiếu, từ thừa. Với dataset nhiều câu, chọn từng mục trong danh sách để xem. Đây là cách nhanh nhất để hiểu **loại lỗi**: lỗi dấu thanh, lỗi tên riêng, hay mất cả cụm ở chỗ cắt đoạn.

### Chi tiết kỹ thuật {#technical-details}

Biểu đồ WER/CER, RTF, độ trễ và CPU; thông tin máy lúc chạy (CPU, RAM, GPU, phiên bản thư viện) và cấu hình đầy đủ của lần chạy. Thông tin máy quan trọng khi so sánh với kết quả chạy trên máy khác.

## So sánh chất lượng và tốc độ {#quality-vs-speed}

Hiếm khi một công nghệ thắng ở mọi cột. Cách cân nhắc gợi ý:

1. **Lọc theo chất lượng trước.** Loại các công nghệ có WER quá cao so với nhu cầu (ví dụ phụ đề cần ít lỗi hơn ghi chú nội bộ).
2. **Sau đó xét tốc độ.** Với nhận diện trực tiếp, RTF phải nhỏ hơn 1 rõ rệt để máy theo kịp người nói. Với xử lý file hằng đêm, tốc độ ít quan trọng hơn.
3. **Cuối cùng xét chi phí và dữ liệu.** Công nghệ cloud có phí theo giờ audio và gửi audio ra ngoài; công nghệ local cần phần cứng và vận hành.

::: project Ví dụ đo trong dự án
Run `984090bf` (VIVOS-50, 3 lần lặp + 1 warm-up): Parakeet CPU và GPU có **cùng** WER 5,76%, nhưng GPU có RTF 0,034 so với 0,151 trên CPU, tức nhanh hơn khoảng 4,4 lần. GPU fp16 không nhanh hơn mà WER tăng lên 8,80% [ref:bench-report].
:::

Tab **Ước tính chi phí** trên màn hình So sánh hiệu năng giúp quy đổi sang chi phí theo tháng với số giờ audio của bạn, và có thể dùng RTF đo được của Parakeet. Công thức chi tiết: [Đánh giá benchmark](/knowledge/benchmark-evaluation) và máy tính chi phí trong [Công cụ tính](/knowledge/tools).

## Xuất báo cáo {#export}

Ở đầu trang kết quả có bốn nút xuất:

| Định dạng | Nội dung | Dùng khi |
|---|---|---|
| **JSON** | Toàn bộ kết quả chi tiết | Lưu trữ, xử lý bằng công cụ khác |
| **CSV** | Bảng số liệu theo công nghệ | Mở bằng Excel/Google Sheets để vẽ biểu đồ |
| **MD** | Báo cáo Markdown dễ đọc | Dán vào wiki, tài liệu dự án |
| **TXT** | Cùng nội dung báo cáo dưới dạng văn bản thuần | Gửi qua email, chat |

Các nút xuất chỉ dùng được khi lần chạy đã hoàn thành. Bạn cũng có thể xuất từ [Lịch sử thử nghiệm](/guide/benchmark-history#export).

## Giới hạn của kết quả benchmark {#limitations}

Hãy đọc mọi con số với các lưu ý sau:

- **Một lần chạy chỉ là một mẫu.** Tốc độ dao động theo tình trạng máy (tác vụ khác, nhiệt độ, chế độ tiết kiệm pin). Dùng nhiều lần lặp và so sánh nhiều lần chạy trong [Lịch sử thử nghiệm](/history) trước khi kết luận.
- **Kết quả phụ thuộc dữ liệu.** VIVOS là giọng đọc sạch của một người; kết quả trên đó **lạc quan** hơn nhiều so với lớp học hay cuộc họp thật có nhiều người, tiếng ồn và chen tiếng Anh [ref:bench-report].
- **Mô hình có thể đã "học" dữ liệu thử.** Trong dự án, PhoWhisper đạt WER 0,64% trên VIVOS — thấp bất thường so với số công bố — nghi do dữ liệu thử nằm trong dữ liệu huấn luyện. **Không dùng con số này để xếp hạng** [ref:bench-report].
- **Công nghệ cloud chưa được kiểm thử.** Gemini và AWS chưa được chạy thực tế trong dự án vì thiếu credentials, nên chưa có số đo nào cho chúng [ref:bench-report].
- **Tốc độ phụ thuộc phần cứng.** RTF đo trên laptop RTX 3050 Ti 4 GB không áp dụng nguyên cho máy chủ khác.
- **RTF không phải độ trễ trực tiếp.** RTF thấp không có nghĩa chữ xuất hiện ngay khi nói; với nhận diện trực tiếp còn có thời gian chờ đủ một đoạn.

Thước đo đáng tin nhất cho quyết định thật là audio thật của bạn, có văn bản chuẩn do con người kiểm tra (và có sự đồng ý của người được ghi âm).

::: tip Đọc thêm
Cách tính WER, CER, RTF, phân vị độ trễ và cách thiết kế benchmark công bằng: [Đánh giá benchmark](/knowledge/benchmark-evaluation).
:::
