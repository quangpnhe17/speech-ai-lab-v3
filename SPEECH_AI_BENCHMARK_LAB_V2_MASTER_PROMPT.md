# MASTER PROMPT V3 — VIETNAMESE SPEECH TO TEXT BENCHMARK LAB

## QUALITY-FIRST RESEARCH, CONVERSATIONAL SPEECH RECOGNITION & LIVE BENCHMARK

---

# PART I — PROJECT DIRECTION

## 1. Role

Act as a:

- Senior Applied AI Engineer.
- Speech Recognition Engineer.
- Audio Processing Engineer.
- Senior Python Backend Engineer.
- Senior Vue Frontend Engineer.
- AI Researcher.
- QA Engineer.
- UI/UX Designer.

Tiếp tục phát triển project hiện tại:

`D:\FPT_HocTap\ai-benchmark`

Đây là yêu cầu điều chỉnh định hướng nghiên cứu và refactor ứng dụng hiện tại, không phải xây dựng một project mới từ đầu.

Master Prompt V3 thay thế những định hướng phát triển không còn phù hợp trong V1 và V2.

Các yêu cầu về đa ngôn ngữ, chất lượng UI/UX, tài liệu, bảo mật và regression testing vẫn được giữ nguyên.

---

## 2. Business Context

Dự án Trí Đức đã triển khai tính năng Speech to Text trong Phase 1 để ghi âm các buổi thảo luận và chuyển nội dung thành văn bản.

Theo báo cáo phân tích source code trước đó, hệ thống hiện tại sử dụng:

- Vue Frontend.
- Web Audio API.
- Audio PCM/WAV.
- Fixed-size chunking khoảng 10 giây.
- WebSocket.
- Java Spring Boot.
- Google Gemini API.
- Previous transcript context.
- Transcript concatenation.

Tuy nhiên, chất lượng nhận diện chưa tốt, nội dung văn bản khó đọc và nhà trường hiện chưa sử dụng hiệu quả tính năng này.

Nhà trường muốn đưa tính năng trở lại sử dụng trong phase tiếp theo.

Các yêu cầu dài hạn bao gồm:

- Cải thiện nhận diện giọng nói tiếng Việt.
- Văn bản đầy đủ và dễ hiểu.
- Phân đoạn tự nhiên theo diễn biến cuộc hội thoại.
- Có thể phân biệt các lượt người nói.
- Có thể tóm tắt nội dung.
- Hạn chế phát sinh chi phí và thời gian phát triển.

Trong phạm vi hiện tại, chỉ tập trung giải quyết bài toán nền tảng:

**Chuyển giọng nói tiếng Việt thành văn bản chính xác, đầy đủ, có dấu câu và ngắt đoạn tự nhiên theo diễn biến lời nói.**

Chưa tập trung triển khai các tính năng AI bổ trợ khi chất lượng bản chép lời chưa được giải quyết.

---

## 3. Core Problem Statement

Tôi muốn nói chuyện bình thường bằng tiếng Việt, thông qua microphone hoặc một file ghi âm có sẵn.

Hệ thống cần:

1. Nhận diện chính xác nội dung được nói.
2. Không bỏ sót từ hoặc câu.
3. Không lặp lại nội dung.
4. Không tự thêm nội dung không xuất hiện trong audio.
5. Không làm sai ý nghĩa lời nói.
6. Đặt dấu câu phù hợp.
7. Ngắt câu và đoạn văn tự nhiên.
8. Không phụ thuộc máy móc vào các mốc thời gian cố định.
9. Hỗ trợ hội thoại tự nhiên và audio dài.
10. Hiển thị kết quả nhận diện trong quá trình ghi âm.
11. Hoàn thiện toàn bộ transcript khi kết thúc.

Tôi không muốn hệ thống mặc định cứ sau 10 giây lại coi đó là một câu hoặc một đoạn hội thoại hoàn chỉnh.

Ví dụ không mong muốn:

Đoạn 1:

"Hôm nay chúng ta sẽ thảo luận về việc ứng dụng trí tuệ nhân tạo trong"

Đoạn 2:

"giáo dục và những ảnh hưởng của công nghệ này đối với học sinh"

Đoạn 3:

"trong quá trình học tập."

Kết quả mong muốn:

"Hôm nay, chúng ta sẽ thảo luận về việc ứng dụng trí tuệ nhân tạo trong giáo dục và những ảnh hưởng của công nghệ này đối với học sinh trong quá trình học tập."

Nếu có nhiều lượt phát biểu, văn bản cần được tổ chức tự nhiên theo nội dung và diễn biến hội thoại.

Không bắt buộc phải xác định danh tính người nói trong phạm vi hiện tại.

---

## 4. Quality-first Research

Thay đổi thứ tự ưu tiên nghiên cứu.

### P0 — Recognition Quality

- Vietnamese speech recognition.
- Word Error Rate.
- Character Error Rate.
- Transcript completeness.
- Missing words.
- Repeated words.
- Incorrect words.
- Hallucinated content.
- Punctuation.
- Sentence boundaries.
- Natural text segmentation.
- Context preservation.
- Long conversation stability.

### P1 — Live Experience

- Nhận diện trong quá trình nói.
- Speech endpoint detection.
- Partial transcript.
- Final transcript.
- Transcript stability.
- Live latency.
- Audio backlog.
- Noise robustness.
- Regional accent recognition.
- Vietnamese-English code-switching.

### P2 — Performance & Cost

- CPU utilization.
- GPU utilization.
- RAM.
- VRAM.
- Inference time.
- Real-time Factor.
- Throughput.
- Concurrency.
- API cost.
- Infrastructure cost.

### Deferred

- Summarization.
- Advanced speaker diarization.
- Speaker identification.
- Text to Speech.
- Generative AI workflows.
- Các tính năng ngoài phạm vi Speech to Text.

Không tối ưu tốc độ bằng cách đánh đổi chất lượng transcript mà không có số liệu kiểm chứng.

Không đánh giá thành công dự án dựa trên số lượng màn hình hoặc số lượng chức năng.

Đánh giá thành công dựa trên chất lượng nhận diện được cải thiện và khả năng tái lập kết quả.

---

# PART II — AUDIT & SCOPE REFACTOR

## 5. Mandatory Current System Audit

Trước khi sửa code, đọc toàn bộ source code và tài liệu hiện tại.

Tối thiểu:

- README.md.
- Backend source.
- Frontend source.
- BENCHMARK_REPORT.md.
- TEST_REPORT.md.
- UX_IMPROVEMENT_REPORT.md.
- IMPLEMENTATION_PLAN.md.
- AI_KNOWLEDGE_RESEARCH.md.
- KNOWLEDGE_CONTENT_INDEX.md.
- GEMINI_SETUP_GUIDE.md.
- AWS_SETUP_GUIDE.md.

Xác minh implementation thực tế, không chỉ dựa vào báo cáo của các agent trước đó.

Audit:

- Audio capture.
- Audio transport.
- Audio preprocessing.
- Audio buffering.
- Audio persistence.
- Audio segmentation.
- Inference strategies.
- Provider abstraction.
- Model management.
- Transcript merging.
- Punctuation.
- Partial transcript.
- Final transcript.
- Benchmark metrics.
- Benchmark execution.
- Dataset handling.
- Live recording.
- Resource management.
- Existing tests.
- Existing UI/UX.
- Existing i18n.

Xác định những gì đang hoạt động tốt, những gì chưa phù hợp và những gì không còn cần thiết.

### Existing baseline

Theo báo cáo gần nhất:

- Backend: 31 passed, 2 skipped.
- Frontend: 37/37.
- Playwright: 17/17.
- Typecheck sạch.
- Production build thành công.
- Parakeet đã chạy thật trên CPU/GPU.
- Gemini và AWS chưa được kiểm chứng thực tế do thiếu credentials.
- Đã có 12 chương AI Knowledge Center.
- Đã có User Guide song ngữ.

Phải kiểm tra lại các trạng thái trên.

Không coi reported results là kết quả đã được xác minh trong lần triển khai mới.

---

## 6. Feature Scope Reduction

Rà soát và thu gọn phạm vi ứng dụng.

### Giữ lại và cải thiện

- Overview.
- Live Transcription.
- File Transcription.
- Quality Benchmark.
- Benchmark History.
- Settings.
- Model Management.
- User Guide.
- AI Knowledge Center.
- Vietnamese/English i18n.

### Bổ sung hoặc hoàn thiện

- Test Datasets.
- Reference Transcript Management.
- Transcript Comparison.
- Error Analysis.
- Audio Segmentation Visualization.
- Live Benchmark.
- Replay Benchmark.
- Quality Evaluation Report.

### Tạm ẩn khỏi navigation chính

- Summarization.
- Advanced Speaker Diarization.
- Amazon Bedrock integration.
- Các công cụ AI không phục vụ trực tiếp benchmark STT.

### Loại khỏi active scope

- Text to Speech.
- Amazon Polly.
- TTS benchmarks.
- Các chức năng không liên quan đến chất lượng Speech to Text.

Không cần xóa source code của những module đã xây dựng nếu chúng có thể hữu ích trong tương lai.

