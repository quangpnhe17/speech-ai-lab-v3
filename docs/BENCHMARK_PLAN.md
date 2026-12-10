# Benchmark Plan

## 1. Nguyên tắc
1. Mọi provider dùng **cùng audio** (cùng file chuẩn hoá 16 kHz mono) và **cùng reference**.
2. Reference là transcript **của con người**. Không bao giờ dùng output của một model làm ground truth. Không có reference → WER/CER = N/A.
3. Mặc định **tuần tự** (sequential), một model local tại một thời điểm, worker inference = 1.
4. Tách **cold start** (import + nạp model), **warm-up** (không tính thống kê) và **lần đo**.
5. Percentile chỉ hiển thị khi đủ mẫu: p50 ≥ 2, p95 ≥ 20, p99 ≥ 100; luôn ghi số mẫu.
6. Lưu cấu hình máy, phiên bản thư viện và cấu hình chạy cùng kết quả (reproducible).
7. Không tự tạo kết quả benchmark; chỉ ghi số đo thực.

## 2. Chỉ số
| Nhóm | Chỉ số | Định nghĩa |
|---|---|---|
| Chính xác | WER, CER, S/D/I | jiwer; **normalized**: NFC, lowercase, bỏ dấu câu, giữ dấu thanh; **strict**: NFC, giữ hoa/thường, dấu câu tách thành token |
| | Completeness | (từ reference − deletions) / từ reference |
| | Punctuation P/R/F1 | Chỉ khi reference có dấu câu; căn chỉnh chuỗi dấu câu (proxy, không theo vị trí) |
| Tốc độ | RTF | processing_s / audio_s (không gồm cold start) |
| | Latency | thời gian mỗi request (file/chunk): mean, p50, p95, p99 |
| | TTFT / TTFinal | thời điểm có transcript đầu tiên / cuối cùng |
| | Cold start | `load_s` (import + restore checkpoint) |
| | Preprocess | thời gian FFmpeg decode/resample |
| | Throughput | giây audio xử lý / giây thực (concurrency mode: request/s) |
| Live | chunk latency, queue wait, backlog, final-after-stop | đo trên RecordingSession |
| Tài nguyên | CPU avg/peak | process CPU, 100% = 1 logical core; system CPU 0–100% |
| | RAM avg/peak | RSS của backend |
| | GPU util, VRAM | NVML util; `torch.cuda.max_memory_allocated` |
| Cloud | API calls, tokens, chi phí | từ usage thực tế của response; giá từ `pricing.json` |

Lưu ý: với provider cloud, CPU/RAM chỉ là **client cục bộ**, không phải tài nguyên inference của nhà cung cấp.

## 3. Tokenization tiếng Việt
Tách theo khoảng trắng → 1 token = 1 **âm tiết** (quy ước chuẩn VIVOS/VLSP). Không tách từ ghép (word segmentation),
vì sẽ làm WER phụ thuộc công cụ tách từ.

## 4. Ma trận thử nghiệm
| ID | Audio | Targets | Mục đích |
|---|---|---|---|
| B1 | VIVOS-50 | Parakeet CPU fp32 / GPU fp32 / GPU fp16 | Baseline CPU vs GPU, ảnh hưởng precision |
| B2 | VIVOS-50 | Parakeet GPU vs PhoWhisper-small GPU | So sánh model self-host |
| B3 | VIVOS-50 | Parakeet vs Gemini (chunk 10 s, "Phase-1 style") vs AWS batch | **BLOCKED** đến khi có credentials |
| B4 | VIVOS-long 30 phút | Parakeet CPU / GPU, full | Audio dài: RAM/VRAM, RTF |
| B5 | File 5 phút | chunking full / fixed 5/10/20/30 / overlap / vad | Ảnh hưởng chunking đến WER (cắt giữa câu) |
| B6 | Live (fake mic, VIVOS) | Parakeet CPU, chunk 4–10 s | Latency, backlog, final-after-stop |
| B7 | Hội thoại 2 người 5 phút | Sortformer + Parakeet | DER, alignment |
| B8 | VIVOS-50 | Parakeet CPU concurrency 2/4 | Throughput, queueing |

## 5. Dataset cần chuẩn bị thêm (hướng dẫn)
Cấu trúc: `data/datasets/<name>/manifest.jsonl` + `audio/` + `dataset.json` (license, nguồn, ghi chú training overlap).
Mỗi dòng: `{"id","audio_filepath","duration","text","text_pnc"?, "rttm"?, "tags"}`.

| Loại | Trạng thái | Gợi ý |
|---|---|---|
| 1 người nói | Có (VIVOS) | |
| Giọng Bắc / Trung / Nam | Thiếu | Tự thu (có đồng ý) hoặc ViMD (CC-BY-NC-ND, parquet 317 MB) |
| Việt xen Anh | Thiếu | Tự thu bài giảng có thuật ngữ tiếng Anh |
| 2 người / nhiều người | Có 1 mẫu 2 người (không transcript) | Tự thu thảo luận nhóm + transcript & RTTM thủ công |
| Ồn | Thiếu | Trộn VIVOS với noise (MS-SNSD/MUSAN) ở các mức SNR |
| Nhiều khoảng lặng | Một phần (VIVOS-long) | |
| 30 / 60 phút | 30 phút (ghép) | Bài giảng thật (cần đồng ý) |

**Không** dùng dữ liệu học sinh hoặc dữ liệu nội bộ gửi sang cloud khi chưa có quyền.
