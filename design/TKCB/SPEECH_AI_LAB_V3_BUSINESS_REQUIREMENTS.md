# Speech AI Lab V3 --- Đặc tả nghiệp vụ và UI/UX

**Trạng thái:** Baseline đề xuất triển khai, dựa trên 11 mockup đã cung cấp. Các màn chưa có mockup được đặc tả để developer tự thiết kế theo cùng design system. Số liệu trên mockup là dữ liệu giả lập, không phải kết quả nghiên cứu.

## 1. Mục tiêu và phạm vi

Xây dựng môi trường nghiên cứu STT tiếng Việt cho Trí Đức: so sánh model, kỹ thuật riêng lẻ, tổ hợp kỹ thuật, chất lượng, độ trễ, chi phí và tài nguyên; đối chiếu với hệ thống hiện tại; xuất báo cáo có thể kiểm chứng. Không mở rộng sang TTS, chatbot, huấn luyện model hay tóm tắt nội dung.

Sidebar thống nhất: Tổng quan; Thử nghiệm nhận diện; Bộ dữ liệu; Lịch sử thử nghiệm; Mô hình & kỹ thuật; Kiến thức AI. Benchmark thuộc Bộ dữ liệu, không có menu riêng. Dashboard chỉ dùng kết quả benchmark hợp lệ.

## 2. Design system bắt buộc

-   Bám sát 11 mockup gốc về bố cục, mật độ thông tin, sidebar navy, nền sáng, bảng và thanh điều hướng. Không tự đổi nhận diện giao diện.
-   Font Roboto hoặc IBM Plex Sans; chữ rõ, phân cấp tiêu đề; bo góc tối đa 4px; viền mảnh; không gradient, glassmorphism, bóng đổ lớn, banner trang trí hoặc icon AI tự vẽ. Dùng một thư viện icon thực thống nhất (đề xuất Lucide).
-   Xanh lá dành cho thao tác chính và thành công; đỏ cho lỗi; vàng cho cảnh báo; xám cho trạng thái trung tính. Hạn chế card lồng card, badge và màu trang trí.
-   Dùng tiếng Việt dễ hiểu; thuật ngữ WER/CER/RTF/TTFT có tooltip giải thích. Không lặp tiêu đề và mô tả không cần thiết.
-   Các màn chưa có ảnh phải tự thiết kế theo các màn tương đồng: danh sách theo Bộ dữ liệu, chi tiết theo Chi tiết bộ dữ liệu, cấu hình hai cột theo Mô hình & kỹ thuật, wizard theo Benchmark, phân tích theo Tổng quan.
-   Mọi màn có trạng thái loading, empty, error, disabled, retry; bảng dài có phân trang/lọc; popup có đóng, ESC, quản lý focus; thao tác phá hủy có xác nhận. Không hardcode dữ liệu giả vào production.

## 3. Danh mục màn hình

  ------------------------------------------------------------------------------------------------------------------------------------
  ID                      Màn / tab                                                                            Nguồn thiết kế
  ----------------------- ------------------------------------------------------------------------------------ -----------------------
  SCR-01.1--01.5          Tổng hợp, So sánh Model, Hiệu quả kỹ thuật, Cấu hình kết hợp, Tìm giải pháp tối ưu   5 mockup

  SCR-02.1                Ghi âm trực tiếp / kết quả                                                           Mockup

  SCR-02.2--02.3          Tải file, Âm thanh có sẵn                                                            Tự thiết kế

  SCR-02.4--02.7          Popup chọn model, cấu hình, toàn màn hình, xác minh/đánh giá                         Tự thiết kế

  SCR-03                  Danh sách bộ dữ liệu                                                                 Mockup

  SCR-03.1--03.3          Tạo/sửa bộ dữ liệu, kho mẫu đã đánh giá, thêm mẫu                                    Tự thiết kế

  SCR-04.1                Chi tiết bộ dữ liệu -- Tổng quan                                                     Mockup

  SCR-04.2--04.5          Danh sách audio, chi tiết audio, phiên benchmark, lịch sử thay đổi                   Tự thiết kế

  SCR-05.1                Benchmark -- chọn dữ liệu                                                            Tự thiết kế

  SCR-05.2--05.3          Benchmark -- model & kỹ thuật, kiểm tra & chạy                                       2 mockup

  SCR-05.4--05.6          Tiến trình, kết quả, HTML report                                                     Tự thiết kế

  SCR-06.1--06.2          Lịch sử thử nghiệm, lịch sử benchmark                                                Tự thiết kế

  SCR-07.1                Mô hình nhận diện                                                                    Mockup

  SCR-07.2--07.5          Kết nối/API Key, kỹ thuật, thêm/sửa model, kiểm tra kết nối                          Tự thiết kế

  SCR-08                  Kiến thức AI và hướng dẫn                                                            Tự thiết kế
  ------------------------------------------------------------------------------------------------------------------------------------