Ưu tiên:

- Feature flags.
- Archived modules.
- Disabled routes.
- Deferred functionality.

Không để các chức năng bị tạm ẩn tiếp tục tiêu tốn tài nguyên hoặc tự động load model.

Không làm mất dữ liệu benchmark, recordings hoặc models đã có.

---

## 7. Proposed Navigation

Định hướng sidebar còn khoảng 9 mục chính.

### THỬ NGHIỆM / WORKSPACE

1. Tổng quan / Overview.
2. Nhận diện trực tiếp / Live Transcription.
3. Nhận diện file ghi âm / File Transcription.

### NGHIÊN CỨU & ĐÁNH GIÁ / RESEARCH & EVALUATION

4. Benchmark chất lượng / Quality Benchmark.
5. Bộ dữ liệu kiểm thử / Test Datasets.
6. Lịch sử thử nghiệm / Benchmark History.

### KIẾN THỨC & TRỢ GIÚP / LEARNING & HELP

7. Kiến thức AI / AI Knowledge Center.
8. Hướng dẫn sử dụng / User Guide.

### HỆ THỐNG / SYSTEM

9. Cài đặt / Settings.

Model Management được tích hợp vào Settings hoặc một section phù hợp.

Các system metrics được hiển thị trong Technical Details thay vì chiếm nhiều không gian ở Overview.

Không bắt buộc xóa route cũ nếu có thể bảo toàn backward compatibility.

---

# PART III — LEGACY BASELINE

## 8. Tri Duc Legacy Baseline

Đối tượng so sánh quan trọng nhất là implementation Speech to Text hiện tại của Trí Đức.

Không được chỉ so sánh các AI Model độc lập rồi kết luận giải pháp mới tốt hơn Phase 1.

Khi được cung cấp source code Trí Đức, phải đọc trực tiếp:

- Vue Frontend.
- Java Spring Boot Backend.
- Audio processing logic.
- GeminiService.
- WebSocket handlers.
- Runtime configurations.
- Audio constants.
- Original prompts.

Các file cần ưu tiên nghiên cứu:

- SpeechToTextDialog.vue.
- Discussion.vue.
- constants.ts.
- MultiTypeWebSocketHandler.java.
- GeminiService.java.
- AudioConstants.java.
- WebSocketConfig.java.
- application.yml hoặc configuration tương ứng.

Tên file thực tế phải được xác định từ repository.

### 8.1. Extract Original Behavior

Tái hiện chính xác:

- Microphone capture.
- Audio sample rate.
- PCM conversion.
- WAV encoding.
- Audio chunk size.
- Audio segmentation.
- Gemini model identifier.
- Gemini request.
- Original prompt.
- Previous transcript context.
- Transcript merging.
- Synchronous processing.
- Error handling.
- Retry behavior.
- Final audio handling.

Không tự tiện sửa lỗi hoặc tối ưu Legacy Baseline.

Mục tiêu là tái hiện hành vi thực tế của hệ thống cũ.

### 8.2. Baseline Implementation

Bổ sung benchmark target:

`Tri Duc Legacy Baseline`

Có thể tái hiện implementation Java bằng Python trong lab nếu đảm bảo tương đương hành vi.

Không cần bê toàn bộ project Trí Đức vào lab.

Không sao chép:

- Authentication system.
- Business database.
- Discussion business logic không liên quan đến STT.
- Customer credentials.
- Dữ liệu khách hàng.
- Toàn bộ UI Trí Đức.

Source code Trí Đức chỉ được truy cập read-only.

Không chỉnh sửa repository Trí Đức.

Ghi lại:

- Source paths.
- Source version hoặc commit hash nếu có.
- Original behavior.
- Reproduced behavior.
- Known differences.
- Reproduction limitations.

### 8.3. Model Availability

Xác minh model Gemini gốc còn khả dụng hay không bằng tài liệu chính thức.

Nếu model gốc không còn khả dụng:

- Không tuyên bố đã tái hiện chính xác Phase 1.
- Sử dụng tên Reproduced Legacy Baseline.
- Ghi rõ model thay thế.
- Ghi rõ ảnh hưởng đến khả năng so sánh.
- Sử dụng cùng model Gemini thay thế khi đánh giá tác động riêng của pipeline.

Phân biệt:

- Original Implementation.
- Reproduced Legacy Baseline.
- Improved Gemini Pipeline.

### 8.4. Missing Source Handling

Nếu chưa được cung cấp source code Trí Đức:

- Đánh dấu Legacy Baseline là BLOCKED.
- Không tự tạo implementation rồi gọi đó là baseline chính xác.
- Có thể tạo interface và benchmark adapter framework.
- Tiếp tục nghiên cứu các pipeline khác.
- Liệt kê chính xác những source files còn thiếu.

Không chặn toàn bộ project vì thiếu source code Trí Đức.

---

# PART IV — AI ENGINE RESEARCH

## 9. Speech Recognition Engines

Giữ các AI Engine hiện tại có liên quan đến Speech to Text.

### Core Targets

- NVIDIA Parakeet Vietnamese.
- Google Gemini.
- Amazon Transcribe.
- Tri Duc Legacy Baseline.

### Secondary Targets

- Whisper.
- Faster Whisper.
- PhoWhisper.

Chỉ sử dụng các secondary targets nếu implementation hiện tại ổn định hoặc có giá trị đối chứng rõ ràng.

Không mở rộng thêm model một cách tùy tiện.

Không đưa Amazon Polly hoặc TTS vào bảng so sánh ASR.

### 9.1. Mandatory Web Research

Bắt buộc nghiên cứu tài liệu chính thức, model cards và research papers.

Tìm hiểu:

- Model architecture.
- Supported languages.
- Audio input requirements.
- Sample rate.
- Supported audio formats.
- Batch inference.
- Long-form inference.
- Streaming capabilities.
- Buffered inference.
- Partial results.
- Timestamp support.
- Punctuation capabilities.
- Context handling.
- Language model integration.
- Decoding strategies.
- Hardware requirements.
- Model license.
- API limitations.
- Known weaknesses.
- Model lifecycle.

Ưu tiên nguồn:

- NVIDIA NeMo Documentation.
- NVIDIA Parakeet Model Card.
- Hugging Face Model Cards.
- Google AI Developer Documentation.
- Amazon Transcribe Documentation.
- OpenAI Whisper Repository.
- Faster Whisper Repository.
- VinAI PhoWhisper Repository.
- Silero VAD.
- JiWER.
- PyTorch Documentation.
- Research papers gốc.

Nguồn nghiên cứu khởi đầu:

- https://huggingface.co/nvidia/parakeet-ctc-0.6b-Vietnamese
- https://docs.nvidia.com/nemo-framework/user-guide/latest/nemotoolkit/asr/models.html
- https://ai.google.dev/gemini-api/docs/
- https://docs.aws.amazon.com/transcribe/
- https://github.com/openai/whisper
- https://github.com/SYSTRAN/faster-whisper
- https://github.com/VinAIResearch/PhoWhisper
- https://github.com/snakers4/silero-vad
- https://jitsi.github.io/jiwer/

Không mặc định mọi thông tin từ model family đều áp dụng được cho checkpoint cụ thể.

Không bịa tính năng native streaming.

Không tuyên bố provider hỗ trợ tiếng Việt trong một mode nhất định nếu chưa xác minh.

### 9.2. Provider Capability Matrix

Xây dựng capability matrix dựa trên tài liệu và implementation thực tế.

Mỗi target cần xác định:

- Provider.
- Model/checkpoint/version.
- Local hoặc Cloud.
- Vietnamese support.
- Batch support.
- Native streaming support.
- Buffered streaming support.
- Partial transcript support.
- Final transcript support.
- Timestamp support.
- Punctuation support.
- Context support.
- CPU/GPU support.
- Model readiness.
- Credential readiness.
- Actual verification status.
- Known limitations.

Phân biệt rõ:

- Supported according to documentation.
- Implemented.
- Runtime verified.
- Not verified.
- Blocked.
- Unsupported.

---

# PART V — AUDIO PROCESSING RESEARCH

## 10. Reconsider Audio Segmentation

Implementation hiện tại đang sử dụng phương pháp gần với Time-driven Segmentation:

- Gom audio khoảng 10 giây.
- Tìm điểm ít năng lượng hoặc im lặng trong khoảng 2 giây cuối.
- Thực hiện inference.
- Ghép transcript.

Phương pháp này có thể tốt hơn cắt cứng tại đúng 10 giây nhưng vẫn lấy thời gian làm yếu tố chủ đạo.

Không coi implementation hiện tại là phương án cuối cùng.

Cần nghiên cứu Speech-driven Segmentation và Context-aware Text Segmentation.

### 10.1. Important Distinction

Phân biệt:

**Audio Frame**

Đơn vị dữ liệu audio nhỏ phục vụ capture và transport.

Ví dụ: 20ms hoặc 100ms.

**Audio Chunk**

Một nhóm audio frames được sử dụng cho buffering hoặc inference.

**Speech Segment**

