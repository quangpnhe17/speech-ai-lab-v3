# BUSINESS REQUIREMENTS DOCUMENT (BRD)
## Vietnamese Speech AI Benchmark Lab — V3

| Thông tin | Giá trị |
|---|---|
| Mã tài liệu | BRD-V3-01 |
| Phiên bản | 1.0-draft |
| Trạng thái | Đề xuất baseline nghiệp vụ, chờ chủ dự án duyệt |
| Ngày | 09/12/2026 |
| Phạm vi | Speech-to-Text tiếng Việt và nghiên cứu cải thiện hệ thống Trí Đức |
| Tài liệu tiếp theo | 02_FUNCTIONAL_SPECIFICATION.md; 03_SCREEN_SPECIFICATION.md; 04_BENCHMARK_METHODOLOGY.md |

> Tài liệu xác định sản phẩm cần làm gì, vì sao cần làm và các nguyên tắc nghiệp vụ bắt buộc. Đây không phải báo cáo audit, thiết kế database/API hay kế hoạch sửa code. Khi được duyệt, tài liệu là nguồn chuẩn về nghiệp vụ cấp sản phẩm. Hiện trạng ứng dụng chỉ là nguồn tham khảo, không mặc nhiên trở thành yêu cầu.

## 1. Bối cảnh và mục tiêu

### 1.1. Bối cảnh

Trí Đức cần đánh giá khả năng chuyển giọng nói tiếng Việt thành văn bản (Speech-to-Text, STT), đặc biệt đối với nội dung nói liên tục và hội thoại. Chất lượng văn bản không chỉ phụ thuộc vào mô hình nhận diện mà còn có thể phụ thuộc vào điều kiện thu âm, cách chia audio, cách ghép các kết quả nhận diện và xử lý dấu câu, đoạn văn.

Speech AI Benchmark Lab là môi trường thử nghiệm độc lập nhằm giúp nhóm dự án kiểm chứng các giải pháp trên dữ liệu thực, thay vì lựa chọn công nghệ dựa trên quảng cáo, cảm nhận chủ quan hoặc một vài mẫu audio đơn lẻ.

Tài liệu chưa khẳng định nguyên nhân lỗi hoặc chất lượng của hệ thống Trí Đức hiện tại. Cần có cấu hình, dữ liệu và kết quả đo thực tế của hệ thống đó trước khi đưa ra kết luận so sánh.

### 1.2. Mục tiêu sản phẩm

| ID | Mục tiêu | Kết quả mong đợi |
|---|---|---|
| OBJ-01 | Trải nghiệm STT tiếng Việt | Người dùng nói trực tiếp hoặc chọn file audio và nhận được văn bản từ một hay nhiều engine. |
| OBJ-02 | Đánh giá AI Engine | Xác định engine phù hợp hơn theo dữ liệu và điều kiện thử nghiệm xác định. |
| OBJ-03 | Đánh giá kỹ thuật xử lý | Kiểm chứng ảnh hưởng của tiền xử lý audio, chia đoạn, ghép transcript và hậu xử lý văn bản. |
| OBJ-04 | Bảo toàn nội dung | Phát hiện và hạn chế từ bị mất, thêm, lặp, thay thế hoặc nội dung bị thay đổi. |
| OBJ-05 | Cải thiện Trí Đức | So sánh phương án đề xuất với pipeline Trí Đức hiện tại khi baseline đủ điều kiện. |
| OBJ-06 | Nghiên cứu có thể kiểm chứng | Lưu dữ liệu, cấu hình, điều kiện chạy và kết quả đủ để kiểm tra lại hoặc tái lập thử nghiệm. |
| OBJ-07 | Dễ sử dụng và dễ hiểu | Người không chuyên AI thực hiện được luồng cơ bản; người có chuyên môn vẫn cấu hình được thực nghiệm nâng cao. |

### 1.3. Thứ tự ưu tiên khi đánh giá giải pháp

1. Bảo toàn nội dung người nói và độ chính xác của transcript.
2. Chất lượng dấu câu, ngắt câu và ngắt đoạn; không đánh đổi tính trung thực để làm đẹp văn bản.
3. Độ trễ, tính ổn định và khả năng đáp ứng chế độ sử dụng thực tế.
4. Tài nguyên, chi phí và khả năng vận hành.

Thứ tự trên là ưu tiên chung, không phải công thức tính điểm tổng hợp. Mỗi thực nghiệm cần nêu tiêu chí lựa chọn phù hợp mục tiêu của mình. Không mặc định một engine thắng ở tất cả tình huống.

## 2. Câu hỏi nghiên cứu bắt buộc