## 4. Luồng nghiệp vụ và nguyên tắc dữ liệu

Model/kết nối → chọn nguồn và cấu hình → nhận diện → xác minh văn bản chuẩn → đánh giá → thêm mẫu vào bộ dữ liệu → benchmark → báo cáo → dashboard.

-   Mỗi lần ghi âm/upload tạo phiên thử nghiệm, lưu audio gốc và kết quả; chưa đánh giá chỉ xuất hiện trong lịch sử, không xuất hiện trong kho mẫu nghiên cứu hoặc dataset.
-   Một mẫu chỉ được đưa vào dataset khi audio hợp lệ, reference đã xác minh và có ít nhất một đánh giá thành công. Người dùng chọn dataset đích; không tự thêm vào dataset chuẩn.
-   Một audio thuộc nhiều dataset mà không nhân bản file. Dataset và reference có phiên bản; benchmark giữ snapshot bất biến.
-   Một giải pháp = model/version + pipeline có thứ tự + phiên bản kỹ thuật + tham số + chế độ nhận diện. RAW không áp dụng kỹ thuật bổ sung, nhưng vẫn có bước chuyển định dạng bắt buộc của adapter, phải ghi nhận.
-   Lưu transcript gốc và transcript sau hậu xử lý riêng. Không ghi đè kết quả cũ khi chạy lại.

## 5. SCR-01 --- Tổng quan nghiên cứu

### Quy tắc chung

Bộ lọc dataset/version, loại nội dung, môi trường, vùng giọng, chế độ, model, cấu hình, chỉ số. Tất cả biểu đồ và bảng dùng cùng phạm vi. Chỉ xếp hạng chính thức khi cùng tập mẫu, reference, quy tắc tính điểm và điều kiện phù hợp. Không coi thiếu dữ liệu là 0; phân biệt chưa chạy, lỗi, không tương thích. Click kết quả mở benchmark/mẫu nguồn. Không hardcode kết luận.

### 01.1 Tổng hợp

KPI số mẫu duy nhất, model, kỹ thuật, cấu hình, độ phủ (số lượt đánh giá hợp lệ / số lượt yêu cầu trong phạm vi xác định). Giải pháp chất lượng tốt nhất, nhanh nhất, cân bằng; biểu đồ chất lượng--thời gian; bảng theo nhóm nội dung. Nếu không đủ dữ liệu, hiển thị lý do và liên kết chạy benchmark.

### 01.2 So sánh Model

Mặc định RAW. Biểu đồ WER/CER, bảng xếp hạng, tốc độ, mức cải thiện so với baseline Trí Đức do người dùng chọn; phân tích theo nội dung/môi trường/vùng giọng. Chỉ so sánh cùng điều kiện. Baseline có thể là model + pipeline thực tế, không mặc định Parakeet RAW.

### 01.3 Hiệu quả kỹ thuật

So sánh RAW với từng kỹ thuật trên cùng model và cùng mẫu; ma trận kỹ thuật × model; hiển thị WER, delta điểm phần trăm, cải thiện tương đối, độ trễ/tài nguyên/chi phí. Improvement = (WER_RAW − WER_new)/WER_RAW × 100%; nếu RAW=0 thì N/A. Giá trị âm là chất lượng giảm. Không suy diễn hiệu quả kỹ thuật đơn lẻ từ tổ hợp.

### 01.4 Cấu hình kết hợp

Ma trận model × cấu hình, heatmap tiết chế; chọn ô mở chi tiết pipeline, tham số, độ phủ và nguồn kết quả. Tổ hợp khác thứ tự/tham số là cấu hình khác. Biểu đồ scatter chất lượng--thời gian và Pareto; bảng so với RAW. Không gộp các cấu hình chỉ vì trùng tên A+B.