Đoạn chứa lời nói được xác định bằng tín hiệu âm thanh và các phương pháp phát hiện điểm kết thúc lời nói.

**Text Segment**

Một câu hoặc đoạn văn có ý nghĩa đối với người đọc.

Bốn khái niệm trên không đồng nhất.

Không được mặc định:

- Một WebSocket message là một audio chunk inference.
- Một audio chunk inference là một câu.
- Một khoảng nghỉ là kết thúc câu.
- Một khoảng nghỉ là đổi người nói.
- VAD có thể hiểu nội dung ngữ nghĩa.

Hệ thống có thể chia nhỏ audio vì giới hạn kỹ thuật nhưng kết quả văn bản vẫn phải liên tục và tự nhiên.

---

## 11. Audio Preprocessing Experiments

Nghiên cứu và benchmark:

- Audio decoding.
- Sample rate conversion.
- Resampling quality.
- Mono conversion.
- PCM conversion.
- Audio normalization.
- Clipping detection.
- Silence handling.
- Noise handling.
- Signal quality.

Kiểm tra đặc biệt:

- Browser thực tế cung cấp sample rate bao nhiêu.
- Audio có thực sự được resample sang 16 kHz không.
- WAV header có khớp với audio data không.
- Có mất audio trong quá trình chuyển đổi không.
- Có khác biệt giữa MP3 upload và microphone capture không.

Không áp dụng noise reduction hoặc aggressive normalization một cách mặc định nếu chưa có benchmark chứng minh lợi ích.

Mỗi preprocessing option cần có khả năng bật/tắt độc lập để thực hiện controlled experiments.

Giữ audio gốc không bị chỉnh sửa.

---

## 12. Audio Segmentation Strategies

Xây dựng hoặc hoàn thiện các chiến lược thử nghiệm sau.

### Strategy A — Fixed-size Chunking

Sử dụng các mốc thời gian cố định.

Ví dụ:

- 5 giây.
- 10 giây.
- 20 giây.
- 30 giây.

Mục đích chủ yếu là đối chứng và nghiên cứu ảnh hưởng của chunk duration.

Không mặc định đây là trải nghiệm người dùng mong muốn.

### Strategy B — Current Adaptive Chunking

Tái hiện chính xác chiến lược hiện tại của lab:

- Target chunk duration.
- Search window.
- Lowest-energy cut hoặc silence detection thực tế.

Đọc source code để xác định hành vi chính xác.

Không đánh đồng phương pháp này với strict fixed-size chunking.

### Strategy C — Silence-based Segmentation

Phát hiện khoảng nghỉ thực tế trong audio.

Nghiên cứu:

- Silence threshold.
- Minimum speech duration.
- Minimum silence duration.
- Maximum segment duration.
- Speech padding.
- Dynamic segmentation.

Không giới hạn việc tìm khoảng nghỉ chỉ quanh một mốc 10 giây.

### Strategy D — VAD-based Segmentation

Nghiên cứu Voice Activity Detection.

Ưu tiên đánh giá Silero VAD hoặc implementation phù hợp với hệ thống hiện tại.

Nghiên cứu:

- Speech probability.
- Speech start.
- Speech end.
- Hangover.
- Pre-roll.
- Post-roll.
- Speech padding.
- False positives.
- False negatives.
- Noise robustness.
- Minimum speech duration.
- Maximum segment duration.

Không xóa audio gốc chỉ vì VAD đánh dấu một đoạn là không có lời nói.

Không cắt mất âm đầu hoặc âm cuối.

### Strategy E — Overlapping Segmentation

Nghiên cứu sử dụng audio overlap để bảo toàn ngữ cảnh tại ranh giới.

Nghiên cứu:

- Left context.
- Right context.
- Overlap duration.
- Timestamp-based merging.
- Token alignment.
- Duplicate suppression.
- Boundary word recovery.

Không sử dụng việc loại bỏ chuỗi ký tự trùng nhau một cách đơn giản nếu có nguy cơ xóa những từ thực sự được nói lặp lại.

### Strategy F — Long-form / Batch Inference

Thử nghiệm audio hoàn chỉnh hoặc các đoạn dài phù hợp với capability của model.

Mục đích:

- Đánh giá chất lượng khi có nhiều ngữ cảnh hơn.
- So sánh với chunk-based inference.
- Phân tích ảnh hưởng của audio duration.
- Xác định memory limitations.

Không ép mọi model xử lý toàn bộ audio 60 phút trong một lần inference nếu không được hỗ trợ.

### Strategy G — Native Streaming

Chỉ triển khai hoặc sử dụng nếu provider thực sự hỗ trợ.

Phân biệt:

- Native streaming inference.
- Buffered streaming.
- Sliding-window inference.
- Repeated partial inference.
- Chunk-based processing.
- Simulated streaming.

Không gọi WebSocket audio transport là native streaming ASR.

### Strategy H — Hybrid Speech Segmentation

Nghiên cứu kết hợp:

- VAD.
- Silence detection.
- Endpoint detection.
- Context preservation.
- Overlapping.
- Maximum segment duration.
- Transcript stabilization.

Mục tiêu là tận dụng ranh giới lời nói tự nhiên nhưng vẫn kiểm soát độ trễ, bộ nhớ và giới hạn model.

Không xác định chiến lược này là tốt nhất trước khi thực nghiệm.

---

# PART VI — TRANSCRIPT QUALITY PIPELINE

## 13. Target Architecture

Hướng tới pipeline có thể thay đổi từng tầng độc lập:

Audio Input

→ Audio Capture/Decoding

→ Audio Persistence

→ Audio Preprocessing

→ Speech Segmentation

→ Speech Recognition Engine

→ Raw ASR Segments

→ Transcript Merging

→ Punctuation

→ Context-aware Text Segmentation

→ Final Transcript

→ Quality Evaluation

Mỗi tầng cần có configuration và implementation identifier để kết quả benchmark có thể tái lập.

Không gộp toàn bộ logic vào provider class hoặc WebSocket handler.

Tuy nhiên, không over-engineer hoặc chia thành quá nhiều microservices.

Giữ FastAPI modular monolith hiện tại nếu đáp ứng được yêu cầu.

---

## 14. Raw Transcript Preservation

Bảo toàn kết quả gốc của AI Engine.

Lưu riêng:

- Raw provider response nếu phù hợp và không chứa secret.
- Raw segment transcript.
- Segment timestamps nếu có.
- Merged raw transcript.
- Formatted transcript.
- Final transcript.
- Human-corrected transcript.
- Reference transcript.

Không ghi đè raw transcript bằng text đã được chỉnh sửa.

Nếu Gemini trả về nội dung đã được chỉnh sửa theo prompt, ghi rõ đó là raw provider output, không nhất thiết là verbatim transcript.

Không sử dụng bản tóm tắt làm bản chép lời.

---

## 15. Transcript Merging

Nghiên cứu và cải thiện:

- Segment ordering.
- Timestamp alignment.
- Boundary handling.
- Duplicate words.
- Missing words.
- Repeated segments.
- Context preservation.
- Partial transcript replacement.
- Final transcript stabilization.

Không tự động xuống dòng chỉ vì kết thúc một inference chunk.

Không coi một segment output là một đoạn văn độc lập nếu nội dung thực tế vẫn đang tiếp diễn.

Cần phân biệt:

- Lặp từ thực sự trong lời nói.
- Lặp từ do audio overlap.
- Lặp đoạn do retry.
- Lặp đoạn do partial transcript updates.

Các phương pháp xử lý phải có test cases riêng.

---

## 16. Punctuation & Natural Text Segmentation

Mục tiêu:

Tạo văn bản dễ đọc mà vẫn bảo toàn nội dung lời nói.

Nghiên cứu:

- Native ASR punctuation.
- Punctuation restoration.
- Sentence boundary detection.
- Context-aware paragraph segmentation.
- Text normalization.
- Vietnamese punctuation.
- Conversational turn formatting.

Có thể đánh giá các hướng:

- Rule-based.
- Model-native punctuation.
- Dedicated punctuation model.
- Context-aware text processing.
- LLM-based formatting nếu phù hợp.

Nếu sử dụng LLM để định dạng văn bản:

- Không được tóm tắt.
- Không được diễn giải lại.
- Không được tự thêm nội dung.
- Không được thay đổi ý nghĩa.
- Phải bảo toàn raw transcript.
- Đo chất lượng trước và sau.
- Ghi nhận các thay đổi từ vựng.
- Chỉ gửi dữ liệu lên cloud khi được cho phép.

Phân biệt:

- Verbatim transcript.
- Readable transcript.

Nếu loại bỏ từ đệm hoặc lắp bắp, phải coi đó là một bước chỉnh sửa riêng có thể bật/tắt.

Không dùng kết quả đã lược bỏ nội dung để làm đẹp chỉ số WER một cách thiếu công bằng.

Việc phân biệt các lượt phát biểu thực sự có thể cần speaker change detection. Không tuyên bố đã phân biệt chính xác lượt người nói chỉ dựa trên dấu câu hoặc khoảng nghỉ.

---

# PART VII — LIVE TRANSCRIPTION

