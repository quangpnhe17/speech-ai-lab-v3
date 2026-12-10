---
title: Các dịch vụ Speech AI và Generative AI trên AWS
description: Amazon Transcribe (nhận diện giọng nói), Amazon Polly (tổng hợp giọng nói) và Amazon Bedrock (Foundation Models): cách hoạt động, ngôn ngữ, giới hạn, giá, IAM, Region và cách dự án gọi chúng (chưa được kiểm thử vì chưa có credentials).
---

## Tổng quan {#overview}

AWS (Amazon Web Services) cung cấp ba dịch vụ mà Speech AI Benchmark Lab tích hợp. Chúng thường bị gọi chung là "AI của AWS", nhưng làm ba việc hoàn toàn khác nhau:

| Dịch vụ | Chiều xử lý | Đầu vào → đầu ra | Vai trò trong dự án |
|---|---|---|---|
| **Amazon Transcribe** | Speech to Text (STT, nhận diện giọng nói) | Audio → văn bản có timestamp | Một "Công nghệ nhận diện" để so sánh với Parakeet, PhoWhisper, Gemini; nhãn người nói cho màn hình Phân đoạn người nói |
| **Amazon Polly** | Text to Speech (TTS, tổng hợp giọng nói) | Văn bản → audio | Màn hình Chuyển văn bản thành giọng nói; **không** nằm trong benchmark ASR |
| **Amazon Bedrock** | Dịch vụ dùng Foundation Models (FM) | Văn bản (và loại dữ liệu khác tùy model) → văn bản | Tóm tắt nội dung transcript (model mặc định `apac.amazon.nova-lite-v1:0`) |

Cả ba đều là **managed service**: bạn gửi request qua API, AWS chạy model trên hạ tầng của họ và tính phí theo lượng sử dụng. Bạn **không** tải được checkpoint (file trọng số model) của Transcribe hay Polly về máy như với Parakeet, không biết kiến trúc hay phiên bản model đang chạy phía sau, và kết quả có thể thay đổi khi AWS cập nhật dịch vụ. Trong code, provider Transcribe ghi rõ điều này: `model_version = "managed service (version not exposed)"` [ref:project-transcribe].

::: warning Chưa kiểm thử với AWS thật
Toàn bộ tích hợp AWS trong dự án (Transcribe batch, Transcribe streaming, nhãn người nói của Transcribe, Bedrock, Polly) **đã được viết nhưng chưa từng chạy với tài khoản AWS thật** vì chưa có credentials. `docs/BENCHMARK_REPORT.md` liệt kê chúng ở trạng thái BLOCKED [ref:project-report]. Vì vậy bài này **không có** số đo WER, độ trễ hay chi phí thực tế nào của AWS; mọi con số về AWS dưới đây là thông tin do nhà cung cấp công bố hoặc phép tính từ đơn giá.
:::

## Công nghệ giải quyết vấn đề gì? {#problem}

Tự vận hành một hệ thống Speech AI đòi hỏi GPU, quản lý model, cập nhật thư viện, giám sát và mở rộng khi tải tăng. Ba dịch vụ trên giải quyết bài toán đó theo cách "thuê dùng":

- **Transcribe** cho phép chuyển audio thành văn bản mà không cần tải hay vận hành model ASR, có sẵn timestamp từng từ, dấu câu, phân biệt người nói, từ điển riêng (custom vocabulary) và chế độ streaming thời gian thực.
- **Polly** đọc văn bản thành giọng nói với nhiều giọng đọc và định dạng audio, dùng cho thông báo, nội dung học tập có âm thanh, trợ lý giọng nói.
- **Bedrock** cho phép gọi nhiều Foundation Model (của Amazon và các nhà cung cấp khác) qua cùng một API, không cần tự host LLM. Dự án dùng nó để tóm tắt biên bản thảo luận từ transcript.

Đổi lại, bạn chấp nhận: dữ liệu (audio, văn bản) rời khỏi máy của bạn, phụ thuộc mạng, chi phí theo lượng dùng, giới hạn (quota) của tài khoản, và việc ngôn ngữ/tính năng có hỗ trợ hay không do AWS quyết định.

## Giải thích đơn giản {#simple}

::: basic
Hãy hình dung một văn phòng dịch vụ có ba quầy:

- **Quầy Transcribe** nhận băng ghi âm và trả lại bản chép lời. Có hai cách gửi: **gửi cả file** (batch) — bạn bỏ file vào "hộp thư" là Amazon S3 (dịch vụ lưu trữ file của AWS), quầy xử lý xong sẽ để bản chép lời vào lại hộp thư; hoặc **đọc trực tiếp qua điện thoại** (streaming) — bạn nói tới đâu, quầy chép tới đó và đọc lại cho bạn gần như ngay lập tức.
- **Quầy Polly** làm ngược lại: bạn đưa văn bản, quầy đọc thành tiếng và trả file âm thanh. Quầy này **không có giọng tiếng Việt** (kiểm tra ngày 2026-12-09).
- **Quầy Bedrock** là nơi có nhiều "chuyên gia ngôn ngữ" (các Foundation Model, tức model AI lớn được huấn luyện sẵn cho nhiều nhiệm vụ). Bạn đưa transcript và yêu cầu "hãy tóm tắt", chuyên gia trả lại bản tóm tắt.

Điểm quan trọng cho người dùng ứng dụng:

1. Ba quầy là ba việc khác nhau. Polly không nhận diện giọng nói, nên **không bao giờ** xuất hiện trong bảng so sánh độ chính xác nhận diện (benchmark ASR).
2. Mỗi lần dùng đều **tốn phí** theo phút audio (Transcribe), theo số ký tự (Polly) hoặc theo số token (Bedrock). Vì vậy ứng dụng luôn hỏi xác nhận trước khi gửi dữ liệu lên cloud.
3. Dữ liệu được gửi tới máy chủ AWS. Với ghi âm lớp học hay cuộc họp, cần có sự đồng ý của người được ghi âm.
4. Trong dự án này, các tính năng AWS **chưa được chạy thử thật** vì chưa có tài khoản AWS cấu hình sẵn.
:::

