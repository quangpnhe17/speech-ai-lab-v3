# AI Model Research (xác minh ngày 2026-12-09)

Mọi thông tin dưới đây được đối chiếu với tài liệu chính thức tại ngày ghi; mục không xác minh được ghi **NOT VERIFIED**.

## 1. NVIDIA Parakeet CTC 0.6B Vietnamese

Nguồn: https://huggingface.co/nvidia/parakeet-ctc-0.6b-Vietnamese

| Hạng mục | Kết quả |
|---|---|
| Kiến trúc | FastConformer encoder + CTC, ~600M tham số, downsampling 8× |
| Phiên bản | "Parakeet-CTC-0.6B-unified ASR Vietnamese_1.1" (Vietnamese–English code-switch) |
| License | NVIDIA Open Model License (thương mại & phi thương mại) |
| Checkpoint | `parakeet-ctc-0.6b-vi.nemo` 2.44 GB (định dạng NeMo, file duy nhất) |
| Kèm theo | KenLM 4-gram `.bin` 174 MB + lexicon 9.1 MB (beam search "flashlight") |
| NeMo | Model card: "Nemo 2.6"; cài `nemo_toolkit[asr]`. Đã chạy với **2.6.2** |
| Load | `ASRModel.from_pretrained("nvidia/parakeet-ctc-0.6b-Vietnamese")` hoặc `ASRModel.restore_from(path)` (lab dùng restore_from file local → offline) |
| Input | mono; 16 kHz (theo cấu hình preprocessor trong checkpoint: `sample_rate: 16000`) |
| Output | Có chữ hoa + dấu câu (quan sát thực tế; dữ liệu huấn luyện có PnC) |
| Timestamps | `transcribe(..., timestamps=True)` → `hyp.timestamp['word'|'segment'|'char']` — đã kiểm chứng |
| Batch | `transcribe(list, batch_size=N)`; nhận cả numpy array — đã kiểm chứng |
| Audio dài | Card: "giới hạn theo bộ nhớ GPU", không nêu local attention → lab chia chunk ~30 s theo khoảng lặng |
| Native streaming | **Không** có checkpoint/hướng dẫn streaming → lab dùng chunk-based/buffered |
| ONNX | Không có trong repo, card không đề cập → **NOT VERIFIED**, không triển khai |
| Quantization | NVIDIA không công bố; chỉ có bản phái sinh bên thứ ba → **NOT VERIFIED**, không tuyên bố INT8/INT4 |
| WER công bố (không tính PnC) | Blind: VIVOS 5.96, VLSP2021-T2 8.99, ViMD 11.02, Gigaspeech2 11.23 |
| Dữ liệu huấn luyện | CV 20, VietMed-L, LSVSC, FLEURS, InfoRe 2, FOSD, VAIS, VLSP 2020, VSV-1100, MS-SNSD (~2000 h) |
| GPU được NVIDIA test | Ampere, Hopper, Volta, Blackwell; OS khuyến nghị Linux |

Đo thực tế trên máy phát triển: xem [BENCHMARK_REPORT.md](BENCHMARK_REPORT.md). CPU baseline được đo trước, rồi GPU.

**LM/lexicon**: chưa tích hợp vào lab (cần `flashlight-text` — trên Windows chưa xác minh). Đề xuất thử ở bước sau trên Linux.

## 2. Google Gemini (Gemini API)

Nguồn: https://aistudio.google.com/docs/models · /docs/deprecations · /docs/audio · /docs/pricing
(`ai.google.dev/gemini-api/docs/*` hiện chuyển hướng 301 sang `aistudio.google.com/docs/*`).

- `gemini-2.5-flash` **đã ngừng 2026-12-01** (tự định tuyến sang `gemini-3.5-flash-lite`). `gemini-2.0-flash*` ngừng 2026-06-01.
  ⇒ Nếu Trí Đức Phase 1 dùng 2.0/2.5 Flash thì **không thể tái hiện chính xác**; lab dùng `gemini-3.5-flash-lite` (mặc định) và ghi rõ là baseline gần đúng.
- Model nhận audio hiện tại: `gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-2.5-flash-lite`, `gemini-3.5-transcribe` (chuyên STT), `gemini-4-hydrogen`.
- Audio: inline tối đa 20 MB/request (lab: chunk inline; file > 9 phút dùng Files API), tối đa 9.5 giờ/prompt, **32 token/giây audio**.
- Giá (paid, per 1M token): 3.5-flash-lite audio $0.30 / output $2.50; 2.5-flash-lite audio $0.30 / output $0.40; 3.8-flash $0.75 / $3.75 (tăng gấp đôi từ 2027-01-01); 3.5-transcribe $2.00 / $12.00.
- Structured output: model page ghi "Supported"; tham số `response_schema` của SDK google-genai cho `generate_content` — **NOT VERIFIED** từ tài liệu hiện tại (trang structured-output chỉ mô tả Interactions API). Lab parse `resp.parsed` và có fallback validate bằng Pydantic.
- Timestamps: Gemini không trả timestamp âm học; lab dùng timestamp cấp chunk (chính xác theo chunk), tuỳ chọn timestamp do LLM ước lượng (gắn nhãn `llm_estimate`).
- Trạng thái kiểm thử thực tế: **BLOCKED** (không có `GEMINI_API_KEY`).

## 3. Amazon Transcribe