### 01.5 Tìm giải pháp tối ưu

Người dùng chọn dataset, điều kiện, mục tiêu chất lượng/tốc độ, giới hạn độ trễ, chi phí, hạ tầng local/cloud, CPU/GPU và yêu cầu bảo mật. Loại các phương án không đáp ứng ràng buộc; mặc định xếp theo WER thấp nhất trong tập hợp lệ. Pareto chỉ dựa trên các chỉ số đo được; thiếu số liệu ràng buộc thì đánh dấu chưa đủ căn cứ. Hiển thị lý do, trade-off, baseline, nguồn benchmark. Không tự đặt trọng số hoặc khẳng định phù hợp triển khai khi chưa kiểm chứng.

## 6. SCR-02 --- Thử nghiệm nhận diện

### 02.1 Ghi âm trực tiếp

Bố cục theo mockup: ba tab nguồn; toolbar gọn gồm chọn model, cấu hình, microphone, ghi/dừng, timer, phát lại; bên dưới các ô transcript, bảng so sánh và vùng đánh giá. Chọn model và cấu hình trước khi ghi; mặc định RAW. Không thay đổi cấu hình lượt đang chạy. Một luồng audio gốc phân phối tới từng pipeline độc lập. Hiển thị chữ liên tục như SpeechTexter; phân biệt partial/final. Streaming native, streaming mô phỏng chia đoạn và batch sau khi dừng phải được ghi nhãn riêng, không giả vờ tất cả đều native streaming. Lỗi một model không dừng model khác. Cho phép thử nghiệm thêm trên audio đã lưu.

### 02.2 Tải file (màn bổ sung)

Giữ nguyên layout 02.1; thay toolbar microphone bằng vùng chọn/kéo thả file, tên, dung lượng, thời lượng, player, chế độ batch hoặc replay theo thời gian thực. Chọn model/cấu hình rồi bắt đầu. Một file mặc định; benchmark hàng loạt thuộc dataset. Kiểm tra định dạng, kích thước và khả năng giải mã; hiển thị lỗi cụ thể.

### 02.3 Âm thanh có sẵn (màn bổ sung)

Popup/drawer chọn audio từ lịch sử hoặc mẫu đã đánh giá; tìm theo tên, ngày, loại, thời lượng; nghe trước; hiển thị tình trạng reference. Chọn audio rồi dùng lại layout nhận diện. Không upload lại. Nếu reference đã xác minh, tính điểm sau khi hoàn tất.

### 02.4 Popup chọn model (màn bổ sung)

Danh sách model, provider, local/cloud, trạng thái, khả năng streaming/batch; checkbox đa lựa chọn; model không khả dụng bị disable kèm lý do. Xác nhận hoặc hủy; chưa chọn model thì không bắt đầu.

### 02.5 Popup cấu hình (màn bổ sung)

Hai cột như wizard benchmark: trái danh sách model đã chọn, phải kỹ thuật tương thích, tham số và tổ hợp của model đang chọn. RAW mặc định; cho phép nhiều cấu hình cùng model. Hiển thị tổng số giải pháp và cảnh báo tài nguyên; áp dụng/hủy. Không áp kỹ thuật chung bắt buộc cho mọi model.

### 02.6 Transcript và toàn màn hình (màn bổ sung)

Một ô = một giải pháp. 1 ô toàn chiều rộng, 2 ô cạnh nhau, 3 ô theo cột khi đủ rộng, 4 ô dạng 2×2; nhiều hơn có grid cuộn hoặc tab. Cho phép copy, tải transcript, bật timestamp, xem từng chunk, fullscreen toàn bộ hoặc một ô. Fullscreen API, ESC thoát; chuyển chế độ không ngắt ghi âm. Chunk là đoạn xử lý, không mặc định là câu.

### 02.7 So sánh, xác minh và đánh giá

