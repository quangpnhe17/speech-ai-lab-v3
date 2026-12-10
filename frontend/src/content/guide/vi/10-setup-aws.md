---
title: Cấu hình AWS (Transcribe, Bedrock, Polly)
description: Credentials tạm thời, chọn region, chính sách IAM tối thiểu, S3 bucket, Amazon Transcribe batch và streaming, Bedrock, Polly, kiểm tra kết nối, chi phí và dọn dẹp tài nguyên.
---

## Tổng quan {#overview}

Phòng lab có thể dùng bốn dịch vụ AWS. Dịch vụ nào cũng là tùy chọn; khi chưa có thông tin đăng nhập (credentials) AWS, ứng dụng vẫn chạy bình thường và các công nghệ này chỉ hiển thị **Chưa cấu hình dịch vụ**.

| Dịch vụ | Dùng vào việc gì trong lab | Id trong Quản lý mô hình AI |
|---|---|---|
| Amazon Transcribe — batch | Nhận diện giọng nói từ file thông qua job trên S3; đồng thời là engine cloud của [Phân đoạn người nói](/diarization) (nhãn người nói) | `aws-transcribe-batch` |
| Amazon Transcribe — streaming | Nhận diện thời gian thực thật sự ở [Nhận diện trực tiếp](/live); phát lại mô phỏng thời gian thực trong benchmark | `aws-transcribe-streaming` |
| Amazon Bedrock (Converse API) | [Tóm tắt nội dung](/summary) với `BEDROCK_MODEL_ID` (mặc định `apac.amazon.nova-lite-v1:0`) | `summary-bedrock` |
| Amazon Polly | Chỉ dùng cho [Chuyển văn bản thành giọng nói](/tts) — không bao giờ nằm trong benchmark nhận diện giọng nói | `polly` |
| Amazon S3 | Lưu tạm đầu vào và đầu ra của Transcribe batch | (batch sử dụng) |

::: warning Chưa được kiểm thử trong dự án
Tất cả tích hợp AWS đã được viết nhưng **chưa từng chạy với một tài khoản AWS thật** trong dự án này vì chưa có credentials. Trong `docs/BENCHMARK_REPORT.md` không có số đo nào về độ chính xác, độ trễ hay chi phí của AWS [ref:bench-report]. Chính sách IAM dưới đây được xây dựng từ đúng các lời gọi API trong mã nguồn và từ tài liệu AWS, nhưng chưa được chạy thử. Hãy chuẩn bị tinh chỉnh một lần, và chạy các lần thử đầu tiên với audio ngắn, không nhạy cảm.
:::

Thứ tự các bước:

1. Lấy **credentials tạm thời** cho một danh tính riêng, quyền tối thiểu (không dùng root, không dùng AdministratorAccess).
2. Chọn **region** (`AWS_REGION`, mặc định `ap-southeast-1`).
3. Tạo một **S3 bucket** riêng tư cho lab.
4. Gắn **chính sách IAM** trong trang này.
5. Điền `backend/.env` và khởi động lại backend.
6. Chạy **kiểm tra kết nối**, rồi một lần thử thật ngắn cho từng dịch vụ.
7. Nắm rõ **chi phí** và cách **dọn dẹp**.

## Lab giao tiếp với AWS như thế nào {#architecture}

```mermaid
flowchart LR
    UI["Trình duyệt"] -->|"không bao giờ có AWS key"| BE["Backend của lab (boto3)"]
    BE -->|"credential chain: AWS_PROFILE / SSO / env / file"| STS["STS GetCallerIdentity"]
    BE -->|"PutObject input.wav"| S3["S3 bucket / AWS_S3_PREFIX / uuid /"]
    BE -->|"StartTranscriptionJob sabl-uuid"| TB["Transcribe batch"]
    TB -->|"đọc input.wav, ghi output.json"| S3
    BE -->|"luồng audio HTTP/2"| TS["Transcribe streaming"]
    BE -->|"Converse"| BR["Bedrock: apac.amazon.nova-lite-v1:0"]
    BE -->|"DescribeVoices, SynthesizeSpeech"| PO["Polly"]
```

- Credentials **chỉ do backend xác định**, thông qua chuỗi nguồn credentials chuẩn của AWS (credential provider chain), có thể thu hẹp về một profile bằng `AWS_PROFILE`. Access key không bao giờ được nhận từ frontend và không bao giờ được ghi cứng trong mã [ref:aws-common].
- Mọi AWS client dùng region trong `AWS_REGION`, timeout kết nối 10 s, timeout đọc 120 s và tối đa 3 lần thử theo chế độ retry chuẩn [ref:aws-common].
- Mọi thao tác cloud đều cần một lần bấm rõ ràng và xác nhận rằng dữ liệu sẽ rời khỏi máy tính.

## Bước 1 — Credentials {#credentials}

### Không bao giờ dùng root hay AdministratorAccess {#never-root}

AWS khuyến nghị người dùng truy cập bằng **credentials tạm thời** thông qua liên kết danh tính (IAM Identity Center), bảo vệ tài khoản root và không dùng root cho công việc hằng ngày, và cấp quyền theo nguyên tắc **quyền tối thiểu** (least privilege) [ref:iam-best-practices]. Với phòng lab, điều đó có nghĩa:

