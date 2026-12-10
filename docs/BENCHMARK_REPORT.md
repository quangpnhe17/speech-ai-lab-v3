# Benchmark Report

## V3 — Quality-first experiments (2026-12-09)

All numbers measured on this machine (Ryzen 7 5800H, RTX 3050 Ti 4 GB, Windows 11; torch 2.8.0+cu126, NeMo 2.6.2,
jiwer 3.1.0, silero-vad 6.3) with **Parakeet CTC 0.6B vi fp32**. Every run is in Benchmark History (ids below) with its
configuration, audio SHA-256, reference version and evaluation version `v3.0`. Normalized WER/CER (NFC, lowercase,
punctuation removed, diacritics kept, 1 token = 1 syllable). Experiment definitions: `STT_QUALITY_EXPERIMENT_PLAN.md`.

**Reproducibility check:** the V2 numbers were reproduced exactly by the V3 pipeline (fixed 10 s 11.58%, V2 "vad" 7.84%
on VIVOS-long), so V2 and V3 results are comparable.

### V3-B1 Segmentation — VIVOS-long 30 min, GPU (`b5d8e2c3`)

| Segmentation | WER | CER | S / D / I | Chunks | RTF |
|---|---|---|---|---|---|
| Fixed 10 s (Phase-1-like) | 11.58% | 6.88% | 307 / **188** / 56 | 181 | 0.014 |
| Adaptive 10 s, 2 s window (V2 live) | 8.66% | 4.61% | 271 / 99 / 42 | 203 | 0.015 |
| V2 "vad" 10 s, 3 s window | **7.84%** | **4.06%** | 249 / 80 / 44 | 213 | 0.016 |
| Overlap 10 s / 2 s (alignment merge) | 9.96% | 5.54% | 282 / 146 / 46 | 226 | 0.017 |
| Silence (pause-driven, 4–25 s) | 8.39% | 4.21% | 272 / 77 / 50 | 115 | 0.012 |
| Silero VAD (pause-driven, 4–25 s) | 8.43% | 4.16% | 278 / **70** / 53 | 116 | 0.023 |
| Hybrid (Silero + 1 s overlap at forced cuts) | 8.43% | 4.16% | 278 / 70 / 53 | 116 | 0.022 |
| Full file (Parakeet internal ~30 s) | 9.18% | 4.61% | 292 / 85 / 60 | 1 | 0.010 |

Findings: every pause-aware method beats fixed 10 s (deletions 188 → 70–99). Pause-driven methods have the fewest
deletions with half the number of engine calls, but the V2 adaptive cut with a 3 s window has the lowest WER on this
**synthetic** file (regular 0.4 s silences everywhere). Hybrid = Silero because no forced cut occurred. No general ranking
is claimed.

### V3-D1 Merging — VIVOS-long, overlap 10 s / 2 s, GPU (`f1af76ef`)

| Merge | WER | S / D / I | Suspected repeats |
|---|---|---|---|
| Concatenate (Phase-1 style) | **30.56%** | 298 / 86 / **1070** | 32 |
| Timestamp ownership | 12.27% | 290 / 137 / 157 | 109 |
| Overlap alignment | **9.96%** | 282 / 146 / 46 | 2 |

Concatenating outputs of overlapping audio triples WER through duplicated text; alignment is required whenever chunks overlap.

### V3-E1 Sentence boundaries and boundary repair — VIVOS-50 joined (233 s, punctuated reference), GPU (`7d96329e`)

| Configuration | WER | Sentence F1 | Comma F1 | Repaired joins |
|---|---|---|---|---|
| Fixed 10 s, raw | 9.28% | 0.418 | 0.339 | — |
| Fixed 10 s + boundary repair | 9.28% | 0.394 | 0.339 | 1 |
| Silence (pause-driven), raw | **7.84%** | **0.585** | 0.227 | — |
| Silence + boundary repair | 7.84% | 0.585 | 0.227 | 0 |
| Full file | 8.96% | 0.540 | 0.314 | — |