Các tab dưới transcript: So sánh kết quả, Thống kê lỗi, Bản ghi âm chung, Văn bản chuẩn & đánh giá. Bảng model/cấu hình, trạng thái, TTFT, RTF, số từ, sai/thiếu/thừa, WER/CER; chưa đánh giá hiện ---. Player chung có seek, thời lượng, tải WAV nếu có. Chọn transcript làm nháp, nghe và sửa, xác nhận reference, tính điểm. Sau đánh giá: từ sai gạch đỏ, từ đúng màu xanh đặt ngay phía trên; từ thiếu hiện tại vị trí chèn với khung nét đứt xanh; từ thừa gạch đỏ; từ đúng bình thường. Dựa trên alignment thuật toán, không dùng AI đoán lỗi. Có nút thêm vào dataset chỉ khi đủ điều kiện. Chi tiết kỹ thuật thu gọn: kết nối, chunk, độ trễ, tài nguyên, log; cảnh báo đo song song có thể gây tranh chấp tài nguyên.

### Trạng thái và chỉ số

Phiên: Chưa bắt đầu → Đang ghi/đang xử lý → Hoàn tất/hoàn tất một phần/thất bại/hủy. Đánh giá độc lập: Chưa đánh giá → Nháp → Đã xác minh → Đã đánh giá. Thêm dataset là quan hệ riêng, không phải trạng thái nhận diện. Sửa reference tạo version mới và tính lại điểm, không cần nhận diện lại; snapshot benchmark cũ không đổi.

WER=(S+D+I)/N; CER tương tự trên ký tự; nhân 100 để ra %. WER có thể \>100%; reference rỗng cần quy tắc riêng, không chia 0. Chuẩn hóa Unicode, dấu câu, chữ hoa, số và tokenization tiếng Việt phải có phiên bản; ghi rõ đơn vị token. TTFT từ mốc bắt đầu đã định nghĩa đến transcript đầu tiên; finalization latency từ kết thúc input đến final; RTF=thời gian xử lý/thời lượng audio, ghi rõ có tính thời gian replay hay không. Không so trực tiếp RTF batch với streaming wall-clock. Đo CPU/GPU/RAM, chi phí khi khả dụng; không giả số liệu.

## 7. SCR-03/04 --- Bộ dữ liệu

### 03 Danh sách

Theo mockup: KPI, tìm kiếm, bộ lọc, grid/list, nút tạo dataset, lịch sử benchmark gần đây. Card gồm tên, mô tả, version, số audio, thời lượng, số đã xác minh, ngày cập nhật, nhãn, số benchmark; xem chi tiết/chạy benchmark/menu. Thống kê tổng audio duy nhất phải phân biệt tổng membership.

### 03.1 Tạo/sửa dataset (bổ sung)

Popup hoặc trang form gọn: tên, mô tả, mục đích, nhãn, nguồn, chọn mẫu đã đánh giá. Cho phép tạo rỗng nhưng không chạy benchmark. Kiểm tra tên theo quy tắc hệ thống; lưu/hủy; cập nhật thành phần tạo version mới.

### 03.2--03.3 Kho mẫu và thêm mẫu (bổ sung)

Tab Kho âm thanh đã đánh giá; bảng tên, thời lượng, nội dung, vùng giọng, môi trường, reference version, số kết quả, dataset đang thuộc. Tìm/lọc, nghe, xem chi tiết, chọn nhiều mẫu thêm dataset. Không hiển thị audio chưa đánh giá tại đây; chúng nằm ở lịch sử. Import audio/reference hàng loạt đi qua xác minh và ít nhất một lượt đánh giá trước khi nhập dataset. Không tự coi transcript import là đã xác minh.

### 04.1 Chi tiết --- Tổng quan

Theo mockup: thông tin dataset/version, số audio, thời lượng, tỷ lệ xác minh, phân bố nội dung/vùng giọng, ghi chú, benchmark gần nhất, thao tác nhanh. Bỏ banner trang trí nếu không cần. Chạy benchmark, cập nhật, sao chép, export danh sách, tải dataset.

### 04.2 Danh sách audio (bổ sung)

Bảng audio, thời lượng, phân loại, reference, số kết quả, thao tác nghe/xem/loại khỏi dataset. Chọn nhiều để loại bỏ hoặc phân loại. Không xóa file gốc khi loại membership.

### 04.3 Chi tiết audio (bổ sung)

Player trên cùng; metadata và reference version; transcript đối chiếu theo model/cấu hình; bảng các lượt chạy và chỉ số; nút thử nghiệm thêm, sửa reference (tạo version), tải audio. Truy xuất benchmark sử dụng mẫu này.

### 04.4 Phiên Benchmark (bổ sung)