## Kiến trúc {#architecture}

Sơ đồ dưới đây mô tả cách backend của dự án (FastAPI) kết nối tới từng dịch vụ AWS. Tất cả lời gọi đi từ backend, trình duyệt không bao giờ nhận access key [ref:project-aws-common].

```mermaid
flowchart LR
  UI["Trình duyệt - Vue 3"] -->|"REST / WebSocket"| BE["Backend FastAPI"]
  BE --> CRED["Chuỗi credentials chuẩn: env, ~/.aws, SSO, role"]
  BE -->|"PutObject / GetObject / DeleteObject"| S3[("Amazon S3 - AWS_S3_BUCKET")]
  BE -->|"StartTranscriptionJob, GetTranscriptionJob"| TRB["Transcribe batch"]
  TRB -->|"đọc input.wav, ghi output.json"| S3
  BE -->|"HTTP/2 event stream, PCM 16 kHz"| TRS["Transcribe streaming"]
  BE -->|"Converse"| BR["Bedrock runtime - apac.amazon.nova-lite-v1:0"]
  BE -->|"DescribeVoices, SynthesizeSpeech"| PO["Amazon Polly"]
```

Vòng đời một job batch của Transcribe (đúng theo thứ tự trong `AwsTranscribeBatchProvider._run`) [ref:project-transcribe]:

```mermaid
sequenceDiagram
  participant B as Backend
  participant S as Amazon S3
  participant T as Transcribe
  B->>S: PutObject prefix/run_id/input.wav
  B->>T: StartTranscriptionJob sabl-run_id, vi-VN
  loop Poll, chờ 1 s tăng dần tới 5 s
    B->>T: GetTranscriptionJob
    T-->>B: QUEUED / IN_PROGRESS / COMPLETED / FAILED
  end
  T->>S: ghi prefix/run_id/output.json
  B->>S: GetObject output.json
  B->>S: DeleteObject input.wav, output.json khi AWS_CLEANUP=true
  B->>T: DeleteTranscriptionJob
```

## Cơ chế hoạt động {#how-it-works}

### Amazon Transcribe: dịch vụ ASR được quản lý {#transcribe}

Transcribe là dịch vụ ASR (Automatic Speech Recognition) do AWS vận hành. Có hai cách dùng chính, khác nhau về giao thức, độ trễ, giá và tính năng:

| Tiêu chí | Batch | Streaming |
|---|---|---|
| Đầu vào | File nằm trong Amazon S3 | Luồng audio gửi theo thời gian thực |
| Giao thức | API REST (`StartTranscriptionJob`, `GetTranscriptionJob`) | HTTP/2 hoặc WebSocket hai chiều [ref:aws-tr-stream-api] |
| Định dạng audio | `mp3, mp4, wav, flac, ogg, amr, webm, m4a` [ref:aws-tr-job] | FLAC, Opus trong Ogg, PCM 16-bit little-endian (không phải WAV) [ref:aws-tr-streaming] |
| Kết quả | Một file JSON khi job xong | Chuỗi sự kiện partial/final |
| Giá standard (US East, xem ngày 2026-12-09) | 0,006 USD/phút | 0,01 USD/phút |

::: vendor Ngôn ngữ tiếng Việt (xác minh ngày 2026-12-09)
Bảng ngôn ngữ của Transcribe ghi `vi-VN` có cột **Data input = batch, streaming**, tức tiếng Việt được hỗ trợ ở cả hai chế độ. Cũng trong bảng đó, với `vi-VN`: chuyển số ("Transcribing numbers") chỉ có ở batch; custom language models, redaction và Call Analytics là "no" [ref:aws-tr-languages]. Speaker diarization và custom vocabulary nằm trong danh sách tính năng không bị đánh dấu là phụ thuộc ngôn ngữ, có ở cả batch và streaming [ref:aws-tr-features]. Danh sách giá trị `LanguageCode` của API streaming cũng có `vi-VN` [ref:aws-tr-stream-api].
:::

**Region.** Theo trang endpoint của AWS (xem ngày 2026-12-09), `ap-southeast-1` (Singapore) — Region mặc định của dự án (`AWS_REGION`) — có cả endpoint batch `transcribe.ap-southeast-1.amazonaws.com` và endpoint streaming `transcribestreaming.ap-southeast-1.amazonaws.com` [ref:aws-tr-quotas]. Dấu `*` trong bảng ngôn ngữ đánh dấu một số ngôn ngữ không có streaming ở vài Region (ví dụ Tokyo, Malaysia, Thailand); `vi-VN` **không** có dấu này [ref:aws-tr-languages].

### Transcribe batch: S3 và vòng đời job {#transcribe-batch}

Batch là quy trình bất đồng bộ:

1. Đưa file audio vào một S3 bucket bạn sở hữu.
2. Gọi `StartTranscriptionJob` với tên job duy nhất, ngôn ngữ, URI của file, nơi ghi kết quả.
3. Job đi qua các trạng thái `QUEUED | IN_PROGRESS | FAILED | COMPLETED` [ref:aws-tr-job]. Khi `FAILED`, trường `FailureReason` cho biết lý do (sai định dạng, sai sample rate, file quá lớn...).
4. Đọc file JSON kết quả: `results.transcripts` (toàn văn), `results.items` (từng từ hoặc dấu câu với `start_time`, `end_time`, `confidence`), và nếu bật phân biệt người nói thì có thêm `speaker_label`.

Đoạn code thật của dự án tạo job [ref:project-transcribe]:

