# FUNCTIONAL SPECIFICATION (FS)
## Vietnamese Speech AI Benchmark Lab — V3

| Thông tin | Giá trị |
|---|---|
| Mã tài liệu | FS-V3-02 |
| Phiên bản | 1.0-draft |
| Trạng thái | Đề xuất đặc tả chức năng, chờ duyệt cùng BRD |
| Ngày | 09/12/2026 |
| Tài liệu cấp trên | `01_BUSINESS_REQUIREMENTS.md` (1.0-draft) |
| Tài liệu tiếp theo | `03_SCREEN_SPECIFICATION.md`; `04_BENCHMARK_METHODOLOGY.md` |

> Đặc tả này là yêu cầu về hành vi của sản phẩm, không phải mô tả code hiện tại, báo cáo audit hay kế hoạch refactor. Các chức năng đã đáp ứng đặc tả được giữ nguyên. Các mã FR và tiêu chí nghiệm thu dưới đây dùng để đối chiếu và kiểm thử sau khi baseline được duyệt.

## 1. Phạm vi và cách đọc

Sản phẩm giữ nguyên 9 module trong BRD. Không bổ sung menu quản lý dự án, kho audio, pipeline hoặc báo cáo riêng. Không yêu cầu đăng nhập/RBAC, huấn luyện mô hình, triển khai vào production Trí Đức, hoặc mở lại Summary/TTS/Diarization độc lập. Những kỹ thuật hiện có được giữ nếu phục vụ nghiên cứu và tương thích; chức năng chưa khả dụng không được trình bày như đã triển khai.

| Module | Mã chức năng | Mục đích |
|---|---|---|
| Tổng quan | FR-OV-* | Bắt đầu, biết khả năng hệ thống, mở kết quả |
| Nhận diện trực tiếp | FR-LIVE-* | Nói một lần, nhận diện song song |
| Nhận diện file | FR-FILE-* | Lấy transcript từ audio có sẵn |
| Benchmark chất lượng | FR-BEN-* | Thực nghiệm có kiểm soát, kể cả nói trực tiếp |
| Bộ dữ liệu kiểm thử | FR-DATA-* | Quản lý mẫu audio và reference |
| Lịch sử thử nghiệm | FR-HIS-* | Đọc, phân tích, so sánh, chạy lại, xuất kết quả |
| Kiến thức AI | FR-KNOW-* | Kiến thức cơ bản/chuyên sâu, VI/EN |
| Hướng dẫn sử dụng | FR-GUIDE-* | Hướng dẫn thao tác và xử lý lỗi |
| Cài đặt | FR-SET-* | Engine, mặc định, tài nguyên, kết nối, lưu trữ |

Các trường mô tả trong tài liệu là dữ liệu nghiệp vụ, không phải schema database hoặc hợp đồng API. Các ngưỡng kỹ thuật lấy từ khả năng thực tế của hệ thống; không tự đặt giới hạn engine, timeout, VRAM, WER hoặc chi phí chưa được xác minh. Quy tắc tính metric chi tiết thuộc tài liệu 04; bố cục và tương tác chi tiết thuộc tài liệu 03.

### 1.1. Phân định ba nghiệp vụ chính

| Nội dung | Live | File | Benchmark |
|---|---|---|---|
| Mục tiêu | Trải nghiệm nhận diện khi nói | Lấy transcript từ audio đã có | Đo lường và giải thích khác biệt |
| Đầu vào | Microphone | Một file/bản ghi | Microphone, file/bản ghi hoặc dataset; replay |
| Chọn giải pháp | Một hoặc nhiều engine | Một hoặc nhiều engine | Ít nhất hai target để so sánh; có thể cùng engine khác cấu hình |
| Reference | Không bắt buộc | Không bắt buộc | Không bắt buộc để chạy; bắt buộc với kết luận độ chính xác |
| Cách chạy | Đồng thời | Đồng thời nếu khả dụng; chế độ thực tế phải rõ | Live đồng thời; File/Replay theo thiết lập |
| Lưu | Lưu audio và phiên nhận diện; người dùng chọn lưu thành run | Lưu audio và phiên nhận diện; người dùng chọn lưu thành run | Tự lưu run khi đã bắt đầu, kể cả lỗi/hủy |
| Kết quả | Transcript từng engine và so sánh nhanh | Transcript, nghe lại, xuất file | Kết quả từng target, metric, phân tích, cấu hình, báo cáo |

Không bắt người dùng tạo dataset hoặc benchmark chỉ để nhận một transcript. Không gọi việc có nhiều transcript là bằng chứng khoa học nếu chưa kiểm soát điều kiện. Khi cần so sánh cùng engine với nhiều kỹ thuật, sử dụng Benchmark thay vì thêm màn riêng.

## 2. Quy tắc chức năng dùng chung

### 2.1. Đối tượng nghiệp vụ

| Đối tượng | Dữ liệu cần giữ/hiển thị khi phù hợp | Quy tắc |
|---|---|---|
| Audio Source | ID, tên, nguồn (mic/upload/dataset), định dạng, thời lượng, kích thước, sample rate, channels, dấu nhận dạng nội dung nếu khả dụng | Bản gốc không bị ghi đè; dùng lại qua các màn; biến đổi kỹ thuật lưu hoặc truy vết riêng |
| Engine | ID, tên, provider/model/version, runtime, local/cloud, tiếng Việt, mode, trạng thái, thiết bị và tính năng hỗ trợ | Danh mục dùng chung, không hardcode danh sách khác nhau giữa màn hình |
| Pipeline | Engine, mode, thiết bị/precision nếu áp dụng, audio processing, chunking, merge, transcript processing, tham số thực tế | Mặc định không xử lý bổ sung; snapshot khi chạy |
| Recognition Session | ID, audio, thời điểm, trạng thái, cấu hình và output từng engine | Phân biệt nhận diện thường với benchmark; có thể lưu thành run nếu đủ thông tin |
| Benchmark Run | ID, tên, mục tiêu, input, mode, target, baseline nếu có, reference snapshot, môi trường, repeats/warmup, kết quả | Bất biến về cấu hình đã chạy; mỗi lần chạy lại tạo run mới |
| Target | ID trong run, tên hiển thị, pipeline, trạng thái, kết quả theo mẫu/lần lặp | Mỗi target độc lập; cùng engine được dùng nhiều lần với cấu hình khác nhau |
| Reference Version | ID phiên bản, nội dung, audio tương ứng, nguồn, trạng thái xác minh, thời điểm | Nội dung phiên bản đã lưu không ghi đè; active chỉ là lựa chọn mặc định cho lần sau |
| Evaluation | Run/session/target, reference version, quy tắc đo, phạm vi mẫu, metrics, thời điểm | Đánh giá lại tạo bản đánh giá mới, giữ số liệu ban đầu |
| Transcript | Raw, processed nếu có, partial/final, segment/timestamp và nguồn timestamp, bản chỉnh sửa dẫn xuất | Không ghi đè raw; không tự tạo mốc thời gian |
| Dataset | Mã, tên, loại, nguồn, giấy phép/quyền sử dụng, metadata, danh sách mẫu | Built-in chỉ đọc; user-created cho phép quản lý theo quy tắc xóa |

### 2.2. Danh mục và khả năng tương thích engine

Danh mục tham chiếu gồm các engine đã được mô tả trong ứng dụng. Bảng dưới đây không xác nhận chúng đã chạy thành công; khả năng chính thức phải lấy từ engine/runtime được tích hợp và kiểm tra trong môi trường thực.

| Engine | Nhóm | Quy tắc chọn |
|---|---|---|
| NVIDIA Parakeet CTC 0.6B Vietnamese | Local STT | Live/chunk-based hoặc File/Replay nếu adapter tương ứng khả dụng |
| VinAI PhoWhisper | Local STT | Hiển thị ở mọi mode được xác nhận; không suy ra native streaming từ việc có thể nhận diện chunk |
| Faster-Whisper | Local STT | Kiểm tra dependency, model và mode trước khi chọn |
| Google Gemini | Cloud, LLM transcription | Phân biệt nhận diện đoạn/file và streaming thực sự; cảnh báo gửi audio ra cloud |
| Amazon Transcribe batch | Cloud STT | Chỉ dùng cho mode được adapter hỗ trợ; không gắn nhãn native live nếu không có streaming |
| Amazon Transcribe streaming | Cloud STT | Kiểm tra tiếng Việt, region và kết nối trước khi cho chạy |

Sortformer/Pyannote là công nghệ phân đoạn người nói, không được liệt kê như STT engine thay thế. Bedrock/Polly và các công cụ ngoài phạm vi không xuất hiện như lựa chọn STT. Việc bổ sung engine mới (ví dụ Azure) cần xác minh phạm vi riêng, không tự coi đã có trong V3.

Các trạng thái engine dùng chung:

| Trạng thái | Ý nghĩa | Có thể chạy? |
|---|---|---|
| Sẵn sàng | Đủ điều kiện cấu hình và tài nguyên theo kiểm tra hiện có; có thể cần tự nạp model | Có, sau kiểm tra trước chạy |
| Cần chuẩn bị | Chưa tải/nạp model hoặc cần thao tác chuẩn bị | Sau khi chuẩn bị thành công |
| Chưa cấu hình | Thiếu cấu hình dịch vụ ngoài hoặc thông tin cần thiết | Không |
| Không khả dụng | Thiếu dependency, không hỗ trợ mode/ngôn ngữ/thiết bị hoặc lỗi | Không cho mode/thiết bị đó |
| Đang chuẩn bị | Đang tải/nạp/kiểm tra | Chờ hoặc hủy nếu hỗ trợ |
| Đang bận | Tài nguyên/engine đang dùng, không nhận thêm tác vụ nếu vượt khả năng | Theo kiểm tra tài nguyên |

Phân biệt trạng thái engine với trạng thái phiên nhận diện. Trạng thái tổng quan không bảo đảm mọi mode đều chạy được. Khi chọn mode, engine không tương thích được giải thích và không thể bắt đầu với cấu hình đó.

### 2.3. Cấu hình pipeline

| Nhóm | Trường/tùy chọn | Quy tắc kiểm tra |
|---|---|---|
| Engine | provider/model, mode, CPU/GPU, precision, batch size | Chỉ hiện/áp dụng trường engine hỗ trợ; không gửi giá trị CPU/GPU giả cho cloud |
| Audio processing | DC removal, Normalize, High-pass, Low-pass; denoise/enhancement nếu đã tích hợp | Mặc định tắt; tham số hợp lệ theo implementation; không bật kỹ thuật chưa có |
| Chunking | Full file, Fixed, Adaptive, Silence/Endpoint, VAD, Overlap nếu hỗ trợ | Chọn một chiến lược chính; tham số phụ chỉ hiện khi áp dụng; Live không dùng full file như native streaming |
| Merge | Ghép theo thứ tự, ownership/timestamp, alignment/overlap hoặc phương pháp có sẵn | Chỉ chọn khi có nhiều đoạn và dữ liệu cần thiết; không xóa lặp tự nhiên của người nói |
| Transcript processing | Sửa ranh giới câu, dấu câu, ngắt đoạn; deduplication/hậu xử lý tương thích | Mặc định tắt xử lý bổ sung; giữ raw, ghi nhận biến đổi; không tóm tắt/dịch |
| Hiển thị | Timestamp, từng đoạn, partial | Timestamp và từng đoạn mặc định bật tại Live; hiển thị không làm đổi kết quả đo |