| ID | Câu hỏi | Bằng chứng cần có để trả lời |
|---|---|---|
| RQ-01 | AI Engine nào nhận diện tiếng Việt chính xác hơn? | Các engine chạy trên cùng audio, reference và quy tắc đánh giá; kết quả theo nhóm dữ liệu. |
| RQ-02 | Phương pháp xử lý audio nào bảo toàn nội dung tốt hơn? | So sánh audio không xử lý bổ sung với từng kỹ thuật hoặc tổ hợp, giữ các yếu tố khác ổn định khi khả thi. |
| RQ-03 | Làm thế nào để không mất từ hoặc lặp từ tại ranh giới? | Thử nghiệm chiến lược chia đoạn và ghép kết quả; phân tích lỗi ở vùng ranh giới, không chỉ WER toàn bài. |
| RQ-04 | Làm thế nào để ngắt câu và đoạn văn tự nhiên theo hội thoại? | Đánh giá dấu câu, ranh giới câu/đoạn, tính dễ đọc và khả năng bảo toàn lời nói; có reference hoặc đánh giá thủ công phù hợp. |
| RQ-05 | Làm thế nào để cải thiện transcript so với Trí Đức hiện tại? | Baseline Trí Đức có cấu hình và kết quả kiểm chứng; chạy phương án đối chứng và đề xuất trên cùng dữ liệu. |
| RQ-06 | Chất lượng cải thiện đến từ AI Model, Audio Processing hay Transcript Processing? | Ablation Study, thay đổi có kiểm soát từng nhóm yếu tố, ghi nhận tương tác giữa các kỹ thuật nếu có. |
| RQ-07 | Người dùng có thể nói trực tiếp và so sánh nhiều giải pháp ngay trên màn Benchmark không? | Luồng live sử dụng một nguồn mic, nhiều cấu hình nhận diện đồng thời, kết quả cập nhật độc lập và có thể đánh giá sau khi nói. |

Sản phẩm phải hỗ trợ tạo bằng chứng cho cả bảy câu hỏi. Có chức năng chạy benchmark không đồng nghĩa với việc đã tìm được câu trả lời nghiên cứu.

## 3. Đối tượng sử dụng

| Đối tượng | Nhu cầu chính |
|---|---|
| Người dùng nghiệp vụ, người demo | Nói hoặc tải audio, quan sát kết quả, nghe lại và hiểu khác biệt mà không phải biết thông số AI. |
| BA / Tester | Chuẩn bị dữ liệu, xác minh reference, chạy đối chứng, kiểm tra lỗi và xuất bằng chứng. |
| Developer / AI Engineer | Cấu hình engine và kỹ thuật, phân tích lỗi, latency, tài nguyên, tái lập thực nghiệm. |
| Người phụ trách dự án | Đọc kết quả có căn cứ, lựa chọn phương án thử nghiệm hoặc áp dụng cho Trí Đức. |

Đây là các nhóm nhu cầu sử dụng, không phải mô hình tài khoản hay phân quyền. V3 không yêu cầu xây dựng RBAC, đăng nhập hoặc quy trình phê duyệt nhiều cấp chỉ để phục vụ phân nhóm này. Nếu triển khai cho nhiều người dùng qua mạng, yêu cầu bảo mật và quyền truy cập cần được thống nhất riêng.

## 4. Phạm vi sản phẩm

### 4.1. Phạm vi chính thức đề xuất

Giữ chín module hiện tại. Không tạo thêm menu cấp cao để quản lý pipeline, câu hỏi nghiên cứu, kho audio hay báo cáo nếu có thể thực hiện trong các module đã có.

| ID | Module | Trách nhiệm duy nhất ở cấp nghiệp vụ |
|---|---|---|
| MOD-01 | Tổng quan | Điểm bắt đầu, thông tin khả dụng của công nghệ, dữ liệu và kết quả nghiên cứu gần đây. |
| MOD-02 | Nhận diện trực tiếp | Trải nghiệm STT trên microphone, một hoặc nhiều engine, quan sát kết quả tức thời. |
| MOD-03 | Nhận diện file ghi âm | Nhận transcript từ file hoặc bản ghi có sẵn, một hoặc nhiều engine, nghe lại và xuất kết quả. |
| MOD-04 | Benchmark chất lượng | Thiết lập và thực hiện các thực nghiệm có kiểm soát trên Live, File hoặc Replay; đánh giá các cấu hình. |
| MOD-05 | Bộ dữ liệu kiểm thử | Quản lý audio mẫu, metadata, văn bản chuẩn và phiên bản phục vụ đánh giá. |
| MOD-06 | Lịch sử thử nghiệm | Xem, phân tích, so sánh, chạy lại và xuất kết quả các thực nghiệm đã lưu. |
| MOD-07 | Kiến thức AI | Tài liệu song ngữ VI/EN từ cơ bản đến chuyên sâu, giải thích công nghệ và phương pháp đánh giá. |
| MOD-08 | Hướng dẫn sử dụng | Hướng dẫn thao tác theo mục tiêu và chức năng; xử lý lỗi thường gặp. |
| MOD-09 | Cài đặt | Quản lý trạng thái engine, cấu hình mặc định, tài nguyên, kết nối và lưu trữ. |

### 4.2. Ngoài phạm vi V3

- Thay thế hoặc triển khai pipeline mới trực tiếp vào production của Trí Đức. Lab chỉ tạo bằng chứng và đề xuất.
- Huấn luyện hoặc fine-tune mô hình nhận diện như một chức năng của ứng dụng.
- Xây dựng nền tảng quản lý dự án nghiên cứu, workflow phê duyệt, báo cáo doanh nghiệp hoặc quản trị đa tenant riêng.
- Tóm tắt nội dung, Text-to-Speech và các công cụ AI độc lập không phục vụ trực tiếp bảy câu hỏi nghiên cứu: giữ ngoài luồng chính V3.
- Speaker diarization hoặc xử lý nhiều người nói chỉ đưa vào pipeline nghiên cứu khi có mục tiêu rõ ràng và kỹ thuật khả dụng; không yêu cầu mở lại module diarization độc lập trong V3.

Không xóa source code hoặc các kỹ thuật hiện có chỉ vì chưa thuộc phạm vi sử dụng chính. Chức năng tạm ẩn không được tạo dead link hoặc xuất hiện như chức năng đang khả dụng trong hướng dẫn chính.

