---
title: Phân đoạn audio, phân đoạn văn bản và chất lượng transcript
description: Vì sao một đoạn audio gửi cho AI không phải là một câu; VAD, endpointing, kết quả tạm thời/chính thức, ghép transcript và đánh giá.
---

## Tổng quan {#overview}

Một hệ thống chuyển giọng nói thành văn bản thường phải chia audio thành nhiều đoạn vì giới hạn bộ nhớ, độ trễ hoặc giới hạn của dịch vụ. Cách chia này ảnh hưởng trực tiếp tới chất lượng: chia sai chỗ có thể **làm mất từ ở ranh giới**, **lặp từ** hoặc **đặt dấu chấm giữa câu**. Chương này giải thích các khái niệm, các chiến lược mà lab đã cài đặt và kết quả đo thật trên dữ liệu của dự án [ref:lab-results].

## Bốn khái niệm khác nhau {#four-concepts}

| Khái niệm | Là gì | Ví dụ trong lab |
|---|---|---|
| Audio frame | Đơn vị nhỏ để thu và truyền audio | 100 ms PCM 16 kHz gửi qua WebSocket |
| Inference chunk | Một lần gọi AI nhận đoạn audio này | 4–25 giây với chiến lược theo khoảng nghỉ |
| Speech segment | Một quãng có tiếng nói do VAD/khoảng lặng xác định | 0,6 giây im lặng kết thúc một quãng nói |
| Text segment | Câu hoặc đoạn văn có nghĩa với người đọc | Đoạn văn bắt đầu sau một câu và một khoảng nghỉ dài |

Bốn đơn vị này **không trùng nhau**. Một WebSocket message không phải một lần nhận diện; một lần nhận diện không phải một câu; một khoảng nghỉ không chắc là hết câu và càng không chắc là đổi người nói.

## Vì sao một chunk không phải là một câu {#why-chunk-not-sentence}

Người nói có thể ngừng giữa câu để suy nghĩ, và nói liền nhiều câu không nghỉ. Nếu mỗi chunk được hiển thị thành một dòng riêng, văn bản sẽ bị ngắt vô lý:

> “Hôm nay chúng ta sẽ thảo luận về việc ứng dụng trí tuệ nhân tạo trong” / “giáo dục và những ảnh hưởng…”

Lab vì vậy **không xuống dòng theo chunk**. Văn bản được nối liền; đoạn văn mới chỉ bắt đầu khi một câu kết thúc (dấu . ? !) **và** người nói nghỉ đủ lâu (mặc định 1,5 giây). Cách này vẫn chỉ là quy tắc gần đúng: khoảng nghỉ không thể hiện chủ đề hay người nói.

## VAD làm được gì và không làm được gì {#vad-no-meaning}

Voice Activity Detection trả lời một câu hỏi: *đoạn audio này có tiếng người không?* Silero VAD là một mô hình nhỏ chạy trên cửa sổ 512 mẫu ở 16 kHz (hoặc 256 mẫu ở 8 kHz) và có các tham số như ngưỡng xác suất, thời lượng nói tối thiểu, thời lượng im lặng tối thiểu và phần đệm quanh tiếng nói [ref:silero]. VAD **không hiểu nội dung**: nó không biết câu đã kết thúc chưa, không biết người nói đã đổi chưa.

::: warning Không xóa audio vì VAD
Trong lab, VAD chỉ dùng để chọn **chỗ được phép cắt**. Các đoạn bị VAD coi là im lặng vẫn được lưu nguyên trên đĩa và vẫn nằm trong các chunk, để không mất âm đầu/âm cuối của từ.
:::

## Endpointing khi nói trực tiếp {#endpointing}

Endpointing là quyết định **khi nào một quãng nói đã xong** để gửi đi nhận diện. Chiến lược `endpoint` của lab:

1. Theo dõi mức năng lượng của audio so với *mức nền đo được trong chính phiên ghi* (hoặc dùng Silero VAD).
2. Khi đã có tiếng nói và sau đó im lặng ≥ 0,6 giây, cắt **ở giữa khoảng lặng**.
3. Nếu nói liền quá 20 giây không nghỉ, buộc cắt ở chỗ nhỏ tiếng nhất trong 2 giây cuối và đánh dấu “buộc cắt”.

So với cắt mỗi 10 giây, người dùng thấy văn bản ngay sau khi ngừng nói, và chỗ cắt thường rơi vào khoảng nghỉ tự nhiên.

::: technical
Nhận diện trong lab với Parakeet là **buffered / chunk-based inference**, không phải native streaming: model card không mô tả chế độ streaming cho checkpoint tiếng Việt [ref:parakeet-card]. NeMo cung cấp pipeline buffered cho mô hình offline và pipeline cache-aware cho mô hình được huấn luyện riêng cho streaming [ref:nemo-inference]. WebSocket chỉ là cách *truyền* audio, không làm mô hình trở thành streaming.
:::

## Các chiến lược chia audio cho file {#strategies}

| Chiến lược | Cắt ở đâu | Mục đích |
|---|---|---|
| Fixed | Đúng mỗi N giây | Đối chứng; giống Phase 1 khi N = 10 |
| Adaptive (V2) | Gần mốc N giây, chỗ nhỏ tiếng nhất trong 2–3 giây cuối | Chiến lược cũ của lab |
| Overlap | Mỗi N giây, chồng lấn vài giây | Bảo toàn ngữ cảnh ở ranh giới |
| Silence / Silero VAD | Khoảng nghỉ dài nhất trong mỗi quãng 4–25 giây | Theo lời nói, không theo đồng hồ |
| Hybrid | Như trên, thêm chồng lấn chỉ khi phải buộc cắt | Không mất từ khi không có chỗ nghỉ |
| Full | Gửi cả file | Nhiều ngữ cảnh nhất; Parakeet tự chia ~30 giây |