Độ dài đoạn phải dương; overlap không âm và nhỏ hơn đoạn tương ứng; ngưỡng/cửa sổ hợp lệ theo thuật toán. Không bỏ âm thanh có lời nói chỉ vì detector nghi ngờ là im lặng mà không ghi nhận thao tác. Resampling, encoding hoặc ghép tối thiểu cần thiết để engine hoạt động được ghi là xử lý bắt buộc, không phải enhancement tùy chọn. Raw transcript là output engine trước hậu xử lý bổ sung của Lab (với các đoạn gốc được giữ/truy vết khi khả dụng), không có nghĩa engine không tự xử lý nội tại.

Cấu hình chung được dùng làm mặc định; cấu hình riêng của target ghi đè các trường tương thích. Thứ tự ưu tiên: mặc định hệ thống → preset/cấu hình chung → ghi đè target → kiểm tra và snapshot cấu hình thực tế. Không âm thầm bỏ tham số được chọn; nếu không hỗ trợ phải thông báo trước chạy.

### 2.4. Kiểm tra trước khi bắt đầu

1. Có nguồn audio phù hợp hoặc microphone có thể cấp quyền.
2. Có số engine/target cần thiết; tất cả cấu hình đã chọn hợp lệ và có khả năng chạy trong mode.
3. Kiểm tra tài nguyên local, dependency, quyền kết nối và giới hạn đồng thời. Nếu không thể chạy song song, yêu cầu bỏ bớt engine, đổi thiết bị hoặc đổi mode ở nơi phù hợp; không tự chuyển sang tuần tự hay cloud.
4. Nếu có cloud, thông báo nguồn dữ liệu được gửi, provider và chi phí có thể phát sinh; chỉ bắt đầu sau khi người dùng đồng ý và dữ liệu được phép xử lý.
5. Kiểm tra reference nếu có: phải khớp audio, không rỗng, đúng phạm vi. Thiếu reference không chặn nhận diện; chỉ chặn kết luận cần reference.
6. Hiển thị lỗi cụ thể tại trường/target liên quan. Người dùng sửa rồi kiểm tra lại; không tạo run đang chạy khi chưa thực sự bắt đầu.

### 2.5. Trạng thái phiên và run

| Trạng thái | Khi nào | Chuyển tiếp hợp lệ |
|---|---|---|
| Chuẩn bị | Chọn nguồn và cấu hình | Đang chạy; giữ ở Chuẩn bị nếu validation lỗi |
| Đang chạy | Thu âm hoặc xử lý thực sự | Tạm dừng (chỉ nếu mode hỗ trợ), Đang hoàn tất, Đã hủy, Thất bại |
| Tạm dừng | Phiên mic tạm ngừng nhận audio | Đang chạy, Đang hoàn tất, Đã hủy, Thất bại |
| Đang hoàn tất | Đã dừng nhận audio, đang xử lý phần còn lại | Hoàn thành, Hoàn thành một phần, Thất bại, Đã hủy |
| Hoàn thành | Tất cả target yêu cầu đã kết thúc thành công | Không đổi trạng thái chạy; đánh giá lại hoặc chạy lại riêng |
| Hoàn thành một phần | Có target thành công và target lỗi/hủy không phải do người dùng hủy toàn run | Giữ kết quả thành công, báo rõ phần thiếu |
| Thất bại | Lỗi nguồn chung hoặc không có target thành công, không phải hủy chủ động | Giữ dữ liệu khả dụng; chạy lại bằng run/phiên mới |
| Đã hủy | Người dùng hủy toàn phiên/run | Giữ dữ liệu đã có và đánh dấu chưa hoàn chỉnh |

Đây là mô hình trạng thái nghiệp vụ, không ép code phải dùng đúng tên enum. Mỗi target có trạng thái riêng (chờ/đang chuẩn bị/đang nhận diện/đang hoàn tất/thành công/lỗi/hủy). Trạng thái aggregate không được che lỗi target. Với batch có thể vào hoàn thành trực tiếp sau xử lý nếu không có bước finalization riêng.

Dừng ghi âm khác Hủy: Dừng kết thúc nguồn mic nhưng cho phép xử lý hết audio đã nhận. Hủy yêu cầu dừng công việc còn lại khi có thể; tác vụ cloud đã gửi có thể vẫn tính phí. Không báo hoàn thành khi engine chưa final hoặc chưa xác định được kết quả cuối. Không trình bày partial của target lỗi như transcript hoàn chỉnh.

### 2.6. Quy tắc kết quả và đánh giá

- Một transcript viewer dùng chung về hành vi: chọn engine/target, chọn raw/processed nếu có, xem timestamp/segment, copy, mở rộng, tải xuống; việc chuyển chế độ xem không sửa dữ liệu.
- Partial có thể bị thay thế khi final đến; không nối lặp partial và final. Đoạn final đã xác nhận được ghép theo thứ tự audio hoặc chiến lược đã chọn.
- Timestamp phải ghi được nguồn/độ chính xác: timestamp engine, timestamp đoạn audio hoặc không có. Timestamp đoạn không được giả làm word-level timestamp. Tua audio khi có mốc hợp lệ.
- Không có reference: WER/CER và metric cần nhãn hiển thị Chưa có. Reference chưa xác minh: kết quả sơ bộ. Reference đã xác minh đúng phạm vi: đủ điều kiện đánh giá, còn phải kiểm tra điều kiện so sánh.
- Số từ/đơn vị nhận diện chỉ là thông tin mô tả, không phải bằng chứng đầy đủ nội dung. Không coi transcript dài hơn là tốt hơn.
- Phân biệt chỉ số thực đo, ước tính và không áp dụng; không dùng 0 cho số liệu thiếu. Thời gian xử lý, TTFT, RTF và chi phí phải nêu rõ cách đo/phạm vi khi áp dụng.
- Đánh giá target thiếu output hoặc thiếu mẫu không được xếp ngang target đầy đủ. Nếu so sánh trên tập con chung, ghi rõ tập con và độ phủ.
- Không khẳng định hậu xử lý tốt hơn chỉ vì văn bản đọc mượt; đối chiếu nội dung với raw và reference.

### 2.7. Lưu, chuyển màn và xóa

- Audio hoàn chỉnh của phiên Live và audio đã upload hợp lệ được lưu để nghe lại/tái sử dụng. Phiên nhận diện lưu cấu hình và output khả dụng khi kết thúc; người dùng không phải tải lại file để mở Benchmark trong cùng luồng. Phiên nhận diện thường không tự động xuất hiện như benchmark đã kiểm soát.
- Benchmark tự lưu từ lúc run thực sự bắt đầu. Lưu run từ Live/File chỉ sử dụng dữ liệu đã đo, đánh dấu nguồn là phiên nhận diện; không biến thành benchmark có repeats/warmup hoặc điều kiện chưa từng thực hiện. Cần ít nhất hai kết quả target để lưu dưới dạng so sánh; phiên một engine vẫn có thể chuyển cấu hình/audio sang Benchmark để chạy so sánh mới.
- Khi chuyển màn, mang theo audio ID và cấu hình tương thích; không tự chạy tác vụ hoặc gửi cloud. Nếu nguồn mất, giải thích và cho chọn lại. Đổi màn/refresh không mặc nhiên hủy job nền; phiên mic phụ thuộc trang phải cảnh báo trước khi rời nếu đang ghi.
- Xóa run chỉ xóa run và dữ liệu riêng thuộc run khi không còn tham chiếu khác; không tự xóa audio/dataset dùng chung. Xóa mẫu khỏi dataset không tự xóa audio được run khác sử dụng. Xóa audio có tham chiếu phải bị chặn hoặc yêu cầu xử lý liên kết trước; không cascade âm thầm. Dọn dẹp bỏ qua dữ liệu đang chạy hoặc còn được tham chiếu, báo danh sách bỏ qua.
- Nếu nguồn bên ngoài bị xóa ngoài Lab, lịch sử vẫn hiển thị snapshot/kết quả còn lại và cảnh báo không thể nghe lại/chạy lại. Không để chi tiết run hoặc dataset trắng.

### 2.8. Quy tắc giao diện xuyên suốt

Mỗi màn có trạng thái loading, empty, error, retry khi phù hợp. Chỉ báo backend mất kết nối không được hiểu là lỗi của tất cả cloud provider. VI/EN đổi nhãn, trợ giúp, thông báo; không dịch nội dung audio/transcript/reference. Các chức năng bị tắt không có link điều hướng hoạt động giả. Không hiển thị secret, credentials hoặc raw log chứa thông tin nhạy cảm. Thao tác đang chạy không được tạo trùng chỉ vì bấm nút nhiều lần.

## 3. MOD-01 — Tổng quan

### FR-OV-01 — Bắt đầu sử dụng
**Liên kết:** BR-01, UX-01/02.

**Điều kiện trước:** Mở ứng dụng; không cần có dataset hay engine đã nạp.

**Luồng chính:** Hiển thị mô tả ngắn về Lab và các thao tác Nhận diện trực tiếp, Nhận diện file, Bắt đầu benchmark, Bộ dữ liệu. Chọn thao tác sẽ mở đúng module, không tự thực hiện nhận diện.

**Ngoại lệ:** Backend không khả dụng: giữ điều hướng và trợ giúp có thể đọc, báo rõ các thao tác cần kết nối; không hiển thị dữ liệu cũ như mới.

**Đầu ra/AC:** Người mới nhận biết điểm bắt đầu cho cả nói trực tiếp, lấy transcript và nghiên cứu; các nút mở đúng màn, không phát sinh job.

### FR-OV-02 — Xem khả dụng của công nghệ
**Liên kết:** BR-01/13/14, RULE-01.

**Đầu vào:** Danh mục engine, trạng thái mới nhất, local/cloud, capability.

**Luồng chính:** Liệt kê STT engine và trạng thái; engine cần chuẩn bị/cấu hình có đường dẫn tới Cài đặt hoặc hướng dẫn. Hiển thị trạng thái theo mode khi cần để tránh hiểu sai Sẵn sàng.

**Ngoại lệ:** Không tải được danh mục: hiện lỗi và thử lại; không gán tất cả engine là chưa cài.

**AC:** Engine đang thiếu credential có lý do; engine chỉ batch không được mô tả là live. Trạng thái nhất quán với Cài đặt sau làm mới.

### FR-OV-03 — Xem kết quả và dữ liệu gần đây
**Liên kết:** BR-01/06/09, RULE-13/14.

**Luồng chính:** Hiển thị tối đa 5 lần benchmark gần đây có reference, tối đa 6 lần chạy gần đây và tóm tắt dataset (tên, số mẫu, thời lượng, độ phủ reference/verified). Mỗi số đo phải gắn run, audio/dataset và ngữ cảnh. Nếu có so sánh baseline trong một run hợp lệ, có thể hiển thị kết luận ngắn trong chính phạm vi run đó.

**Ngoại lệ:** Chưa có benchmark, chưa có reference hoặc thiếu baseline Trí Đức: hiển thị thông báo tương ứng, không tạo WER giả. Dataset không reference không được ghi Đã xác minh toàn bộ.