## 5. Thuật ngữ nghiệp vụ thống nhất

| Thuật ngữ | Định nghĩa |
|---|---|
| AI Engine | Khả năng nhận diện cụ thể do model/provider/runtime cung cấp, có chế độ hỗ trợ và điều kiện sử dụng xác định. |
| Audio Source | Nguồn âm thanh gốc: microphone, file, bản ghi hoặc mẫu dataset. |
| Audio Processing | Kỹ thuật tác động vào tín hiệu âm thanh trước khi nhận diện, ví dụ lọc nhiễu, chuẩn hóa âm lượng. |
| Chunking / Segmentation | Cách xác định các đoạn audio gửi vào engine; không đồng nhất với câu hoặc đoạn văn của transcript. |
| Transcript Processing | Ghép kết quả, xử lý trùng lặp tại ranh giới, phục hồi dấu câu, ngắt đoạn hoặc kỹ thuật hậu xử lý khác. |
| Pipeline | Một cấu hình nhận diện đầy đủ gồm engine và các tham số liên quan, tiền xử lý, chia đoạn, ghép/hậu xử lý. |
| Raw Audio / Raw Transcript | Audio gốc và kết quả trực tiếp của engine trước xử lý bổ sung do Lab thực hiện. Chuyển định dạng bắt buộc hoặc xử lý nội tại của engine vẫn có thể tồn tại và phải được ghi nhận. |
| Reference | Văn bản đối chiếu với audio; có nguồn, phiên bản và trạng thái xác minh. Không mặc nhiên là đúng chỉ vì do AI tạo. |
| Baseline | Cấu hình đối chứng xác định cho một thực nghiệm. Baseline kỹ thuật của Lab khác baseline Trí Đức hiện tại. |
| Target | Một cấu hình pipeline tham gia benchmark. Hai target có thể dùng cùng engine nhưng khác kỹ thuật hoặc tham số. |
| Recognition Session | Một phiên nhận diện thông thường từ Live hoặc File. |
| Benchmark Run | Một lần thực nghiệm có nguồn dữ liệu, tập target, điều kiện chạy và kết quả được lưu để đánh giá. |
| Replay | Phát audio đã lưu vào pipeline theo nhịp thời gian mô phỏng; tốc độ 1× gần với nhịp phát thực nhưng không mặc nhiên tương đương mic thực tế. |

## 6. Luồng nghiệp vụ chuẩn

### 6.1. Trải nghiệm nhanh bằng microphone (UC-01)

1. Mở Nhận diện trực tiếp.
2. Chọn microphone và một hoặc nhiều engine khả dụng. Cấu hình cơ bản có giá trị mặc định hợp lý; người dùng không bắt buộc mở cài đặt nâng cao.
3. Bắt đầu ghi âm một lần. Hệ thống cung cấp cùng nguồn audio gốc tới các pipeline đã chọn.
4. Mỗi engine hiển thị transcript và trạng thái riêng, cập nhật theo khả năng thực tế của engine. Không gọi kết quả batch là native streaming.
5. Dừng ghi âm; hệ thống hoàn tất phần audio đã nhận, hiển thị kết quả cuối cùng hoặc trạng thái lỗi từng engine.
6. Người dùng có thể nghe lại, sao chép/tải kết quả, nhập reference tùy chọn, lưu thành thực nghiệm hoặc chuyển sang Benchmark/Bộ dữ liệu bằng chính bản ghi này.

### 6.2. Nhận diện audio có sẵn (UC-02)

1. Mở Nhận diện file ghi âm; tải file mới hoặc chọn audio đã có.
2. Xem thông tin file và nghe thử nếu cần.
3. Chọn một hoặc nhiều engine; kiểm tra điều kiện khả dụng, xác nhận nếu dùng dịch vụ cloud có thể phát sinh phí.
4. Chạy nhận diện; theo dõi trạng thái từng engine, có thể hủy.
5. Xem transcript, timestamp nếu hỗ trợ, nghe lại audio, xuất kết quả hoặc chuyển sang Benchmark/Bộ dữ liệu.

Cả UC-01 và UC-02 phục vụ trải nghiệm và lấy văn bản. Không bắt buộc reference, warmup, repeats hoặc chọn câu hỏi nghiên cứu mới được sử dụng.

### 6.3. Thực nghiệm có kiểm soát (UC-03)

1. Mở Benchmark; chọn mục tiêu: so sánh engine, audio processing, chunking/ghép ranh giới, transcript processing, baseline Trí Đức hoặc cấu hình tùy chỉnh.
2. Chọn nguồn Live, File hoặc Replay; lựa chọn reference nếu muốn đánh giá độ chính xác.
3. Chọn preset (mẫu cấu hình) phù hợp hoặc tự thiết lập baseline và target. Preset không phải wizard bắt buộc; người dùng chuyên sâu có thể chỉnh trực tiếp.
4. Kiểm tra khả dụng, tính tương thích, dữ liệu, tài nguyên và điều kiện so sánh trước khi chạy.
5. Thực hiện benchmark; với Live, người dùng ghi âm ngay trên màn Benchmark và thấy các target chạy song song. Với File/Replay, lựa chọn chế độ chạy theo mục tiêu đánh giá và tài nguyên.
6. Hiển thị trạng thái và kết quả từng target. Lưu cấu hình và kết quả thực tế của lần chạy, kể cả trạng thái thất bại/hủy khi đã tạo run.
7. Đọc kết quả, phân tích transcript, so sánh baseline và xuất báo cáo. Kết luận chỉ trong phạm vi dữ liệu và điều kiện thực nghiệm.