Pause-driven cutting improves both content (WER −1.4 pt) and sentence boundaries (F1 +0.17). The boundary-repair rule
did **not** help (only one join qualified; F1 dropped) — it stays an optional, off-by-default experiment. The punctuated
reference comes from the corpus mirror (origin not verified): indicative only.

### V3-C1 Preprocessing — VIVOS-50, full utterance, GPU (`7585dd89`)

None / peak normalization / RMS −20 dBFS / high-pass 80 Hz / DC removal: **WER 5.76%, CER 2.78% for all five**; comma
F1 0.60 (0.585 with RMS). No preprocessing benefit on clean studio audio → all options remain off by default. Untested on
noisy recordings.

### V3-F2 Live strategies — VIVOS-50 joined, replay at 1× real time through the live pipeline, GPU (`23b9ca81`)

| Live strategy | WER | Sentence F1 | Segments | Finalization lag (mean) | First text after | Final after stop | Partial stability | Real time |
|---|---|---|---|---|---|---|---|---|
| **Endpoint (speech-driven, default)** | **6.24%** | **0.763** | 34 | 0.46 s | 2.2 s | 0.14 s | 0.83 | kept up |
| Adaptive 10 s (V2 live) | 7.68% | 0.548 | 26 | 0.97 s | 2.3 s | 0.19 s | 0.84 | kept up |
| Fixed 10 s (Phase-1-like) | 9.28% | 0.418 | 24 | 0.14 s | 2.3 s | 0.24 s | 0.83 | kept up |

“Finalization lag” = audio time between the end of a segment and its final event. With fixed/adaptive 10 s chunks the
user additionally waits for the chunk to fill (up to 10 s after speaking); with endpointing the final arrives ~0.5 s after
the speaker pauses. “First text” includes interim (partial) results. One run per strategy, synthetic continuous read
speech — repeat on real discussions before drawing conclusions.

### V3-B2 Telephone conversation (`4a626b8a`)

Fixed 10 s: 30 chunks · silence: 20 · Silero: 21 · full: 1. **No reference transcript → no WER**; listed only to show that
the strategies run on real 2-speaker audio.

### Blocked / not verified in V3

| Item | Status |
|---|---|
| Gemini (any pipeline), Amazon Transcribe batch/streaming | BLOCKED — no credentials |
| Tri Duc Legacy Baseline | BLOCKED — STT source not available (see `TRIDUC_LEGACY_BASELINE.md`) |
| Conversational / multi-speaker / accent / noisy quality | NOT VERIFIED — no dataset with a verified reference |
| Real microphone | NOT VERIFIED by the agent (fake capture device fed with real speech only) |

---

# V2 report (kept for reference)


Ngày đo: 2026-12-09. Mọi số liệu dưới đây là **đo thực tế** trên máy phát triển, lấy từ `data/benchmarks/<run id>/results.json`
(xem chi tiết và export tại màn hình *Benchmark History*). Không có số liệu ước đoán hay giả lập.

## 1. Môi trường đo

| Thành phần | Giá trị |
|---|---|
| Máy | Laptop, AMD Ryzen 7 5800H (8C/16T), RAM 27.9 GB |
| GPU | NVIDIA GeForce RTX 3050 Ti Laptop **4 GB**, driver 546.30 (WDDM) |
| OS | Windows 11 (native, không WSL) |
| Runtime | Python 3.11.17, torch 2.8.0+cu126, nemo_toolkit 2.6.2, transformers 4.53.3, jiwer 3.1.0 |
| Chế độ | Sequential, 1 model local resident trên GPU, 1 inference worker |

## 2. Dữ liệu

| Dataset | Mô tả | Reference | Trong training Parakeet? |
|---|---|---|---|
| VIVOS-50 | 50 câu từ VIVOS test (rải đều 1000 câu), 213.7 s, đọc trong phòng yên tĩnh | Con người (VIVOS gốc, không dấu câu) | **Không** (blind test theo model card) |
| VIVOS-long | 1000 câu VIVOS test đầu nối nhau (0.4 s lặng), **1804.9 s ≈ 30 phút** | Ghép reference | Không |
| Hội thoại 2 người | Cuộc gọi thật 5 phút (datahiveai), mỗi người một kênh stereo | Không có transcript; RTTM suy ra từ VAD từng kênh (gần đúng) | Không |