```python
# backend/app/providers/stt/aws_transcribe.py — AwsTranscribeBatchProvider._run
settings = {}
if options.diarization:
    settings = {"ShowSpeakerLabels": True, "MaxSpeakerLabels": int(options.max_speakers or 4)}
vocab = options.extra.get("vocabulary_name")
if vocab:
    settings["VocabularyName"] = vocab
kwargs = dict(TranscriptionJobName=job_name, LanguageCode=LANGUAGE_CODE,
              Media={"MediaFileUri": f"s3://{s.aws_s3_bucket}/{in_key}"}, MediaFormat="wav",
              MediaSampleRateHertz=sr, OutputBucketName=s.aws_s3_bucket, OutputKey=out_key,
              Tags=[{"Key": "created-by", "Value": "speech-ai-benchmark-lab"}])
if settings:
    kwargs["Settings"] = settings
tr.start_transcription_job(**kwargs)
```

Sau đó backend hỏi trạng thái theo kiểu backoff: chờ 1 giây, mỗi lần nhân 1,5, tối đa 5 giây, và có thể hủy giữa chừng. Khi xong, nếu `AWS_CLEANUP=true` (mặc định), backend **chỉ xóa** hai object nằm dưới prefix riêng của lần chạy đó (`input.wav`, `output.json`) và xóa job — không động tới dữ liệu khác trong bucket [ref:project-transcribe].

::: vendor Giới hạn của batch (service quotas, xem ngày 2026-12-09)
Độ dài file tối đa 28.800 giây (8 giờ), kích thước file tối đa 2 GB, độ dài tối thiểu 500 ms — ba giới hạn này không điều chỉnh được. Số job chạy đồng thời mặc định 250 và `StartTranscriptionJob` 25 lần/giây — điều chỉnh được qua Service Quotas. Bản ghi job được giữ 90 ngày [ref:aws-tr-quotas].
:::

### Transcribe streaming: HTTP/2 hoặc WebSocket {#transcribe-streaming}

`StartStreamTranscription` mở **một luồng hai chiều HTTP/2 hoặc WebSocket**: audio đi lên, kết quả đi xuống liên tục [ref:aws-tr-stream-api]. AWS khuyên dùng SDK; với Python, đó là thư viện `amazon-transcribe` (Python Streaming SDK) — AWS CLI và SDK PHP không hỗ trợ streaming [ref:aws-tr-languages].

Kết quả trả về theo **partial results**: Transcribe chia luồng audio theo "đoạn nói tự nhiên" (khoảng ngừng hoặc đổi người nói), gửi liên tục các bản tạm có `IsPartial = true`, rồi một bản cuối `IsPartial = false` cho mỗi đoạn [ref:aws-tr-partial]. Tùy chọn *partial-result stabilization* (`low | medium | high`) khóa dần các từ phía trước để giảm độ trễ hiển thị, đổi lại độ chính xác có thể giảm nhẹ.

::: vendor Khuyến nghị và giới hạn streaming (xem ngày 2026-12-09)
- Mỗi gói audio nên dài 50–200 ms, kích thước đều; với PCM: `chunk_size_in_bytes = chunk_ms / 1000 × sample_rate × 2`. Nên dùng 16.000 Hz; khi không có tiếng nói vẫn gửi im lặng (byte 0) thay vì ngừng gửi [ref:aws-tr-streaming].
- Sample rate hợp lệ 8.000–48.000 Hz [ref:aws-tr-stream-api].
- Mặc định 25 luồng đồng thời (HTTP/2 + WebSocket) mỗi Region, điều chỉnh được [ref:aws-tr-quotas].
- Có giới hạn cứng về thời lượng một phiên; vượt quá sẽ nhận `LimitExceededException` và phải mở phiên mới [ref:aws-tr-streaming]. Nếu kết nối rơi, có thể nối lại cùng `SessionId` trong tối đa 35 giây, hoặc lâu hơn với `SessionResumeWindow` (1–300 phút) [ref:aws-tr-stream-api].
:::

::: unverified Thời lượng tối đa của một phiên streaming
Các trang tài liệu đã mở ngày 2026-12-09 chỉ nói đó là "hard limit" không tăng được, không ghi con số cụ thể. Bài này không nêu con số để tránh sai.
:::

Dự án bọc SDK trong lớp `AwsStreamingSession` [ref:project-transcribe]:

```python
# backend/app/providers/stt/aws_transcribe.py — AwsStreamingSession.start
client = TranscribeStreamingClient(region=get_settings().aws_region,
                                   credential_resolver=_BotoCredentialResolver())
self._stream = await client.start_stream_transcription(
    language_code=LANGUAGE_CODE, media_sample_rate_hz=self.sr, media_encoding="pcm")
self._reader = asyncio.create_task(self._read())
```

`_read()` duyệt các `TranscriptEvent`, phân loại `partial` hoặc `final` theo `res.is_partial`, và chỉ lấy timestamp từng từ từ kết quả final. `_BotoCredentialResolver` chuyển credentials từ chuỗi chuẩn của boto3 (kể cả `AWS_PROFILE`, SSO) sang SDK streaming.

### Diarization, custom vocabulary và timestamp {#transcribe-features}

**Speaker diarization** (phân đoạn người nói, AWS gọi là *speaker partitioning*): batch bật bằng `ShowSpeakerLabels=true` và **bắt buộc** kèm `MaxSpeakerLabels` trong khoảng 2–30 [ref:aws-tr-settings]. Tối đa 30 người nói, nhãn `spk_0` … `spk_29` [ref:aws-tr-diarization]. Nếu audio có nhiều người hơn giá trị `MaxSpeakerLabels`, nhiều người sẽ bị gộp thành một nhãn. Streaming bật bằng `ShowSpeakerLabel`. Nhãn là **ẩn danh**: `spk_0` không phải là "cô Lan" — Transcribe không nhận dạng danh tính.

Dự án dùng `MaxSpeakerLabels = max_speakers or 4` và gom các từ liền nhau cùng người nói thành lượt nói (khoảng nghỉ ≤ 1,5 s) nếu JSON không có `audio_segments` [ref:project-transcribe].