**AC:** Hai WER thuộc hai audio khác nhau không bị xếp hạng như cùng thực nghiệm; bấm một run hoặc dataset mở đúng chi tiết; số liệu thiếu có trạng thái rõ.

## 4. MOD-02 — Nhận diện trực tiếp

### FR-LIVE-01 — Chọn microphone và engine
**Liên kết:** BR-02/13/14, RULE-01/03/04, UX-01/03.

**Điều kiện trước:** Chưa ghi âm hoặc đã kết thúc phiên trước.

**Đầu vào:** Mic mặc định hoặc thiết bị người dùng chọn; ít nhất một engine hỗ trợ live (native hoặc chunk-based được ghi rõ); cấu hình chung và riêng nếu cần.

**Luồng chính:** Hiển thị một nơi chọn engine bằng checkbox; mặc định một engine khả dụng theo Cài đặt, không tự chuyển local sang cloud. Chọn mic, kiểm tra quyền khi cần, cấu hình tùy chọn. Mỗi engine được chọn tạo một vùng kết quả dự kiến. Nếu có cloud, thông báo trước khi gửi dữ liệu.

**Validation/ngoại lệ:** Không có mic, quyền bị từ chối, engine chưa cấu hình hoặc thiếu tài nguyên: hướng xử lý cụ thể; không cho bắt đầu cấu hình không hợp lệ. Giới hạn số engine theo khả năng thực tế, không hardcode chỉ ba engine. Không yêu cầu bật enhancement.

**AC:** Chọn 1/2/3 engine khả dụng thì có 1/2/3 vùng kết quả tương ứng; bỏ chọn thì cập nhật trước khi chạy; hai checkbox Hiện mốc thời gian và Xem từng đoạn nhận diện mặc định bật; mặc định kỹ thuật bổ sung tắt.

### FR-LIVE-02 — Bắt đầu và nhận diện đồng thời
**Liên kết:** BR-02, RULE-02/05/06/07/10, AC-01/09.

**Điều kiện trước:** FR-LIVE-01 và kiểm tra trước chạy đạt.

**Luồng chính:** Bắt đầu ghi âm bằng nút hoặc phím tắt hiện có (Shift + Space khi không nhập liệu). Khởi tạo một phiên, một nguồn microphone; phân phối cùng audio gốc theo thứ tự thời gian đến các engine đã chọn. Mỗi engine có trạng thái chuẩn bị/đang nhận diện, hàng đợi và output riêng. Waveform và thời lượng thuộc nguồn audio chung. Cập nhật partial/final theo khả năng thực tế của từng engine.

**Business rules:** Cố định engine và pipeline trong phiên. Không đợi tất cả engine trả kết quả mới cập nhật UI. Không bắt một engine chậm làm mất audio của engine khác; backlog hoặc tràn bộ đệm phải báo cho target bị ảnh hưởng. Ghi nhận khoảng thiếu nếu không thể bảo toàn audio; không âm thầm đánh dấu thành công đầy đủ.

**Ngoại lệ:** Một engine lỗi: các engine còn lại tiếp tục nếu nguồn chung còn hoạt động. Nếu mic mất kết nối hoặc mọi engine không thể tiếp tục, kết thúc phiên với lý do và dữ liệu còn giữ được.

**Đầu ra/AC:** Nói một lần, ít nhất hai engine thực sự xử lý đồng thời và xuất kết quả độc lập; có bằng chứng cùng nguồn audio và thời gian chạy chồng nhau; một engine lỗi không xóa transcript của engine còn lại.

### FR-LIVE-03 — Tạm dừng, tiếp tục và kết thúc
**Liên kết:** BR-02/10, RULE-06/07/10/16.

**Luồng chính:** Tạm dừng ngừng thu/gửi audio mới, tiếp tục xử lý phần đã nhận nếu có. Tiếp tục sử dụng cùng phiên; ghi nhận khoảng tạm dừng và timeline của audio thực tế. Dừng ghi âm chuyển sang Đang hoàn tất; xử lý phần audio cuối; khi mọi target kết thúc, hiển thị trạng thái tổng và riêng. Hủy (nếu người dùng muốn bỏ tác vụ) không đồng nghĩa dừng bình thường.

**Ngoại lệ:** Engine không hỗ trợ nối tiếp phiên sau pause: chỉ cung cấp pause khi có cơ chế tương thích, hoặc thông báo và xử lý theo khả năng đã công bố. Nếu kết thúc khi chưa có lời nói, hiển thị transcript rỗng hợp lệ thay vì tạo nội dung. Nếu một target không final được, báo lỗi/hủy riêng, giữ phần đã nhận.

**AC:** Dừng không cắt bỏ phần cuối đang chờ xử lý; có trạng thái Đang hoàn tất; pause không tạo audio giả; bấm ghi âm mới không ghi đè phiên cũ. Không báo hoàn thành giả khi kết nối mất.

### FR-LIVE-04 — Đọc và đối chiếu transcript
**Liên kết:** BR-02/10, RULE-08/09/10/11/14.

**Luồng chính:** Mỗi engine một vùng transcript. 1 engine dùng toàn chiều rộng, 2 chia 2 cột, 3 chia 3 cột nếu đủ không gian; nhiều hơn có bố cục/cuộn phù hợp. Hiển thị partial phân biệt final. Người dùng bật/tắt timestamp và từng đoạn; mở rộng một vùng hoặc toàn màn hình; copy/tải transcript từng engine. Bảng nhanh hiển thị trạng thái, TTFT, RTF nếu đo phù hợp, số từ/đơn vị, WER/CER khi có đánh giá hợp lệ. Chi tiết kỹ thuật (kết nối, queue, sample rate, tài nguyên, log) nằm vùng mở rộng.

**Ngoại lệ:** Không có timestamp: báo không hỗ trợ thay vì suy ra mốc giả. Chưa có reference: không tính WER bằng cách so engine này với engine khác. Khi partial được sửa, không lặp lại toàn bộ câu.

**AC:** Người dùng đổi chế độ hiển thị không đổi nội dung transcript hoặc metric; copy đúng engine và loại output; một kết quả đến sớm hiển thị ngay; khi phóng to không làm dừng phiên.

### FR-LIVE-05 — Nghe lại, đánh giá và tái sử dụng
**Liên kết:** BR-02/04/07/08/10, UX-10.

**Điều kiện trước:** Phiên đã kết thúc, audio/output tương ứng khả dụng.

**Luồng chính:** Phát lại và tải audio chung; nhập reference đúng với bản ghi nếu muốn đánh giá; hiển thị kết quả sơ bộ cho reference chưa xác minh. Cho phép lưu kết quả so sánh thành run theo mục 2.7, thêm audio vào dataset tự tạo hoặc chuyển sang File/Benchmark với audio và cấu hình tương thích. Người dùng chọn thao tác, không tự động chạy.

**Ngoại lệ:** Audio lỗi hoặc chưa ghi đủ: chỉ cho thao tác trên phần khả dụng, ghi rõ giới hạn. Nếu đã lưu cùng phiên thành run, không tạo trùng do bấm nhiều lần; đánh giá mới lưu riêng.

**AC:** Nghe lại cùng bản ghi dùng cho mọi engine; nhập reference sau ghi âm tạo metric đúng phiên; chuyển sang Benchmark không upload lại; phiên một engine có thể dùng làm nguồn cho lần so sánh mới.

## 5. MOD-03 — Nhận diện file ghi âm

### FR-FILE-01 — Chọn nguồn audio
**Liên kết:** BR-03/14, RULE-02/18.

**Đầu vào:** File mới (kéo thả/chọn), file đã tải trước đó hoặc bản ghi âm còn tồn tại. Định dạng tham chiếu hiện tại: MP3, WAV, M4A, FLAC, OGG, WEBM, OPUS; giới hạn hiện tại được mô tả là 500 MB và 120 phút, cần giữ đồng nhất với giới hạn backend thực tế.

**Luồng chính:** Kiểm tra file thực sự giải mã được; hiển thị tên, thời lượng, dung lượng, định dạng, sample rate/channels nếu có; nghe thử, đổi nguồn trước khi chạy. File upload thành công có thể tái sử dụng. Không xóa bản gốc khi chuyển đổi format.

**Ngoại lệ:** File rỗng/hỏng/không hỗ trợ/quá giới hạn hoặc upload thất bại: nêu lý do và cho thử lại/chọn file khác. Đang upload không coi là sẵn sàng nhận diện.

**AC:** Chọn lại file đã tải không cần upload lần hai; file có đuôi hợp lệ nhưng dữ liệu hỏng bị từ chối; vượt giới hạn có thông báo; không tạo job khi chưa có audio hợp lệ.

### FR-FILE-02 — Chọn engine và đánh giá tùy chọn
**Liên kết:** BR-03/05/08, RULE-01/03/04/12.

**Luồng chính:** Chọn một hoặc nhiều engine hỗ trợ file, mặc định một engine khả dụng; dùng cấu hình pipeline chung/riêng theo mục 2.3. Reference có thể nhập trước hoặc sau; mặc định không bắt buộc. Cài đặt nâng cao thu gọn, hiện trường theo capability. Xác nhận cloud trước khi chạy.

**Ngoại lệ:** Cấu hình không hỗ trợ hoặc tài nguyên không đủ: giải thích, yêu cầu điều chỉnh. Nếu các engine không thể chạy đồng thời, không gắn nhãn song song; người dùng có thể bỏ bớt hoặc dùng Benchmark với chế độ tuần tự phù hợp.

**AC:** Chọn hai engine batch khả dụng trên cùng audio; mỗi engine có cấu hình riêng và vùng kết quả riêng; không bắt nhập reference để lấy transcript.

### FR-FILE-03 — Chạy, theo dõi và hủy
**Liên kết:** BR-03/10, RULE-05/06/07/16.

**Luồng chính:** Bắt đầu tạo phiên và công việc nền; hiển thị trạng thái từng engine, tiến trình nếu đo được, thời gian đã chạy. Có thể xem output từng engine khi đã có; engine khác không phải chờ để hiển thị. Hủy toàn phiên dừng công việc còn lại khi có thể. Khi kết thúc, lưu cấu hình và output, kể cả lỗi/hủy với trạng thái phù hợp.

**Ngoại lệ:** Không đo được phần trăm tiến trình: dùng trạng thái xử lý thay vì phần trăm giả. Refresh/mất kết nối: khôi phục thông tin job nếu backend còn chạy; không tạo job mới tự động. Engine lỗi không xóa kết quả engine thành công.

**AC:** Chạy hai engine trên cùng MP3; tiến trình độc lập; bấm Bắt đầu liên tiếp không tạo trùng; hủy không hiển thị hoàn thành; sau refresh mở lại được kết quả còn tồn tại.

### FR-FILE-04 — Xem, chỉnh sửa bản sao và xuất kết quả
**Liên kết:** BR-03/08/10, RULE-08/09/11/12/14.

**Luồng chính:** Hiển thị audio player chung, transcript theo engine và raw/processed, mốc thời gian có thể tua, các metric phù hợp (thời lượng, thời gian xử lý, cold start, RTF, WER/CER, local/cloud, chi phí ước tính). Copy hoặc chỉnh sửa bản sao; xuất TXT, JSON và SRT nếu có timing hợp lệ. Nhập/thay reference tạo đánh giá mới không ghi đè đánh giá cũ. Cho phép chuyển sang Benchmark và lưu run so sánh nếu đủ điều kiện mục 2.7.

