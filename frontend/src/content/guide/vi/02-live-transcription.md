---
title: Nhận diện trực tiếp
description: Ghi âm từ micro, xem transcript xuất hiện theo từng đoạn, lưu bản ghi và xử lý sự cố micro, độ trễ, mất kết nối.
---

## Cách văn bản xuất hiện (V3) {#speech-driven}

Mặc định ứng dụng **không cắt audio theo mốc 10 giây**. Mỗi khi bạn ngừng nói khoảng 0,6 giây, đoạn vừa nói được gửi đi nhận diện và **nối tiếp** vào văn bản; chỉ khi nói liền hơn 20 giây không nghỉ mới bị buộc cắt. Văn bản hiển thị liền mạch, đoạn văn mới chỉ bắt đầu khi một câu kết thúc và bạn nghỉ lâu (≥ 1,5 giây). Chữ nghiêng màu nhạt là kết quả tạm thời, có thể thay đổi. Muốn xem từng đoạn audio đã gửi cho AI, bật **Xem từng đoạn nhận diện**. Chế độ cũ (cắt mỗi ~N giây) vẫn có trong *Cài đặt nâng cao* để so sánh. Sau khi dừng, bấm **Lưu bản ghi vào bộ dữ liệu** để dùng lại trong [Benchmark chất lượng](/benchmark).

## Màn hình này dùng để làm gì? {#overview}

[Nhận diện trực tiếp](/live) cho phép bạn nói vào micro và xem văn bản xuất hiện trong lúc đang ghi âm. Khi kết thúc, bản ghi âm và transcript được lưu lại để bạn nghe lại, tải về, tóm tắt, phân đoạn người nói hoặc đem đi so sánh với công nghệ khác.

::: note Cách hoạt động: theo từng đoạn, không phải từng chữ
Với Parakeet, ứng dụng gom audio thành từng **đoạn (chunk)**, mặc định **10 giây**, rồi mới nhận diện đoạn đó. Vì vậy chữ của một câu thường xuất hiện sau khoảng **độ dài đoạn + khoảng 1 giây**. Trong phép đo của dự án (Parakeet trên CPU, đoạn 10 giây), thời gian xử lý mỗi đoạn trung bình khoảng 0,95 giây [ref:bench-report]. Lý do chi tiết có trong [Nhận diện thời gian thực](/knowledge/realtime-speech).
:::

## Trước khi bắt đầu {#before-you-start}

- Máy tính có micro (micro gắn sẵn, tai nghe hoặc micro USB).
- Trình duyệt mở ứng dụng qua `http://localhost:5173` hoặc một địa chỉ HTTPS. Trình duyệt chỉ cho phép trang web dùng micro trong "ngữ cảnh an toàn" (HTTPS hoặc `localhost`) [ref:mdn-gum].
- Backend đang chạy (trạng thái trên thanh tiêu đề báo hoạt động).

## Các bước thực hiện {#steps}

### 1. Mở Nhận diện trực tiếp {#step-open}

Trên thanh bên trái, trong nhóm **CHỨC NĂNG**, chọn [Nhận diện trực tiếp](/live).

### 2. Chọn microphone {#step-choose-mic}

Trong ô chọn micro, giữ "micro mặc định" hoặc chọn một thiết bị cụ thể. Nếu danh sách chỉ hiện tên khó hiểu hoặc trống, hãy làm bước 3 trước: trình duyệt chỉ hiển thị tên đầy đủ của thiết bị sau khi bạn đã cấp quyền.

### 3. Cấp quyền microphone {#step-permission}

1. Bấm **"Kiểm tra quyền micro"**.
2. Trình duyệt hiện hộp thoại hỏi quyền dùng micro. Chọn **Cho phép**.
3. Dòng trạng thái quyền micro chuyển sang "đã cấp quyền".