**Giới hạn quan trọng**: VIVOS là giọng **đọc**, sạch, một người nói. Kết quả **lạc quan** so với lớp học thật (nhiều người, ồn, nói tự nhiên, xen tiếng Anh).
Strict WER cao (~22–27%) chủ yếu do reference VIVOS không có chữ hoa/dấu câu trong khi model có xuất; dùng **normalized WER** để so sánh.

## 3. Kết quả

### B1 — Parakeet CPU vs GPU, precision (VIVOS-50, 3 repeats + 1 warm-up, 150 mẫu/target) — run `984090bf`

| Target | WER | CER | RTF | Latency mean / p50 / p95 (s) | Cold load (s) | CPU process avg | RSS peak | VRAM peak (torch) |
|---|---|---|---|---|---|---|---|---|
| CPU fp32 | **5.76%** | 2.78% | 0.151 | 0.644 / 0.594 / 0.968 | 50.9* | 764% (~7.6 core) | 4.4 GB | — |
| GPU fp32 | **5.76%** | 2.78% | **0.034** | 0.147 / 0.140 / 0.158 | 11.4 | 771% | 4.9 GB | 2.37 GB |
| GPU fp16 (autocast) | 8.80% | 6.23% | 0.037 | 0.157 / 0.141 / 0.219 | 11.5 | 754% | 5.6 GB | 2.34 GB |

\* Lần nạp đầu tiên trong process, gồm import NeMo (~10–30 s); các lần nạp sau 6–9 s. GPU cold load gồm CUDA warm-up.
- Parakeet WER 5.76% trên VIVOS-50 phù hợp với số công bố 5.96% (VIVOS test) → dữ liệu và cách đo hợp lý.
- GPU nhanh hơn CPU ~4.4×. **fp16 autocast không nhanh hơn và làm tăng WER** (deletions 21 → 78) → không khuyến nghị.
- CPU ~0.15 RTF: một server CPU 8 nhân xử lý ~6–7 luồng audio thời gian thực theo lý thuyết (chưa tính hàng đợi).

### B2 — Parakeet vs PhoWhisper-small (GPU, VIVOS-50) — run `fd902f58`

| Target | WER | CER | RTF | Latency mean (s) | VRAM peak |
|---|---|---|---|---|---|
| Parakeet CTC 0.6B fp32 | 5.76% | 2.78% | **0.031** | 0.134 | 2.37 GB |
| PhoWhisper-small fp16 | **0.64%** ⚠ | 0.45% | 0.155 | 0.662 | 0.77 GB |

⚠ **Không dùng con số PhoWhisper này để kết luận.** Paper PhoWhisper công bố WER 6.33% (small) trên VIVOS test; kết quả 0.64% thấp hơn ~10 lần
⇒ rất có thể các câu VIVOS này nằm trong dữ liệu huấn luyện của checkpoint PhoWhisper (data contamination; danh sách dữ liệu huấn luyện 844 h chưa xác minh được).
Cần so sánh lại trên dữ liệu chắc chắn chưa ai huấn luyện (thu âm lớp học riêng). PhoWhisper chậm hơn Parakeet ~5× trên GPU (decoder autoregressive).

### B4 — Audio dài 30 phút (full file) — run `200595e8`

| Target | WER | CER | RTF | Thời gian xử lý 30 phút | RSS peak | VRAM peak |
|---|---|---|---|---|---|---|
| GPU fp32 | 9.18% | 4.61% | **0.0083** | 15.0 s | 6.6 GB | 2.49 GB |
| CPU fp32 | 9.18% | 4.61% | 0.068 | 123.2 s | 8.0 GB | — |

Audio dài được chia ~30 s theo khoảng lặng bên trong provider; không giữ toàn bộ kết quả trung gian trên GPU.
Audio 60 phút: **chưa đo** (dự kiến tuyến tính: ~30 s GPU, ~4 phút CPU).

### B5 — Chiến lược chia chunk (VIVOS-long 30 phút, GPU) — run `833a2770`