**Ngoại lệ:** Thiếu timing: không xuất phụ đề giả; transcript lỗi/hủy xuất được phần hiện có nếu ghi rõ chưa hoàn chỉnh. Nếu không có dữ liệu metric, hiển thị Không có/Không áp dụng. Không đưa link Summary/Diarization khi route bị tắt.

**AC:** Chỉnh sửa bản sao không đổi raw, processed hoặc metric đã lưu; xuất đúng engine và loại transcript; timestamp tua đúng đoạn khi có căn cứ; chuyển Benchmark giữ audio.

## 6. MOD-04 — Benchmark chất lượng

### FR-BEN-01 — Chọn mục tiêu và mẫu thực nghiệm
**Liên kết:** BR-04/05/06/15, RQ-01 đến RQ-06.

**Điều kiện trước:** Mở lần chạy mới hoặc chuyển từ Live/File/Dataset/Lịch sử.

**Luồng chính:** Người dùng chọn mục tiêu/preset phù hợp hoặc Tùy chỉnh. Preset điền cấu hình gợi ý vào cùng biểu mẫu hiện tại, không bắt buộc qua wizard, không tự bắt đầu. Cho phép đổi target/tham số trước khi chạy. Preset chỉ chứa kỹ thuật khả dụng và có giải thích ngắn về yếu tố cần giữ cố định.

| Mục tiêu | Đối chứng và target | Yếu tố giữ nguyên khi khả thi |
|---|---|---|
| So sánh AI Engine | Các engine khác nhau, xử lý bổ sung tắt | Audio, reference, quy tắc đo; ghi khác biệt nội tại/format |
| Audio Processing | Raw vs từng kỹ thuật hoặc tổ hợp | Engine, chunking, merge, hậu xử lý |
| Chunking & Merge | Fixed/Adaptive/Endpoint/VAD/Overlap và phương pháp ghép phù hợp | Engine, audio processing, hậu xử lý khác |
| Transcript Processing | Raw vs sửa ranh giới, dấu câu, ngắt đoạn hoặc tổ hợp | Cùng raw output nếu có thể tái sử dụng |
| Ablation/Pipeline | Baseline, từng nhóm yếu tố riêng, tổ hợp | Audio/reference và điều kiện còn lại |
| Trí Đức | Baseline Trí Đức đã xác nhận vs ứng viên | Audio, reference, quy tắc đánh giá; ghi khác biệt không kiểm soát được |
| Tùy chỉnh | Người dùng tự xác định ít nhất hai target | Hệ thống ghi và cảnh báo khác biệt, không ép một biến số |

**Ngoại lệ:** Preset có engine hoặc kỹ thuật chưa sẵn sàng: hiển thị target cần cấu hình/không khả dụng, cho chỉnh sửa hoặc chọn preset khác. Không tự thay model bằng một model không tương đương. Chưa có baseline Trí Đức: vẫn tạo thử nghiệm ứng viên, nhưng không dùng nhãn so sánh Trí Đức đã xác nhận.

**AC:** Chọn preset Audio Processing sinh được đối chứng raw và ứng viên có khác biệt đúng cấu hình; có thể dùng cùng engine nhiều lần. Chọn Tùy chỉnh không bắt điền mục tiêu phức tạp. Không có baseline thật không sinh mức cải thiện giả.

### FR-BEN-02 — Xác định nguồn và chế độ chạy
**Liên kết:** BR-04/06/07, RULE-02/12/13, RQ-07.

| Mode | Nguồn | Hành vi |
|---|---|---|
| Live | Một microphone, reference có thể nhập trước/sau | Ghi âm ngay tại Benchmark, phân phối đồng thời cho mọi target |
| File | File mới, file cũ, bản ghi, dataset | Xử lý audio đã có nhanh theo khả năng engine; không giả lập realtime |
| Replay | File/bản ghi hoặc mẫu dataset tương thích | Phát dữ liệu theo nhịp thời gian vào pipeline live/chunk; tốc độ 1×, 2×, 4× nếu đã hỗ trợ |

**Luồng chính:** Chọn mode và đúng một nguồn nghiệp vụ; dataset có thể gồm nhiều mẫu, lưu danh sách mẫu cụ thể tại thời điểm chạy. Cho nghe thử và xem độ phủ reference; với file/mic cho nhập reference tùy chọn. Với dataset chọn phiên bản active hoặc phiên bản cụ thể tương ứng từng mẫu. Đổi mode giữ nguồn/cấu hình còn tương thích, yêu cầu sửa các trường không tương thích.

**Ngoại lệ:** Dataset rỗng, mẫu thiếu file, audio hỏng: nêu rõ mẫu bị ảnh hưởng, yêu cầu loại bỏ khỏi phạm vi hoặc khôi phục; không âm thầm bỏ mẫu. Thiếu reference không chặn đo latency/định tính; cảnh báo metric độ chính xác không khả dụng hoặc chỉ trên tập con. Replay tốc độ cao không được trình bày như đo độ trễ live 1×.

**AC:** Cùng một file được dùng ở File và Replay mà không tải lại; mode được lưu; dataset nhiều mẫu có danh sách nguồn cố định; Live không yêu cầu upload trước.

### FR-BEN-03 — Thiết lập target, baseline và tham số
**Liên kết:** BR-04/05/06/10/15, RULE-03/04/07/15.

**Đầu vào:** Tối thiểu hai target hợp lệ để so sánh; tên hiển thị tùy chọn, engine/model, pipeline, thiết bị phù hợp. Baseline là một target được chỉ định hoặc baseline Trí Đức đã được xác nhận đủ điều kiện theo tài liệu 04. Baseline không bắt buộc cho so sánh ngang giữa engine; bắt buộc để báo mức cải thiện so với đối chứng.

**Luồng chính:** Thêm/xóa/sửa target trên cùng biểu mẫu; có thể sao chép cấu hình target hiện tại để thay một yếu tố, không tạo job. Target được nhận dạng độc lập với tên hiển thị. Cấu hình chi tiết áp dụng mục 2.3. Hiển thị tóm tắt khác biệt giữa target và đối chứng. Cho đặt tên run, số lần lặp, warmup, chế độ chạy và đo cold start ở phần nâng cao. Dùng mặc định hiện hành nếu hợp lệ.

**Validation:** Repeats là số nguyên từ 1; warmup là số nguyên không âm; concurrency là số nguyên dương trong giới hạn môi trường. Live mic là một lần ghi thật, chạy song song; không tự tạo nhiều repeats/warmup từ lời nói khác nhau. Muốn lặp lại chính xác, chuyển bản ghi sang Replay hoặc File. Warmup không được tính vào mẫu đo chính; cold-start đo riêng theo protocol. Target trùng cấu hình hoàn toàn được cảnh báo, có thể dùng để kiểm tra biến thiên nếu người dùng chủ động xác nhận.

**Ngoại lệ:** Tham số không áp dụng phải ẩn/vô hiệu hóa có lý do; không âm thầm lưu giá trị mà engine không dùng. Nhiều local model vượt tài nguyên: cảnh báo và yêu cầu đổi thiết bị/chế độ hoặc bỏ target trước chạy.

**AC:** Có thể tạo hai target Parakeet cùng model nhưng khác chiến lược chia đoạn; xóa một target không ảnh hưởng target khác; preset và chỉnh tay cùng lưu cấu hình thực tế; Live không cho chọn sequential như thể là so sánh trực tiếp.

### FR-BEN-04 — Kiểm tra và bắt đầu run
**Liên kết:** BR-06/14, RULE-05/07/12/13/19.

**Luồng chính:** Thực hiện kiểm tra mục 2.4 và phân loại điều kiện so sánh. Lỗi nguồn/engine/cấu hình không hợp lệ hoặc thiếu đồng ý cloud chặn chạy. Cảnh báo thiếu reference, khác nhiều yếu tố, dữ liệu không tương đương, replay tăng tốc hoặc tài nguyên dùng chung không nhất thiết chặn thực nghiệm, nhưng phải giới hạn kết luận. Người dùng xác nhận các cảnh báo cần thiết, bắt đầu; hệ thống tạo run mới, cố định cấu hình, source/reference và môi trường thực tế.

**Quy tắc:** Không dùng một chỉ báo «công bằng» chung cho mọi metric: hai target có thể so được WER nhưng không so được latency nếu thiết bị hoặc cách chạy khác; điều kiện phải được ghi theo mục tiêu. Chi phí cloud nếu không biết thì ghi chưa ước tính được, không mặc định miễn phí.

**Ngoại lệ:** Preflight thất bại giữ form; chưa tạo run chạy giả. Nếu bắt đầu thành công nhưng engine không khởi tạo được, ghi target lỗi trong run.

**AC:** Chưa có hai target hợp lệ thì nút so sánh bị chặn có lý do. Có hai target hợp lệ nhưng không reference vẫn chạy được và không sinh WER. Khi chọn cloud phải xác nhận trước truyền audio.

### FR-BEN-05 — Chạy Benchmark trực tiếp
**Liên kết:** BR-04/06, RULE-02/05/06/10, RQ-07, AC-03/09.

**Luồng chính:** Ngay tại màn Benchmark, hiển thị khu vực mic/waveform, nút ghi âm và các vùng transcript theo target. Dùng chung hành vi FR-LIVE-02/03/04; một nguồn mic, pipeline độc lập. Khi nói, mỗi target cập nhật trạng thái và partial/final theo khả năng; sau Dừng, đợi finalization và lưu bản ghi, transcript, metrics thực đo. Có thể nhập reference sau khi kết thúc.

**Ngoại lệ:** Engine chỉ xử lý file đầy đủ không được coi là đang nhận diện trực tiếp. Nếu adapter chunk-based, ghi rõ đặc tính đó. Một target lỗi không dừng target khác; nếu thiếu tài nguyên hoặc nguồn chung lỗi áp dụng trạng thái mục 2.5.

**AC:** Người dùng không phải sang màn Live để nói. Hai target cùng engine khác chiến lược hoặc hai engine live khác nhau hiển thị kết quả đồng thời; bản ghi và run có thể mở lại từ Lịch sử; đánh giá sau khi nói dùng đúng bản ghi.

### FR-BEN-06 — Chạy File/Replay và quản lý tiến trình
**Liên kết:** BR-04/06/09, RULE-06/07/16.

**Luồng chính:** Tạo công việc nền theo cấu hình thực nghiệm. Chạy tuần tự để đo riêng hoặc song song/concurrency để đánh giá điều kiện chia sẻ tài nguyên khi hỗ trợ. Ghi chế độ thực tế, từng target, mẫu, lần lặp đo và warmup; hiển thị tiến trình theo đơn vị hoàn tất nếu biết tổng công việc. Replay phân phối cùng dữ liệu và nhịp phát theo cấu hình. Cho hủy; sau hoàn tất cung cấp đường mở kết quả (có thể tự chuyển nếu người dùng vẫn ở màn chạy).

**Ngoại lệ:** Một target hoặc mẫu thất bại được ghi rõ; không tự coi retry là lần đo ban đầu. Nếu có retry, lưu số lần và ảnh hưởng đến đo lường. Hủy giữ kết quả đã có. Mất kết nối/refresh không tự tạo run trùng; khi kết nối lại đọc trạng thái job thực tế. Không đo được progress thì không dùng phần trăm giả.