**Custom vocabulary** giúp nhận đúng tên riêng, thuật ngữ, viết tắt. Mỗi tài khoản tối đa 100 vocabulary, mỗi file tối đa 50 KB, mỗi mục tối đa 256 ký tự; vocabulary phải tạo **cùng Region** với job; định dạng danh sách (list) đang bị loại bỏ dần, nên dùng định dạng bảng [ref:aws-tr-vocab]. Dự án chỉ truyền `VocabularyName` khi có `options.extra["vocabulary_name"]`; chưa có giao diện tạo vocabulary.

**Timestamp**: batch trả `start_time`/`end_time` cho từng từ; streaming trả `StartTime`/`EndTime` cho từng đoạn và từng item. Dấu câu là item riêng loại `punctuation`; parser của dự án nối dấu câu vào từ đứng trước [ref:project-transcribe].

### IAM, Region và chi phí của Transcribe {#transcribe-iam-region}

**IAM** (Identity and Access Management) quyết định ai được gọi API nào. AWS nêu rằng role gọi Transcribe phải có quyền truy cập S3 bucket — ví dụ chính thức cấp `s3:GetObject`, `s3:ListBucket` cho bucket đầu vào và `s3:PutObject` cho bucket đầu ra [ref:aws-tr-iam].

Từ các lời gọi trong code, danh sách quyền tối thiểu mà dự án cần có thể suy ra như sau. Đây là **suy luận từ code, chưa kiểm thử với tài khoản thật**:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    { "Effect": "Allow",
      "Action": ["transcribe:StartTranscriptionJob", "transcribe:GetTranscriptionJob",
                 "transcribe:DeleteTranscriptionJob", "transcribe:ListTranscriptionJobs",
                 "transcribe:StartStreamTranscription"],
      "Resource": "*" },
    { "Effect": "Allow",
      "Action": ["s3:PutObject", "s3:GetObject", "s3:DeleteObject"],
      "Resource": "arn:aws:s3:::amzn-s3-demo-bucket/speech-ai-benchmark-lab/*" },
    { "Effect": "Allow", "Action": ["s3:ListBucket"],
      "Resource": "arn:aws:s3:::amzn-s3-demo-bucket" },
    { "Effect": "Allow", "Action": ["bedrock:InvokeModel"], "Resource": "*" },
    { "Effect": "Allow", "Action": ["polly:DescribeVoices", "polly:SynthesizeSpeech"], "Resource": "*" }
  ]
}
```

`s3:ListBucket` có mặt vì health check của dự án gọi `HeadBucket`; `ListTranscriptionJobs` dùng trong health check; `bedrock:InvokeModel` là quyền mà AWS yêu cầu cho thao tác `Converse` [ref:aws-br-converse]. Thay `amzn-s3-demo-bucket` bằng bucket của bạn và thu hẹp `Resource` khi có thể.

::: vendor Giá Transcribe (xem ngày 2026-12-09)
Trang giá công bố mức standard tại US East: batch **0,006 USD/phút**, streaming **0,01 USD/phút**; tính theo từng giây, **không có mức tối thiểu**. Free tier: 60 phút/tháng trong 12 tháng đầu [ref:aws-tr-pricing]. File `backend/configs/pricing.json` ghi đơn giá theo giây cho `ap-southeast-1`: batch 0,0001 USD/giây, streaming 0,0001667 USD/giây (lấy từ AWS Price List API cùng ngày) [ref:project-pricing]. Bảng giá có nhiều bậc theo khối lượng; bài này chỉ dùng mức bậc đầu.
:::

### Amazon Polly: tổng hợp giọng nói {#polly}

Polly nhận văn bản (hoặc SSML) và trả về luồng audio (MP3, OGG Vorbis hoặc PCM). Các khái niệm chính:

- **Voice (giọng)**: mỗi giọng có `Id`, ngôn ngữ, giới tính và danh sách engine hỗ trợ. API `DescribeVoices` liệt kê giọng hiện có.
- **Engine**: Polly có bốn engine — **Standard, Neural, Long-form, Generative** [ref:aws-polly-engines]. Engine Generative là model TTS lớn nhất của Polly, dùng transformer khoảng một tỷ tham số sinh "speech codes" và một decoder dạng convolution chuyển thành sóng âm theo kiểu có thể stream [ref:aws-polly-generative].
- **SSML** (Speech Synthesis Markup Language): thẻ điều khiển cách đọc như `<break>`, `<prosody>`, `<say-as>`, `<phoneme>`. Mức hỗ trợ khác nhau theo engine — ví dụ `<emphasis>` và `<amazon:effect name="whispered">` không có ở Neural, Long-form, Generative [ref:aws-polly-ssml]; `<break>` tối đa 10 giây [ref:aws-polly-limits].

::: vendor Polly không hỗ trợ tiếng Việt (xác minh ngày 2026-12-09)
Trang ngôn ngữ của Polly liệt kê 41 mã ngôn ngữ/biến thể (từ `arb`, `cmn-CN`, `en-US` tới `cy-GB`); **không có `vi-VN`** hay bất kỳ biến thể tiếng Việt nào [ref:aws-polly-languages]. Vì vậy màn hình Text to Speech của dự án chỉ dùng được với văn bản tiếng Anh hoặc các ngôn ngữ trong danh sách; đọc văn bản tiếng Việt bằng giọng tiếng Anh sẽ cho phát âm sai.
:::

::: vendor Giới hạn và giá Polly (xem ngày 2026-12-09)
- `SynthesizeSpeech`: tối đa 3.000 ký tự tính phí (6.000 ký tự tổng, thẻ SSML không tính phí); audio đầu ra tối đa 10 phút. Văn bản dài hơn dùng tác vụ bất đồng bộ `StartSpeechSynthesisTask` (tối đa 100.000 ký tự tính phí) [ref:aws-polly-limits].
- Tốc độ `SynthesizeSpeech` mặc định: Standard 80 TPS; Neural, Long-form, Generative 8 TPS [ref:aws-polly-endpoints].
- Giá theo 1 triệu ký tự: Standard 4 USD, Neural 16 USD, Generative 30 USD, Long-Form 100 USD [ref:aws-polly-pricing].
- `ap-southeast-1` có endpoint Polly [ref:aws-polly-endpoints] và nằm trong danh sách Region có giọng Generative [ref:aws-polly-generative].
:::

Code của dự án gọi Polly như sau [ref:project-polly]:

```python
# backend/app/providers/tts/polly.py — synthesize
MAX_CHARS = 3000  # SynthesizeSpeech limit for plain text (billed characters)
...
r = aws_common.client("polly").synthesize_speech(Text=text, VoiceId=voice_id, Engine=engine,
                                                 OutputFormat=output_format)