| Chunking | WER | CER | S / D / I | RTF |
|---|---|---|---|---|
| Fixed 5 s | 12.88% | 7.29% | 345 / 176 / 92 | 0.026 |
| **Fixed 10 s (kiểu Phase-1 Trí Đức)** | 11.58% | 6.88% | 307 / 188 / 56 | 0.013 |
| Fixed 20 s | 10.38% | 5.47% | 306 / 126 / 62 | 0.009 |
| Fixed 30 s | 9.88% | 5.31% | 295 / 121 / 54 | 0.008 |
| Overlap 10 s / 2 s (ghép theo căn chỉnh từ) | 9.96% | 5.54% | 282 / 146 / 46 | 0.017 |
| **VAD 10 s (cắt tại khoảng lặng)** | **7.84%** | **4.06%** | 249 / 80 / 44 | 0.016 |
| VAD 20 s | 8.43% | 4.41% | 265 / 84 / 52 | 0.010 |
| Full file (provider tự chia ~30 s theo lặng, B4) | 9.18% | 4.61% | 292 / 85 / 60 | 0.008 |

**Phát hiện quan trọng cho Trí Đức**: cắt cứng 10 s làm WER tăng ~48% tương đối so với cắt tại khoảng lặng cùng độ dài
(11.58% → 7.84%); lỗi chủ yếu là deletions ở ranh giới chunk (188 → 80). Với cùng model, **chỉ đổi cách cắt chunk** đã cải thiện đáng kể.
Lưu ý: VIVOS-long có khoảng lặng 0.4 s giữa các câu nên VAD có lợi thế; hội thoại tự nhiên ít khoảng lặng rõ hơn.

### B6 — Live transcription (Parakeet CPU, chunk 10 s, fake mic VIVOS 48 kHz → AudioWorklet → 16 kHz)
Từ phiên E2E gần nhất (`8ee99e68`, 19.6 s audio, có pause/resume):

| Chỉ số | Giá trị |
|---|---|
| Chunk latency (n=3) | mean 0.95 s, p50 0.95 s (p95: N/A, chưa đủ 20 mẫu) |
| Final transcript sau khi Stop | 0.96 s |
| Sequence gaps / audio bị mất | 0 / 0 (pytest: thời lượng lưu khớp thời lượng gửi tới 10 ms) |

Đây là **chunk-based**, không phải native streaming: transcript cuối của mỗi chunk xuất hiện ~chunk_seconds + ~1 s sau khi nói.

### B7 — Speaker diarization (hội thoại 2 người, 5 phút, GPU) — diarization `8d9ae82b`

| Chỉ số | Giá trị |
|---|---|
| Engine | NVIDIA Streaming Sortformer 4spk v2 (preset very_high_latency) + Parakeet (word timestamps) |
| Thời gian | Diarization 3.9 s, ASR 3.9 s cho 300 s audio |
| DER (collar 0.25 s) vs RTTM gần đúng | **8.9%** (miss 16.0 s, false alarm 3.1 s, confusion 1.9 s / 236.4 s) |
| Số speaker phát hiện | 4 (thực tế 2) — 2 nhãn thừa chiếm rất ít thời lượng |

Chất lượng ASR trên audio điện thoại (băng hẹp) kém rõ rệt so với VIVOS (nhiều từ dính/sai) — không có reference nên không có WER.

### B8 — Concurrency (VIVOS-20, CPU, 4 request đồng thời) — runs `b5605240`, `92b1074b`

| Chỉ số | Run 1 | Run 2 |
|---|---|---|
| Throughput | 8.30 s audio / s | 7.59 s audio / s |
| Requests/s | 2.07 | 1.90 |
| Latency mỗi request mean / p95 | 1.84 / 2.31 s | 2.02 / 2.50 s |
| WER | 10.61% | 10.61% |

80/80 output **giống hệt** chạy tuần tự (WER 10.61% là của 20 câu đầu, khác tập 50 câu). Một instance model xử lý tuần tự
→ concurrency chỉ tăng latency (xếp hàng), không tăng throughput (sequential ≈ 6.6 s audio/s). Muốn tăng throughput cần batching hoặc nhiều instance.