**AC:** Dataset N mẫu và R lần lặp lưu được kết quả của từng target theo phạm vi thực tế, không tính warmup vào trung bình chính. Run song song ghi điều kiện dùng chung tài nguyên. Run hủy có thể mở từ lịch sử và không được đánh dấu thành công.

### FR-BEN-07 — Kết quả và đánh giá sau khi chạy
**Liên kết:** BR-06/09/10/15, RULE-08/09/12/13/14/17.

**Luồng chính:** Hiển thị trạng thái run, số target thành công/thất bại, độ phủ đánh giá và liên kết chi tiết. Kết quả dùng chung viewer Lịch sử (FR-HIS-02/03/04). Với run một audio, cho nhập reference sau khi chạy; với dataset, phiên bản đánh giá mới phải gắn từng mẫu. Không tự tạo đánh giá mới khi reference active thay đổi. Nhận xét kết quả chỉ dựa trên metric khả dụng và điều kiện so sánh.

**Ngoại lệ:** Chưa có reference, thiếu output, khác phạm vi dữ liệu: giải thích lý do không kết luận. Nếu chỉ còn một target thành công, vẫn xem được kết quả nhưng không tuyên bố thắng các target lỗi. Baseline thiếu/không hợp lệ: không tính mức cải thiện đối chứng.

**AC:** Có thể đọc transcript raw/processed và lỗi S/D/I của từng target đủ điều kiện; có reference mới thì giữ kết quả đánh giá cũ; không xếp hạng target lỗi hoặc tính WER từ số từ đơn thuần.

### FR-BEN-08 — Ước tính chi phí
**Liên kết:** BR-06/13, RULE-14/19.

**Đầu vào:** Số giờ audio/tháng, chi phí máy/vận hành, đơn giá dịch vụ/region nếu đã xác minh, RTF hoặc lượng sử dụng đo được nếu có, đơn vị tiền tệ.

**Luồng chính:** Tính theo tham số người dùng nhập hoặc nguồn có ngày/đơn vị rõ ràng; tách chi phí API, hạ tầng local và vận hành. Ghi giả định về công suất, khối lượng và các khoản chưa tính. Cho thay tham số và xem ước tính, không khởi tạo API nhận diện chỉ để tính chi phí.

**Ngoại lệ:** Thiếu đơn giá hoặc dữ liệu token/usage cần thiết: hiển thị chưa đủ dữ liệu; không dùng 0 mặc định cho khoản chưa biết. RTF không tự chuyển thành hóa đơn cloud nếu cách tính giá không dựa trên thời gian xử lý.

**AC:** Thay đổi số giờ audio cập nhật ước tính; kết quả có đơn vị và giả định; không gắn nhãn chi phí thực tế nếu chưa có số liệu hóa đơn/usage tương ứng.

## 7. MOD-05 — Bộ dữ liệu kiểm thử

### FR-DATA-01 — Danh sách và chi tiết dataset
**Liên kết:** BR-07/08/14, RULE-21.

**Luồng chính:** Hiển thị dataset có sẵn và do người dùng tạo; tên, số mẫu, tổng thời lượng, loại dữ liệu, số mẫu có reference và số mẫu có phiên bản active đã xác minh. Khi chọn dataset, tải chi tiết và danh sách mẫu; hiển thị thông tin nguồn/giấy phép nếu có. Cho tìm/chọn dataset bằng danh sách hiện có; danh sách mẫu dài có thể phân trang.

**Ngoại lệ:** Dataset rỗng: hiện thông báo và nút thêm mẫu nếu được sửa; lỗi tải chi tiết: báo lỗi và thử lại; không để panel trắng. Nếu dataset có mẫu thiếu metadata, hiển thị chưa biết thay vì tự suy đoán.

**AC:** Chọn bất kỳ dataset tồn tại nào mở được đúng chi tiết hoặc trạng thái lỗi cụ thể; 0/1 reference không được ghi như 1/1 đã xác minh; built-in không có thao tác sửa/xóa trực tiếp.

### FR-DATA-02 — Tạo và cập nhật dataset tự quản
**Liên kết:** BR-07, RULE-18/20.

| Trường | Điều kiện |
|---|---|
| Mã dataset | Bắt buộc, duy nhất, không xung đột built-in; giữ ổn định sau tạo |
| Tên hiển thị | Bắt buộc, không chỉ khoảng trắng |
| Phân loại | Chọn nhóm như đọc văn bản, hội thoại, tiếng ồn, audio dài, nghiệp vụ hoặc khác; không bắt khai báo đặc tính chưa biết |
| Nguồn/giấy phép | Ghi nguồn và điều kiện sử dụng; chưa biết ghi rõ, không mặc định được phép |
| Quyền sử dụng/consent | Xác nhận có căn cứ sử dụng audio; không thay thế chính sách xử lý cloud |
| Ghi chú | Tùy chọn |

**Luồng chính:** Tạo dataset sau khi kiểm tra thông tin; có thể rỗng lúc mới tạo. Cho cập nhật tên, metadata, ghi chú của dataset tự tạo; mã và nguồn gốc không bị thay âm thầm gây mất truy vết. Nếu cần biến thể built-in, tạo dataset riêng và thêm audio được phép dùng; không bắt buộc xây tính năng clone riêng.

**Ngoại lệ:** Mã trùng hoặc dữ liệu không hợp lệ: báo tại trường, giữ nội dung đã nhập. Không cho sửa built-in.

**AC:** Tạo dataset hợp lệ xuất hiện trong danh sách và Benchmark; mã trùng bị từ chối; dataset rỗng không thể chạy benchmark; thay tên không làm lịch sử mất liên kết.

### FR-DATA-03 — Thêm, xem và nghe mẫu audio
**Liên kết:** BR-07, RULE-02/18/20.

**Đầu vào:** Dataset tự tạo; nguồn upload hoặc bản ghi đã có; metadata tùy chọn gồm vùng miền, số người nói, điều kiện thu âm, tiếng ồn, nội dung; reference ban đầu nếu có.

**Luồng chính:** Chọn audio theo FR-FILE-01, thêm thành mẫu. Hiển thị tên, thời lượng, format, sample rate/channels, hash nếu có, thông tin metadata và trạng thái reference. Cho nghe lại audio và xem chi tiết. Có thể thêm nhiều mẫu bằng các lần thao tác hiện có; không yêu cầu bulk import riêng. Cảnh báo nếu cùng audio đã có trong dataset để tránh đếm trùng vô ý; không cấm sử dụng audio đó trong dataset khác.

**Ngoại lệ:** Audio chưa upload xong, thiếu quyền sử dụng hoặc không giải mã được: không thêm mẫu. Thiếu metadata không chặn nếu nguồn hợp lệ; ghi chưa biết. File mất ngoài ứng dụng: báo không còn nguồn, không cho chạy mẫu đó.

**AC:** Thêm bản ghi Live không cần upload lại; nghe được đúng audio; số mẫu/thời lượng cập nhật sau thao tác; mẫu không có reference vẫn hiện rõ trạng thái.

### FR-DATA-04 — Tạo, xác minh và chọn phiên bản reference
**Liên kết:** BR-07/08/10, RULE-08/12/16/17, AC-07.

| Trạng thái | Ý nghĩa |
|---|---|
| Chưa có | Không có reference active hoặc chưa tạo phiên bản nào; cần phân biệt khi hiển thị |
| Draft | Bản đang soạn, chưa dùng làm bằng chứng xác nhận |
| Unverified | Có nội dung để đánh giá sơ bộ, chưa đối chiếu/xác minh đầy đủ |
| Verified | Người dùng xác nhận đã đối chiếu nội dung với audio theo quy tắc nghiên cứu |

**Luồng chính:** Mở mẫu, nghe audio, nhập/paste reference hoặc sử dụng transcript AI làm bản nháp có ghi nguồn. Lưu phiên bản với ID/thời điểm/nội dung/nguồn. Người dùng đối chiếu audio và xác nhận trạng thái verified; nếu cần sửa chữ, tạo phiên bản mới thay vì ghi đè phiên bản đã lưu. Cho chọn active từ phiên bản hợp lệ; chỉ một active trên mỗi mẫu tại một thời điểm. Lưu thông tin thay đổi trạng thái xác minh/active để truy vết; thay trạng thái không tự thay nội dung cũ.

**Validation:** Reference không rỗng và thuộc đúng mẫu; không dùng bản tóm tắt, bản dịch hoặc lời nói khác làm ground truth. Draft/unverified không được coi là verified tự động. Việc xác minh ở đây là xác nhận nghiệp vụ của người dùng, không yêu cầu thêm RBAC hoặc quy trình duyệt nhiều cấp.

**Ngoại lệ:** Built-in chỉ đọc; nếu cần reference thay thế dùng dataset tự quản. Phiên bản không còn phù hợp có thể chuyển khỏi active hoặc hủy xác minh với lý do; run cũ giữ snapshot và trạng thái tại thời điểm đo, hiển thị ghi chú nếu biết reference đã bị thay đổi/hủy xác minh sau đó.

**AC:** Tạo v1, xác minh và chạy benchmark; tạo v2 rồi chọn active; run cũ vẫn dùng v1. Reference từ AI không tự verified. Không thể sửa đè nội dung v1 bằng thao tác lưu v2.

### FR-DATA-05 — Dùng dataset trong Benchmark
**Liên kết:** BR-04/06/07/08, UX-10.

**Luồng chính:** Chọn dataset (toàn bộ hoặc tập mẫu nếu lựa chọn có sẵn) và thao tác Dùng trong Benchmark. Mở FR-BEN-02 với dataset/mẫu đã chọn, thông tin độ phủ reference; người dùng thiết lập target và xác nhận chạy. Dùng phiên bản reference được chọn tại thời điểm bắt đầu.

**Ngoại lệ:** Dataset rỗng, nguồn mất, không hợp lệ: báo lỗi trước chạy. Thiếu reference không chặn benchmark phi độ chính xác; ghi mẫu được và chưa được đánh giá.

**AC:** Không phải tải lại file hay nhập lại reference đã lưu; thêm mẫu sau khi run bắt đầu không làm thay đổi phạm vi run đang chạy.

### FR-DATA-06 — Xóa mẫu và dataset tự quản
**Liên kết:** BR-07/09/14, RULE-18/21.

**Luồng chính:** Chỉ dataset tự tạo cho phép xóa. Hiển thị số mẫu, reference và dữ liệu liên quan bị ảnh hưởng; yêu cầu xác nhận. Xóa quan hệ mẫu/dataset, bảo toàn audio và reference snapshot còn được run sử dụng. Nếu không thể bảo toàn tham chiếu theo implementation, chặn xóa và hướng dẫn. Không xóa source audio dùng chung tự động.

**Ngoại lệ:** Đang dùng trong run hoạt động: chặn thao tác ảnh hưởng nguồn đang chạy. Built-in không được xóa. Lỗi xóa: danh sách phản ánh trạng thái thực, không báo thành công sai.

**AC:** Xóa mẫu khỏi dataset tự tạo không làm hỏng run cũ; xóa dataset không xóa audio dùng chung; có thể mở lại kết quả lịch sử hoặc thấy giới hạn tái lập rõ ràng.