Bảng mã phiên, version dataset, số model/cấu hình, tiến độ, độ phủ, WER tốt nhất hợp lệ, trạng thái, thời gian, xem kết quả/tải report. Không hiển thị WER tốt nhất nếu chưa đủ điều kiện xếp hạng.

### 04.5 Lịch sử thay đổi (bổ sung)

Timeline/bảng version, thời gian, người thực hiện nếu có, mẫu thêm/bớt, reference thay đổi, ghi chú. Xem snapshot cũ. Sao chép dataset tạo định danh mới, dùng lại audio. Xóa/archive dataset phải bảo toàn benchmark lịch sử và quan hệ đang tham chiếu.

### Phân loại

Loại nội dung, vùng giọng, môi trường, số người nói, tốc độ nói, chủ đề, nguồn, thời lượng, định dạng, sample rate. Cho phép chưa xác định; không tự gán thiếu căn cứ. Không thêm trùng mẫu trong cùng version.

## 8. SCR-05 --- Benchmark

### 05.1 Chọn dữ liệu (bổ sung)

Wizard 3 bước. Chọn dataset/version, toàn bộ hoặc lọc nhóm mẫu, chế độ batch/replay streaming. Hiển thị số mẫu hợp lệ, thời lượng, phân bố, số bị loại và lý do. Tiếp tục chỉ khi có mẫu hợp lệ; giữ lựa chọn khi quay lại.

### 05.2 Model & kỹ thuật

Theo mockup hai cột. Chọn model, cấu hình riêng từng model qua tab Kỹ thuật, Tham số, Tổ hợp. RAW; RAW + từng kỹ thuật; tất cả tổ hợp khả thi; tùy chỉnh. Ba kỹ thuật độc lập có tối đa 8 cấu hình gồm RAW; RAW + 3 kỹ thuật riêng lẻ = 4. Kiểm tra tương thích, thứ tự, tham số, phiên bản. Hiển thị danh sách tổ hợp thực tế, số lượt = số mẫu × tổng cấu hình các model. Cảnh báo tổ hợp bùng nổ và chi phí.

### 05.3 Kiểm tra & chạy

Theo mockup: tóm tắt dataset, ma trận model × cấu hình, tổng lượt, đã có, cần chạy, thời gian/chi phí ước tính nếu có căn cứ. Ví dụ 2.500 × 13 = 32.500 lượt; nếu 26.000 hợp lệ thì cần 6.500 lượt. Bảng từng model phải nhân số cấu hình. Tùy chọn concurrency, CPU/GPU phù hợp, retry có giới hạn, chỉ chạy thiếu (mặc định), chạy lại toàn bộ, tự tạo HTML report. Kết quả luôn lưu tự động; không có checkbox lưu kết quả vào dataset. Kiểm tra credentials, quota, model, dữ liệu và tài nguyên trước khi chạy. Xác nhận chi phí cloud nếu có.

### Tái sử dụng

Khớp nội dung audio, model/version, pipeline/version/thứ tự/tham số, chế độ, điều kiện ảnh hưởng chất lượng và trạng thái thành công. Reference mới chỉ cần re-score nếu transcript tương thích. Hiệu năng chỉ tái sử dụng khi môi trường và phương pháp đo tương đương; nếu không, đánh dấu thiếu hoặc chạy lại đo hiệu năng. Không tái sử dụng lỗi. Ghi provenance của mỗi kết quả tái sử dụng. Nếu provider không công bố phiên bản cố định, ghi nhận ID và thời điểm; không cam kết tái lập tuyệt đối.

### 05.4 Tiến trình (bổ sung)

Header mã phiên, dataset/version, thời điểm, trạng thái. Thanh tiến độ, tổng lượt, tái sử dụng, thành công mới, lỗi cuối cùng, đang chạy, chờ; các nhóm không đếm trùng. Bảng model/cấu hình với tiến độ, lỗi, thời gian; log thu gọn. Tạm dừng điều phối lượt mới, tiếp tục, hủy có xác nhận; lượt đang chạy có thể hoàn tất tùy adapter. Retry lượt lỗi, không chạy lại lượt thành công. Tác vụ nền không phụ thuộc trình duyệt; mở lại thấy trạng thái. Khôi phục sau restart theo khả năng backend; không tạo lượt trùng khi retry.