audio = r["AudioStream"].read()
```

Module chỉ gửi văn bản thuần (không đặt `TextType="ssml"`), giới hạn 3.000 ký tự để khớp quota, và lấy danh sách giọng trực tiếp từ `DescribeVoices` (có phân trang `NextToken`) nên giao diện chỉ hiển thị giọng thật sự tồn tại ở Region đang dùng. Số ký tự tính phí lấy từ trường `RequestCharacters` của phản hồi.

### Amazon Bedrock: Foundation Models theo dạng dịch vụ {#bedrock}

Bedrock là dịch vụ **managed inference** cho Foundation Models: bạn chọn model bằng `modelId`, gửi request tới endpoint `bedrock-runtime`, AWS chạy model và trả kết quả cùng số token đã dùng. Bạn không quản lý GPU, không tải trọng số model.

**Model access.** Theo tài liệu hiện tại, phần lớn model serverless được bật mặc định ở các Region thương mại khi tài khoản có quyền AWS Marketplace phù hợp; lần gọi đầu tiên với model của bên thứ ba sẽ tự khởi tạo đăng ký. Model của Amazon (như Nova) không bán qua AWS Marketplace. Một số model của Anthropic (trước Claude Opus 4.7) vẫn yêu cầu điền form "First Time Use" [ref:aws-br-access].

### Converse và InvokeModel {#converse-vs-invoke}

| | `InvokeModel` | `Converse` |
|---|---|---|
| Thân request | Định dạng riêng của từng model (JSON body tự soạn) | Cấu trúc chung `messages`, `system`, `inferenceConfig`, `toolConfig` |
| Đổi model | Thường phải sửa code tạo body | Đổi `modelId` là đủ nếu model hỗ trợ messages |
| Tool use, guardrails | Tùy model | Hỗ trợ qua cùng API |
| Streaming | `InvokeModelWithResponseStream` | `ConverseStream` |
| Quyền IAM | `bedrock:InvokeModel` | `bedrock:InvokeModel` (Converse), `bedrock:InvokeModelWithResponseStream` (ConverseStream) |

AWS mô tả Converse là API nhất quán cho mọi model hỗ trợ messages, "viết code một lần, dùng với nhiều model" [ref:aws-br-converse]. Dự án chọn Converse để có thể thay `BEDROCK_MODEL_ID` mà không đổi code.

### Inference profile `apac.*` và Region {#inference-profiles}

Một số model không chạy "in-Region" ở mọi Region mà phải gọi qua **cross-Region inference profile**. Profile có tiền tố địa lý (`us.`, `eu.`, `apac.`) định tuyến request tới một Region trong cùng vùng địa lý; profile `global.` có thể định tuyến tới mọi Region thương mại [ref:aws-br-profiles].

::: vendor Nova Lite từ ap-southeast-1 (xác minh ngày 2026-12-09)
Model card Nova Lite cho thấy `ap-southeast-1` **không** hỗ trợ In-Region nhưng hỗ trợ Geo. ID profile APAC là `apac.amazon.nova-lite-v1:0`; gọi từ `ap-southeast-1` có thể được định tuyến tới Tokyo, Seoul, Osaka, Mumbai, Singapore, Sydney. Nova Lite không hỗ trợ Global profile. Model nhận text, ảnh, video; xuất text; context window 300K token, output tối đa 10K token; hỗ trợ Converse, Invoke, client-side tool calling và Guardrails, nhưng **không** hỗ trợ tính năng Structured outputs [ref:aws-br-nova-lite].
:::

Về chi phí và dữ liệu: cross-Region inference không thu thêm phí định tuyến; giá tính theo **Region nơi bạn gọi** (source Region); dữ liệu đi trong mạng AWS, được mã hóa khi truyền giữa các Region; CloudTrail ghi log ở source Region với trường `additionalEventData.inferenceRegion` cho biết Region thực sự xử lý [ref:aws-br-cris]. Với yêu cầu lưu trú dữ liệu (data residency), cần hiểu rằng audio/transcript có thể được xử lý ở Region khác trong vùng APAC chứ không chỉ Singapore.

### Structured output, tóm tắt và Guardrails {#structured-output}

Bedrock có tính năng **Structured outputs** ép phản hồi theo JSON schema (`outputConfig.textFormat` trong Converse) hoặc tool dùng `strict: true` [ref:aws-br-structured]. Nhưng Nova Lite **không** hỗ trợ tính năng này [ref:aws-br-nova-lite]. Vì vậy dự án dùng cách khác: khai báo một tool tên `save_summary` có `inputSchema` là JSON schema của bản tóm tắt, rồi **ép model gọi tool đó** bằng `toolChoice: {"tool": ...}`. Kiểu ép tool cụ thể này chỉ được hỗ trợ bởi Anthropic Claude 3 và Amazon Nova [ref:aws-br-toolchoice].

```python
# backend/app/providers/summarization/summarizers.py — BedrockSummarizer._converse
kw = dict(modelId=model, messages=messages, system=[{"text": SYSTEM_PROMPT}],
          inferenceConfig={"temperature": 0.2, "maxTokens": 4096})
if tool:
    kw["toolConfig"] = {"tools": [{"toolSpec": {"name": "save_summary", "description": "Lưu bản tóm tắt",
                                                "inputSchema": {"json": _schema()}}}],
                        "toolChoice": {"tool": {"name": "save_summary"}}}