Whisper và nhiều mô hình khác cũng xử lý audio dài bằng cửa sổ trượt; lỗi ở một cửa sổ có thể lan sang cửa sổ sau [ref:whisper-paper].

## Kết quả tạm thời và kết quả chính thức {#partial-final}

- **Kết quả tạm thời (partial)**: văn bản của đoạn đang nói, có thể còn thay đổi. Lab hiển thị bằng chữ nghiêng màu nhạt.
- **Kết quả chính thức (final)**: văn bản của một đoạn đã chốt; không bị ghi đè.

Với Parakeet, partial được tạo bằng cách nhận diện lại đoạn đang mở khi máy rảnh — không có partial giả. Dịch vụ cloud không có partial trong lab (để không phát sinh chi phí ẩn), trừ Amazon Transcribe streaming vốn tự trả partial và có cơ chế ổn định kết quả (partial-result stabilization) [ref:aws-partial].

## Ổn định transcript {#stabilization}

Lab đo **độ ổn định** của partial: tỷ lệ từ của partial cuối cùng còn giữ nguyên vị trí trong final. Giá trị thấp nghĩa là văn bản “nhảy” nhiều khi người dùng đang đọc.

## Ghép kết quả các đoạn {#merging}

| Cách ghép | Hoạt động | Rủi ro |
|---|---|---|
| Nối liền (concat) | Nối văn bản các đoạn | Khi có chồng lấn: lặp nguyên phần trùng |
| Theo mốc thời gian | Giữ từ có tâm nằm trong vùng “sở hữu” của đoạn | Mốc thời gian CTC lệch 0,1–0,3 s gây mất/lặp từ |
| Căn chỉnh vùng chồng lấn | Tìm chuỗi từ chung trong vùng chồng lấn rồi nối ở giữa | Cần mốc thời gian từ |

Lặp từ có thể do: người nói lặp thật, chồng lấn audio, retry, hoặc partial được cập nhật. Lab chỉ đánh dấu một cụm lặp là “nghi ngờ” khi nó **không** xuất hiện trong văn bản chuẩn.

## Đánh giá dấu câu và ranh giới câu {#punctuation-metrics}

WER/CER (chế độ chuẩn hóa) bỏ qua dấu câu, nên không đo được văn bản có dễ đọc hay không. Lab căn chỉnh từ của văn bản chuẩn và kết quả bằng JiWER [ref:jiwer], rồi so dấu sau mỗi cặp từ được căn chỉnh:

- **Ranh giới câu**: dấu . ? ! … — tính precision, recall, F1.
- **Dấu phẩy**: tính riêng.

Chỉ tính được khi văn bản chuẩn **có dấu câu**. Dấu câu của VIVOS trong lab lấy từ bản mirror của bộ dữ liệu và chưa được xác minh nguồn gốc, nên chỉ dùng làm chỉ báo.

## Phân tích lỗi {#error-analysis}

Màn kết quả benchmark tô màu từ **sai**, **thiếu** và **thêm**, liệt kê các chuỗi thêm dài (≥ 3 từ) để nghe lại — đây là *ứng viên* nội dung tự sinh, không phải kết luận — và thống kê từ bị thiếu ở 10% đầu/cuối bản ghi, nơi thường mất âm khi bắt đầu/kết thúc ghi.

## Token hóa tiếng Việt {#tokenization}

Tiếng Việt viết cách nhau theo **âm tiết**, nên “từ” trong WER của lab là một âm tiết (quy ước thường dùng với VIVOS/VLSP). Dấu thanh luôn được giữ: “dep” khác “đẹp”.

## Kết quả đo trong lab {#project-results}

::: project Thí nghiệm có kiểm soát (Parakeet, GPU, 2026-12-09)
- VIVOS-long 30 phút: cắt cố định 10 s WER **11,58%** (188 từ bị thiếu); cắt theo khoảng nghỉ **8,39%** (77 thiếu); Silero VAD **8,43%**; adaptive V2 với cửa sổ 3 s **7,84%**; cả file 9,18%.
- Ghép trên chunk chồng lấn 10/2 s: nối liền **30,56%** (1070 từ thêm), theo mốc thời gian 12,27%, căn chỉnh 9,96%.
- 50 câu VIVOS nối thành 4 phút: cắt theo khoảng nghỉ giảm WER 9,28% → 7,84% và tăng F1 ranh giới câu 0,42 → 0,58. Sửa dấu câu tại chỗ buộc cắt **không** cải thiện (F1 0,42 → 0,39).
- Tiền xử lý (chuẩn hóa, lọc thông cao, bỏ DC) không thay đổi WER trên VIVOS sạch.
- Nhận diện trực tiếp (phát lại 4 phút đúng thời gian thực): theo khoảng nghỉ WER **6,24%**, F1 ranh giới câu **0,76**; cắt ~10 s kiểu V2 7,68% / 0,55; cắt cố định 10 s 9,28% / 0,42. Kết quả chính thức đến ~0,5 giây sau khi người nói ngừng.
:::

## Giới hạn {#limitations}

VIVOS là giọng đọc, một người nói, phòng yên tĩnh; các bản dài là audio ghép có khoảng lặng 0,4 giây đều đặn — điều kiện thuận lợi cho cắt theo khoảng nghỉ. Hội thoại thật có nhiều người, nói chồng và ít khoảng lặng rõ ràng. Không kết luận chiến lược nào tốt nhất cho Trí Đức trước khi đo trên bản ghi thảo luận thật có văn bản chuẩn đã xác minh.