Trạng thái phiên: Draft → Queued → Running → Aggregating → Completed / Partial / Failed; Running ↔ Paused; Queued/Running/Paused → Cancelled. Lượt con: Pending, Running, Success, Failed, Cancelled, Reused. Tiến độ hoàn tất gồm lượt đã xử lý dứt điểm; độ phủ chỉ tính kết quả đánh giá hợp lệ.

### 05.5 Kết quả (bổ sung)

Header mã phiên, dataset/version, trạng thái, nút tải HTML report và chạy lại. Tab Tổng hợp (KPI, xếp hạng, độ phủ), So sánh model, Hiệu quả kỹ thuật, Tổ hợp, Chi tiết audio, Nhật ký. Bám style dashboard. Bảng từng audio cho phép lọc lỗi/model/cấu hình, nghe và xem alignment. Phiên partial vẫn xem/export được nhưng phải ghi rõ mẫu thiếu; chỉ xếp hạng chính thức trên tập tương đương, nêu rõ phạm vi. WER tổng hợp = tổng S+D+I / tổng N, không trung bình WER từng file. CER tương tự. Hiệu năng có median/p95 nếu đủ dữ liệu; ghi rõ concurrency và môi trường.

### 05.6 HTML report (bổ sung)

Báo cáo kiểu ReportGenerator/xUnit/Coverlet: header mã phiên, thời gian, dataset/version, trạng thái, summary, bảng xếp hạng, chart, ma trận, chi tiết mẫu và lỗi, cấu hình/version, môi trường, phương pháp tính điểm, provenance, độ phủ. HTML tự chứa CSS/JS và dữ liệu cần thiết, mở offline, tìm/lọc/sắp xếp, không phụ thuộc CDN/backend. Audio tùy chọn đóng gói ZIP cùng report, không mặc định nhúng toàn bộ audio vào HTML. Escape transcript và metadata để tránh XSS. Không chứa credentials. Tải từ kết quả, chi tiết dataset và lịch sử. Tạo lại report từ snapshot không chạy lại STT. Export JSON/CSV và ZIP là chức năng bổ sung. Tên ví dụ benchmark_BM-0025_VN-General_v1.2.html.

## 9. SCR-06 --- Lịch sử thử nghiệm (bổ sung)

Hai tab Thử nghiệm nhận diện và Benchmark. Bảng phiên, thời gian, nguồn/dataset, model, cấu hình, trạng thái xử lý/đánh giá, chỉ số nếu có. Tìm kiếm, lọc, phân trang. Mở phiên nhận diện dùng lại màn SCR-02 ở chế độ xem/đánh giá; mở benchmark tới tiến trình hoặc kết quả. Nghe lại, tiếp tục reference, thử thêm cấu hình, tải report. Không ghi đè lịch sử. Audio chưa đánh giá chỉ ở đây; chính sách xóa/retention phải bảo vệ dữ liệu đang được tham chiếu.

## 10. SCR-07 --- Mô hình & kỹ thuật

### 07.1 Model

Theo mockup hai cột: danh sách trái (tìm/lọc/trạng thái/version), chi tiết phải (Thông tin chung, Tham số & cấu hình, Hiệu năng). Kết nối liên quan và kỹ thuật tương thích. Thêm/sửa, bật/tắt, kiểm tra model. Model dự kiến Parakeet Vietnamese, Gemini, Azure Speech, Amazon Transcribe, PhoWhisper; khả năng thực tế do adapter xác định. Không tự động hỗ trợ provider mới chỉ bằng nhập tên/API Key. Hiệu năng lấy từ kết quả có nguồn, không hardcode.

### 07.2 Kết nối & API Key (bổ sung)

Danh sách provider, tên kết nối, trạng thái, region, model sử dụng, lần kiểm tra cuối, key đã che. Nút thêm, kiểm tra, thay key, vô hiệu hóa/xóa có kiểm tra phụ thuộc. Popup động theo provider: Google AI/OpenAI API Key; Azure key + region/endpoint; AWS ưu tiên IAM role/credential chain, hoặc access key + secret + session token nếu cần + region; Local/custom endpoint và auth tùy adapter. Không yêu cầu trường không liên quan. Kiểm tra kết nối có kết quả rõ ràng, phân biệt auth, quota, network, model unsupported. Một kết nối dùng cho nhiều model.