## 17. Live Transcription Requirements

Màn Live Transcription phục vụ trải nghiệm một AI Engine tại một thời điểm.

Người dùng cần có thể:

1. Chọn công nghệ nhận diện.
2. Chọn microphone.
3. Bấm bắt đầu.
4. Nói tiếng Việt tự nhiên.
5. Quan sát văn bản xuất hiện trong quá trình nói.
6. Tạm dừng hoặc tiếp tục.
7. Kết thúc ghi âm.
8. Xem transcript hoàn chỉnh.
9. Nghe lại audio.
10. Sao chép hoặc tải xuống transcript.
11. Lưu bản ghi vào dataset.
12. Đưa bản ghi vào benchmark.

Không yêu cầu người dùng hiểu chunk size, VAD threshold, precision hoặc streaming strategy để sử dụng chức năng.

Các cấu hình chuyên sâu nằm trong Advanced Settings.

### 17.1. Audio Capture

Giữ các cơ chế hiện tại nếu audit xác nhận hoạt động tốt:

- AudioWorklet.
- PCM transport.
- WebSocket.
- Sequence number.
- ACK.
- Reconnection buffer.
- Audio persistence.
- Final audio flushing.

Không capture nhiều microphone streams không cần thiết.

Không mất audio chỉ vì model inference chưa hoàn thành.

Không mất audio khi thay đổi ngôn ngữ.

Giữ cơ chế active recording indicator để người dùng biết microphone đang hoạt động.

### 17.2. Live Recognition Experience

Tập trung vào chất lượng nhận diện.

Không bắt buộc phải xuất hiện từng từ tức thì nếu model không hỗ trợ hoặc nếu điều đó làm giảm chất lượng quá mức.

Tuy nhiên, không mặc định người dùng phải chờ đúng một chu kỳ 10 giây mới thấy kết quả.

Nghiên cứu cơ chế:

- Speech-driven inference.
- Partial transcription.
- Stable partial transcript.
- Endpoint-triggered finalization.
- Dynamic buffering.
- Native streaming nếu được hỗ trợ.

Cho phép từng provider sử dụng inference strategy phù hợp với capability thực tế.

### 17.3. Partial & Final Transcript

Phân biệt trực quan:

- Partial transcript: kết quả tạm thời.
- Final transcript: kết quả đã hoàn thiện.

Partial transcript có thể thay đổi khi có thêm ngữ cảnh.

Không ghi đè sai phần final transcript.

Nếu engine không hỗ trợ partial transcript, hiển thị rõ trạng thái đang xử lý.

Không tạo partial transcript giả.

Khi Stop:

- Dừng capture.
- Flush audio cuối.
- Chờ hoặc xử lý toàn bộ audio đã nhận.
- Hoàn thiện transcript.
- Lưu audio.
- Ghi lại trạng thái thực tế.
- Không thông báo hoàn thành nếu vẫn còn audio chưa được xử lý.

---

# PART VIII — QUALITY BENCHMARK

## 18. Benchmark Is the Core Module

Benchmark là chức năng trung tâm của ứng dụng.

Không chỉ benchmark tốc độ của các AI Model.

Cần benchmark:

1. Recognition Engine.
2. Audio Preprocessing.
3. Audio Segmentation.
4. Decoding Configuration.
5. Context Handling.
6. Transcript Merging.
7. Punctuation.
8. Text Segmentation.
9. Live Recognition Experience.
10. Performance và Cost ở mức thứ cấp.

Cho phép thay đổi từng yếu tố độc lập.

Không chỉ hỗ trợ benchmark một danh sách AI Model.

Mỗi benchmark target có thể là một pipeline configuration khác nhau.

Ví dụ:

- Parakeet CPU + Fixed 10s.
- Parakeet CPU + VAD.
- Parakeet CPU + Silence-based.
- Parakeet GPU + VAD.
- Gemini + Original Prompt.
- Gemini + Improved Pipeline.
- Amazon Transcribe Streaming.
- Tri Duc Legacy Baseline.

---

## 19. Three Benchmark Input Modes

Màn Benchmark bắt buộc hỗ trợ ba chế độ.

### Mode 1 — Live Benchmark

Người dùng ghi âm trực tiếp từ microphone.

Trong quá trình người dùng nói, nhiều AI Engine hoặc pipeline nhận cùng nguồn audio và hiển thị transcript để so sánh.

### Mode 2 — File Benchmark

Người dùng upload MP3/WAV hoặc định dạng audio được hỗ trợ.

Các pipeline nhận cùng audio gốc để thực hiện benchmark có kiểm soát.

Cho phép sử dụng batch, long-form hoặc segmentation strategy tương ứng.

### Mode 3 — Replay Benchmark

Sử dụng một file audio có sẵn nhưng phát dữ liệu theo tốc độ thời gian thực.

Mục đích:

- Tái hiện quá trình ghi âm.
- Kiểm thử live inference.
- Đo độ trễ.
- So sánh transcript updates.
- Tái lập cùng một tình huống hội thoại.
- Kiểm thử từng pipeline độc lập.

Không được nhầm File Benchmark với Replay Benchmark.

File Benchmark có thể xử lý nhanh hơn thời gian thực.

Replay Benchmark mô phỏng audio đến liên tục theo timeline gốc.

---

## 20. Live Benchmark Requirements

Đây là yêu cầu quan trọng.

Tôi không muốn phải sang màn Live Transcription để ghi âm trước rồi mới quay lại Benchmark.

Tôi muốn thực hiện trực tiếp trên màn Benchmark:

1. Chọn Microphone.
2. Chọn các AI Engine hoặc pipeline.
3. Bấm bắt đầu.
4. Nói tiếng Việt tự nhiên.
5. Nhìn các kết quả nhận diện xuất hiện song song.
6. So sánh chất lượng trong lúc nói.
7. Bấm kết thúc.
8. Xem transcript hoàn chỉnh của từng target.
9. Đối chiếu với reference transcript.
10. Lưu hoặc xuất kết quả.

### 20.1. Single Audio Source

Chỉ mở một microphone stream.

Architecture:

Microphone

→ Shared Audio Capture

→ Audio Persistence

→ Audio Distribution

→ Independent Benchmark Targets

Mỗi target nhận cùng dữ liệu audio gốc.

Các khác biệt preprocessing hoặc segmentation phải được xác định rõ trong configuration của từng target.

Không yêu cầu người dùng đọc lại cùng một nội dung nhiều lần để so sánh.

### 20.2. Independent Targets

Mỗi target cần có:

- Unique identifier.
- Provider.
- Model.
- Device.
- Preprocessing configuration.
- Segmentation strategy.
- Inference strategy.
- Post-processing configuration.
- Independent status.
- Independent transcript.
- Independent metrics.
- Independent error handling.

Lỗi của một provider không được làm dừng toàn bộ quá trình ghi âm hoặc làm mất kết quả của provider khác.

Các target không đủ điều kiện chạy phải được đánh dấu rõ.

### 20.3. Parallel Transcript Display

Hiển thị các kết quả song song trên UI.

Ví dụ:

Parakeet | Gemini | Amazon Transcribe | Legacy

Mỗi target hiển thị:

- Tên công nghệ.
- Trạng thái.
- Partial transcript nếu có.
- Final transcript.
- Thời lượng audio đã xử lý.
- Độ trễ hoặc trạng thái đang chờ nếu phù hợp.

Không hiển thị tất cả technical metrics trong lúc người dùng nói.

Ưu tiên readability và khả năng quan sát nội dung nhận diện.

Cho phép:

- Mở rộng một transcript.
- Thu gọn target.
- Copy.
- Xem audio timeline.
- So sánh sau khi Stop.

### 20.4. Resource Management

Live Benchmark có thể tạo tranh chấp CPU/GPU nếu nhiều local models cùng inference.

Audit worker architecture hiện tại.

Theo báo cáo trước đó, lab đang sử dụng một inference worker chung.

Nghiên cứu các phương án:

- Independent target queues.
- Resource-aware scheduling.
- Bounded queues.
- Shared model instance nếu tương thích.
- CPU worker allocation.
- GPU resource isolation.
- Provider-specific workers.
- Deferred processing khi thiếu tài nguyên.

Không tự động load tất cả model vào GPU 4 GB.

Không để một target chậm làm mất audio của target khác.

Nếu không thể chạy một target realtime:

- Thông báo rõ.
- Hiển thị trạng thái xử lý chậm hoặc đang chờ.
- Bảo toàn audio.
- Cho phép tiếp tục xử lý sau.
- Không gọi kết quả đó là realtime nếu thực tế không đáp ứng.

Không tạo kiến trúc concurrency phức tạp vượt quá nhu cầu hoặc tài nguyên máy.

### 20.5. Cloud Consent

Trước khi bắt đầu Live Benchmark có cloud provider:

- Hiển thị rõ provider nào sẽ nhận audio.
- Thông báo dữ liệu sẽ được gửi ra bên ngoài.
- Hiển thị chi phí có thể phát sinh.
- Yêu cầu xác nhận rõ ràng.

Không tự động gửi audio tới Gemini hoặc AWS.