### 6.4. Chuẩn bị bộ dữ liệu và văn bản chuẩn (UC-04)

1. Chọn bộ dữ liệu có sẵn hoặc tạo bộ dữ liệu của người dùng.
2. Chọn/thêm mẫu audio và metadata liên quan.
3. Nhập, hiệu đính và xác minh reference bằng cách đối chiếu audio thực tế.
4. Chọn phiên bản reference sử dụng trong thực nghiệm.
5. Chuyển trực tiếp bộ dữ liệu sang Benchmark.

Dataset có sẵn được bảo vệ khỏi chỉnh sửa/xóa trực tiếp; nếu cần nghiên cứu biến thể, sử dụng dataset do người dùng tạo. Việc cập nhật reference không tự động thay đổi kết quả của lần chạy cũ.

### 6.5. Xem lại và tái sử dụng kết quả (UC-05)

1. Mở Lịch sử thử nghiệm; tìm theo tên, nguồn dữ liệu hoặc cấu hình.
2. Mở kết quả của một run hoặc chọn các run để so sánh.
3. Xem kết quả tổng quan, đối chiếu transcript, điều kiện và cấu hình gốc.
4. Chạy lại bằng cấu hình đã lưu nếu tài nguyên và dữ liệu còn khả dụng, hoặc tạo run mới từ cấu hình đó.
5. Xuất báo cáo với thông tin cần thiết để giải thích kết quả.

So sánh các run không tương đương được phép phục vụ tra cứu, nhưng không được trình bày như kết luận xếp hạng hoặc mức cải thiện có kiểm soát.

## 7. Yêu cầu nghiệp vụ theo module

| ID | Module | Yêu cầu bắt buộc |
|---|---|---|
| BR-01 | Tổng quan | Người dùng nhận biết engine nào khả dụng, đi đến các nghiệp vụ chính và mở kết quả gần đây. Không xếp hạng WER giữa nguồn dữ liệu không tương đương. |
| BR-02 | Live | Chọn một hoặc nhiều engine, ghi âm một lần, nhận diện đồng thời và hiển thị kết quả độc lập. |
| BR-03 | File | Tái sử dụng audio đã có hoặc tải audio mới, chọn một hoặc nhiều engine, nhận transcript và xuất kết quả. |
| BR-04 | Benchmark | Hỗ trợ Live, File, Replay; baseline và nhiều target, kể cả nhiều target cùng engine khác cấu hình. |
| BR-05 | Benchmark | Có preset theo mục tiêu nghiên cứu, hỗ trợ bật/tắt độc lập kỹ thuật phù hợp và tùy chỉnh nâng cao. |
| BR-06 | Benchmark | So sánh đối chứng trên cùng audio và reference; lưu điều kiện chạy để giải thích kết quả. |
| BR-07 | Dataset | Quản lý mẫu audio, metadata, reference và phiên bản; hỗ trợ sử dụng lại dữ liệu. |
| BR-08 | Dataset | Phân biệt reference chưa có, chưa xác minh và đã xác minh. Không tự coi AI transcript là ground truth. |
| BR-09 | Lịch sử | Xem chi tiết, so sánh hợp lệ, chạy lại, xuất hoặc xóa run với quy tắc bảo toàn dữ liệu liên quan. |
| BR-10 | Lịch sử | Có thể xác định transcript gốc, transcript đã xử lý, cấu hình và phiên bản reference của mỗi kết quả. |
| BR-11 | Kiến thức AI | Cung cấp kiến thức có nguồn tham khảo, VI/EN, mức cơ bản và chuyên sâu; liên kết với các thuật ngữ/kỹ thuật trong Lab. |
| BR-12 | Hướng dẫn | Có hướng dẫn theo thao tác thực tế và mục tiêu; chỉ dẫn rõ các tính năng khả dụng. |
| BR-13 | Cài đặt | Hiển thị trạng thái engine, tài nguyên, dependency, kết nối và cấu hình mặc định; không yêu cầu hiểu vòng đời model để dùng luồng đơn giản nếu có thể tự chuẩn bị an toàn. |
| BR-14 | Toàn hệ thống | Dữ liệu, trạng thái, thuật ngữ, ngôn ngữ và điều kiện khả dụng nhất quán giữa các module. |
| BR-15 | Toàn hệ thống | Có thể xác định phương án cải thiện so với baseline Trí Đức khi đủ bằng chứng; không giả định mức cải thiện trước khi đo. |

## 8. Business Rules dùng chung

### 8.1. Engine, audio và pipeline