## 8. MOD-06 — Lịch sử và kết quả

### FR-HIS-01 — Danh sách và tìm kiếm
**Liên kết:** BR-09/14, RULE-16/21.

**Luồng chính:** Hiển thị các benchmark đã bắt đầu và các run so sánh được lưu từ phiên nhận diện, mới nhất trước. Tên, mode/nguồn, thời điểm, thời lượng, target/cấu hình tóm tắt, trạng thái. Phân biệt nguồn run và mục tiêu nếu có. Tìm theo tên, audio/dataset, engine hoặc ID; lọc theo trạng thái/mode/ngày khi cần; phân trang hoặc tải thêm, tránh danh sách dài không kiểm soát. Thao tác Xem kết quả, Chạy lại, Xuất, Xóa; chọn từ hai run để so sánh.

**Ngoại lệ:** Chưa có run, không có kết quả tìm kiếm, backend lỗi: thông báo riêng. Không hiển thị run bị hủy như hoàn thành. Run cũ thiếu dữ liệu mới vẫn mở được thông tin còn lại, đánh dấu legacy/thiếu thông tin nếu cần.

**AC:** Tìm đúng run theo tên/ID; reset lọc trả danh sách phù hợp; run hủy/lỗi hiển thị trạng thái và có thể xem chi tiết khả dụng.

### FR-HIS-02 — Mở kết quả tổng quan
**Liên kết:** BR-06/09/10/15, RULE-13/14/16/21.

**Luồng chính:** Mở đúng run; hiển thị nguồn, mục tiêu, mode, thời điểm, reference/độ phủ, baseline nếu có, cấu hình thực tế và trạng thái từng target. Bảng so sánh ưu tiên metric theo mục tiêu: WER/CER/S-D-I, lỗi ranh giới, dấu câu/đoạn, latency/RTF, tài nguyên/chi phí khi có. Biểu đồ và nhận xét chỉ dùng dữ liệu thật, có đơn vị, phạm vi đánh giá và điều kiện tương đương. Chi tiết kỹ thuật gồm thông số phần cứng, tham số, repeats/warmup, thống kê latency, log an toàn khi có.

**Ngoại lệ:** Run lỗi/hủy/legacy thiếu trường vẫn hiển thị kết quả tồn tại; không crash do metric null. Run không tồn tại: báo không tìm thấy, quay về Lịch sử. Nếu lỗi tải: có thử lại và chi tiết kỹ thuật an toàn. Không có dữ liệu so sánh: không vẽ biểu đồ giả.

**AC:** Mở run hoàn thành, hủy, lỗi, legacy đều có trạng thái thích hợp; target không có metric không được hiển thị 0 hoặc xếp hạng. So sánh baseline Trí Đức chỉ xuất hiện khi có căn cứ xác nhận.

### FR-HIS-03 — Phân tích transcript và lỗi
**Liên kết:** BR-06/10, RQ-02/03/04/06, RULE-08/09/11/12.

**Luồng chính:** Chọn mẫu (nếu dataset), target và loại transcript. Hiển thị audio player nếu nguồn còn, raw và processed; đối chiếu với reference theo phiên bản đánh giá. Đánh dấu thay thế, mất, thêm theo phép alignment; phân biệt lỗi lặp nghi ngờ và lỗi ranh giới nếu có dữ liệu. Cho xem từng đoạn/timestamp, nghe lại vùng tương ứng; xem thông tin dấu câu, ngắt đoạn và thay đổi do hậu xử lý. Với nhiều lần lặp cho xem output từng lần đo, không chọn bản đẹp nhất làm đại diện mà không ghi rõ.

**Ngoại lệ:** Không reference: chỉ đối chiếu định tính giữa output và audio, không gán S/D/I như lỗi xác định. Không có timestamp/nhãn ranh giới: không giả lập boundary score. Nếu nguồn audio mất, vẫn xem transcript còn lưu, nhưng chức năng nghe lại bị vô hiệu hóa có lý do.

**AC:** Phân biệt được từ bị mất, từ bị thêm và thay thế trên reference hợp lệ; mở raw trước và processed sau; thấy phần thay đổi hậu xử lý; lỗi thiếu dữ liệu không làm trang trắng.

### FR-HIS-04 — Đánh giá lại với reference
**Liên kết:** BR-08/09/10, RULE-12/16/17.

**Điều kiện trước:** Run/phiên có output lưu được và audio tương ứng xác định được.

**Luồng chính:** Với một audio, nhập reference mới hoặc chọn phiên bản tương ứng nếu có; với dataset, chọn phiên bản phù hợp từng mẫu khi hỗ trợ. Tạo evaluation mới, lưu trạng thái xác minh và quy tắc đo, giữ evaluation cũ. Cho chọn bản đánh giá để xem/xuất; mặc định nhận diện rõ bản nào được chọn. Không chạy nhận diện lại chỉ để tính metric từ transcript đã lưu.

**Ngoại lệ:** Reference sai phạm vi/rỗng hoặc output không đầy đủ: báo rõ; nếu đánh giá tập con thì ghi phạm vi, không thay đổi kết luận toàn run cũ. Nếu không còn output, không tính lại bằng dữ liệu giả.

**AC:** Run chưa reference có thể đánh giá sau; đổi reference không đổi cấu hình và transcript gốc; hai evaluation có kết quả và phiên bản truy vết riêng.

### FR-HIS-05 — So sánh các lần chạy
**Liên kết:** BR-06/09/15, RULE-13/15.

**Luồng chính:** Chọn từ hai run; hiển thị bảng thông tin so sánh: audio/tập mẫu, reference, quy tắc đo, model/params, mode, thiết bị, warmup/repeats, trạng thái, độ phủ. Cho xem metric có điều kiện tương đương, khác biệt cấu hình, liên kết chi tiết. Có thể đối chiếu mô tả các run khác điều kiện nhưng ghi rõ không thể xếp hạng trực tiếp ở metric bị ảnh hưởng. Nếu cùng nguồn, reference và quy tắc đo nhưng nhiều yếu tố pipeline khác, chỉ kết luận khác biệt của tổ hợp.

**Ngoại lệ:** Một run thiếu thông tin, lỗi hoặc dùng dữ liệu khác: không chặn xem thông tin mô tả nhưng vô hiệu hóa mức cải thiện/xếp hạng thiếu căn cứ. Không tự ghép các WER khác dataset thành điểm tổng.

**AC:** So hai run khác audio không hiện phần trăm cải thiện WER như thử nghiệm đối chứng; so hai run tương đương có thể hiển thị khác biệt metric; cảnh báo thay nhiều yếu tố cùng lúc.

### FR-HIS-06 — Chạy lại
**Liên kết:** BR-09/10, RULE-07/16/19.

**Luồng chính:** Chọn Chạy lại để mở Benchmark với cấu hình và nguồn đã lưu; hiển thị phiên bản engine/reference đã dùng và khả dụng hiện tại. Người dùng xác nhận trước chạy; được sửa để tạo thực nghiệm mới. Với run Live, không tự thu mic hoặc gọi đó là tái lập chính xác: nếu bản ghi còn, đề xuất Replay hoặc File theo mục tiêu và ghi mode mới; nếu muốn Live mới, phải thu phiên khác. Mỗi lần bắt đầu tạo ID run mới và giữ run cũ.

**Ngoại lệ:** File/model/version không còn hoặc cấu hình không tương thích: thông báo và yêu cầu lựa chọn; nếu thay đổi phải ghi nhận, không tự gắn nhãn tái lập giống hệt. Cloud cần xác nhận lại.

**AC:** Chạy lại không ghi đè kết quả cũ; config cũ giữ được; thiếu audio hoặc credential không tự tạo run lỗi mơ hồ; Live replay được phân biệt mode.

### FR-HIS-07 — Xuất báo cáo và transcript
**Liên kết:** BR-09/10/15, RULE-16/19/20.

**Luồng chính:** Chọn định dạng Markdown, CSV, JSON, TXT theo chức năng hiện có; báo cáo run gồm ID, thời điểm, nguồn, mode, mục tiêu, baseline, target/config thực tế, reference version, quy tắc/phạm vi đánh giá, trạng thái, metrics, giới hạn và nhận xét có căn cứ. CSV dùng cho bảng số liệu, JSON cho cấu hình/kết quả có cấu trúc, TXT/Markdown cho đọc và báo cáo. Xuất transcript riêng đúng target và loại output; không biến bản chỉnh sửa thành raw.

**Ngoại lệ:** Run lỗi/hủy xuất phần có sẵn với nhãn chưa hoàn chỉnh; metric thiếu để trống hoặc có trạng thái, không điền 0. Không xuất API key, credential, log nhạy cảm. Nếu chứa nội dung nghiệp vụ nhạy cảm, thông báo phạm vi dữ liệu xuất để người dùng quyết định.

**AC:** File xuất mở được, khớp run/evaluation được chọn; không có secret; thiếu baseline không xuất kết luận cải thiện giả; CSV và JSON giữ giá trị số và đơn vị rõ ràng.

### FR-HIS-08 — Xóa run
**Liên kết:** BR-09/14, RULE-18.

**Luồng chính:** Người dùng chọn xóa run đã kết thúc; hộp xác nhận nêu tên run và kết quả bị xóa. Áp dụng mục 2.7, giữ nguồn audio/dataset/reference còn dùng ở nơi khác. Sau thành công, làm mới danh sách và số liệu tổng quan.

**Ngoại lệ:** Run đang chạy: yêu cầu hủy và đợi trạng thái kết thúc trước xóa; lỗi xóa: giữ dòng hoặc hiển thị trạng thái thực. Không xóa hàng loạt ngầm khi người dùng chỉ chọn một run.

**AC:** Xóa run A không xóa run B dùng chung audio; chi tiết ID đã xóa hiện không tìm thấy; Tổng quan không còn link đến run bị xóa.

## 9. MOD-07 — Kiến thức AI

### FR-KNOW-01 — Đọc, tìm kiếm và chuyển ngôn ngữ
**Liên kết:** BR-11/14, UX-04/07.

**Luồng chính:** Giữ kho kiến thức hiện có, tổ chức bốn nhóm và 13 chương. Mỗi chương có nội dung cơ bản và chuyên sâu hoặc đường dẫn chuyển mức tương ứng, ví dụ, thuật ngữ, nguồn tham khảo và giới hạn. Tìm theo tiêu đề/nội dung có dấu hoặc không dấu; mở đúng chương/mục. VI/EN cung cấp nội dung tương ứng; chuyển ngôn ngữ giữ chương đang đọc nếu khả dụng.

| Nhóm | Chủ đề hiện có cần bảo toàn |
|---|---|
| Nền tảng | AI/ML/DL; cơ chế model; phần cứng và tài nguyên |
| Âm thanh & nhận diện | Xử lý âm thanh số; ASR; phân đoạn audio, văn bản và chất lượng transcript |
| Mô hình & dịch vụ | Parakeet; Whisper/Faster-Whisper/PhoWhisper; Gemini; AWS speech/AI |
| Hệ thống & đánh giá | Real-time speech; metrics/benchmark; kiến trúc và triển khai |