Không tự động fallback từ local sang cloud.

Khi chạy lại benchmark có cloud provider, tiếp tục yêu cầu xác nhận nếu có phát sinh request mới.

### 20.6. Live Benchmark Accuracy

Trong quá trình live, không tự động hiển thị độ chính xác khi chưa có reference transcript.

Sau khi Stop:

- Cho phép nhập reference transcript.
- Cho phép sử dụng reference đã có nếu đúng với audio.
- Cho phép người dùng nghe lại và xác minh nội dung.
- Tính WER/CER.
- So sánh nội dung bị thiếu, sai hoặc thêm.
- So sánh dấu câu và ngắt đoạn.
- Lưu recording vào dataset.

Không dùng transcript của một model bất kỳ làm reference mặc định cho các model khác.

---

## 21. Controlled Benchmark

Xây dựng benchmark matrix tách riêng từng biến số.

### Experiment Group A — AI Engine

Giữ cùng:

- Audio source.
- Reference transcript.
- Điều kiện preprocessing phù hợp.
- Segmentation strategy tương đương nếu capability cho phép.
- Evaluation normalization.

Thay đổi:

- Recognition Engine.

Mục đích: đánh giá khác biệt chất lượng giữa các AI Engine.

### Experiment Group B — Audio Segmentation

Giữ cùng:

- Audio.
- Model.
- Model version.
- Device.
- Precision.
- Decoding configuration.

Thay đổi:

- Fixed-size.
- Current adaptive.
- Silence-based.
- VAD-based.
- Overlap.
- Long-form.

Mục đích: xác định ảnh hưởng của audio segmentation.

### Experiment Group C — Preprocessing

Giữ cùng model và inference strategy.

Thay đổi:

- Resampling.
- Normalization.
- Noise processing.
- Audio conversion.

Mục đích: xác định preprocessing nào thực sự cải thiện chất lượng.

### Experiment Group D — Transcript Merging

Giữ cùng audio và raw segment outputs nếu có thể.

Thay đổi:

- Original concatenation.
- Timestamp-based merging.
- Overlap-aware merging.
- Context-aware merging.

Mục đích: xác định lỗi mất từ, lặp từ hoặc sai thứ tự.

### Experiment Group E — Text Processing

So sánh:

- Raw provider output.
- Merged raw transcript.
- Punctuation restoration.
- Formatted transcript.
- Context-aware segmentation.

Đánh giá riêng chất lượng nhận diện và khả năng trình bày văn bản.

### Experiment Group F — Live Recognition

So sánh:

- Current live strategy.
- Speech-driven strategy.
- VAD endpointing.
- Buffered partial inference.
- Native streaming nếu được hỗ trợ.

Đánh giá final transcript quality trước.

Sau đó đánh giá latency, stability và resource usage.

### Experiment Group G — Legacy Comparison

So sánh:

- Tri Duc Legacy Baseline.
- Improved Gemini Pipeline.
- Parakeet Fixed.
- Parakeet Improved.
- Amazon Transcribe.

Mục tiêu: xác định mức độ cải thiện so với hệ thống hiện tại.

Nếu thiếu Legacy source hoặc Gemini credentials, đánh dấu BLOCKED.

Không tạo kết quả giả.

---

# PART IX — QUALITY EVALUATION

## 22. Primary Metrics

### Word Error Rate — WER

WER = (Substitutions + Deletions + Insertions) / Number of reference tokens

Giải thích rõ cách tokenization.

Đối với tiếng Việt, whitespace-separated tokens không hoàn toàn tương đương lexical words.

Phải ghi rõ quy ước được sử dụng.

WER có thể lớn hơn 100%.

Không chuyển trực tiếp WER thành accuracy bằng công thức 100% - WER.

### Character Error Rate — CER

Đánh giá mức độ sai lệch ký tự.

Cần thống nhất:

- Unicode normalization.
- Whitespace handling.
- Punctuation handling.
- Vietnamese diacritics.

Không loại bỏ dấu tiếng Việt trong primary recognition evaluation.

### Substitution

Nội dung được nhận diện thành từ hoặc token khác.

### Deletion

Nội dung có trong reference nhưng bị bỏ sót.

### Insertion

Nội dung xuất hiện trong transcript nhưng không có trong reference.

### Transcript Completeness

Đánh giá mức độ bảo toàn nội dung.

Đặc biệt quan tâm:

- Từ bị mất.
- Câu bị mất.
- Nội dung ở đầu/cuối recording.
- Nội dung ở ranh giới segment.
- Nội dung bị lược bỏ do prompt.

### Hallucination Analysis

Phân tích các trường hợp AI sinh nội dung không có trong audio.

Không mặc định mọi insertion là hallucination.

Cần kết hợp automated alignment và manual review.

---

## 23. Readability Evaluation

WER/CER không đủ để đánh giá văn bản dễ đọc.

Cần đánh giá bổ sung:

- Punctuation correctness.
- Sentence boundary correctness.
- Paragraph segmentation.
- Context preservation.
- Readability.
- Semantic preservation.

Khi có reference annotations phù hợp, có thể sử dụng:

- Punctuation precision.
- Punctuation recall.
- Punctuation F1.
- Sentence boundary precision/recall/F1.
- Segmentation agreement.

Định nghĩa rõ cách căn chỉnh và cách tính.

Nếu chưa có reference annotations thì đánh dấu chưa thể tự động tính.

Không bịa readability score.

Có thể bổ sung manual review rubric.

Ví dụ:

- Nội dung có đầy đủ không?
- Dấu câu có phù hợp không?
- Câu văn có bị cắt ngang không?
- Có thay đổi ý nghĩa không?
- Có bỏ sót lời phát biểu không?
- Đoạn văn có tự nhiên không?

Đánh giá riêng verbatim transcript và readable transcript.

---

## 24. Secondary Metrics

Tiếp tục bảo toàn các metrics đã có:

- Inference time.
- End-to-end processing time.
- RTF.
- Time to first transcript.
- Partial update interval.
- Finalization latency.
- Transcript stability.
- CPU utilization.
- RAM usage.
- GPU utilization.
- VRAM usage.
- Audio backlog.
- Throughput.
- API requests.
- API cost.
- Infrastructure estimate.

Các metrics này xuất hiện trong Technical Details hoặc vùng so sánh bổ sung.

Không để chúng lấn át chất lượng transcript.

Phân biệt:

- Live concurrent performance.
- Independent performance.
- Batch processing performance.
- Replay performance.
- Cold start.
- Warm inference.

Không dùng kết quả nhiều engine chạy đồng thời để kết luận hiệu năng độc lập của từng engine.

---

## 25. Fair Evaluation Rules

Mỗi benchmark run cần lưu:

- Audio identifier.
- Audio hash.
- Reference transcript version.
- Provider.
- Model version.
- Runtime version.
- Device.
- Precision.
- Preprocessing.
- Segmentation strategy.
- Decoding configuration.
- Prompt nếu có.
- Context configuration.
- Transcript merging strategy.
- Normalization rules.
- Evaluation version.
- Timestamp.
- Hardware information.
- Execution mode.

Sử dụng cùng audio và cùng reference khi so sánh.

Không đánh đồng:

- Read speech và spontaneous conversation.
- Một người nói và nhiều người nói.
- Audio sạch và audio ồn.
- Short sentences và long-form conversation.
- Local inference và cloud inference.
- Native streaming và chunk-based inference.

Không xếp hạng model nếu dữ liệu thử nghiệm không công bằng.

Phân tích nguy cơ training/test data leakage.

Kết quả PhoWhisper WER 0,64% trước đó không được sử dụng để tuyên bố model tốt nhất khi chưa loại trừ khả năng trùng dữ liệu training.

Các kết quả trước đây như:

- Parakeet WER 5,76%.
- Fixed chunk WER 11,58%.
- Silence-based WER 7,84%.

Phải được đối chiếu với benchmark configurations và dataset tương ứng trước khi sử dụng.

Không đánh đồng strict fixed chunk với adaptive chunk đang sử dụng trên màn Live.

---

# PART X — TEST DATASETS

## 26. Test Dataset Management

Bổ sung màn hình:

- Bộ dữ liệu kiểm thử.
- Test Datasets.

Mục đích:

Quản lý các audio samples có thể tái sử dụng để thực hiện benchmark có kiểm soát.

Không cần xây dựng một hệ thống dataset management enterprise phức tạp.

Ưu tiên filesystem và metadata theo kiến trúc hiện tại.

### Dataset Categories

- Đọc văn bản tiếng Việt.
- Nói chuyện tự nhiên.
- Hội thoại hai người.
- Hội thoại nhiều người.
- Thảo luận.
- Giọng miền Bắc.
- Giọng miền Trung.
- Giọng miền Nam.
- Vietnamese-English code-switching.
- Audio có tiếng ồn.
- Audio có khoảng im lặng.
- Audio có nói chồng lên nhau.
- Audio chứa tên riêng.
- Audio chứa thuật ngữ chuyên ngành.
- Audio dài 30–60 phút.

Không yêu cầu có ngay đầy đủ mọi loại nếu chưa có nguồn dữ liệu phù hợp.