- **RULE-01 — Danh mục engine nhất quán:** Các màn hình sử dụng cùng danh mục và trạng thái khả dụng. Chỉ cho phép chạy engine hỗ trợ chế độ đã chọn, hoặc có phương thức mô phỏng phù hợp được ghi rõ. Các engine chưa sẵn sàng có lý do và đường dẫn thiết lập.
- **RULE-02 — Cùng nguồn audio:** Một lần ghi âm hoặc một file gốc được dùng cho mọi target trong cùng run. Mỗi target có thể áp dụng biến đổi riêng, nhưng không ghi đè audio gốc.
- **RULE-03 — Đối chứng mặc định:** Các xử lý bổ sung do Lab cung cấp mặc định tắt trong cấu hình cơ bản. Chuyển đổi kỹ thuật bắt buộc để engine nhận được audio không bị coi là một tùy chọn enhancement. Cấu hình thực tế phải được ghi nhận.
- **RULE-04 — Kỹ thuật tùy chọn:** Các kỹ thuật đã có và tương thích được giữ, có thể bật/tắt riêng hoặc kết hợp. Không cung cấp toggle giả hoặc coi một kỹ thuật chưa được tích hợp là khả dụng.
- **RULE-05 — Chạy đồng thời:** Live nhiều engine/target phải xử lý cùng phiên audio và cập nhật độc lập. Nếu tài nguyên không đủ, cảnh báo hoặc yêu cầu điều chỉnh cấu hình; không âm thầm chạy tuần tự rồi gọi là chạy song song.
- **RULE-06 — Lỗi độc lập:** Lỗi của một target không mặc nhiên hủy các target còn lại. Kết quả từng target có trạng thái và lý do lỗi riêng. Lỗi nguồn chung có thể ảnh hưởng toàn phiên và phải được báo rõ.
- **RULE-07 — Khóa điều kiện thực nghiệm:** Cấu hình thực tế được cố định cho lần chạy. Thay đổi engine hoặc kỹ thuật sau khi bắt đầu không được làm mất khả năng giải thích kết quả; thay đổi phục vụ nghiên cứu phải thuộc run mới.

### 8.2. Transcript và đánh giá

- **RULE-08 — Bảo toàn lời nói:** Không tự ý tóm tắt, dịch, bổ sung nội dung, bỏ từ đệm hoặc sửa ý nghĩa của người nói trong transcript dùng để đánh giá STT.
- **RULE-09 — Raw và processed:** Kết quả trước/sau xử lý bổ sung phải phân biệt được. Bản người dùng chỉnh sửa là bản dẫn xuất, không ghi đè output gốc của engine.
- **RULE-10 — Partial và final:** Kết quả tạm thời có thể thay đổi. Chỉ kết quả phù hợp điều kiện đo mới dùng làm transcript cuối để đánh giá. Trạng thái hoàn tất không đồng nghĩa nhận diện chính xác.
- **RULE-11 — Mốc thời gian:** Mặc định bật Hiện mốc thời gian và Xem từng đoạn nhận diện ở Live; áp dụng nhất quán tại trình xem transcript khi có dữ liệu phù hợp. Không tự tạo timestamp nếu engine không cung cấp và Lab chưa có căn cứ xác định.
- **RULE-12 — Reference:** WER/CER hoặc chỉ số đòi hỏi ground truth chỉ được tính khi có reference phù hợp. Reference chưa xác minh chỉ tạo đánh giá sơ bộ; không dùng như bằng chứng xác nhận chính thức.
- **RULE-13 — So sánh hợp lệ:** Không suy diễn mức cải thiện nếu khác audio, reference hoặc điều kiện đánh giá không tương đương. Nếu khác nhiều yếu tố, chỉ kết luận về tổ hợp, không quy toàn bộ cải thiện cho một thành phần.
- **RULE-14 — Chỉ số không khả dụng:** Chỉ số chưa đo hoặc không được hỗ trợ hiển thị “Chưa có”/“Không áp dụng”, không hiển thị 0 giả hoặc giá trị giả định như số liệu thực đo.
- **RULE-15 — Trí Đức baseline:** Baseline Trí Đức phải đại diện đúng cấu hình hệ thống thực tế hoặc một bản tái hiện được xác nhận. Không lấy engine mặc định của Lab thay thế mà không có bằng chứng.

### 8.3. Lưu trữ, khả dụng và chi phí

- **RULE-16 — Truy vết:** Run đã lưu phải giữ được thông tin nguồn audio, phiên bản reference, engine/model, cấu hình thực tế, thời điểm, chế độ chạy, trạng thái và kết quả khả dụng. Nếu dữ liệu gốc không còn, báo rõ giới hạn tái lập.
- **RULE-17 — Phiên bản reference:** Đánh giá lại với reference khác là kết quả đánh giá mới được ghi nhận riêng; không âm thầm sửa số liệu lịch sử.
- **RULE-18 — Xóa dữ liệu:** Trước khi xóa hoặc dọn dẹp, thông báo dữ liệu bị ảnh hưởng. Không tạo lịch sử hỏng hoặc mất dữ liệu liên quan mà người dùng không được biết.
- **RULE-19 — Cloud:** Người dùng được biết khi audio được gửi ra dịch vụ ngoài và có thể phát sinh phí trước khi chạy. Không tự động fallback từ local sang cloud. Chi phí ước tính phải phân biệt với chi phí thực tế.
- **RULE-20 — Bảo mật:** Không hiển thị API key, credential hoặc secret trong UI, báo cáo, log công khai hay file xuất. Chỉ sử dụng audio được phép thu thập và xử lý; thông tin cá nhân trong dữ liệu thực cần được bảo vệ.
- **RULE-21 — Không dead end:** Mọi màn hình có trạng thái chờ, rỗng, lỗi và hướng xử lý phù hợp. Khi một thao tác không khả dụng, phải giải thích nguyên nhân; không để vùng nội dung trắng không rõ lý do.

## 9. Yêu cầu nghiên cứu cấp sản phẩm

### 9.1. Công nghệ nhận diện

Danh mục tham chiếu từ ứng dụng hiện tại gồm Parakeet Vietnamese, PhoWhisper, Faster-Whisper, Gemini và Amazon Transcribe (batch/streaming). Phạm vi khả dụng thực tế phụ thuộc cài đặt, phiên bản, hỗ trợ tiếng Việt, chế độ nhận diện và tài nguyên. Không cam kết mọi engine hỗ trợ mọi chế độ, cũng không bắt buộc bổ sung engine mới trước khi V3 ổn định.