### 07.3 Kỹ thuật xử lý (bổ sung)

Danh sách trái theo nhóm, chi tiết phải: mô tả dễ hiểu, version, tham số, giai đoạn pipeline, tương thích model/chế độ, trạng thái, tài liệu. Nhóm: RNNoise/DeepFilterNet/FFmpeg, gain/normalization, VAD/chunking, overlap, speech separation/diarization (bao gồm hướng CSS/NOTSOFAR nếu tích hợp được), merging/deduplication, punctuation/normalization/AI correction. Không coi diarization là separation. Chỉ bật kỹ thuật đã có implementation; bật ở đây chỉ làm khả dụng, không tự áp vào lượt chạy. Mỗi kỹ thuật có ID ổn định, không dùng A/B/C làm định danh toàn hệ thống.

### 07.4--07.5 Popup model và kiểm tra (bổ sung)

Form provider/adapter, connection, model ID/version, tên, chế độ, ngôn ngữ, timeout, concurrency, tham số hợp lệ. Kiểm tra bằng audio mẫu có sẵn; hiển thị transcript, latency, lỗi và thời điểm; cảnh báo có thể phát sinh chi phí. Kích hoạt sau kiểm tra hợp lệ. Thay đổi cấu hình áp dụng cho lượt mới, snapshot lượt cũ giữ nguyên.

### Bảo mật

Credentials mã hóa khi lưu, khóa mã hóa tách khỏi dữ liệu; không trả secret về FE, không localStorage, không log/report; phân quyền thao tác cấu hình, audit thay đổi không chứa secret. Kiểm soát endpoint tùy chỉnh chống SSRF; hạn chế quyền IAM. Không xóa kết nối đang dùng bởi tác vụ. Không yêu cầu restart khi đổi key nếu kiến trúc hỗ trợ; refresh client an toàn. Không gửi audio nội bộ lên cloud nếu chưa được phép.

## 11. SCR-08 --- Kiến thức AI (bổ sung)

Layout sidebar nội dung trái, bài viết phải; tìm kiếm, danh mục, chuyển VI/EN. Hai khu vực Kiến thức AI và Hướng dẫn sử dụng. Chủ đề STT, model/provider, streaming/batch, kỹ thuật audio, WER/CER, hạ tầng, phương pháp benchmark, đọc báo cáo. Nguồn chính thức, ngày cập nhật, phân biệt lý thuyết và thực nghiệm Trí Đức. Hướng dẫn theo luồng thực tế. Không chatbot; không tự tạo bài viết thiếu nguồn. Nội dung chưa có thì hiện trạng thái đang cập nhật.

## 12. Đối tượng nghiệp vụ (không phải schema DB)

Connection; Model/ModelVersion; Technique/TechniqueVersion; SolutionConfiguration; ExperimentSession; AudioSample; ReferenceVersion; RecognitionRun; Evaluation; Dataset/DatasetVersion/Membership; BenchmarkRun/BenchmarkItem; ReportSnapshot. Một audio nhiều recognition run/reference version; một run nhiều evaluation theo reference/scoring version; dataset version nhiều membership; benchmark snapshot nhiều item, mỗi item tham chiếu audio, cấu hình, run/evaluation. Không chốt schema/API trước audit.