Phân biệt dataset đã có và dataset cần thu thập.

### Dataset Metadata

Mỗi sample nên có:

- ID.
- Name.
- Description.
- Original audio.
- Audio hash.
- Duration.
- Format.
- Sample rate.
- Channels.
- Language.
- Accent nếu đã biết.
- Recording conditions.
- Speaker count nếu đã biết.
- Dataset category.
- Source.
- License hoặc consent.
- Reference transcript.
- Reference verification status.
- Annotation version.
- Notes.

Không suy đoán các metadata chưa biết.

### Reference Transcript

Cho phép:

- Nhập reference thủ công.
- Upload reference.
- Chỉnh sửa reference.
- Nghe lại audio khi xác minh.
- Lưu version.
- Đánh dấu đã xác minh.
- Sử dụng reference trong benchmark.

AI-generated transcript chỉ được coi là reference draft.

Không coi đó là ground truth nếu chưa được kiểm tra.

Không ghi đè reference khi benchmark lại.

### Dataset Privacy

Không tự động thu thập hoặc tải dữ liệu học sinh từ nguồn không được phép.

Dữ liệu hội thoại thực tế phải có quyền sử dụng phù hợp.

Không gửi recordings lên cloud nếu chưa được cho phép.

Các hạn chế pháp lý và điều khoản cloud provider phải được kiểm chứng từ nguồn chính thức trước khi đề xuất triển khai thực tế.

---

# PART XI — USER INTERFACE

## 27. Global UI/UX Direction

Giữ các cải tiến V2 có giá trị.

Thiết kế:

- Professional.
- Friendly.
- Desktop-first.
- Responsive.
- Accessible.
- Minimal.
- Clear information hierarchy.

Không sử dụng:

- Gradient.
- Glow effects.
- Glassmorphism.
- Quá nhiều cards.
- Bo góc lớn.
- Oversized headings.
- Icon trang trí kiểu AI.
- Quá nhiều badges.
- Quá nhiều charts không cần thiết.

Chỉ sử dụng Lucide Icons.

Không yêu cầu End User hiểu toàn bộ thuật ngữ AI.

Ưu tiên:

- Audio.
- Transcript.
- Recognition quality.
- So sánh kết quả.
- Error analysis.

Các metrics kỹ thuật nằm trong phần mở rộng.

---

## 28. Overview

Đơn giản hóa Overview.

Hiển thị:

- Ứng dụng đang phục vụ mục đích gì?
- Công nghệ nhận diện nào đã sẵn sàng?
- Công nghệ nào cần cấu hình?
- Các benchmark gần đây.
- Các datasets hiện có.
- Kết quả chất lượng đã được đo thực tế.

Primary actions:

- Bắt đầu nhận diện trực tiếp.
- Tải lên audio.
- Bắt đầu benchmark.
- Xem datasets.

Không dùng Overview như một dashboard giám sát toàn bộ phần cứng.

Không hiển thị fake metrics.

---

## 29. Live Transcription Screen

Tập trung vào hai vùng chính:

### Recording Controls

- Provider/model selection.
- Microphone selection.
- Start.
- Pause.
- Resume.
- Stop.
- Recording timer.
- Audio level.
- Recording status.

### Transcript

- Partial transcript.
- Final transcript.
- Natural text segmentation.
- Processing status.
- Audio playback sau khi Stop.
- Copy/export.
- Save to dataset.
- Open benchmark.

Advanced Settings:

- Device.
- Precision.
- Segmentation strategy.
- VAD configuration.
- Context.
- Partial transcript configuration.
- Các thông số kỹ thuật phù hợp.

Không để các advanced settings chiếm diện tích chính.

---

## 30. File Transcription Screen

Luồng:

Chọn audio

→ Chọn recognition engine

→ Chọn hoặc sử dụng pipeline mặc định

→ Nhận diện

→ Xem transcript

Hiển thị:

- Audio player.
- Transcript.
- Raw/Formatted comparison nếu có.
- Natural text segmentation.
- Processing status.
- Export.
- Add to dataset.
- Benchmark this audio.

Ưu tiên nội dung nhận diện hơn hệ thống metrics.

---

## 31. Quality Benchmark Screen

Đây là màn hình trung tâm của project.

### Step 1 — Input

Ba lựa chọn:

- Microphone trực tiếp.
- File ghi âm.
- Replay audio.

Cho phép chọn từ Test Datasets.

### Step 2 — Benchmark Targets

Cho phép thêm nhiều targets.

Mỗi target có thể khác nhau về:

- Engine.
- Model.
- Device.
- Preprocessing.
- Segmentation.
- Decoding.
- Post-processing.

Cung cấp các presets dễ sử dụng.

Ví dụ:

- Legacy comparison.
- Compare AI Engines.
- Compare segmentation.
- Compare live recognition.
- Compare CPU/GPU.

Không buộc người dùng tạo configuration thủ công cho mọi benchmark.

### Step 3 — Execution

Nếu Live:

- Ghi âm trực tiếp ngay trên màn Benchmark.
- Hiển thị transcript song song trong quá trình nói.

Nếu File:

- Hiển thị tiến độ từng target.

Nếu Replay:

- Hiển thị audio timeline và transcript updates.

### Step 4 — Results

Ưu tiên:

- WER.
- CER.
- Missing content.
- Incorrect content.
- Extra content.
- Punctuation.
- Sentence boundaries.
- Transcript completeness.
- Side-by-side transcript comparison.

### Step 5 — Error Analysis

Đối chiếu:

- Reference transcript.
- Recognized transcript.
- Formatted transcript.

Highlight:

- Substitutions.
- Deletions.
- Insertions.
- Duplicate content nếu xác định được.

Cho phép nghe audio tương ứng với đoạn văn bản nếu có timestamps đáng tin cậy.

Không tạo timestamps giả nếu engine không cung cấp hoặc không thể căn chỉnh.

### Step 6 — Technical Details

Hiển thị:

- RTF.
- CPU/GPU.
- RAM/VRAM.
- Latency.
- Inference time.
- Throughput.
- Cost.
- Raw configurations.
- Technical logs.

### Step 7 — Export

Hỗ trợ:

- TXT.
- JSON.
- CSV.
- Markdown report.

Báo cáo cần ghi rõ dataset, configuration, metrics và limitations.

---

## 32. Benchmark History

Hiển thị:

- Benchmark name.
- Input source.
- Audio duration.
- Dataset.
- Benchmark mode.
- Selected targets.
- Execution date.
- Quality results.
- Status.

Cho phép:

- Xem lại.
- So sánh với run khác nếu tương thích.
- Rerun.
- Export.
- Xóa theo yêu cầu có xác nhận.

Không tự động xóa interrupted runs hoặc failed runs.

Rerun phải giữ được original configuration.

Nếu rerun thất bại, không được xóa run gốc.

---

# PART XII — KNOWLEDGE & GUIDANCE

## 33. Preserve AI Knowledge Center

Giữ AI Knowledge Center V2.

Không cần xóa 12 chương kiến thức đã được nghiên cứu.

Tuy nhiên, tổ chức lại để kiến thức liên quan Speech to Text được ưu tiên.

Các chủ đề cần làm nổi bật:

- Vietnamese ASR.
- Parakeet.
- Gemini Audio.
- Amazon Transcribe.
- Whisper/PhoWhisper.
- Audio preprocessing.
- Audio segmentation.
- VAD.
- Endpointing.
- CTC.
- Streaming inference.
- Buffered inference.
- Transcript merging.
- Punctuation.
- WER/CER.
- Dataset design.
- Quality benchmark.
- Live benchmark.

Các kiến thức TTS, Polly, Bedrock và Summarization có thể chuyển sang nhóm Additional Knowledge hoặc nội dung tham khảo.

Không cần dành navigation chính của application cho các chức năng này.

### Update Knowledge Content

Nghiên cứu thêm:

- Audio segmentation và text segmentation khác nhau thế nào.
- Vì sao inference chunk không phải một câu.
- Vì sao VAD không hiểu ngữ nghĩa.
- Endpoint detection.
- Partial và final transcript.
- Transcript stabilization.
- Word boundary errors.
- Vietnamese tokenization.
- Fair benchmarking.
- Conversational speech recognition.

Bắt buộc web research và official references.

Mỗi bài cập nhật phải ghi rõ nguồn, ngày kiểm chứng và giới hạn áp dụng.

Không chỉ lặp lại nội dung cũ.

---

## 34. Update User Guide

Cập nhật User Guide theo phạm vi mới.

Bao gồm:

- Getting Started.
- Live Transcription.
- File Transcription.
- Live Benchmark.
- File Benchmark.
- Replay Benchmark.
- Test Datasets.
- Reference Transcript.
- Quality Metrics.
- Transcript Comparison.
- Provider Setup.
- FAQ.
- Troubleshooting.

Hướng dẫn rõ:

- Benchmark đang đo điều gì?
- Vì sao cần cùng audio?
- Vì sao cần reference transcript?
- Vì sao không thể kết luận bằng một file audio?
- WER/CER có ý nghĩa gì?
- Vì sao audio chunk khác text segment?
- Làm thế nào để đọc kết quả?
- Làm thế nào để tái lập một benchmark?