### 9.2. Nhóm kỹ thuật cần có khả năng nghiên cứu

| Nhóm | Các hướng so sánh |
|---|---|
| AI Engine | Model/provider/runtime, cấu hình suy luận; local/cloud và CPU/GPU khi phù hợp. |
| Audio Processing | Raw, normalization, lọc tần số, DC removal; các kỹ thuật khử nhiễu/enhancement khi đã khả dụng. |
| Chunking & Merge | Full file, fixed/adaptive, silence/endpoint, VAD, overlap, chiến lược ghép theo timestamp hoặc nội dung. |
| Transcript Processing | Raw output, xử lý lặp ở ranh giới, phục hồi dấu câu, ngắt đoạn tự nhiên; không làm thay đổi lời nói. |
| Pipeline tổng thể | Kết hợp các kỹ thuật và đối chiếu baseline Trí Đức. |

Danh sách trên định nghĩa phạm vi nghiên cứu, không phải yêu cầu tự động cài mọi thuật toán. Tài liệu Functional Specification và Benchmark Methodology sẽ xác định tính tương thích, preset, quy tắc chạy và phương pháp kiểm chứng cụ thể.

### 9.3. Dữ liệu nghiên cứu

Bộ dữ liệu cần đại diện cho các tình huống nghiên cứu liên quan: đọc văn bản, nói tự nhiên, audio dài, audio nhiễu, giọng vùng miền, hội thoại nhiều người và nội dung nghiệp vụ Trí Đức nếu được phép sử dụng. Có thể sử dụng dữ liệu công khai và dữ liệu tự tạo; nguồn, điều kiện sử dụng và giới hạn của dữ liệu cần được ghi nhận.

Không kết luận chất lượng chung của tiếng Việt chỉ từ một tập đọc văn bản sạch. Tập không có reference vẫn có thể dùng đánh giá latency, độ ổn định hoặc kiểm tra định tính; không dùng để xác nhận WER/CER.

### 9.4. Kết quả đánh giá

| Khía cạnh | Chỉ số/bằng chứng cấp yêu cầu |
|---|---|
| Độ chính xác | WER, CER; lỗi thay thế, mất, thêm từ/đơn vị đánh giá. |
| Ranh giới | Lỗi mất và lặp nội dung tại vùng cắt; đối chiếu audio/transcript. |
| Dấu câu và đoạn văn | Chỉ số phù hợp khi có nhãn/reference; đánh giá thủ công theo tiêu chí rõ ràng khi cần. |
| Tính trung thực | Đối chiếu nội dung gốc và sau hậu xử lý; phát hiện nội dung tự thêm hoặc bị thay đổi. |
| Độ trễ và tốc độ | Thời gian có transcript đầu tiên, thời gian hoàn tất, độ trễ live, RTF khi áp dụng. |
| Tài nguyên và chi phí | CPU/RAM/GPU/VRAM và chi phí API/vận hành khi đo hoặc ước tính được. |

Công thức, quy tắc chuẩn hóa tiếng Việt, tokenization, điều kiện đo, warmup/repeats và tổng hợp số liệu sẽ thuộc tài liệu 04. Không đặt ngưỡng WER hoặc tỷ lệ cải thiện tùy ý khi chưa có dữ liệu Trí Đức.

## 10. Yêu cầu khả năng sử dụng (Usability)

| ID | Yêu cầu |
|---|---|
| UX-01 | Luồng Live cơ bản chỉ cần chọn nguồn mic, engine và bắt đầu; luồng File chỉ cần chọn audio, engine và chạy. Các mặc định hợp lệ được điền sẵn. |
| UX-02 | Benchmark giải thích khác biệt với nhận diện thông thường; cho phép chọn mục tiêu và preset hoặc cấu hình tùy chỉnh, không ép người dùng qua quá nhiều màn hình. |
| UX-03 | Một nơi chọn engine trên mỗi màn; một engine/target tương ứng một vùng kết quả, bố cục tự thích ứng theo số lượng. Khi nhiều cột, hỗ trợ mở rộng hoặc cuộn phù hợp. |
| UX-04 | Thuật ngữ kỹ thuật có giải thích ngắn và liên kết tới Kiến thức AI khi cần; thông số nâng cao được thu gọn mặc định. |
| UX-05 | Các thao tác phổ biến có tên, vị trí và hành vi nhất quán: chọn audio, chọn engine, bắt đầu, dừng/hủy, nghe lại, sao chép, tải kết quả. |
| UX-06 | Kết quả ưu tiên nội dung transcript và chỉ số liên quan đến mục tiêu; log, JSON, tài nguyên và thông số chi tiết nằm trong vùng mở rộng. |
| UX-07 | Giao diện VI/EN; đổi ngôn ngữ không dịch hoặc sửa transcript/reference. Kiến thức và hướng dẫn có nội dung tương ứng với chức năng khả dụng. |
| UX-08 | Giữ khung sidebar/header và phong cách ứng dụng hiện tại; ưu tiên chữ rõ, bố cục gọn, ít màu sắc trang trí. Không thiết kế lại toàn bộ chỉ vì đổi đặc tả nghiệp vụ. |
| UX-09 | Trạng thái đang chạy, đang hoàn tất, hoàn thành, lỗi, hủy và chưa có dữ liệu được phân biệt rõ bằng chữ, không chỉ màu sắc. |
| UX-10 | Không buộc tải lại audio hoặc nhập lại cấu hình khi chuyển từ Live/File sang Benchmark nếu dữ liệu đã có và còn khả dụng. |