## 13. Yêu cầu phi chức năng và kiểm thử nghiệm thu

  ------------------------------------------------------------------------------------------------------------
  ID                      Kịch bản                              Kết quả mong đợi
  ----------------------- ------------------------------------- ----------------------------------------------
  AC-01                   Chưa chọn model, nhấn ghi             Không bắt đầu, hướng dẫn chọn

  AC-02                   Hai model nhận cùng microphone        Cùng nguồn audio, transcript độc lập

  AC-03                   Một model lỗi                         Model còn lại tiếp tục

  AC-04                   Chưa xác minh reference               Không WER/CER, không thêm dataset

  AC-05                   Xác minh và đánh giá                  WER/CER đúng, alignment đỏ/xanh đúng

  AC-06                   Sửa reference                         Tạo version, re-score, không ghi đè snapshot

  AC-07                   Thêm cùng audio vào hai dataset       Không nhân bản file

  AC-08                   Chọn 3 kỹ thuật độc lập               Tối đa 8 tổ hợp gồm RAW

  AC-09                   2.500 mẫu, 13 cấu hình                32.500 lượt

  AC-10                   Kết quả khớp hoàn toàn                Tái sử dụng, không gọi STT lại

  AC-11                   Thay tham số hoặc version             Không tái sử dụng sai

  AC-12                   Đóng trình duyệt khi benchmark chạy   Backend tiếp tục; mở lại thấy tiến độ

  AC-13                   Retry lượt lỗi                        Không chạy lại lượt thành công

  AC-14                   Benchmark thiếu mẫu                   Ghi rõ độ phủ, không xếp hạng sai

  AC-15                   Mở HTML offline                       Xem bảng/biểu đồ/chi tiết, không cần mạng

  AC-16                   Đổi filter dashboard                  Toàn bộ số liệu cập nhật đồng nhất

  AC-17                   Thêm API key                          Không lộ secret qua response/log/report

  AC-18                   Fullscreen/chuyển tab transcript      Không ngắt phiên ghi âm

  AC-19                   Dataset rỗng                          Không chạy benchmark

  AC-20                   Model không hỗ trợ kỹ thuật           Không sinh cấu hình không hợp lệ

  AC-21                   Audio chưa đánh giá                   Chỉ xuất hiện lịch sử, không kho nghiên cứu

  AC-22                   Report chứa transcript có HTML        Hiển thị text an toàn, không thực thi script
  ------------------------------------------------------------------------------------------------------------

Kiểm thử unit cho scoring, alignment, tổ hợp, cache key; integration cho adapter, storage, credentials, job; E2E theo luồng đầy đủ. Đo hiệu năng thực tế, kiểm tra quota, giới hạn đồng thời, timeout, retry/backoff, bảo mật và quyền dữ liệu. Không tuyên bố pass khi chưa chạy test.

## 14. Sai lệch mockup cần sửa khi triển khai

Sidebar không thống nhất; thông tin Parakeet bị lẫn Gemini; số lượt benchmark không khớp; RAW + A/B/C phải là 4, tất cả tổ hợp tối đa 8; ký hiệu C thay đổi nghĩa; WER 10% xuống 5,2% cải thiện 48% chứ không phải 47%; thời gian A+C khác nhau giữa các tab; tổng thời lượng dataset không nhất quán; không lưu benchmark tùy chọn; không hardcode kết luận. Các số liệu khác nhau chỉ được giữ nếu có phạm vi/điều kiện khác nhau được ghi rõ.

## 15. Chỉ dẫn triển khai cho coding agent

1.  Đọc tài liệu này và 11 mockup; audit source hiện tại, route, UI, adapter, storage, scoring, job, test và dữ liệu. Không giả định hệ thống đang trống.
2.  Lập gap analysis theo SCR/BR/AC, phân loại đã có/thiếu/sai/cần xác minh; ghi file và vị trí code. Đề xuất implementation plan theo phase, migration và rủi ro; không phá chức năng đang hoạt động.
3.  Phase 1: adapter, kết nối, nhận diện RAW. Phase 2: reference, đánh giá, dataset. Phase 3: pipeline kỹ thuật. Phase 4: benchmark engine. Phase 5: kết quả/report. Phase 6: dashboard. Phase 7: knowledge, E2E, bảo mật và polish.
4.  Các màn có mockup phải bám bố cục gốc; các màn thiếu tự thiết kế theo đặc tả và design system, không chờ ảnh bổ sung. Tái sử dụng component hiện có; không tự mở rộng scope.
5.  Không hardcode model capability, số liệu, trạng thái hay kết luận. Dữ liệu demo phải phân biệt rõ với dữ liệu thật. Nếu chưa có backend, ghi rõ mock/stub, không giả vờ đã tích hợp.
6.  Những điểm cần xác minh qua audit: model/version và khả năng streaming thực tế, pipeline hiện có, baseline Trí Đức, scoring normalization, quyền quản lý credentials, chính sách lưu/xóa audio, giới hạn tài nguyên và chi phí. Không tự quyết định các vấn đề có ảnh hưởng bảo mật hoặc dữ liệu lịch sử.
7.  Bàn giao mapping màn hình → nghiệp vụ → API/component → test; ghi rõ phần chưa làm, lỗi, quyết định và kết quả kiểm thử thực tế.