## 4. Chi phí (giá xác minh 2026-12-09)

| Lựa chọn | USD / giờ audio | 100 giờ/tháng |
|---|---|---|
| Amazon Transcribe batch | $0.36 | $36 |
| Amazon Transcribe streaming | $0.60 | $60 |
| Gemini 3.5 Flash-Lite (audio $0.30/M tok, 32 tok/s + output ước tính) | ~$0.09 | ~$9 |
| Parakeet self-host | không có phí API | = chi phí server + vận hành (người dùng nhập) |

Chi phí Gemini chỉ là ước tính vì phụ thuộc số token output thực tế (chưa đo được do thiếu API key).
Self-host **không miễn phí**: một GPU nhỏ đã xử lý 30 phút audio trong 15 s, nhưng vẫn phải trả server/điện/vận hành.

## 5. Chưa đo được (BLOCKED / NOT VERIFIED)

| Hạng mục | Trạng thái | Cần gì |
|---|---|---|
| Gemini (chunk 10 s kiểu Phase-1, full file) | BLOCKED | `GEMINI_API_KEY` |
| Amazon Transcribe batch / streaming / speaker labels | BLOCKED | AWS credentials + S3 bucket |
| Tóm tắt Gemini / Bedrock | BLOCKED | Credentials |
| Polly TTS | BLOCKED | Credentials (và Polly không hỗ trợ tiếng Việt) |
| pyannote, faster-whisper, Silero VAD, KenLM beam search | NOT VERIFIED | Cài đặt thêm |
| Audio 60 phút, nhiều phiên live song song, Docker, WSL2 | NOT VERIFIED | |

## 6. Lỗi tìm thấy nhờ benchmark và đã sửa (bằng chứng)

| Vấn đề | Trước khi sửa | Sau khi sửa |
|---|---|---|
| Lần inference CUDA đầu tiên cấp phát ~4.7 GB trên GPU 4 GB → tràn sang RAM chia sẻ (WDDM) và allocator tái sử dụng vùng tràn | Long audio GPU RTF 0.054, VRAM peak 4.69 GB | RTF **0.0083**, VRAM 2.49 GB (warm-up + `empty_cache` khi nạp) |
| Ghép chunk overlap chỉ dựa timestamp (CTC lệch ~0.1–0.3 s ở biên) → lặp/mất từ | Overlap 10/2: WER 12.27%, insertions 157 | WER **9.96%**, insertions 46 (căn chỉnh văn bản trong vùng overlap) |
| Nhiều model local cùng nằm trên GPU (Parakeet + PhoWhisper + Sortformer = 3.9/4.0 GB) | PhoWhisper ~40 s/câu | Chính sách 1 model/GPU (tự unload model khác) |
| PhoWhisper yêu cầu timestamp token (model không được huấn luyện với chúng) → sinh lặp đến max length | Không dùng được | RTF 0.155 |
| Run GPU ngắn hơn chu kỳ lấy mẫu 0.5 s → không có số CPU/VRAM | N/A | Thêm mẫu cuối (trung bình psutil cả run) |

Các run bị ảnh hưởng đã bị loại khỏi History (bản sao kết quả cũ: `data/discarded/`).

## 7. Khuyến nghị

1. **Parakeet trên GPU là ứng viên self-host mạnh**: WER 5.8% trên VIVOS (khớp công bố), RTF 0.03 (câu ngắn) / 0.008 (audio dài) trên GPU laptop 4 GB; CPU 8 nhân vẫn nhanh hơn thời gian thực ~7 lần.
2. **Thay chunk cứng 10 s bằng chunk cắt tại khoảng lặng** — cải thiện lớn nhất đo được với chi phí gần như bằng 0 (áp dụng được cho cả Gemini).
3. Không dùng fp16 autocast cho Parakeet.
4. Trước khi quyết định: cấp API key/credentials để chạy B3 (Parakeet vs Gemini vs Transcribe) và **thu thập 1–2 giờ audio lớp học thật có transcript** (có đồng ý) — đây là thước đo duy nhất phản ánh đúng bài toán.