Nguồn: https://docs.aws.amazon.com/transcribe/latest/dg/supported-languages.html · feature-matrix · diarization · API_Settings · general/latest/gr/transcribe.html

- vi-VN: **batch + streaming**; transcribing numbers chỉ batch; custom language model / redaction / call analytics: không.
- Speaker diarization: batch + streaming, không giới hạn ngôn ngữ (suy ra từ feature matrix); `ShowSpeakerLabels` + `MaxSpeakerLabels` 2–30.
- Streaming endpoint có tại ap-southeast-1, us-east-1, ...; giới hạn batch 4 giờ / 2 GB; 25 stream đồng thời mặc định.
- Giá (Price List API, publication 2026-11-21): batch $0.006/phút, streaming ~$0.01/phút ở cả us-east-1 và ap-southeast-1; **tính theo giây, không có mức tối thiểu**.
- Custom vocabulary: hỗ trợ (feature matrix) — chưa xác minh riêng cho vi-VN.
- Trạng thái kiểm thử thực tế: **BLOCKED** (không có AWS credentials / S3 bucket).

## 4. Amazon Bedrock (tóm tắt)

- ap-southeast-1: Nova Lite qua `apac.amazon.nova-lite-v1:0` ($0.081 / $0.324 per 1M in/out); Claude Haiku 4.5 qua `global.` profile ($1 / $5).
- us-east-1: `amazon.nova-lite-v1:0` ($0.06 / $0.24), `amazon.nova-micro-v1:0` ($0.035 / $0.14).
- Nova Lite không có native structured output → lab dùng **forced tool use** với JSON schema.
- Chất lượng tiếng Việt của các model này: **NOT VERIFIED** (AWS không công bố). Trạng thái: **BLOCKED** (không credentials).

## 5. Amazon Polly

- **Không hỗ trợ tiếng Việt** (danh sách 41 ngôn ngữ chính thức). Module TTS lấy danh sách voice trực tiếp từ `DescribeVoices`.
- Giá per 1M ký tự: Standard $4, Neural $16, Generative $30, Long-Form $100.

## 6. Speaker diarization

| Lựa chọn | License | Gated | Ghi chú |
|---|---|---|---|
| `nvidia/diar_streaming_sortformer_4spk-v2` (**mặc định lab**) | CC-BY-4.0 | Không | Tối đa 4 speaker; xử lý audio dài nhờ speaker cache; chạy trên NeMo 2.6.2 — **đã kiểm chứng** |
| `nvidia/diar_sortformer_4spk-v1` | CC-BY-NC-4.0 | Không | Offline, phi thương mại |
| `nvidia/diar_streaming_sortformer_4spk-v2.1` | NVIDIA Open Model License | Không | Chạy được trên NeMo 2.6.2? **NOT VERIFIED** |
| pyannote `speaker-diarization-community-1` (pyannote.audio 4.2.0) | MIT / CC-BY-4.0 | **Có** | Cần torch ≥ 2.8 + torchcodec (Windows: FFmpeg shared build; torch 2.8 ↔ torchcodec 0.7.*). Adapter có sẵn, chưa cài → **NOT VERIFIED** |
| Amazon Transcribe speaker labels | AWS | — | **BLOCKED** (credentials) |

Hướng dẫn pyannote gated: đăng nhập Hugging Face → mở trang model → *Agree and access* (cả pipeline) →
tạo token *read* tại https://huggingface.co/settings/tokens → đặt `HF_TOKEN=...` trong `backend/.env` →
`pip install "pyannote.audio==4.2.*" "torchcodec==0.7.*"` → kiểm tra ở *Model Management → Health*.

Lab **không** dùng LLM để đoán người nói từ transcript.

## 7. Silero VAD
`pip install silero-vad` (6.3, MIT, weights trong wheel, không cần internet; hỗ trợ 8/16 kHz). Lab hiện dùng **energy VAD** (không phụ thuộc thêm) cho chunk VAD và phát hiện im lặng; Silero là tuỳ chọn mở rộng (chưa tích hợp vào pipeline).

## 8. Whisper family (Phase 7)
- **PhoWhisper** (VinAI, BSD-3-Clause; tiny→large 39M–1.55B; WER VIVOS công bố 10.41 → 4.67). Lab chạy qua HF Transformers pipeline (đã có sẵn do NeMo phụ thuộc transformers).
- **faster-whisper** 1.2.1 (CTranslate2; CUDA trên Windows cần cuBLAS 12 + cuDNN 9). Adapter có sẵn; chưa cài đặt → **NOT VERIFIED**. Có bản chuyển đổi PhoWhisper-CT2 bên thứ ba (chưa xác minh chất lượng) — khuyến nghị tự chuyển đổi bằng `ct2-transformers-converter`.

## 9. Dataset đánh giá
| Dataset | License | Trong training Parakeet? | Dùng cho |
|---|---|---|---|
| VIVOS test (mirror `ademax/vivos-vie-speech2text`) | CC-BY-NC-SA-4.0 | **Không** (blind test) | WER/CER, 50 câu (≈3.6 phút) |
| VIVOS-long (ghép 0.4 s im lặng) | như trên | Không | Audio dài 30 phút |
| datahiveai/vietnamese-conversations-sample | CC-BY-4.0 | Không | Diarization 2 người (reference từ VAD mỗi kênh stereo, gần đúng) |
| FLEURS vi_vn / Common Voice / VLSP2020 | — | **Có** | Không dùng làm thước đo chính (thiên lệch có lợi cho Parakeet) |