Nếu bạn lỡ bấm "Chặn", xem [Trình duyệt không cấp quyền](#browser-permission-denied).

### 4. Chọn công nghệ nhận diện {#step-technology}

1. Trong ô **Công nghệ nhận diện**, chọn công nghệ. Danh sách chỉ hiện các công nghệ hỗ trợ nhận diện trực tiếp; công nghệ chưa cấu hình sẽ không chọn được.
2. Với công nghệ local như Parakeet, chọn **Thiết bị xử lý**: CPU hoặc GPU (nếu máy có GPU NVIDIA dùng được). Xem [Chọn CPU hay GPU](/guide/models-settings#cpu-or-gpu).
3. Mở **Cài đặt nâng cao** nếu muốn đổi độ dài đoạn (từ 2 đến 30 giây) hoặc bật/tắt **kết quả tạm thời** (chữ tạm hiện ra trước khi đoạn kết thúc; chỉ áp dụng cho mô hình local). Phần lớn người dùng nên giữ mặc định.

### 5. Bắt đầu ghi âm {#step-start}

1. Bấm **"Bắt đầu ghi âm"**.
2. Nếu bạn chọn công nghệ cloud, ứng dụng hỏi xác nhận vì audio sẽ được gửi ra ngoài và có thể phát sinh phí. Bấm đồng ý để tiếp tục, hoặc hủy để quay lại.
3. Trạng thái lần lượt chuyển qua **Đang kết nối**, **Đang tải mô hình** (chỉ khi mô hình chưa có trong bộ nhớ) rồi **Đang ghi âm**.

### 6. Nói trực tiếp {#step-speak}

Nói rõ ràng với tốc độ bình thường, cách micro khoảng một gang tay. Biểu đồ mức âm thanh nhảy lên khi bạn nói; nếu biểu đồ đứng yên, micro không thu được tiếng (xem [Micro không hoạt động](#mic-not-working)).

Mẹo để có kết quả tốt hơn:

- Giảm tiếng ồn xung quanh, tắt quạt hoặc điều hòa gần micro.
- Mỗi lần chỉ một người nói.
- Ngắt nghỉ ngắn giữa các câu.

### 7. Theo dõi transcript {#step-follow}

Văn bản xuất hiện theo từng đoạn kèm mốc thời gian. Nếu bật kết quả tạm thời, bạn có thể thấy một dòng chữ tạm cho đoạn đang nói; dòng này được thay bằng kết quả chính thức khi đoạn hoàn tất. Bấm vào một dòng có mốc thời gian để nghe lại đúng đoạn đó (sau khi đã kết thúc ghi âm).

Phần **Chi tiết kỹ thuật** hiển thị độ trễ của đoạn gần nhất, lượng audio đang chờ xử lý, trạng thái kết nối và mức dùng CPU/RAM/GPU. Bạn không cần đọc phần này để sử dụng bình thường.

### 8. Tạm dừng hoặc tiếp tục {#step-pause}

- Bấm **"Tạm dừng"** khi cần ngắt quãng. Trạng thái chuyển sang **Đã tạm dừng**; trong lúc này audio **không** được gửi đi và không được lưu.
- Bấm **"Tiếp tục"** để ghi tiếp vào cùng bản ghi.

### 9. Kết thúc ghi âm {#step-stop}

1. Bấm **"Kết thúc"**.
2. Trạng thái chuyển sang **Đang xử lý phần audio cuối**: ứng dụng nhận diện nốt phần cuối, kể cả khi phần đó ngắn hơn một đoạn. Không đóng trang trong lúc này.
3. Khi thấy **Hoàn thành**, bản ghi đã được lưu trong thư mục `data/recordings/` trên máy chạy backend.

### 10. Phát lại audio {#step-playback}

Trình phát audio xuất hiện bên dưới. Bấm phát để nghe toàn bộ bản ghi, hoặc bấm vào một dòng transcript để nhảy tới mốc thời gian tương ứng.

### 11. Tải transcript {#step-download}

- **"Tải transcript"**: tải file văn bản, mỗi dòng có mốc thời gian bắt đầu và kết thúc.
- **"Tải audio"**: tải file WAV của bản ghi.
- **"Sao chép"**: sao chép toàn bộ văn bản để dán vào tài liệu khác.

### 12. So sánh bản ghi với công nghệ khác {#step-benchmark}

Sau khi kết thúc, khu vực "bước tiếp theo" có các nút:

| Nút | Tác dụng |
|---|---|
| **So sánh với công nghệ khác** | Mở [So sánh hiệu năng](/benchmark) với bản ghi này đã được chọn sẵn làm audio đầu vào |
| **Nhận diện lại bằng công nghệ khác** | Mở [Nhận diện file ghi âm](/file) với bản ghi này |
| **Tóm tắt nội dung** | Mở [Tóm tắt nội dung](/summary) với transcript của bản ghi |
| **Phân đoạn người nói** | Mở [Phân đoạn người nói](/diarization) với bản ghi này |

Để có chỉ số độ chính xác khi so sánh, bạn cần nhập **văn bản chuẩn** (bản chép tay chính xác của những gì đã nói). Xem [So sánh hiệu năng](/guide/benchmark#reference-transcript).

## Xử lý sự cố {#troubleshooting}

### Micro không hoạt động {#mic-not-working}

| Dấu hiệu | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Biểu đồ mức âm thanh đứng yên | Chọn sai micro, micro bị tắt tiếng trong Windows | Chọn đúng thiết bị trong ô micro; mở Windows Settings → System → Sound và kiểm tra micro đầu vào |
| Báo lỗi không tìm thấy thiết bị | Không có micro nào được kết nối | Cắm micro hoặc tai nghe rồi bấm lại "Kiểm tra quyền micro" |
| Báo lỗi không đọc được thiết bị | Ứng dụng khác (Zoom, Teams…) đang giữ micro, hoặc lỗi phần cứng [ref:mdn-gum] | Đóng ứng dụng đang dùng micro, rút ra cắm lại thiết bị |
| Báo trình duyệt không có API micro | Trang không được mở qua `localhost` hoặc HTTPS | Mở lại ứng dụng tại `http://localhost:5173` |

### Trình duyệt không cấp quyền {#browser-permission-denied}

Khi quyền micro bị từ chối, trình duyệt sẽ không hỏi lại cho đến khi bạn đổi cài đặt. Với Chrome [ref:chrome-mic]:

1. Bấm biểu tượng bên trái thanh địa chỉ (cạnh `localhost:5173`) và đổi quyền **Microphone** sang **Cho phép**; hoặc
2. Mở **Settings → Privacy and security → Site settings → Microphone**, tìm `localhost:5173` trong danh sách bị chặn và đổi sang **Allow**.
3. Tải lại trang [Nhận diện trực tiếp](/live) và bấm "Kiểm tra quyền micro".

Ngoài ra, hãy kiểm tra Windows Settings → Privacy & security → Microphone để chắc chắn trình duyệt được phép dùng micro.

### Transcript cập nhật chậm {#slow-transcript}

- **Đây là hành vi bình thường ở mức vài giây.** Với đoạn 10 giây, chữ của câu đầu tiên chỉ xuất hiện sau khoảng 11 giây. Giảm độ dài đoạn trong **Cài đặt nâng cao** giúp chữ hiện sớm hơn, nhưng đoạn quá ngắn dễ cắt ngang từ và làm tăng lỗi (đo trên audio dài: đoạn cố định 5 giây cho tỉ lệ lỗi cao hơn đoạn 10 giây) [ref:bench-report].
- Nếu độ trễ **tăng dần** theo thời gian, máy xử lý không kịp: lượng audio chờ xử lý trong Chi tiết kỹ thuật sẽ tăng. Hãy chuyển sang GPU nếu có, đóng các tác vụ nặng khác, hoặc tránh chạy benchmark cùng lúc. Audio không bị mất; ứng dụng chỉ xử lý chậm hơn và sẽ xử lý hết khi bạn bấm Kết thúc.

### Mô hình chưa được nạp {#model-not-loaded}

Lần đầu ghi âm sau khi khởi động backend, trạng thái **Đang tải mô hình** có thể kéo dài **từ vài giây đến vài chục giây**: ứng dụng phải nạp mô hình từ ổ đĩa vào bộ nhớ. Trên máy phát triển, lần nạp đầu tiên của Parakeet mất khoảng 11–51 giây tùy CPU/GPU, các lần sau khoảng 6–9 giây [ref:bench-report]. Hãy chờ, không bấm lại.

Để tránh chờ khi đang có người nói, mở [Quản lý mô hình AI](/models) và bấm **Nạp** trước buổi ghi. Nếu báo lỗi, xem [Nạp mô hình thất bại](/guide/troubleshooting#model-load-failed).

### Mất kết nối WebSocket {#websocket-disconnected}

Audio được gửi tới backend qua một kết nối liên tục (WebSocket). Nếu kết nối bị ngắt (mạng chập chờn, backend tạm bận):

- Ứng dụng **tự kết nối lại** nhiều lần và **gửi lại phần audio chưa được backend xác nhận**. Trình duyệt giữ tối đa **120 giây** audio chờ gửi lại [ref:recorder].
- Bạn có thể tiếp tục nói; micro vẫn thu âm trong lúc kết nối lại.
- Nếu mất kết nối lâu hơn 120 giây, ứng dụng hiện cảnh báo rằng một phần audio cũ không gửi được.
- Phía backend chờ trình duyệt kết nối lại trong khoảng 60 giây (cấu hình mặc định); quá thời gian đó, bản ghi được tự động kết thúc và lưu phần đã nhận [ref:session].

Nếu kết nối liên tục bị ngắt, kiểm tra backend còn chạy không (xem [Backend không hoạt động](/guide/troubleshooting#backend-offline)).

::: tip Muốn hiểu sâu hơn?
Vì sao nhận diện theo đoạn tạo độ trễ, và khác gì so với streaming thực sự: xem [Nhận diện thời gian thực](/knowledge/realtime-speech).
:::