**Quy tắc:** Phân biệt kiến thức chung, ví dụ minh họa và kết quả thực đo của Lab. Nội dung dịch vụ/version/giá cần ghi nguồn và thời điểm, không dùng tài liệu như bằng chứng engine đã tích hợp. Các công nghệ ngoài scope được giải thích như kiến thức, không dẫn tới chức năng bị tắt. Không yêu cầu CMS biên tập hoặc sinh bài tự động.

**Ngoại lệ:** Không có kết quả tìm kiếm: cho xóa từ khóa; bản dịch thiếu: ghi rõ chưa có bản tương ứng, không hiển thị như đã hoàn thiện. Link tham khảo hỏng cần có thông báo hoặc nguồn thay thế khi cập nhật tài liệu.

**AC:** Tìm thuật ngữ có/không dấu mở đúng bài; chuyển mức đọc được; bài giải thích không nhầm chunk với câu văn hoặc ước tính với số liệu đo.

### FR-KNOW-02 — Liên kết kiến thức với thực nghiệm
**Liên kết:** BR-11/05/14, UX-04.

**Luồng chính:** Từ thuật ngữ hoặc cấu hình ở Live/File/Benchmark/Cài đặt, người dùng có thể mở bài kiến thức phù hợp. Từ bài có preset thực nghiệm tương ứng, cho mở Benchmark đã chọn preset, không tự chạy. Người dùng quay về công việc đang chuẩn bị mà không mất cấu hình nếu có thể; khi đang ghi âm, áp dụng cảnh báo rời phiên.

**Ngoại lệ:** Kỹ thuật chưa tích hợp: chỉ đọc lý thuyết, không hiện thao tác thử nghiệm giả. Không buộc mọi bài phải có preset.

**AC:** Mở giải thích VAD từ cấu hình chia đoạn; preset tương thích mở đúng form; không phát sinh job khi đọc bài.

### FR-KNOW-03 — Công cụ tính toán
**Liên kết:** BR-11/13, RULE-14.

**Luồng chính:** Giữ sáu công cụ hiện có: bộ nhớ model, dung lượng audio, RTF, WER/CER, năng lực xử lý đồng thời và chi phí. Mỗi công cụ có trường đầu vào, đơn vị, điều kiện hợp lệ, kết quả, công thức/giả định ngắn và giới hạn. Các giá trị tính từ giả định được đánh dấu là ước tính, không ghi vào kết quả benchmark thực tế. Không gọi cloud API chỉ để tính.

**Ngoại lệ:** Số âm không hợp lệ, chia cho 0, thiếu reference hoặc thiếu đơn giá cần thiết: báo lỗi/không đủ dữ liệu. Không cam kết năng lực xử lý thực tế chỉ từ phép tính lý thuyết.

**AC:** Thay đầu vào cập nhật kết quả; đơn vị rõ; WER/CER không tính khi reference không phù hợp; kết quả công cụ không xuất hiện trong lịch sử như một run thực đo.

## 10. MOD-08 — Hướng dẫn sử dụng

### FR-GUIDE-01 — Bắt đầu và hướng dẫn theo mục tiêu
**Liên kết:** BR-12, UX-01/02/04/07.

**Luồng chính:** Cung cấp hướng dẫn ngắn cho người mới: nói vào mic, nhận diện file, so sánh engine, so sánh kỹ thuật, tạo dataset/reference và đọc kết quả. Mỗi hướng dẫn nêu điều kiện trước, các bước thao tác, kết quả mong đợi, lưu ý cloud/chi phí và lỗi thường gặp nếu liên quan. Từ hướng dẫn có thể mở đúng màn, không tự chạy.

**Ngoại lệ:** Engine chưa khả dụng: hướng dẫn chuẩn bị hoặc chọn engine phù hợp; không giả định mọi người có GPU/cloud key. Hướng dẫn tính năng tạm ẩn không xuất hiện như chức năng khả dụng của V3.

**AC:** Người mới có thể theo hướng dẫn để chạy Live/File cơ bản và benchmark hai target; mọi nút dẫn tới route hoạt động; VI/EN giữ đúng hướng dẫn đang mở.

### FR-GUIDE-02 — Thiết lập engine và xử lý lỗi
**Liên kết:** BR-12/13/14, RULE-19/20/21.

**Luồng chính:** Tìm kiếm/mục lục hướng dẫn theo công nghệ và lỗi: quyền mic, file hỏng, backend mất kết nối, model chưa tải/nạp, thiếu dependency, thiếu VRAM, thiếu credential, lỗi cloud và chi phí. Chỉ dẫn các bước kiểm tra an toàn, cách thử lại và cách đọc trạng thái. Hướng dẫn cấu hình secret tại backend/phương thức an toàn hiện có; không yêu cầu paste credential vào màn hoặc báo cáo không hỗ trợ bảo mật.

**Ngoại lệ:** Hướng dẫn phụ thuộc phiên bản phải ghi rõ; chưa xác minh giải pháp thì trình bày là bước kiểm tra, không khẳng định đã sửa được. Không hướng dẫn người dùng vào route đã tắt.

**AC:** Từ lỗi engine chưa cấu hình mở đúng hướng dẫn; có thể tìm theo thuật ngữ hoặc mô tả triệu chứng; secret không xuất hiện trong ví dụ thật hoặc UI.

## 11. MOD-09 — Cài đặt

### FR-SET-01 — Cấu hình mặc định
**Liên kết:** BR-13/14, RULE-03/07/11, UX-07.

| Nhóm | Trường | Quy tắc |
|---|---|---|
| Giao diện | VI/EN | Chỉ đổi giao diện và tài liệu, không dịch transcript |
| Engine | Engine, CPU/GPU mặc định | Phải là lựa chọn hỗ trợ; không tự chọn cloud nếu local lỗi |
| Live | Chiến lược chia đoạn mặc định nếu có; độ dài/threshold tương ứng; hiện partial | Chỉ áp dụng trường có liên quan đến chiến lược; không ép mọi mode cắt 10 giây |
| Benchmark | Repeats, warmup | Validation FR-BEN-03; Live mic ghi một lần |
| Chi phí | Giờ audio/tháng, chi phí máy/vận hành, region | Số không âm, đơn vị rõ, chưa nhập khác 0; region khả dụng theo cấu hình |
| Nâng cao | Backend URL, giới hạn concurrency, thông tin server | Chỉ trường thực sự sửa được mới cho sửa; thông tin read-only có nhãn |

**Luồng chính:** Đọc cấu hình hiện hành; sửa và Lưu. Kiểm tra trường hợp lệ, hiển thị lưu thành công khi thực sự lưu; nếu đổi mặc định ảnh hưởng các màn thì áp dụng cho phiên/run mới. Cấu hình đã khóa của phiên/run đang chạy không đổi. Chuyển ngôn ngữ từ header và Cài đặt đồng bộ.

**Ngoại lệ:** Lưu lỗi giữ giá trị đang chỉnh và cho thử lại, không báo thành công. Engine mặc định không còn khả dụng: báo ở màn chọn, yêu cầu chọn engine khác; không gửi audio ra cloud ngầm.

**AC:** Lưu mặc định mới, mở lại form Live/File/Benchmark có giá trị phù hợp; run cũ vẫn giữ snapshot; tham số độ dài đoạn không áp dụng sai cho chiến lược endpoint; hai checkbox Live mặc định bật.

### FR-SET-02 — Xem danh mục model và tài nguyên
**Liên kết:** BR-13/14, RULE-01/05/14.

**Luồng chính:** Phân nhóm model local và dịch vụ cloud, phân biệt STT với công cụ hỗ trợ. Hiển thị model/version, runtime, thiết bị hỗ trợ, dependency, dung lượng nếu biết, trạng thái tải/nạp, tài nguyên CPU/RAM/GPU/VRAM khả dụng nếu đo được, chế độ nhận diện. Nếu chính sách môi trường chỉ cho một model trên GPU cùng lúc, hiển thị giới hạn đó và áp dụng kiểm tra trước chạy.

**Ngoại lệ:** Không đọc được thông tin phần cứng: hiện không có dữ liệu, không đoán. Model đã tải nhưng chưa nạp không đồng nhất với đang nhận diện; trạng thái sẵn sàng cần nêu có thể tự nạp hay cần thao tác.

**AC:** Danh mục và trạng thái đồng bộ Tổng quan và các màn nhận diện; không cho chọn GPU nếu không khả dụng; cloud không hiện thao tác tải model vào VRAM.

### FR-SET-03 — Chuẩn bị và quản lý model local
**Liên kết:** BR-13, RULE-05/06/14.

**Luồng chính:** Tải mô hình nếu cần; hiển thị tiến trình thực hoặc trạng thái đang tải; nạp model lên thiết bị hỗ trợ, kiểm tra khả năng hoạt động, giải phóng khi không bận, nạp lại khi cần. Luồng cơ bản có thể tự chuẩn bị model đã cài khi bắt đầu nếu an toàn và hiển thị thời gian chuẩn bị; tải lớn hoặc thiếu tài nguyên cần thông báo trước. Tách trạng thái dependency, tải, nạp và chạy.

**Validation/ngoại lệ:** Không tải/nạp trùng bởi bấm nhiều lần. Thiếu dung lượng, dependency, RAM/VRAM: báo lý do và cách xử lý. Không giải phóng/nạp lại model đang phục vụ run theo cách làm hỏng run; chặn hoặc yêu cầu kết thúc công việc trước. Nếu tự nạp model ảnh hưởng model khác, phải kiểm tra tài nguyên và không làm gián đoạn tác vụ đang chạy.

**AC:** Có thể tải/nạp/kiểm tra/giải phóng model khả dụng; lỗi dependency có hướng xử lý; kiểm tra model đang bận không tự dừng nhận diện; thiếu VRAM không âm thầm chuyển CPU nếu cấu hình đã khóa.

### FR-SET-04 — Kiểm tra dịch vụ cloud
**Liên kết:** BR-13/14, RULE-19/20.

**Luồng chính:** Hiển thị dịch vụ STT đã cấu hình, mode/ngôn ngữ/region khi xác định được, trạng thái credential và nút kiểm tra kết nối. Link tới hướng dẫn cấu hình backend. Kiểm tra kết nối ưu tiên thao tác không gửi audio và không phát sinh phí nhận diện; nếu một kiểm tra đòi hỏi nhận diện tính phí thì phải thông báo và xin xác nhận riêng trước khi thực hiện. Kết quả kiểm tra có thời điểm và lý do khi lỗi.

**Ngoại lệ:** Thiếu key, quyền IAM, region không tương thích, rate limit, lỗi mạng: trạng thái cụ thể có thể hành động; không hiển thị giá trị secret. Kiểm tra kết nối thành công không đồng nghĩa đã xác nhận độ chính xác hoặc mọi mode hoạt động.

**AC:** Credential thiếu không cho chạy cloud; sau cấu hình và kiểm tra thành công trạng thái cập nhật; không gửi audio tự động khi mở Cài đặt; log lỗi không chứa secret.

### FR-SET-05 — Quản lý lưu trữ và dọn dẹp
**Liên kết:** BR-09/13/14, RULE-16/18/20.