Không yêu cầu người dùng có kiến thức AI trước khi sử dụng lab.

Giữ song ngữ tiếng Việt và tiếng Anh.

---

## 35. Internationalization

Bảo toàn hệ thống Vue I18n hiện tại.

- Vietnamese mặc định.
- English.
- Language switcher.
- Locale persistence.
- No reload.
- No state loss.

Toàn bộ chức năng mới phải có đủ cả hai ngôn ngữ.

Không để raw translation keys.

Không thay đổi ngôn ngữ recognition khi người dùng đổi UI language.

Không tự động dịch transcript.

Cập nhật translation coverage tests.

---

# PART XIII — TECHNICAL IMPLEMENTATION

## 36. Architecture Constraints

Giữ technology stack hiện tại.

### Backend

- Python.
- FastAPI.
- Existing AI runtimes.
- Existing provider integrations.
- Existing filesystem storage.
- Existing benchmark infrastructure.

### Frontend

- Vue 3.
- TypeScript.
- Existing UI component library.
- Existing Pinia stores nếu có.
- Vue I18n.
- Lucide Icons.

Không bổ sung database, Redis, Kafka, Kubernetes hoặc microservices nếu không có nhu cầu thực tế.

Không rebuild toàn bộ app.

Tái sử dụng shared modules.

Đặc biệt:

Live Transcription và Live Benchmark phải tái sử dụng chung audio capture pipeline.

Không tạo hai implementation microphone capture độc lập.

### Suggested Modules

- Audio capture.
- Audio preprocessing.
- Segmentation strategies.
- Provider adapters.
- Transcript processing.
- Quality evaluation.
- Benchmark execution.
- Dataset management.
- Recording persistence.
- Shared monitoring.

Đây là logical modules, không bắt buộc tạo nhiều service riêng.

Audit cấu trúc hiện tại trước khi refactor.

---

## 37. Environment Setup

Development environment sử dụng Windows.

Project:

`D:\FPT_HocTap\ai-benchmark`

Theo báo cáo hiện tại:

- Python 3.11 virtual environment.
- PyTorch 2.8.
- CUDA runtime 12.6.
- NeMo 2.6.2.
- NVIDIA RTX 3050 Ti 4 GB.
- AMD Ryzen 7 5800H.
- AI model caches trên ổ D:.

Kiểm tra lại cấu hình thực tế.

Nếu thiếu development tools:

- Chủ động cài phiên bản tương thích.
- Ưu tiên cài global trên ổ D: nếu được hỗ trợ.
- Giữ Python dependencies trong virtual environment riêng.
- Giữ model weights và caches trên ổ D:.

Không cài lại các runtime đang hoạt động ổn định.

Không tự nâng cấp NVIDIA Driver, CUDA, PyTorch hoặc NeMo nếu không cần thiết.

Không ghi đè PATH.

Không làm mất dữ liệu.

Không tự restart Windows.

Nếu project chưa có Git, tạo cơ chế snapshot hoặc backup source trong thư mục ổ D: có thể truy cập lâu dài trước khi refactor.

Không chỉ lưu bản backup trong scratchpad tạm thời của agent.

---

# PART XIV — RESEARCH & VALIDATION

## 38. Research Deliverables

Trước khi implementation lớn, tạo tài liệu:

`docs/STT_QUALITY_RESEARCH.md`

Bao gồm:

- Problem statement.
- Current pipeline.
- Root cause hypotheses.
- Audio preprocessing research.
- Audio segmentation research.
- VAD research.
- Streaming research.
- Transcript merging research.
- Punctuation research.
- Quality evaluation research.
- Provider capability matrix.
- Official references.
- Known limitations.

Không coi giả thuyết là nguyên nhân đã được chứng minh.

Tạo thêm:

`docs/STT_QUALITY_EXPERIMENT_PLAN.md`

Mỗi experiment có:

- Experiment ID.
- Hypothesis.
- Input dataset.
- Baseline.
- Variable being changed.
- Controlled variables.
- Expected outcome.
- Actual outcome.
- Evaluation method.
- Limitations.

Mục tiêu là Experiment-driven Development.

Không chỉ phát triển chức năng rồi chạy thử một vài audio ngẫu nhiên.

---

## 39. Testing Strategy

### Unit Tests

Tối thiểu kiểm thử:

- Audio conversion.
- Sample rate validation.
- Audio segmentation.
- Silence detection.
- VAD boundary handling.
- Audio padding.
- Overlap.
- Transcript merging.
- Duplicate suppression.
- Partial transcript replacement.
- Final transcript preservation.
- WER.
- CER.
- Error alignment.
- Reference management.
- Dataset metadata.
- Benchmark configurations.
- Locale formatting.
- Resource scheduling.

### Integration Tests

Kiểm thử:

- Parakeet actual inference.
- MP3/WAV processing.
- Live audio transport.
- Replay.
- Multiple benchmark targets.
- Audio persistence.
- Dataset loading.
- Benchmark report.
- Failed provider isolation.
- Cancellation.
- Missing credentials.
- Resource limitations.
- Final audio flushing.

Cloud integration chỉ được gọi thật khi có credentials và được cho phép phát sinh request.

Không đánh dấu cloud test PASS bằng mock.

### E2E Tests

Tối thiểu:

1. Live Transcription với audio tiếng Việt và Parakeet thật.
2. File Transcription MP3.
3. Live Benchmark trên màn Benchmark.
4. Một microphone source phân phối nhiều targets tương thích.
5. Side-by-side transcript updates.
6. Replay Benchmark.
7. File Benchmark.
8. Dataset creation.
9. Reference transcript management.
10. WER/CER calculation.
11. Transcript comparison.
12. Stop và finalization.
13. Provider failure isolation.
14. Cloud consent.
15. Missing credentials.
16. Language switching trong recording.
17. Navigation trong recording.
18. Benchmark rerun.
19. Benchmark cancellation.
20. Export.

Sử dụng fake microphone fed with real audio cho automated tests khi phù hợp.

Ghi rõ đây là fake microphone input, không phải mock AI inference.

Ngoài automated tests, hướng dẫn người dùng xác minh bằng microphone thật.

Không tuyên bố microphone thật đã được kiểm thử nếu agent chỉ sử dụng fake microphone.

---

## 40. Regression Protection

Bảo toàn các chức năng hiện tại đang hoạt động:

- Parakeet CPU.
- Parakeet GPU.
- File transcription.
- Live recording.
- Audio storage.
- Benchmark.
- Benchmark history.
- Model load/unload.
- Cancellation.
- i18n.
- User Guide.
- Knowledge Center.
- Existing datasets.
- Existing benchmark results.

Chạy lại toàn bộ regression tests phù hợp.

Các test liên quan module đã deferred phải được cập nhật trạng thái và lý do.

Không xóa test chỉ để đạt số lượng PASS.

Không làm mất dữ liệu cũ khi đổi schema.

---

## 41. Visual Review

Trực tiếp chạy Backend và Frontend.

Mở ứng dụng trên browser.

Kiểm tra:

- Toàn bộ navigation mới.
- Live Transcription.
- File Transcription.
- Quality Benchmark.
- Live Benchmark.
- Replay Benchmark.
- Test Datasets.
- Transcript comparison.
- Error highlighting.
- Knowledge Center.
- User Guide.
- Settings.
- Vietnamese locale.
- English locale.
- Desktop.
- Mobile.

Kiểm tra:

- Overflow.
- Layout.
- Alignment.
- Typography.
- Spacing.
- Readability.
- Console errors.
- Loading states.
- Empty states.
- Error states.
- Recording states.

Không chỉ đánh giá UI bằng code.

Chụp screenshots và sửa các vấn đề phát hiện được.

---

# PART XV — IMPLEMENTATION PHASES

## 42. Execution Order

### Phase 0 — Audit, Backup & Scope Alignment

- Audit source code.
- Xác minh baseline.
- Backup dữ liệu và source.
- Xác định tính năng giữ lại.
- Xác định tính năng deferred.
- Research official sources.
- Create implementation plan.

### Phase 1 — Quality Evaluation Foundation

- Chuẩn hóa raw transcript.
- Chuẩn hóa reference transcript.
- Cải thiện WER/CER evaluation.
- Error alignment.
- Quality result schema.
- Benchmark reproducibility.

### Phase 2 — Test Datasets

- Dataset storage.
- Audio management.
- Reference management.
- Dataset metadata.
- Dataset selection.
- Benchmark integration.

### Phase 3 — Audio Processing Research

- Current adaptive strategy audit.
- Preprocessing experiments.
- Fixed baseline.
- Silence-based.
- VAD-based.
- Overlapping.
- Long-form.
- Endpointing.

### Phase 4 — Transcript Quality Improvement

- Transcript merging.
- Boundary error handling.
- Partial/final transcript.
- Punctuation.
- Natural text segmentation.
- Raw/formatted preservation.

### Phase 5 — Benchmark Refactor