## 11. Vòng đời và dữ liệu nghiệp vụ

V3 cần phân biệt bốn đối tượng: nguồn audio, phiên nhận diện, run benchmark và bộ dữ liệu/reference. Một nguồn audio có thể được dùng nhiều lần; mỗi run phải có cấu hình và kết quả riêng. Không đồng nhất việc lưu audio với lưu một benchmark.

| Đối tượng | Quy tắc cấp nghiệp vụ |
|---|---|
| Audio | Giữ bản gốc khi còn được lưu; tái sử dụng qua các chức năng; quản lý xóa theo RULE-18. |
| Recognition Session | Có trạng thái từ chuẩn bị đến đang chạy, hoàn tất/lỗi/hủy; có kết quả riêng theo engine. Có thể chuyển thành benchmark đã lưu khi đủ thông tin cần thiết. |
| Benchmark Run | Có cấu hình cố định, từng target, kết quả và trạng thái riêng; lưu lần chạy đã bắt đầu kể cả hủy/lỗi. |
| Dataset / Reference | Dataset chứa mẫu audio; mỗi reference có phiên bản và trạng thái xác minh; run tham chiếu đúng phiên bản đã dùng. |

Các trạng thái chi tiết, transition, quy tắc lưu phiên nhận diện thường và thao tác xóa cụ thể sẽ được chốt trong tài liệu 02. Không suy ra schema database từ bảng trên.

## 12. Tiêu chí nghiệm thu cấp sản phẩm

| ID | Kịch bản nghiệm thu | Liên kết |
|---|---|---|
| AC-01 | Người dùng chọn hai engine live khả dụng, nói một lần, thấy hai luồng kết quả độc lập cập nhật theo khả năng từng engine; dừng và nghe lại audio chung. | OBJ-01, RQ-07, BR-02 |
| AC-02 | Người dùng chọn MP3 đã có, chạy ít nhất hai engine batch khả dụng, xem và xuất transcript từng engine mà không tải lại audio. | OBJ-01, BR-03 |
| AC-03 | Chạy benchmark từ mic ngay trên màn Benchmark, với hai target khác nhau, lưu được kết quả và điều kiện thực tế. | RQ-07, BR-04 |
| AC-04 | Cùng audio/reference, cùng engine, so sánh raw với một kỹ thuật xử lý bật; xem được cấu hình và kết quả của cả hai. | RQ-02, RQ-06, BR-05/06 |
| AC-05 | So sánh ít nhất hai chiến lược chia/ghép đoạn, có bằng chứng phân tích vùng ranh giới trên dữ liệu phù hợp. | RQ-03, BR-05/06 |
| AC-06 | Đối chiếu raw và processed transcript, kiểm tra thay đổi dấu câu/đoạn văn và phát hiện nội dung bị biến đổi. | RQ-04, BR-10 |
| AC-07 | Tạo dataset tự quản, thêm audio, tạo và xác minh reference; chạy benchmark, đổi reference và kiểm tra run cũ không bị âm thầm thay đổi. | BR-07/08, RULE-17 |
| AC-08 | Mở lại kết quả đã lưu, xem transcript, cấu hình và điều kiện chạy; xuất báo cáo và chạy lại khi dữ liệu còn khả dụng. | OBJ-06, BR-09/10 |
| AC-09 | Một target gặp lỗi độc lập trong live/benchmark; target còn lại tiếp tục nếu nguồn chung vẫn hoạt động; nguyên nhân được hiển thị. | RULE-05/06 |
| AC-10 | Khi thiếu reference hoặc điều kiện so sánh không tương đương, UI không kết luận độ chính xác hay mức cải thiện không có căn cứ. | RULE-12/13/14 |
| AC-11 | Khi có baseline Trí Đức được xác nhận và dữ liệu phù hợp, có thể thực hiện so sánh và xuất bằng chứng cải thiện hoặc không cải thiện. Nếu thiếu baseline, ghi rõ chưa thể kết luận. | RQ-05, BR-15 |
| AC-12 | Người dùng không chuyên AI thực hiện được luồng Live, File và benchmark cơ bản từ hướng dẫn, không phải tự thiết lập mọi tham số kỹ thuật; kiểm chứng bằng walkthrough với người dùng đại diện. | OBJ-07, UX-01/02 |
| AC-13 | Trạng thái engine, điều hướng, VI/EN và trợ giúp nhất quán; lỗi hoặc chức năng chưa khả dụng không tạo trang trắng hoặc liên kết chết. | BR-11/12/13/14 |
| AC-14 | Hệ thống cảnh báo trước khi gửi audio ra cloud có thể phát sinh phí, không tiết lộ secret trong màn hình hoặc báo cáo. | RULE-19/20 |

Đây là điều kiện nghiệm thu đề xuất, chưa phải kết quả test PASS. Kiểm thử cần ghi lại engine, nguồn audio và điều kiện chạy thực tế. Trường hợp môi trường không có hai engine khả dụng phải đánh dấu blocked, không dùng mock để công nhận nghiệm thu.

## 13. Truy vết mục tiêu nghiên cứu