return aws_common.client("bedrock-runtime").converse(**kw)
```

Kết quả `toolUse.input` được kiểm tra lại bằng Pydantic (`MeetingSummary`: chủ đề, tổng quan, ý chính, ý kiến khác nhau, điểm thống nhất, kết luận, việc tiếp theo, vấn đề còn mở). Nếu model không gọi tool, code tìm khối JSON trong văn bản trả về; sai schema thì báo lỗi `invalid_model_output` thay vì lưu kết quả hỏng [ref:project-summarizers]. Lưu ý: tool use thường **không** đảm bảo tuyệt đối đúng schema như constrained decoding, nên bước kiểm tra bằng Pydantic là cần thiết.

Transcript dài hơn 60.000 ký tự được tóm tắt **phân cấp** (map-reduce): chia thành các phần khoảng 20.000 ký tự theo ranh giới câu, tóm tắt từng phần thành ghi chú, rồi tóm tắt các ghi chú [ref:project-summarizers]. System prompt yêu cầu chỉ dùng thông tin có trong transcript và để trống mục không có.

**Guardrails** là lớp lọc cấu hình được cho đầu vào/đầu ra của FM: content filters, denied topics, word filters, sensitive information filters (che/khóa PII), contextual grounding checks, Automated Reasoning checks; áp dụng trong lời gọi inference hoặc qua API `ApplyGuardrail` [ref:aws-br-guardrails]. Về tiếng Việt: content filters, denied topics và contextual grounding ở tier Standard, cùng sensitive information filters, ghi "Optimized and supported"; tier Classic chỉ có tiếng Anh, Pháp, Tây Ban Nha; word filters chỉ hỗ trợ tiếng Anh, Pháp, Tây Ban Nha [ref:aws-br-guardrails-lang]. **Dự án hiện không dùng Guardrails** (không có `guardrailConfig` trong code); với transcript lớp học có tên học sinh hay số điện thoại, sensitive information filter là ứng viên đáng cân nhắc.

## Ví dụ thực tế {#example}

Giả sử một trường muốn chép lời **một buổi học 45 phút** và tóm tắt nó. Các phép tính dưới đây dùng đơn giá đã xác minh ngày 2026-12-09; đây là **phép tính**, không phải chi phí đo được.

**1. Transcribe batch.** 45 phút = 2.700 giây. Chi phí = 2.700 × 0,0001 = **0,27 USD**. Audio WAV 16 kHz mono 16-bit có dung lượng 32.000 byte/giây → khoảng 86,4 MB tải lên S3, xa dưới giới hạn 2 GB.

**2. Transcribe streaming** (nếu chép lời trực tiếp trong buổi học): 2.700 × 0,0001667 ≈ **0,45 USD**.

**3. Quy mô tháng.** 100 giờ audio/tháng: batch 100 × 0,36 = **36 USD**, streaming 100 × 0,60 = **60 USD** — khớp bảng chi phí trong `BENCHMARK_REPORT.md` mục 4 [ref:project-report].

**4. Tóm tắt bằng Nova Lite qua `apac.*` từ ap-southeast-1.** Đơn giá: 0,081 USD / 1 triệu token đầu vào, 0,324 USD / 1 triệu token đầu ra [ref:aws-br-pricelist].

::: unverified Số token của transcript tiếng Việt
Dự án chưa đo số token Nova Lite cho một transcript tiếng Việt 45 phút. Giả định minh họa: 20.000 token đầu vào và 1.000 token đầu ra. Khi đó chi phí ≈ 20.000 × 0,081 / 10⁶ + 1.000 × 0,324 / 10⁶ ≈ 0,0016 + 0,0003 ≈ **0,002 USD**. Con số thật phụ thuộc tokenizer và độ dài transcript; màn hình Tóm tắt nội dung hiển thị số token thật khi chạy.
:::

**5. Polly.** Đọc một đoạn thông báo tiếng Anh 3.000 ký tự: Standard 3.000 × 4 / 10⁶ = **0,012 USD**; Neural 0,048 USD; Generative 0,09 USD.

Công thức chung cho chi phí API theo audio:

$$
C_{\text{tháng}} = H_{\text{audio}} \times 3600 \times p_{\text{giây}}
$$

trong đó $H_{\text{audio}}$ là số giờ audio mỗi tháng và $p_{\text{giây}}$ là đơn giá mỗi giây. Bạn có thể thử với công cụ tính chi phí (không có giá dựng sẵn, hãy nhập đơn giá mỗi giờ audio, ví dụ 0,36 cho Transcribe batch):

```calculator
cost
```

::: tip Chi phí API không phải toàn bộ chi phí
Với AWS còn có phí lưu trữ S3 (dự án tự xóa file sau job khi `AWS_CLEANUP=true`), truyền dữ liệu, và thời gian kỹ sư cấu hình IAM. Ngược lại, "self-host không có phí API" cũng không có nghĩa là miễn phí — xem [Đánh giá và so sánh](/knowledge/benchmark-evaluation).
:::

## Phân tích chuyên sâu {#deep-dive}

::: technical
**Độ trễ của batch gồm nhiều thành phần.** Với Transcribe batch, thời gian bạn chờ là:

$$
T_{\text{batch}} = T_{\text{upload S3}} + T_{\text{hàng đợi}} + T_{\text{xử lý}} + T_{\text{poll}} + T_{\text{tải kết quả}}
$$

Dự án ghi riêng `upload_s` và `job_s` vào `usage` của kết quả, nên khi chạy thật có thể tách thời gian tải lên khỏi thời gian job. Vòng poll bắt đầu ở 1 giây và tăng 1,5 lần tới trần 5 giây, nên kết quả có thể đến muộn tới vài giây sau khi job hoàn thành; với file ngắn, phần cố định này chiếm tỉ lệ lớn. Vì vậy provider batch ghi chú "not suitable for live use", và RTF của nó sẽ không so sánh được trực tiếp với model local chạy trong cùng process. Bảng quota cũng nhắc tới *job queueing* — job có thể nằm `QUEUED` khi vượt số job đồng thời [ref:aws-tr-quotas].

**Streaming trong benchmark là "replay mô phỏng thời gian thực".** Khi benchmark một file với `aws-transcribe-streaming`, provider cắt audio PCM thành gói 100 ms (nằm trong khoảng 50–200 ms AWS khuyến nghị) và `sleep(0.1 / realtime_factor)` giữa các gói. Với `realtime_factor = 1`, thời gian xử lý luôn ≥ độ dài audio, nên RTF ≈ 1 là **do thiết kế**, không phải do dịch vụ chậm. Chỉ số có ý nghĩa ở chế độ này là `time_to_first_partial_s` và độ trễ của các kết quả final. Phí cũng tính theo độ dài audio đã stream, nên dự án ghi `billed_seconds = ceil(duration)`.

**Live session với streaming thật.** Trong màn hình Nhận diện trực tiếp, nếu chọn Transcribe streaming, phiên ghi âm chạy ở chế độ `native_streaming`: mỗi khung PCM nhận từ trình duyệt được chuyển ngay sang `AwsStreamingSession.send`. Khi người dùng Tạm dừng, code **đóng** luồng streaming (chú thích trong code: tránh tính phí và timeout khi đang dừng), và khi Tiếp tục thì mở luồng mới, cộng `_stream_offset` vào timestamp để giữ thời gian tuyệt đối. Cách này khác khuyến nghị "gửi im lặng khi không nói" của AWS, vì mục tiêu là không trả tiền cho thời gian dừng. Chi tiết pipeline nằm ở [Xử lý giọng nói thời gian thực](/knowledge/realtime-speech#architecture).

**Parse JSON batch.** `parse_transcribe_json` đọc `results.items`: item `punctuation` được nối vào từ trước; mỗi từ có `start`, `end`, `confidence` và `speaker` nếu có `speaker_label`. Nếu JSON có `audio_segments` thì dùng làm segment; nếu không, `group_words_into_turns` gộp từ cùng speaker có khoảng nghỉ ≤ 1,5 s. Kết quả này chính là đầu vào cho màn hình Phân đoạn người nói khi chọn engine Amazon Transcribe.

**Retry và timeout.** Mọi client boto3 tạo qua `aws_common.client()` dùng `retries={"max_attempts": 3, "mode": "standard"}`, `connect_timeout=10`, `read_timeout=120`. Credentials chỉ lấy từ chuỗi chuẩn (biến môi trường, `~/.aws`, SSO, role), có thể chọn profile bằng `AWS_PROFILE`; frontend không bao giờ gửi hay nhận khóa [ref:project-aws-common]. Lưu ý `LimitExceededException` của streaming nên được xử lý bằng exponential backoff [ref:aws-tr-streaming]; code hiện báo lỗi lên phiên ghi âm thay vì tự mở lại luồng.

**Health check không tốn phí inference.** `health_check()` của batch gọi `GetCallerIdentity` (STS), `ListTranscriptionJobs(MaxResults=1)` và `HeadBucket`; streaming chỉ kiểm tra credentials. Nút "Kiểm tra" ở Quản lý mô hình AI vì vậy xác minh cấu hình mà không gửi audio.

**Lựa chọn Bedrock model: trade-off.** Nova Lite rẻ (0,081/0,324 USD mỗi triệu token tại ap-southeast-1) và context 300K token đủ chứa transcript dài; nhưng không có Structured outputs nên phải dựa vào forced tool + kiểm tra Pydantic. `pricing.json` còn ghi Claude Haiku 4.5 qua profile `global.` với giá 1 USD / 5 USD mỗi triệu token — đắt hơn khoảng 12–15 lần, và profile `global.` có thể định tuyến request tới mọi Region thương mại, tức có thể xử lý ngoài APAC [ref:project-pricing] [ref:aws-br-profiles]. Model này chưa được thử trong dự án. Với dữ liệu lớp học, quyết định nên dựa trên chính sách dữ liệu trước, giá sau.

**Managed service và khả năng tái lập.** Vì phiên bản model không lộ ra, một benchmark Transcribe chạy hôm nay và sau ba tháng có thể cho WER khác nhau mà bạn không đổi gì. Khi ghi kết quả, dự án lưu `model = "amazon-transcribe/vi-VN"` cùng thời điểm chạy; khi so sánh lịch sử, hãy coi chênh lệch giữa hai thời điểm là có thể do dịch vụ thay đổi.
:::

## Ưu điểm {#advantages}

- **Không cần GPU hay quản lý model**: không tải checkpoint, không lo CUDA, VRAM, cập nhật thư viện.
- **Tiếng Việt cho cả batch và streaming** ở Transcribe, có timestamp từng từ, dấu câu, diarization tới 30 người, custom vocabulary.
- **Streaming thật** với partial/final do dịch vụ xử lý, khác với chế độ chunk-based của model local.
- **Bedrock một API cho nhiều model**: đổi `BEDROCK_MODEL_ID` là thử model khác; có Guardrails, prompt caching, cross-Region inference.
- **Quota và mở rộng do AWS lo**: 250 job batch đồng thời, 25 luồng streaming (đều điều chỉnh được).
- **Trả theo dùng**: không có chi phí cố định khi không dùng; Transcribe tính theo giây, không có mức tối thiểu.

## Hạn chế {#limitations}

- **Chưa kiểm thử trong dự án**: không có số WER, độ trễ hay chi phí đo được cho bất kỳ dịch vụ AWS nào [ref:project-report].
- **Dữ liệu rời khỏi máy**: audio lớp học được tải lên S3 và xử lý ở Region AWS (với profile `apac.*`, có thể ở Region khác trong APAC).
- **Batch không dùng được cho live**: cần S3, có hàng đợi và vòng poll.
- **Polly không có tiếng Việt**; Generative/Long-form có TPS thấp (8 TPS) và giá cao hơn nhiều.
- **Nova Lite không có Structured outputs**; tool use có thể vẫn sai schema, cần kiểm tra lại.
- **Một số tính năng Transcribe không có cho `vi-VN`**: custom language model, redaction PII, Call Analytics; chuyển số chỉ ở batch [ref:aws-tr-languages].
- **Phiên bản model không minh bạch**: khó tái lập benchmark theo thời gian.
- **Chi phí tăng tuyến tính theo khối lượng**, khác với self-host có chi phí gần như cố định theo phần cứng.

## Hiểu nhầm phổ biến {#misconceptions}

| Hiểu nhầm | Thực tế |
|---|---|
| "Polly cũng nhận diện giọng nói, nên đưa vào benchmark ASR." | Polly là TTS (văn bản → giọng nói). Benchmark ASR chỉ gồm STT; Polly không bao giờ xuất hiện trong đó. |
| "Bedrock là một model." | Bedrock là dịch vụ cung cấp nhiều Foundation Model; model cụ thể do `modelId` hoặc inference profile chọn. |
| "Dùng AWS thì tải model về chạy offline được." | Transcribe, Polly là managed service; không có checkpoint để tải. Một số model trên Bedrock có bản open-weight ở nơi khác, nhưng thứ bạn gọi trên Bedrock vẫn là dịch vụ. |
| "Có `vi-VN` thì mọi tính năng Transcribe đều dùng được cho tiếng Việt." | Phải xem từng cột trong bảng ngôn ngữ; ví dụ redaction và custom language model là "no" với `vi-VN`. |
| "Diarization cho biết ai đang nói." | Chỉ cho nhãn ẩn danh `spk_0`, `spk_1`…; gán tên người thật là việc khác (speaker identification). |
| "Profile `apac.*` nghĩa là dữ liệu ở Singapore." | Request có thể được xử lý ở bất kỳ Region đích nào của profile; tiền tố không đủ để kết luận về nơi xử lý [ref:aws-br-profiles]. |
| "Streaming trong benchmark có RTF ≈ 1 nên Transcribe chậm." | Benchmark phát lại audio theo thời gian thực có chủ đích; RTF ≈ 1 là do thiết kế. |
| "Không có mức tối thiểu nên gửi chunk 10 giây hay file 30 phút chi phí như nhau." | Đúng về giá theo giây, nhưng số lần gọi, độ trễ, và chất lượng ở ranh giới chunk khác nhau. |

## Ứng dụng trong Speech AI Benchmark Lab {#in-this-lab}

**Nơi xuất hiện trong ứng dụng:**

| Màn hình | Dịch vụ | Ghi chú |
|---|---|---|
| [Nhận diện file ghi âm](/file), [So sánh hiệu năng](/benchmark) | Amazon Transcribe (batch), Amazon Transcribe (streaming) | Chọn ở "Công nghệ nhận diện"; ứng dụng hỏi xác nhận chi phí trước khi gửi |
| [Nhận diện trực tiếp](/live) | Amazon Transcribe (streaming) | Chế độ native streaming duy nhất của ứng dụng |
| [Phân đoạn người nói](/diarization) | Amazon Transcribe batch với speaker labels | Nhãn ẩn danh; mặc định tối đa 4 người |
| [Tóm tắt nội dung](/summary) | Amazon Bedrock (Converse) | Mặc định `apac.amazon.nova-lite-v1:0` |
| [Chuyển văn bản thành giọng nói](/tts) | Amazon Polly | Không có giọng tiếng Việt |
| [Quản lý mô hình AI](/models) | Tất cả | Trạng thái "Chưa cấu hình dịch vụ" khi thiếu credentials; "Kiểm tra" không chạy inference tính phí |

**Biến cấu hình thật** (`backend/.env`): `AWS_REGION` (mặc định `ap-southeast-1`), `AWS_PROFILE`, `AWS_S3_BUCKET` (bắt buộc cho Transcribe batch), `AWS_S3_PREFIX` (mặc định `speech-ai-benchmark-lab/`), `AWS_CLEANUP` (mặc định `true`), `BEDROCK_MODEL_ID` (mặc định `apac.amazon.nova-lite-v1:0`), `ALLOW_CLOUD`. Các bước cấu hình chi tiết nằm ở [Hướng dẫn cấu hình AWS](/guide/setup-aws).

::: project Trạng thái đo trong dự án
`docs/BENCHMARK_REPORT.md` mục 5: "Amazon Transcribe batch / streaming / speaker labels — BLOCKED — cần AWS credentials + S3 bucket"; "Tóm tắt Gemini / Bedrock — BLOCKED"; "Polly TTS — BLOCKED (và Polly không hỗ trợ tiếng Việt)". Bảng chi phí mục 4 chỉ là phép tính từ đơn giá: Transcribe batch 0,36 USD/giờ audio, streaming 0,60 USD/giờ [ref:project-report].
:::

**Kế hoạch kiểm thử khi có credentials** (đề xuất, theo thứ tự rủi ro thấp tới cao):

1. Bấm "Kiểm tra" cho từng dịch vụ ở Quản lý mô hình AI — xác minh credentials, quyền IAM, bucket mà không tốn phí inference.
2. Chạy Transcribe batch trên VIVOS-50 (213,7 giây audio ≈ 0,02 USD) để có WER so sánh được với Parakeet (5,76%) trong cùng điều kiện; ghi nhớ VIVOS là giọng đọc sạch.
3. Chạy lại B5 với Transcribe để xem cách cắt chunk ảnh hưởng tới dịch vụ cloud ra sao — kết quả của Parakeet không tự động áp dụng cho Transcribe.
4. Thử Bedrock trên một transcript ngắn, ghi lại số token thật để thay giả định ở mục Ví dụ.
5. Với dữ liệu lớp học thật: chỉ gửi lên cloud khi đã có sự đồng ý và chính sách lưu trữ dữ liệu rõ ràng.

Xem thêm: [Nhận diện giọng nói](/knowledge/speech-recognition) cho nền tảng ASR, [Gemini đa phương thức](/knowledge/gemini-multimodal) cho lựa chọn cloud còn lại, và [Thiết kế hệ thống](/knowledge/system-design) cho kiến trúc local/cloud.