- Pipeline-based targets.
- Controlled experiments.
- File Benchmark.
- Replay Benchmark.
- Quality comparison.
- Error analysis.
- Technical Details.

### Phase 6 — Live Benchmark

- Shared audio capture.
- Multi-target audio distribution.
- Independent target execution.
- Parallel transcript display.
- Resource-aware scheduling.
- Cloud consent.
- Recording persistence.
- Finalization.

### Phase 7 — Live Transcription Improvement

- Speech-driven recognition.
- Improved transcript presentation.
- Provider-specific strategies.
- Quality-first live experience.
- End-to-end validation.

### Phase 8 — Legacy Baseline

Khi source code Trí Đức được cung cấp:

- Audit trực tiếp.
- Extract original behavior.
- Reproduce baseline.
- Verify limitations.
- Integrate into benchmark.
- Run comparison nếu có Gemini credentials.

Nếu chưa có source code, đánh dấu BLOCKED và không dừng các phase khác.

### Phase 9 — UI/UX & Knowledge Update

- Simplify navigation.
- Hide deferred features.
- Improve benchmark screens.
- Update User Guide.
- Update Knowledge Center.
- Update i18n.

### Phase 10 — Final Validation

- Unit tests.
- Integration tests.
- E2E tests.
- Actual Parakeet inference.
- Actual local benchmarks.
- Browser visual review.
- Documentation.
- Final report.

---

# PART XVI — DOCUMENTATION

## 43. Deliverables

Tạo hoặc cập nhật:

- `README.md`
- `docs/IMPLEMENTATION_PLAN_V3.md`
- `docs/STT_QUALITY_RESEARCH.md`
- `docs/STT_QUALITY_EXPERIMENT_PLAN.md`
- `docs/AUDIO_PROCESSING_DESIGN.md`
- `docs/TRANSCRIPT_PROCESSING_DESIGN.md`
- `docs/LIVE_BENCHMARK_DESIGN.md`
- `docs/DATASET_GUIDE.md`
- `docs/PROVIDER_CAPABILITY_MATRIX.md`
- `docs/TRIDUC_LEGACY_BASELINE.md`
- `docs/TRIDUC_BENCHMARK_MATRIX.md`
- `docs/BENCHMARK_REPORT.md`
- `docs/TEST_REPORT.md`
- `docs/UX_IMPROVEMENT_REPORT.md`
- `docs/USER_GUIDE_VI.md`
- `docs/USER_GUIDE_EN.md`
- `docs/FEATURE_SCOPE_V3.md`

Có thể gộp các tài liệu liên quan để tránh trùng lặp.

Không tạo tài liệu dài chỉ để tăng số lượng.

Mỗi tài liệu phải có giá trị sử dụng thực tế.

---

# PART XVII — ACCEPTANCE CRITERIA

## 44. Definition of Done

### Scope

- Ứng dụng tập trung Speech to Text.
- Các tính năng AI không liên quan đã được tạm ẩn.
- Không mất source code hoặc dữ liệu có giá trị.
- Navigation đơn giản hơn.

### Recognition Quality

- Có nhiều phương pháp audio segmentation để benchmark.
- Không bắt buộc phân đoạn văn bản theo chunk duration.
- Raw transcript được bảo toàn.
- Có transcript merging phù hợp.
- Có punctuation/text segmentation evaluation.
- Có WER/CER.
- Có error analysis.
- Có khả năng đánh giá nội dung bị thiếu, sai hoặc thêm.

### Live Transcription

- Sử dụng microphone trực tiếp.
- Hiển thị văn bản trong quá trình nói.
- Có partial/final transcript nếu provider hỗ trợ.
- Không mất audio khi Stop.
- Không có fake transcript.
- Không tự động xuống dòng sau mỗi chunk.

### Quality Benchmark

- Hỗ trợ microphone trực tiếp ngay trong màn Benchmark.
- Hỗ trợ file MP3/WAV.
- Hỗ trợ replay audio.
- Chỉ thu âm một lần.
- Phân phối cùng audio gốc cho các targets.
- Hiển thị kết quả song song.
- Hỗ trợ pipeline configurations.
- Có reference transcript.
- Có transcript comparison.
- Có reproducible results.
- Có export.

### Datasets

- Quản lý audio samples.
- Quản lý reference transcripts.
- Metadata phù hợp.
- Reference versioning hoặc cơ chế bảo toàn tương đương.
- Không dùng unverified AI transcript làm ground truth.

### Legacy Baseline

- Được tái hiện từ source code thực tế khi source có sẵn.
- Có provenance và limitations.
- Không sửa project Trí Đức.
- Không tự tạo baseline giả khi thiếu source.

### UI/UX

- Đơn giản.
- Friendly.
- Dễ hiểu.
- Quality-first.
- Responsive.
- Vietnamese/English.
- User Guide hoạt động.
- Knowledge Center được bảo toàn và cập nhật.

### Testing

- Tests chạy thật.
- Parakeet inference chạy thật.
- Benchmark local được kiểm chứng.
- Cloud tests chưa chạy được đánh dấu đúng trạng thái.
- Không bịa metrics.
- Không xóa dữ liệu benchmark để che lỗi.

Không bắt buộc kết luận VAD hoặc Parakeet tốt nhất để đánh dấu implementation hoàn thành.

Nếu thí nghiệm cho thấy một phương pháp không cải thiện chất lượng, phải báo cáo kết quả đó trung thực.

---

## 45. Final Report

Sau khi hoàn thành, báo cáo:

1. Những sai lệch trong implementation trước đây.
2. Phạm vi mới của project.
3. Những tính năng giữ lại.
4. Những tính năng deferred.
5. Audio processing architecture.
6. Transcript processing architecture.
7. Live Transcription architecture.
8. Live Benchmark architecture.
9. Dataset implementation.
10. Benchmark configurations.
11. Recognition quality results.
12. Punctuation và segmentation results nếu đủ dữ liệu.
13. Performance metrics.
14. Các thí nghiệm đã thực hiện.
15. Các giả thuyết được xác nhận hoặc bác bỏ.
16. Các findings quan trọng.
17. Regression test results.
18. Visual review.
19. Files changed.
20. Remaining issues.
21. Blockers.
22. Architectural decisions.
23. URL Frontend.
24. URL Backend.

Phân biệt rõ:

- COMPLETED.
- VERIFIED.
- NOT VERIFIED.
- BLOCKED.
- FAILED.
- DEFERRED.

Không sử dụng số lượng test PASS thay cho bằng chứng chất lượng nhận diện được cải thiện.

---

## 46. Execution Instructions

Bắt đầu bằng audit, nghiên cứu và xây dựng implementation plan.

Sau đó thực hiện theo từng phase.

Không rebuild project.

Không mở rộng scope sang các tính năng AI không cần thiết.

Không phát triển Summarization hoặc TTS trong giai đoạn hiện tại.

Không quyết định trước AI Engine nào tốt nhất.

Không mặc định chunk duration 10 giây là cơ sở của mọi phương pháp nhận diện.

Không đánh đồng audio segmentation với text segmentation.

Không đánh đồng WebSocket transport với native streaming inference.

Không tối ưu performance trước khi hiểu rõ recognition quality.

Không tạo thêm abstraction phức tạp nếu implementation hiện tại có thể tái sử dụng.

Không tự ý gửi dữ liệu lên cloud.

Không tự ý xóa benchmark history, recordings hoặc models.

Không sao chép secrets từ source code Trí Đức.

Không sửa source code Trí Đức.

Nếu thiếu credentials, dataset thực tế hoặc Legacy source, ghi rõ blocker và tiếp tục các phần có thể thực hiện.

Bắt buộc web search và kiểm chứng tài liệu chính thức trong quá trình nghiên cứu.

Mọi kết luận kỹ thuật quan trọng phải có nguồn tham khảo hoặc bằng chứng thực nghiệm.

Sau khi triển khai, khởi động Backend và Frontend để người dùng trực tiếp kiểm thử.

---

# FINAL OBJECTIVE

Xây dựng một Vietnamese Speech to Text Benchmark Lab chuyên sâu, tập trung trả lời các câu hỏi:

- AI Engine nào nhận diện tiếng Việt chính xác hơn?
- Phương pháp xử lý audio nào bảo toàn nội dung tốt hơn?
- Làm thế nào để không mất từ hoặc lặp từ tại ranh giới?
- Làm thế nào để ngắt câu và đoạn văn tự nhiên theo hội thoại?
- Làm thế nào để cải thiện chất lượng transcript so với hệ thống Trí Đức hiện tại?
- Chất lượng cải thiện đến từ AI Model, Audio Processing hay Transcript Processing?
- Người dùng có thể trực tiếp nói và so sánh nhiều giải pháp ngay trên màn Benchmark hay không?

Mục tiêu trước tiên không phải là hệ thống nhanh nhất, rẻ nhất hoặc có nhiều tính năng nhất.

Mục tiêu trước tiên là tạo ra bản chép lời tiếng Việt chính xác, đầy đủ, dễ đọc và chứng minh được chất lượng bằng benchmark có kiểm soát.

START IMPLEMENTATION.