**Luồng chính:** Hiển thị dung lượng theo loại dữ liệu và giới hạn/dung lượng khả dụng khi biết. Người dùng chọn dọn dữ liệu cũ hơn N ngày (số nguyên dương); trước xác nhận hiển thị phạm vi, số lượng/dung lượng có thể xóa nếu đo được, nhóm bị bỏ qua do đang chạy hoặc còn tham chiếu. Chỉ xóa sau xác nhận; báo kết quả thực tế, lỗi và phần bị bỏ qua. Không yêu cầu tự động xóa định kỳ trong V3.

**Ngoại lệ:** Dữ liệu đang dùng, có reference run hoặc built-in cần bảo vệ: bỏ qua theo mục 2.7; không cascade ngầm. Thiếu quyền hoặc lỗi ổ đĩa: báo phần đã xóa và phần chưa xóa. Nếu không xác định được dữ liệu ảnh hưởng, không thực hiện xóa mù.

**AC:** Dọn dẹp không xóa audio đang được run khác tham chiếu; không xóa trước xác nhận; dung lượng cập nhật sau thao tác; lịch sử không hỏng do dọn dẹp.

## 12. Tiêu chí nghiệm thu liên module

Các kịch bản sau bổ sung cho acceptance criteria từng FR. Không phải báo cáo test PASS; mỗi kịch bản cần kiểm chứng trên ứng dụng thực với engine/audio phù hợp, không dùng dữ liệu mock để xác nhận năng lực nhận diện.

| ID | Kịch bản | Kết quả bắt buộc | Liên kết BRD |
|---|---|---|---|
| E2E-01 | Chọn 2 engine Live, nói, dừng, nghe lại | Một audio, hai vùng output độc lập, finalization rõ | AC-01/09 |
| E2E-02 | Chọn file MP3 đã tải, chạy 2 engine | Không upload lại, hai kết quả, xuất riêng | AC-02 |
| E2E-03 | Benchmark mic ngay trên màn, 2 target cùng engine khác chunking | Cùng bản ghi, output đồng thời, run lưu và mở được | AC-03 |
| E2E-04 | File benchmark raw vs Normalize | Cùng nguồn/reference, khác đúng yếu tố cấu hình, kết quả có truy vết | AC-04 |
| E2E-05 | So sánh Fixed và VAD/Overlap tương thích | Có dữ liệu phân tích ranh giới nếu đủ điều kiện; không giả score | AC-05 |
| E2E-06 | Raw và processed với sửa dấu câu/ngắt đoạn | Giữ nguyên raw, đối chiếu thay đổi và reference | AC-06 |
| E2E-07 | Tạo dataset, mẫu, v1 verified; chạy; tạo v2 active | Lịch sử cũ giữ v1; evaluation mới tách riêng | AC-07 |
| E2E-08 | Mở run, xuất Markdown/CSV/JSON/TXT, chạy lại | File khớp dữ liệu; run mới độc lập, cloud xác nhận | AC-08 |
| E2E-09 | Một engine lỗi giữa phiên, engine khác còn hoạt động | Target lỗi riêng, engine kia tiếp tục, kết quả một phần | AC-09 |
| E2E-10 | Thiếu reference; so run khác audio | Không sinh WER giả, không kết luận cải thiện sai | AC-10 |
| E2E-11 | Baseline Trí Đức thiếu, sau đó dùng bản đã xác nhận nếu có | Thiếu: không kết luận; đủ: so cùng điều kiện và xuất bằng chứng | AC-11 |
| E2E-12 | Người mới theo Guide thực hiện Live, File, Benchmark | Không cần chỉnh nâng cao ngoài nhu cầu, lỗi có chỉ dẫn | AC-12 |
| E2E-13 | Dataset chọn chi tiết; mở run hủy/legacy; đổi VI/EN | Không panel trắng, không dead route, nội dung audio giữ nguyên | AC-13 |
| E2E-14 | Chọn cloud chưa cấu hình, rồi cấu hình nếu có quyền | Chặn đúng lý do, xác nhận trước truyền, không lộ secret | AC-14 |
| E2E-15 | Job nền đang chạy, refresh/mất kết nối tạm thời | Không tạo trùng; đọc trạng thái thực khi kết nối lại | RULE-16/21 |
| E2E-16 | Xóa run/mẫu hoặc dọn dẹp khi audio dùng chung | Dữ liệu còn tham chiếu được bảo toàn, thông báo ảnh hưởng | RULE-18 |
| E2E-17 | Nhiều local model vượt giới hạn GPU | Cảnh báo/chặn trước chạy, không gọi tuần tự là song song | RULE-05 |
| E2E-18 | Chuyển Live → File → Benchmark | Giữ audio, cấu hình tương thích; không tự chạy | UX-10 |
| E2E-19 | Replay 1× và 4× nếu khả dụng | Ghi mode/tốc độ, không xếp độ trễ 4× như live 1× | RULE-13 |
| E2E-20 | Copy/tải bản đã chỉnh hoặc đổi cách hiển thị | Không làm thay đổi raw hoặc kết quả đánh giá đã lưu | RULE-09/11 |

## 13. Ma trận truy vết yêu cầu BRD

| BRD | Chức năng đáp ứng chính |
|---|---|
| BR-01 | FR-OV-01/02/03 |
| BR-02 | FR-LIVE-01/02/03/04/05 |
| BR-03 | FR-FILE-01/02/03/04 |
| BR-04 | FR-BEN-01/02/03/05/06 |
| BR-05 | FR-BEN-01/03; mục 2.3; FR-KNOW-02 |
| BR-06 | FR-BEN-02/04/06/07/08; FR-HIS-02/05 |
| BR-07 | FR-DATA-01/02/03/04/05/06 |
| BR-08 | FR-DATA-04; FR-HIS-04; mục 2.6 |
| BR-09 | FR-HIS-01/02/03/04/05/06/07/08 |
| BR-10 | FR-LIVE-04/05; FR-FILE-04; FR-HIS-02/03/04/07; mục 2.1/2.6 |
| BR-11 | FR-KNOW-01/02/03 |
| BR-12 | FR-GUIDE-01/02 |
| BR-13 | FR-SET-01/02/03/04/05; FR-OV-02 |
| BR-14 | Mục 2; tất cả module |
| BR-15 | FR-BEN-01/03/07; FR-HIS-02/05/07 |

| Câu hỏi nghiên cứu | Chức năng tạo bằng chứng |
|---|---|
| RQ-01 — Engine | FR-BEN-01/03/06/07; FR-HIS-03 |
| RQ-02 — Audio processing | FR-BEN-01/03/07; FR-HIS-03 |
| RQ-03 — Ranh giới | FR-BEN-01/03/05/06; FR-HIS-03 |
| RQ-04 — Câu và đoạn | FR-BEN-01/03/07; FR-HIS-03 |
| RQ-05 — Trí Đức | FR-BEN-01/03/07; FR-HIS-05/07 |
| RQ-06 — Ablation | FR-BEN-01/03/04/07; FR-HIS-05 |
| RQ-07 — Nói trực tiếp | FR-LIVE-02/04; FR-BEN-05 |

## 14. Quyết định chi tiết đề xuất và giới hạn

Các quyết định sau cụ thể hóa BRD, chưa phải thay đổi scope đã được duyệt. Khi review, chỉ cần chốt những điểm này nếu có cách vận hành khác mong muốn; không giao Coding Agent tự suy diễn.

| ID | Quyết định đề xuất | Lý do |
|---|---|---|
| FS-DEC-01 | Live/File lưu phiên và audio để tái sử dụng, nhưng chỉ xuất hiện trong lịch sử Benchmark khi người dùng lưu run so sánh đủ điều kiện; Benchmark tự lưu run khi bắt đầu. | Phân biệt nhận diện thường và nghiên cứu, tránh lịch sử nhiễu. |
| FS-DEC-02 | Benchmark so sánh yêu cầu tối thiểu hai target; một engine vẫn có thể xuất hiện nhiều lần với cấu hình khác nhau. | Giữ ý nghĩa của so sánh; nhận diện một engine dùng Live/File. |
| FS-DEC-03 | Khóa cấu hình lúc bắt đầu; Live không lặp nhiều lần từ những lời nói khác nhau, dùng bản ghi cho Replay/File khi muốn lặp. | Bảo đảm truy vết và cùng nguồn audio. |
| FS-DEC-04 | Có trạng thái Hoàn thành một phần; giữ output khi lỗi/hủy nhưng không đánh giá như đầy đủ. | Không làm mất công việc hoặc kết luận sai. |
| FS-DEC-05 | Xóa/dọn dẹp không xóa nguồn chung còn tham chiếu; chặn nếu không bảo toàn được lịch sử. | Đơn giản hóa vòng đời, bảo toàn nghiên cứu. |
| FS-DEC-06 | Phiên bản reference không ghi đè; evaluation sau khi đổi reference là bản mới. | Bảo toàn số liệu lịch sử, tránh rework không truy vết. |
| FS-DEC-07 | Preset là lựa chọn trong form hiện có; không thêm wizard bắt buộc hay màn quản lý pipeline. | Dễ dùng nhưng không mở rộng cấu trúc sản phẩm. |
| FS-DEC-08 | File hỗ trợ chọn nhiều engine; nếu không đủ tài nguyên để chạy song song, điều chỉnh lựa chọn hoặc dùng Benchmark tuần tự. | Đồng nhất với Live, không báo song song giả. |

Các điểm OPEN-01 đến OPEN-04 của BRD vẫn còn: baseline Trí Đức thực tế; capability/phiên bản/điều kiện engine; KPI chất lượng và latency; chính sách cloud/lưu trữ. Giới hạn file 500 MB/120 phút, preset/định dạng hiện có và các lựa chọn thiết bị lấy từ mô tả chức năng, phải kiểm tra lại khi đối chiếu implementation. Đặc tả không xác nhận engine, thuật toán hoặc E2E nào đã PASS. Không xác lập giá, quota, thời gian chờ, ngưỡng metric hoặc tài nguyên cụ thể chưa có căn cứ.

## 15. Quan hệ với tài liệu tiếp theo

- `03_SCREEN_SPECIFICATION.md`: dùng các FR trong tài liệu này để chốt bố cục, vị trí thao tác, điều hướng, trạng thái màn hình, hộp thoại, responsive và nhãn VI/EN. Không phát sinh thêm nghiệp vụ nếu chưa có quyết định.
- `04_BENCHMARK_METHODOLOGY.md`: chốt quy tắc đo WER/CER tiếng Việt, boundary/dấu câu, latency, cost, kiểm soát biến số, dataset, baseline, ablation, aggregation và báo cáo.
- Sau khi duyệt cả bốn tài liệu, đối chiếu source code và kiểm thử trên ứng dụng; chỉ sửa phần thiếu/không đúng đặc tả. Không chuyển tài liệu này thành yêu cầu viết lại toàn bộ code.

### Căn cứ soạn thảo

1. `01_BUSINESS_REQUIREMENTS.md`, BRD-V3-01, 1.0-draft — nguồn chuẩn cấp sản phẩm đề xuất.
2. `Markdown đã dán (1)(1).md` — mô tả 9 module và các chức năng hiện tại; dùng để giữ những khả năng phù hợp, không coi mô tả là bằng chứng kiểm thử.
3. 12 ảnh giao diện do chủ dự án cung cấp và yêu cầu nhận diện song song, mặc định hai checkbox timestamp/từng đoạn; sử dụng để xác định hành vi mong muốn, không dùng làm bằng chứng hệ thống đã hoạt động đúng.