- **không** tạo access key cho tài khoản root;
- **không** gắn `AdministratorAccess` (hay `PowerUserAccess`) cho danh tính mà backend sử dụng;
- chỉ cấp cho danh tính của backend [chính sách bên dưới](#iam-policy). Việc tạo bucket và chính sách là việc quản trị làm một lần, bằng một danh tính khác có quyền cao hơn.

### Backend tìm credentials ở đâu {#credential-chain}

boto3 dò theo một danh sách nguồn và dừng ở nguồn đầu tiên cung cấp được credentials. Các nguồn liên quan trên máy cá nhân, theo thứ tự [ref:boto3-credentials]:

1. Biến môi trường `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` và `AWS_SESSION_TOKEN` (biến cuối dành cho credentials tạm thời).
2. Thiết lập assume role trong `~/.aws/config`.
3. Thiết lập **IAM Identity Center (SSO)** trong `~/.aws/config`.
4. File credentials dùng chung `~/.aws/credentials`.
5. File cấu hình `~/.aws/config`.

Phòng lab truyền `AWS_PROFILE` trong `backend/.env` cho boto3 làm tên profile, nên khi đã đặt profile, backend dùng đúng profile đó [ref:aws-common]. Trên Windows, `~` là thư mục người dùng, ví dụ `C:\Users\ban\.aws\`.

### Cách A (khuyến nghị): IAM Identity Center với AWS CLI {#cred-sso}

Cách này cho credentials ngắn hạn, được CLI và boto3 tự làm mới từ phiên đăng nhập đã lưu [ref:cli-sso].

1. Đề nghị quản trị viên AWS cấp một **permission set** IAM Identity Center chỉ chứa [chính sách của lab](#iam-policy), cùng **SSO start URL** và **SSO region**.
2. Cài AWS CLI v2, rồi chạy:

```powershell
aws configure sso
```

3. Trả lời các câu hỏi: tên phiên (ví dụ `lab-sso`), start URL, SSO region, và registration scope `sso:account:access`. Trình duyệt sẽ mở để bạn chấp thuận đăng nhập; sau đó chọn tài khoản và role, đặt region mặc định là `ap-southeast-1` và đặt tên profile, ví dụ `speech-lab` [ref:cli-sso].
4. Đăng nhập (lặp lại mỗi khi phiên hết hạn) và xác nhận danh tính:

```powershell
aws sso login --profile speech-lab
aws sts get-caller-identity --profile speech-lab
```

5. Trong `backend/.env`, đặt `AWS_PROFILE=speech-lab`.

`sts get-caller-identity` không cần bất kỳ quyền IAM nào, nên luôn chạy được khi credentials hợp lệ [ref:sts-gci]. Khi xong việc trong ngày, `aws sso logout` sẽ xóa credentials đã lưu [ref:cli-sso].

### Cách B: một role hoặc profile có sẵn {#cred-profile}

Nếu tổ chức cấp cho bạn một role để assume (cấu hình bằng `role_arn` và `source_profile` trong `~/.aws/config`), hãy đặt tên profile đó vào `AWS_PROFILE`. boto3 tự lấy credentials tạm thời cho role [ref:boto3-credentials].

### Cách C: biến môi trường (chỉ với credentials tạm thời) {#cred-env}

Nếu bạn được cấp credentials tạm thời (key id, secret và **session token**), có thể đặt chúng cho một phiên PowerShell trước khi khởi động backend:

```powershell
$env:AWS_ACCESS_KEY_ID = "<temporary key id>"
$env:AWS_SECRET_ACCESS_KEY = "<temporary secret>"
$env:AWS_SESSION_TOKEN = "<session token>"
cd backend
.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Trường hợp này để trống `AWS_PROFILE`. Không ghi secret key vào `backend/.env`, vào mã nguồn hay bất kỳ file nào có thể bị commit. Access key dài hạn của IAM user là phương án cuối cùng; nếu buộc phải dùng, hãy để trong `~/.aws/credentials`, giới hạn theo chính sách của lab và xoay vòng (rotate) định kỳ [ref:iam-best-practices].

::: note Ứng dụng hiển thị gì
Màn hình [Cài đặt](/settings) không bao giờ hiển thị secret của AWS; backend thậm chí không đọc access key từ cấu hình của nó. Trạng thái provider chỉ cho biết credentials được tìm thấy bằng cách nào (ví dụ `credentials found via 'sso'`). Trạng thái đó chỉ kiểm tra credentials **có tồn tại**; phiên SSO hết hạn chỉ được phát hiện khi bấm **Kiểm tra (Check)** hoặc khi gọi thật [ref:aws-common].
:::

## Bước 2 — Chọn region {#region}

`AWS_REGION` (mặc định `ap-southeast-1`, Asia Pacific Singapore) được dùng cho **mọi** AWS client của lab: S3, Transcribe, Bedrock Runtime, Polly và STS [ref:config].

::: vendor Mức độ hỗ trợ do AWS công bố (mở ngày 2026-12-09)
Tiếng Việt (`vi-VN`) được Amazon Transcribe hỗ trợ cho **cả batch và streaming** [ref:transcribe-languages]. `ap-southeast-1` có cả endpoint batch (`transcribe.ap-southeast-1.amazonaws.com`) và endpoint streaming (`transcribestreaming.ap-southeast-1.amazonaws.com`) [ref:transcribe-endpoints]. Nova Lite **không** chạy in-region tại `ap-southeast-1`; mô hình được gọi qua **APAC geo inference profile** `apac.amazon.nova-lite-v1:0`, với các region đích cho yêu cầu xuất phát từ Singapore là ap-northeast-1 (Tokyo), ap-northeast-2 (Seoul), ap-northeast-3 (Osaka), ap-south-1 (Mumbai), ap-southeast-1 (Singapore) và ap-southeast-2 (Sydney) [ref:bedrock-nova-lite].
:::

Nếu chọn region khác, hãy kiểm tra lại cả ba điều: một số region không có streaming cho `vi-VN` (bảng ngôn ngữ liệt kê các ngoại lệ) [ref:transcribe-languages], bucket phải được tạo ở region đó, và `BEDROCK_MODEL_ID` phải là mô hình hoặc inference profile gọi được từ region đó [ref:bedrock-ip-support].

::: warning Vị trí xử lý dữ liệu khi dùng cross-region inference
Với `apac.amazon.nova-lite-v1:0`, transcript bạn gửi đi tóm tắt có thể được xử lý ở bất kỳ region đích nào nêu trên, không chỉ ở Singapore [ref:bedrock-nova-lite]. Nếu có yêu cầu về nơi lưu trữ/xử lý dữ liệu, hãy kiểm tra các region đích bằng `GetInferenceProfile` từ region nguồn của bạn, như AWS khuyến nghị [ref:bedrock-ip-support].
:::

## Bước 3 — Tạo S3 bucket {#s3-bucket}

Transcribe **batch** đọc đầu vào từ S3 và ghi kết quả JSON vào S3, nên cần một bucket thuộc sở hữu của bạn. Streaming, Bedrock và Polly không dùng S3.

### Tạo bucket riêng tư {#bucket-create}

Dùng danh tính quản trị cho bước làm một lần này. Tên bucket là duy nhất trên toàn cầu, nên hãy chọn tên không trùng.

```powershell
$Bucket = "ten-bucket-lab-duy-nhat-cua-ban"
$Region = "ap-southeast-1"
aws s3api create-bucket --bucket $Bucket --region $Region --create-bucket-configuration LocationConstraint=$Region --profile your-admin-profile
aws s3api put-public-access-block --bucket $Bucket --public-access-block-configuration "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true" --profile your-admin-profile
aws s3api get-public-access-block --bucket $Bucket --profile your-admin-profile
```

- Ngoài `us-east-1`, bắt buộc phải có `LocationConstraint`, nếu không bucket sẽ được tạo ở `us-east-1` [ref:s3-create-bucket].
- Bucket mới mặc định không cho phép truy cập công khai; dù vậy AWS vẫn khuyến nghị bật cả bốn thiết lập Block Public Access cho mọi bucket [ref:s3-bpa]. Phòng lab không bao giờ cần truy cập công khai.
- Tạo bucket cùng region với `AWS_REGION`: backend dùng một region duy nhất cho mọi client.
- Giữ chế độ mã hóa mặc định. Nếu bạn chọn KMS key do khách hàng quản lý, danh tính còn cần quyền KMS trên key đó, mà chính sách dưới đây không bao gồm [ref:transcribe-iam-examples].

### Tùy chọn: lifecycle rule làm lưới an toàn {#bucket-lifecycle}

Phòng lab tự xóa object của mình sau mỗi job (xem [Dọn dẹp](#cleanup)). Một lifecycle rule sẽ xóa những gì còn sót lại nếu backend bị dừng giữa chừng. Lưu nội dung sau thành `lifecycle.json`:

```json
{
  "Rules": [
    {
      "ID": "expire-speech-lab-temp",
      "Filter": { "Prefix": "speech-ai-benchmark-lab/" },
      "Status": "Enabled",
      "Expiration": { "Days": 1 },
      "AbortIncompleteMultipartUpload": { "DaysAfterInitiation": 1 }
    }
  ]
}
```

```powershell
aws s3api put-bucket-lifecycle-configuration --bucket $Bucket --lifecycle-configuration file://lifecycle.json --profile your-admin-profile
```

Rule chỉ áp dụng cho các key dưới prefix, giống bộ lọc prefix trong ví dụ của AWS [ref:s3-lifecycle]. Nếu đổi `AWS_S3_PREFIX`, hãy đổi cả rule. Việc hết hạn theo lifecycle không diễn ra tức thì, nên cơ chế dọn dẹp của ứng dụng vẫn là cơ chế chính.

## Bước 4 — Gắn chính sách IAM quyền tối thiểu {#iam-policy}

### Mã nguồn thực sự gọi những gì {#api-calls}

Chính sách được xây dựng từ mọi lời gọi AWS trong backend [ref:transcribe-code] [ref:polly-code] [ref:summarizers-code] [ref:aws-common]:

| Tính năng | Lời gọi API của lab | Quyền IAM |
|---|---|---|
| Transcribe batch | S3 `PutObject` (input.wav), `GetObject` (output.json), `DeleteObject` (cả hai, khi dọn dẹp) | `s3:PutObject`, `s3:GetObject`, `s3:DeleteObject` |
| | `StartTranscriptionJob` có gửi `Tags` | `transcribe:StartTranscriptionJob` + `transcribe:TagResource` (bắt buộc khi gửi tag) [ref:transcribe-iam-actions] |
| | `GetTranscriptionJob` (hỏi trạng thái), `DeleteTranscriptionJob` (dọn dẹp) | `transcribe:GetTranscriptionJob`, `transcribe:DeleteTranscriptionJob` |
| | Transcribe đọc đầu vào và ghi đầu ra trong bucket của bạn | `s3:GetObject`, `s3:ListBucket`, `s3:PutObject` trên bucket, như ví dụ input/output bucket của AWS [ref:transcribe-iam-examples] |
| Kiểm tra batch | STS `GetCallerIdentity`, `ListTranscriptionJobs(MaxResults=1)`, S3 `HeadBucket` | STS không cần quyền [ref:sts-gci]; `transcribe:ListTranscriptionJobs`; `s3:ListBucket` cho HeadBucket [ref:s3-headbucket] |
| Transcribe streaming | `StartStreamTranscription` qua HTTP/2 (SDK amazon-transcribe) | `transcribe:StartStreamTranscription` |
| Tóm tắt Bedrock | `bedrock-runtime` `Converse` (không streaming) | `bedrock:InvokeModel` trên inference profile, mô hình bên dưới và project [ref:bedrock-converse] |
| Polly | `DescribeVoices`, `SynthesizeSpeech` | `polly:DescribeVoices`, `polly:SynthesizeSpeech` [ref:polly-iam-actions] |

### Chính sách {#policy-json}

Thay `YOUR-LAB-BUCKET` bằng tên bucket và `111122223333` bằng số tài khoản 12 chữ số của bạn. Nếu bạn đổi `AWS_REGION`, `AWS_S3_PREFIX` hoặc `BEDROCK_MODEL_ID`, hãy đổi các ARN tương ứng.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "LabS3ObjectsUnderPrefix",
      "Effect": "Allow",
      "Action": ["s3:PutObject", "s3:GetObject", "s3:DeleteObject"],
      "Resource": "arn:aws:s3:::YOUR-LAB-BUCKET/speech-ai-benchmark-lab/*"
    },
    {
      "Sid": "LabS3BucketLevel",
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::YOUR-LAB-BUCKET"
    },
    {
      "Sid": "TranscribeStartListStream",
      "Effect": "Allow",
      "Action": [
        "transcribe:StartTranscriptionJob",
        "transcribe:TagResource",
        "transcribe:ListTranscriptionJobs",
        "transcribe:StartStreamTranscription"
      ],
      "Resource": "*"
    },
    {
      "Sid": "TranscribeOwnJobsOnly",
      "Effect": "Allow",
      "Action": ["transcribe:GetTranscriptionJob", "transcribe:DeleteTranscriptionJob"],
      "Resource": "arn:aws:transcribe:ap-southeast-1:111122223333:transcription-job/sabl-*"
    },
    {
      "Sid": "PollyVoicesAndSynthesis",
      "Effect": "Allow",
      "Action": ["polly:DescribeVoices", "polly:SynthesizeSpeech"],
      "Resource": "*"
    },
    {
      "Sid": "BedrockNovaLiteProfile",
      "Effect": "Allow",
      "Action": "bedrock:InvokeModel",
      "Resource": [
        "arn:aws:bedrock:ap-southeast-1:111122223333:inference-profile/apac.amazon.nova-lite-v1:0",
        "arn:aws:bedrock:ap-southeast-1:111122223333:project/*"
      ]
    },
    {
      "Sid": "BedrockNovaLiteOnlyThroughProfile",
      "Effect": "Allow",
      "Action": "bedrock:InvokeModel",
      "Resource": "arn:aws:bedrock:*::foundation-model/amazon.nova-lite-v1:0",
      "Condition": {
        "StringLike": {
          "bedrock:InferenceProfileArn": "arn:aws:bedrock:ap-southeast-1:111122223333:inference-profile/apac.amazon.nova-lite-v1:0"
        }
      }
    }
  ]
}
```

Tạo chính sách dưới dạng customer managed policy (IAM console → Policies → Create policy → JSON) rồi gắn vào role hoặc permission set mà backend sử dụng. Phần kiểm tra chính sách của IAM Access Analyzer trong trình soạn thảo là một lớp kiểm tra bổ sung hữu ích [ref:iam-best-practices].

### Vì sao từng câu lệnh được viết như vậy {#policy-explained}

- **Object S3** bị giới hạn trong prefix của lab. Backend ghi các key dạng `speech-ai-benchmark-lab/<uuid>/input.wav` và `.../output.json` [ref:transcribe-code].
- **s3:ListBucket** trên bucket là cần thiết vì phép kiểm tra batch gọi `HeadBucket`, mà thao tác này đòi hỏi `s3:ListBucket` [ref:s3-headbucket], và vì chính ví dụ input bucket cho Transcribe của AWS cũng cấp quyền này [ref:transcribe-iam-examples]. Quyền này cho phép liệt kê tên các key trong bucket — thêm một lý do để dùng bucket riêng cho lab.
- **StartTranscriptionJob, TagResource, ListTranscriptionJobs, StartStreamTranscription** không có loại tài nguyên (resource type) trong Service Authorization Reference, nên cần `"Resource": "*"` [ref:transcribe-iam-actions]. `TagResource` được liệt kê là hành động bổ sung mà `StartTranscriptionJob` yêu cầu; lab gắn tag `created-by=speech-ai-benchmark-lab` cho mọi job, nên thiếu quyền này thì việc tạo job sẽ bị từ chối.
- **Get / DeleteTranscriptionJob** hỗ trợ tài nguyên `transcriptionjob`, nên được giới hạn trong các job tên `sabl-*` — đúng dạng tên mà lab sinh ra [ref:transcribe-iam-actions] [ref:transcribe-code].
- Các hành động **Polly** được cho phép trên `*`; lab không dùng lexicon hay giọng tùy chỉnh [ref:polly-iam-actions].
- **Bedrock**: khi dùng inference profile, AWS yêu cầu quyền trên profile **và** trên foundation model ở mỗi region đích; điều kiện `bedrock:InferenceProfileArn` đảm bảo mô hình chỉ được gọi qua profile này [ref:bedrock-ip-prereq]. Converse "yêu cầu quyền `bedrock:InvokeModel` trên cả đích suy luận và project", kể cả project mặc định của tài khoản khi không chỉ định project [ref:bedrock-converse]; ARN `project/*` theo đúng định dạng tài nguyên `project` trong Service Authorization Reference [ref:bedrock-authz].
- **Không cần câu lệnh STS**: `GetCallerIdentity` chạy được mà không cần quyền [ref:sts-gci].
- Cố ý không đưa vào: `iam:PassRole` (lab không truyền data-access role), `bedrock:InvokeModelWithResponseStream` (lab không stream Bedrock), quyền tạo hoặc xóa bucket S3, và mọi ký tự đại diện `*:*`.

::: unverified Cần xác nhận ở lần chạy thật đầu tiên
(1) Tài nguyên `project/*` có bắt buộc với tài khoản chưa từng tạo Bedrock project hay không — được đưa vào vì tài liệu Converse nêu vậy, nhưng chưa được chạy thử. (2) Transcribe có cần thêm quyền `s3:GetObject` / `s3:PutObject` từ danh tính của bạn ngoài những gì chính sách đã cấp hay không (chính sách đã cấp cả hai trong prefix). (3) Custom vocabulary: mã nguồn có thể truyền `vocabulary_name`; dùng tính năng này cần thêm quyền Transcribe không có trong chính sách này.
:::

### Siết chặt thêm (tùy chọn) {#policy-hardening}

Khi chính sách đã chạy đúng, bạn có thể siết thêm và kiểm thử lại:

- thêm `"Condition": {"StringEquals": {"transcribe:OutputBucketName": "YOUR-LAB-BUCKET"}}` cho `StartTranscriptionJob` (hành động này hỗ trợ condition key đó) [ref:transcribe-iam-actions];
- bỏ câu lệnh Polly hoặc Bedrock nếu bạn không dùng các màn hình đó;
- bỏ `transcribe:StartStreamTranscription` nếu chỉ dùng batch.

## Bước 5 — Cấu hình backend {#app-config}

Chỉ có các khóa AWS sau trong `backend/app/core/config.py` [ref:config]:

| Khóa | Mặc định | Ý nghĩa |
|---|---|---|
| `AWS_REGION` | `ap-southeast-1` | Region của mọi AWS client |
| `AWS_PROFILE` | chưa đặt | Tên profile trong `~/.aws/config` (SSO, role hoặc key). Để trống nghĩa là dùng chuỗi mặc định |
| `AWS_S3_BUCKET` | chưa đặt | Bucket cho Transcribe batch. **Bắt buộc với batch**; thiếu thì dòng batch vẫn ở trạng thái **Chưa cấu hình dịch vụ** |
| `AWS_S3_PREFIX` | `speech-ai-benchmark-lab/` | Prefix cho mọi thứ lab ghi lên S3. Không để trống, và luôn khớp với chính sách IAM và lifecycle rule |
| `AWS_CLEANUP` | `true` | Xóa object S3 và job Transcribe của lab sau mỗi lần chạy batch |
| `BEDROCK_MODEL_ID` | `apac.amazon.nova-lite-v1:0` | Mô hình hoặc inference profile cho tóm tắt bằng Bedrock |
| `ALLOW_CLOUD` | `true` | Công tắc tổng: `false` sẽ từ chối mọi lời gọi cloud |

Ví dụ phần AWS trong `backend/.env` (không chứa secret nào):

```text
AWS_REGION=ap-southeast-1
AWS_PROFILE=speech-lab
AWS_S3_BUCKET=ten-bucket-lab-duy-nhat-cua-ban
AWS_S3_PREFIX=speech-ai-benchmark-lab/
AWS_CLEANUP=true
BEDROCK_MODEL_ID=apac.amazon.nova-lite-v1:0
```

Cài nhóm thư viện cloud nếu chưa có (`boto3` và `amazon-transcribe`), rồi khởi động lại backend — thiết lập và phiên AWS được tạo một lần cho mỗi tiến trình:

```powershell
cd backend
py -m uv pip install --python .venv/Scripts/python.exe -e ".[cloud]"
.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Quyền truy cập mô hình Bedrock {#bedrock-access}

::: vendor Quyền truy cập mô hình theo AWS công bố (Bedrock User Guide, mở ngày 2026-12-09)
Quyền truy cập nhiều foundation model của Bedrock được bật sẵn; ở các region thương mại, hầu hết mô hình được kích hoạt ở lần dùng đầu tiên và không cần gửi yêu cầu ở trang **Model access**. Các mô hình bán qua AWS Marketplace cần quyền `aws-marketplace` cho lần đăng ký tự động đầu tiên. Mô hình của **Amazon** không bán qua AWS Marketplace và không có product key [ref:bedrock-model-access]. Nova Lite hỗ trợ Converse API và gọi công cụ phía client (client-side tool calling), nhưng không hỗ trợ structured outputs [ref:bedrock-nova-lite].
:::

Với mặc định `apac.amazon.nova-lite-v1:0`, điều này có nghĩa là không cần quyền Marketplace và không cần điền biểu mẫu — nhưng dự án chưa chạy thử. Bộ tóm tắt của lab dùng Converse với một lời gọi công cụ bắt buộc có input schema chính là schema của bản tóm tắt, đúng vì Nova không có structured output gốc [ref:summarizers-code].

Để xác nhận profile và các region đích trước lần gọi đầu, danh tính quản trị có thể chạy lệnh sau (cần quyền `bedrock:GetInferenceProfile`, quyền mà chính sách của lab cố ý không cấp) [ref:bedrock-ip-support]:

```powershell
aws bedrock get-inference-profile --region ap-southeast-1 --inference-profile-identifier apac.amazon.nova-lite-v1:0 --query "models[].modelArn" --profile your-admin-profile
```

Nếu đổi `BEDROCK_MODEL_ID` sang mô hình khác, hãy cập nhật hai câu lệnh Bedrock trong chính sách, và kiểm tra xem mô hình đó có cần quyền Marketplace hay biểu mẫu use case không (một số mô hình Anthropic cần) [ref:bedrock-model-access].

## Amazon Transcribe: batch hay streaming? {#transcribe-modes}

| | Batch (`aws-transcribe-batch`) | Streaming (`aws-transcribe-streaming`) |
|---|---|---|
| Cách hoạt động | Tải WAV lên S3 → tạo job → hỏi trạng thái → đọc JSON từ S3 | Luồng sự kiện HTTP/2, PCM 16-bit gửi theo từng mẩu 100 ms |
| Cần S3 | Có (`AWS_S3_BUCKET`) | Không |
| Nhãn người nói | Có (màn hình Phân đoạn người nói, tối đa `max_speakers`, mặc định 4) | Lab không dùng |
| Dùng ở đâu trong ứng dụng | File, Benchmark, Phân đoạn người nói | Trực tiếp (streaming thật); Benchmark (phát lại mô phỏng thời gian thực) |
| Độ trễ | Gồm cả truyền S3 và thời gian xếp hàng job — không dùng cho trực tiếp | Có kết quả tạm thời ngay khi đang nói |
| Giá (ap-southeast-1) | 0,0001 USD mỗi giây | 0,0001667 USD mỗi giây |

### Chi tiết batch {#transcribe-batch}

Với mỗi lần chạy, backend [ref:transcribe-code]:

1. tải lên `s3://AWS_S3_BUCKET/AWS_S3_PREFIX<uuid>/input.wav`;
2. tạo job `sabl-<uuid>` với `LanguageCode=vi-VN`, sample rate của file WAV, đầu ra ghi vào `.../output.json` trong cùng bucket, và tag `created-by=speech-ai-benchmark-lab`;
3. hỏi trạng thái bằng `GetTranscriptionJob`, chờ 1 s rồi tăng dần tới tối đa 5 s giữa các lần hỏi;
4. đọc `output.json`, phân tích từ, mốc thời gian, độ tin cậy và nhãn người nói;
5. nếu `AWS_CLEANUP=true`, xóa cả hai object và job — kể cả khi job thất bại hoặc bị hủy.

Một file audio batch có thể dài tới 4 giờ (28.800 s) và 2 GB; tối thiểu 500 ms [ref:transcribe-endpoints].

### Chi tiết streaming {#transcribe-streaming}

Client streaming là SDK streaming Python chính thức, dùng chung credentials của boto3 (kể cả SSO) thông qua một bộ chuyển đổi nhỏ [ref:transcribe-code]. Audio được gửi dạng PCM 16-bit little-endian theo từng mẩu 100 ms, khớp với khuyến nghị của AWS là ưu tiên PCM và dùng mẩu 50–200 ms [ref:transcribe-streaming]. Trong benchmark, file được phát lại với tốc độ thời gian thực, nên **thời gian xử lý luôn ít nhất bằng độ dài audio theo thiết kế** — hãy so sánh streaming theo độ trễ, không theo RTF.

## Amazon Polly (không có tiếng Việt) {#polly}

::: vendor Thông tin do AWS công bố (Languages in Amazon Polly, mở ngày 2026-12-09)
Danh sách ngôn ngữ của Polly **không** có tiếng Việt [ref:polly-languages].
:::

Vì vậy Polly chỉ là module thử nghiệm chuyển văn bản thành giọng nói cho ngôn ngữ khác (ví dụ giọng tiếng Anh). Danh sách giọng trong ứng dụng được lấy trực tiếp từ `DescribeVoices` ở region của bạn, nên chỉ hiển thị giọng thực sự có ở đó. Ứng dụng giới hạn mỗi yêu cầu 3.000 ký tự; engine mặc định là `standard` và đầu ra là MP3 [ref:polly-code]. Polly không bao giờ được dùng trong benchmark nhận diện giọng nói.

## Bước 6 — Kiểm tra kết nối trong ứng dụng {#connection-checks}

Mở [Quản lý mô hình AI](/models) và bấm **Kiểm tra (Check)** ở từng dòng AWS. Các phép kiểm tra không bao giờ chạy inference có tính phí, nhưng vẫn là lời gọi API thật [ref:models-api]:

| Dòng | Backend làm gì | Thành công chứng minh điều gì |
|---|---|---|
| `aws-transcribe-batch` | có credentials + đã đặt `AWS_S3_BUCKET` → STS `GetCallerIdentity` → `ListTranscriptionJobs(MaxResults=1)` → S3 `HeadBucket` | Credentials hợp lệ, Transcribe truy cập được và có quyền trong region, bucket tồn tại và nhìn thấy được. Trả về tài khoản và ARN của bạn |
| `aws-transcribe-streaming` | đã cài `amazon-transcribe` + có credentials → STS `GetCallerIdentity` | Credentials hợp lệ. **Không** mở luồng streaming, nên quyền `StartStreamTranscription` chỉ được kiểm chứng ở một phiên Trực tiếp thật |
| `summary-bedrock` | có credentials (kiểm tra cục bộ, không gọi mạng) | Chỉ chứng minh credentials tồn tại. Quyền truy cập mô hình và chính sách được kiểm chứng ở lần tóm tắt thật đầu tiên |
| `polly` | `DescribeVoices` (mọi trang kết quả) | Credentials, quyền và region hoạt động; trả về số lượng giọng |

Các phép kiểm tra tương tự từ PowerShell khi backend đang chạy:

```powershell
"aws-transcribe-batch","aws-transcribe-streaming","summary-bedrock","polly" | ForEach-Object {
  Invoke-RestMethod -Method Post "http://127.0.0.1:8000/api/models/$_/health-check"
}
```

Sau đó chạy một lần thử thật ngắn cho từng dịch vụ bạn cần, với 10–30 giây audio không nhạy cảm:

1. **Batch**: [Nhận diện file ghi âm](/file) → Amazon Transcribe (batch) → xác nhận. Sau đó kiểm tra bucket không còn gì sót lại (xem [Dọn dẹp](#cleanup-check)).
2. **Streaming**: [Nhận diện trực tiếp](/live) → Amazon Transcribe (streaming) → nói khoảng 15 giây → Kết thúc.
3. **Bedrock**: [Tóm tắt nội dung](/summary) → dán một đoạn văn ngắn → Amazon Bedrock → xác nhận.
4. **Polly**: [Chuyển văn bản thành giọng nói](/tts) → chọn một giọng tiếng Anh → một câu ngắn.

## Chi phí {#costs}

::: vendor Giá do AWS công bố (mở ngày 2026-12-09)
**Transcribe, ap-southeast-1** (AWS Price List API, công bố 2026-11-21): batch tiêu chuẩn 0,0001 USD mỗi giây; streaming tiêu chuẩn 0,0001667 USD mỗi giây [ref:pricelist-transcribe]. Trang giá ghi việc sử dụng tiêu chuẩn được tính theo từng giây, không có mức tối thiểu, và liệt kê free tier 60 phút mỗi tháng trong 12 tháng kể từ yêu cầu đầu tiên [ref:transcribe-pricing]. **Bedrock Nova Lite, ap-southeast-1** (Price List API, công bố 2026-12-04): đầu vào 0,000081 USD và đầu ra 0,000324 USD cho mỗi 1.000 token, tức 0,081 / 0,324 USD mỗi triệu token [ref:pricelist-bedrock]. **Polly**, mỗi triệu ký tự: Standard 4,00 USD, Neural 16,00 USD, Long-Form 100,00 USD, Generative 30,00 USD; free tier gồm 5 triệu ký tự Standard mỗi tháng [ref:polly-pricing].
:::

Các con số này cũng được lưu trong `backend/configs/pricing.json` (`verified_at` 2026-12-09) và là cơ sở cho ô **Chi phí API** và tab [Ước tính chi phí](/benchmark) [ref:pricing-json].

### Ví dụ tính toán {#cost-example}

| Tình huống | Cách tính | Chi phí |
|---|---|---|
| 1 giờ, Transcribe batch | 3.600 s × 0,0001 | 0,36 USD |
| 1 giờ, Transcribe streaming | 3.600 s × 0,0001667 | khoảng 0,60 USD |
| Benchmark: file 10 phút, 3 lần lặp + 1 lần warm-up, batch | 4 lần × 600 s × 0,0001 | 0,24 USD |
| Tóm tắt Bedrock, **giả sử** 20.000 token vào và 1.000 token ra | 0,02 × 0,081 + 0,001 × 0,324 | khoảng 0,0019 USD |
| Polly, một yêu cầu 3.000 ký tự, Standard | 0,003 × 4,00 | 0,012 USD |

Lưu ý dòng benchmark: **các lần warm-up trên công nghệ cloud cũng bị tính phí**. Số token của Bedrock là giả định để minh họa, không phải số đo.

::: unverified Chưa kiểm chứng
Chưa kiểm tra phí lưu trữ và phí request của S3; khi bật dọn dẹp, object chỉ tồn tại trong thời gian chạy job nên dự kiến rất nhỏ. Chưa xác nhận cách tính giá cho yêu cầu geo cross-region inference (theo region nguồn hay cách khác) trên trang giá Bedrock, vì bảng giá Nova không hiển thị khi mở trang. Điều kiện hưởng free tier phụ thuộc vào tài khoản của bạn.
:::

```calculator
cost
```

## Dọn dẹp {#cleanup}

### Ứng dụng tự xóa những gì {#cleanup-app}

Với `AWS_CLEANUP=true` (mặc định), sau **mỗi** lần chạy batch — thành công, thất bại hay bị hủy — backend xóa đúng hai object `<prefix>/<uuid>/input.wav` và `<prefix>/<uuid>/output.json`, cùng job `sabl-<uuid>` [ref:transcribe-code]. Ứng dụng không bao giờ xóa thứ gì khác trong bucket và không bao giờ xóa bucket. Nếu xóa thất bại, ứng dụng chỉ ghi cảnh báo vào log.

Có thể còn sót tài nguyên khi:

- `AWS_CLEANUP=false` (hữu ích khi gỡ lỗi, nhưng object và bản ghi job sẽ còn lại);
- tiến trình backend bị tắt ngang khi job đang chạy;
- lời gọi xóa thất bại (ví dụ thiếu quyền).

Bản ghi job không bị xóa được Transcribe giữ trong 90 ngày [ref:transcribe-endpoints]. Streaming, Bedrock và Polly không tạo tài nguyên AWS nào. Kết quả lưu cục bộ trong `data/` không bị ảnh hưởng bởi việc dọn dẹp trên AWS.

### Kiểm tra tài nguyên còn sót {#cleanup-check}

```powershell
aws s3 ls "s3://$Bucket/speech-ai-benchmark-lab/" --recursive --profile speech-lab
aws transcribe list-transcription-jobs --region ap-southeast-1 --job-name-contains sabl- --profile speech-lab
```

### Xóa tài nguyên còn sót {#cleanup-manual}

```powershell
aws s3 rm "s3://$Bucket/speech-ai-benchmark-lab/" --recursive --profile speech-lab
aws transcribe delete-transcription-job --region ap-southeast-1 --transcription-job-name sabl-REPLACE-WITH-JOB-ID --profile speech-lab
```

Cả hai lệnh chạy được với chính sách của lab (liệt kê và xóa trong prefix, xóa job `sabl-*`).

### Gỡ bỏ toàn bộ những gì đã tạo cho lab {#cleanup-full}

Khi thôi dùng AWS với phòng lab, dùng danh tính quản trị:

1. Làm rỗng và xóa bucket — chỉ khi bucket được tạo riêng cho lab:

```powershell
aws s3 rb "s3://$Bucket" --force --profile your-admin-profile
```

2. Gỡ và xóa chính sách IAM của lab, và xóa permission set hoặc role đã tạo cho nó.
3. Xóa `AWS_PROFILE` và `AWS_S3_BUCKET` khỏi `backend/.env`, và chạy `aws sso logout`.
4. Một ngày sau, kiểm tra trang billing để chắc chắn không phát sinh phí nữa.

## Xử lý sự cố {#troubleshooting}

| Bạn thấy gì | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| **Chưa cấu hình dịch vụ**: `No AWS credentials found in provider chain` | Không có profile, chưa đăng nhập SSO, không có biến môi trường | Đặt `AWS_PROFILE` và chạy `aws sso login`, rồi khởi động lại backend |
| `AWS credentials error: ... profile ... could not be found` | Tên `AWS_PROFILE` không có trong `~/.aws/config` | Sửa tên; `aws configure list-profiles` liệt kê các profile hiện có |
| `boto3 not installed` / `amazon-transcribe SDK not installed` | Thiếu nhóm thư viện cloud | `py -m uv pip install --python .venv/Scripts/python.exe -e ".[cloud]"` |
| Kiểm tra lỗi token hết hạn / `UnauthorizedSSOToken` | Phiên SSO đã kết thúc | `aws sso login --profile speech-lab`; khởi động lại backend nếu vẫn lỗi |
| Dòng batch **Chưa cấu hình dịch vụ**: `AWS_S3_BUCKET not set` | Thiếu bucket trong `.env` | Đặt giá trị và khởi động lại |
| Kiểm tra batch: `AccessDenied` ở `ListTranscriptionJobs` hoặc 403 ở `HeadBucket` | Chưa gắn chính sách, sai tên bucket trong chính sách, hoặc bucket thuộc tài khoản khác | So ARN trong chính sách với `.env`; kiểm tra danh tính do STS trả về |
| Kiểm tra batch: 404 ở `HeadBucket` | Sai tên bucket hoặc bucket đã bị xóa | Sửa `AWS_S3_BUCKET` |
| Job `FAILED` với lý do liên quan S3 | Transcribe không đọc được đầu vào hoặc không ghi được đầu ra | Kiểm tra region của bucket và các câu lệnh S3; tránh KMS key do khách hàng quản lý hoặc bổ sung quyền KMS |
| Bedrock `AccessDeniedException` | Chính sách thiếu tài nguyên (profile, mô hình, project) hoặc quyền truy cập mô hình chưa kích hoạt | So với [chính sách](#policy-json); xem [Quyền truy cập mô hình Bedrock](#bedrock-access) |
| Bedrock `ValidationException` về model id | Model id không gọi được ở region này (ví dụ id in-region tại Singapore) | Dùng inference profile id `apac.amazon.nova-lite-v1:0` |
| Streaming `LimitExceededException` | Chạm quota số luồng đồng thời (mặc định 25) hoặc thời lượng phiên tối đa | Thử lại sau, giảm số phiên song song [ref:transcribe-streaming] |
| Polly không có giọng tiếng Việt | Polly không hỗ trợ tiếng Việt | Đúng như dự kiến; dùng ngôn ngữ khác [ref:polly-languages] |

## Danh sách kiểm tra {#checklist}

- [ ] Danh tính của backend dùng credentials ngắn hạn (SSO hoặc role), không phải root và không có AdministratorAccess
- [ ] `aws sts get-caller-identity --profile ...` hiển thị đúng role mong đợi
- [ ] `AWS_REGION=ap-southeast-1` (hoặc region khác đã kiểm tra hỗ trợ `vi-VN` batch/streaming và Bedrock)
- [ ] Bucket riêng tư cùng region, đã bật Block Public Access, có lifecycle rule cho prefix (tùy chọn)
- [ ] Đã gắn chính sách IAM của lab, đã điền tên bucket, số tài khoản và region
- [ ] `backend/.env` có `AWS_PROFILE`, `AWS_S3_BUCKET` và không có secret nào; đã khởi động lại backend
- [ ] **Kiểm tra** thành công cho batch, streaming và Polly; lần tóm tắt Bedrock thật đầu tiên thành công
- [ ] Sau lần thử batch đầu tiên, không còn object nào dưới prefix và không còn job `sabl-*`
- [ ] Đã đặt cảnh báo thanh toán (billing alert) trong tài khoản AWS