| Câu hỏi | Module chính | Yêu cầu/tiêu chí |
|---|---|---|
| RQ-01 | Benchmark, Dataset, Lịch sử | BR-04/06/08/09; AC-02/08/10 |
| RQ-02 | Benchmark | BR-05/06; AC-04 |
| RQ-03 | Benchmark, Lịch sử | BR-05/06/10; AC-05 |
| RQ-04 | Benchmark, Lịch sử | BR-05/10; AC-06 |
| RQ-05 | Benchmark, Lịch sử | BR-15; AC-11 |
| RQ-06 | Benchmark, Lịch sử | BR-05/06/10; AC-04/06 |
| RQ-07 | Live, Benchmark | BR-02/04; AC-01/03/09 |

## 14. Các điều kiện chưa xác nhận và quyết định đề xuất

| ID | Nội dung | Cách xử lý trong baseline đề xuất |
|---|---|---|
| OPEN-01 | Cấu hình và dữ liệu thực tế của pipeline Trí Đức chưa được cung cấp đầy đủ. | Không tự dựng baseline giả; nghiệm thu khả năng so sánh và kết luận nghiên cứu là hai việc khác nhau. |
| OPEN-02 | Khả năng tiếng Việt, live/batch, tài nguyên và thông tin model của từng engine cần xác minh theo implementation thực tế. | Hiển thị capability thực; không mở tất cả engine cho mọi mode một cách mặc định. |
| OPEN-03 | Ngưỡng WER, latency, chất lượng dấu câu và mức cải thiện tối thiểu của nghiệp vụ Trí Đức chưa được thống nhất. | Chưa đặt KPI số bắt buộc; xác lập sau khi đo baseline. |
| OPEN-04 | Chính sách cho phép gửi audio nghiệp vụ ra cloud và thời hạn lưu dữ liệu chưa có căn cứ đầy đủ. | Không mặc định gửi dữ liệu; cần chủ dự án xác nhận chính sách trước khi dùng audio thật trên cloud. |
| DEC-01 | Nhận diện file hỗ trợ nhiều engine. | Đề xuất để đồng nhất với Live; nhận diện thường vẫn khác Benchmark ở mục đích và mức kiểm soát. |
| DEC-02 | Giữ chín module, không bổ sung hệ thống phân quyền/workflow nghiên cứu mới. | Giữ scope nhỏ; không suy diễn từ nhóm người dùng thành vai trò hệ thống. |
| DEC-03 | Preset theo câu hỏi nghiên cứu. | Đề xuất cải thiện khả năng sử dụng; không thêm module hoặc wizard bắt buộc. |
| DEC-04 | Không mở lại các module TTS/Summary/Diarization độc lập trong luồng chính V3. | Giữ code hiện có ngoài scope; kỹ thuật phân đoạn người nói có thể được nghiên cứu trong pipeline nếu cần. |

Các mục OPEN là điều kiện cần xác minh, không phải yêu cầu phát triển thêm. Các mục DEC là quyết định được đề xuất trong bản nháp, cần được duyệt cùng tài liệu.

## 15. Quản lý thay đổi và tài liệu kế tiếp

Sau khi chủ dự án duyệt BRD, các thay đổi phạm vi phải ghi rõ yêu cầu bị ảnh hưởng, lý do và quyết định. Coding Agent không tự mở rộng nghiệp vụ từ một lỗi UI, nhận xét audit hoặc khả năng mới của thư viện.

| Tài liệu | Trách nhiệm |
|---|---|
| 01_BUSINESS_REQUIREMENTS.md | Mục tiêu, scope, quy tắc nghiệp vụ chung, yêu cầu và nghiệm thu cấp sản phẩm. |
| 02_FUNCTIONAL_SPECIFICATION.md | Luồng chi tiết, trường dữ liệu, trạng thái, validation, ngoại lệ, điều kiện trước/sau và acceptance criteria từng chức năng. |
| 03_SCREEN_SPECIFICATION.md | Bố cục, component, thao tác, điều hướng, loading/empty/error state và hành vi VI/EN của từng màn. |
| 04_BENCHMARK_METHODOLOGY.md | Protocol thực nghiệm, dataset/reference, metrics, chuẩn hóa, ablation, tính hợp lệ và cách báo cáo kết quả. |

Chỉ sau khi bộ đặc tả được thống nhất mới đối chiếu với code hiện tại và tạo kế hoạch triển khai những chênh lệch cần thiết. Tái sử dụng implementation hiện có nếu đáp ứng yêu cầu; không refactor hoặc viết lại toàn hệ thống chỉ vì tài liệu mới.

## Phụ lục — Căn cứ soạn thảo

- Bảy câu hỏi nghiên cứu do chủ dự án nêu trong cuộc trao đổi về Speech AI Benchmark Lab V3.
- Các yêu cầu đã thống nhất trong trao đổi: microphone và file, nhiều engine song song, giữ audio gốc, tùy chọn kỹ thuật xử lý, mặc định raw, hai checkbox transcript được bật, Knowledge Center VI/EN.
- Tài liệu mô tả chức năng hiện tại: `Markdown đã dán (1)(1).md`, các mục App Shell, Overview, Live, File, Benchmark, Datasets, History, Knowledge, Guide và Settings; dùng để nhận biết phạm vi, không coi là bằng chứng code đã hoạt động.
- Bộ 12 ảnh giao diện hiện tại do chủ dự án cung cấp, dùng để nhận diện cấu trúc module và ngữ cảnh sử dụng.

Không có kiểm thử localhost, đọc repository hoặc xác minh kết quả benchmark trong quá trình soạn BRD này.
