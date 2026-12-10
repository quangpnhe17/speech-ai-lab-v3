# API Design

Base URL: `http://127.0.0.1:8000`. OpenAPI/Swagger: `/docs`, schema: `/openapi.json` (45 paths).
Mọi request/response là JSON (trừ upload multipart, file audio, export text).

## Error envelope (chuẩn cho mọi lỗi)

```json
{ "error": { "code": "provider_not_configured", "message": "GEMINI_API_KEY not set", "details": null } }
```

| HTTP | code (ví dụ) | Khi nào |
|---|---|---|
| 400 | `invalid_id`, `bad_request`, `invalid_audio` | UUID sai, audio không đọc được |
| 404 | `not_found` | Entity / provider không tồn tại |
| 409 | `not_ready`, `conflict`, `cancelled` | Kết quả chưa có, recording đang live, job bị huỷ |
| 412 | `provider_not_configured`, `cloud_confirmation_required` | Thiếu credentials / chưa xác nhận gửi cloud |
| 413 / 415 | `file_too_large`, `audio_too_long` / `unsupported_format` | Giới hạn upload |
| 422 | `validation_error` | Sai schema request |
| 429 / 502 | `rate_limited` / `provider_error` | Lỗi provider sau retry có giới hạn |
| 503 | `ffmpeg_missing`, `provider_unavailable` | Thiếu FFmpeg, CUDA không khả dụng |
| 507 | `storage_limit` | Vượt `STORAGE_LIMIT_GB` |

## System
| Method | Path | Mô tả |
|---|---|---|
| GET | `/api/health` | Trạng thái, FFmpeg, provider nào đã cấu hình (không lộ secret) |
| GET | `/api/system/info` | OS, CPU, RAM, disk, GPU, CUDA, version thư viện |
| GET | `/api/system/resources` | CPU/RAM/GPU hiện tại, RSS backend |
| GET | `/api/system/storage` · POST `/api/system/storage/cleanup?days=N` | Dung lượng / dọn dẹp |
| GET/PUT | `/api/settings` | Cấu hình UI không bí mật (data/settings.json) |
| GET | `/api/settings/server` | Cấu hình backend hiệu lực (secret chỉ hiện set/unset) |
| GET | `/api/pricing` · POST `/api/cost/estimate` | Bảng giá đã xác minh · ước tính chi phí tháng |
| GET | `/api/datasets` | Dataset cục bộ (manifest) |

## Models
| Method | Path | Mô tả |
|---|---|---|
| GET | `/api/models` | Tất cả provider/model: capabilities, license, trạng thái thật (loaded/device/size/memory) |
| POST | `/api/models/{id}/download` | Job tải weights (trả job) |
| POST | `/api/models/{id}/load` `{device}` | Nạp model vào CPU/CUDA (đo `load_s`) |
| POST | `/api/models/{id}/unload` · `/reload` | Giải phóng / nạp lại |
| POST | `/api/models/{id}/health-check` | Kiểm tra cấu hình/kết nối, không chạy inference có phí |

## Uploads & Recordings
| Method | Path | Mô tả |
|---|---|---|
| POST | `/api/uploads` (multipart `file`) | Lưu file gốc, ffprobe, chuẩn hoá 16 kHz mono; trả metadata |
| GET | `/api/uploads` · `/api/uploads/{id}` · `/api/uploads/{id}/audio[?normalized=true]` · DELETE | |
| POST | `/api/recordings` `{name?}` | Tạo recording id |
| GET | `/api/recordings` · `/api/recordings/{id}` · `/{id}/audio` · `/{id}/transcript[?timestamps]` · DELETE | |
| WS | `/ws/recordings/{id}` | Live streaming (giao thức bên dưới) |

### Giao thức WebSocket `/ws/recordings/{id}`
Client → server:
- Text `{"type":"start","provider","device","precision","chunk_seconds","partials","sample_rate":16000}`
- Binary: `uint32 LE seq` + PCM16 LE mono 16 kHz (khung 100 ms = 3200 byte)
- Text `{"type":"pause"|"resume"|"stop"|"ping"}`

Server → client:
| type | Nội dung |
|---|---|
| `status` / `ready` | Đang nạp model / sẵn sàng: `mode` (`chunked` \| `native_streaming`), `cold_start_s`, `resume_from_seq` |
| `ack` | `seq`, `received_s` (mỗi 5 khung) |
| `partial` | `start,end,text` (buffered re-decode, model local) |
| `final` | `index,start,end,text,words,latency_s,queue_wait_s,usage` |
| `stats` | `received_s, queue_size, overflow_chunks, backlog_s, last_latency_s` |
| `backpressure` | Inference chậm hơn thời gian thực; audio vẫn an toàn trên đĩa |
| `gap` | `expected, got` — phát hiện mất khung |
| `paused` / `resumed` | `resumed` khi reconnect kèm `finals` và `resume_from_seq` |
| `stopping` / `stopped` | `stopped`: tóm tắt (duration, latency p50/p95, gaps, errors, transcript) |
| `error` | `code, message[, chunk]` |

## Transcription
| Method | Path | Mô tả |
|---|---|---|
| POST | `/api/transcriptions` | Body `TranscriptionCreate`: `source{type: upload\|recording\|dataset,id,name}`, `provider`, `device`, `precision`, `batch_size`, `chunking{strategy: full\|fixed\|overlap\|vad, chunk_seconds, overlap_seconds, skip_silence}`, `reference_text`, `confirm_cloud` → job (id = transcription id) |
| GET | `/api/transcriptions` · `/{id}` (job + metadata) · `/{id}/result` | Kết quả: text, segments, words, metrics, evaluation |
| POST | `/api/transcriptions/{id}/evaluate` `{reference_text}` | Tính WER/CER |
| GET | `/api/transcriptions/{id}/export?format=txt\|json\|srt` | Tải về |
| POST | `/api/transcriptions/{id}/cancel` · DELETE | |

## Benchmark
| Method | Path | Mô tả |
|---|---|---|
| POST | `/api/benchmarks` | `BenchmarkCreate`: `source`, `reference_text`, `targets[]` (provider, device, precision, model, batch_size, chunking), `repeats`, `warmup_runs`, `mode: sequential\|parallel\|concurrency`, `concurrency`, `measure_cold_start`, `confirm_cloud` |
| GET | `/api/benchmarks` · `/{id}` (metadata + job + results + config + system info) | |
| GET | `/api/benchmarks/{id}/transcripts` | `{references, targets{key: [{item,text,segments}]}}` |
| POST | `/api/benchmarks/{id}/cancel` · `/{id}/rerun` · DELETE | |
| GET | `/api/benchmarks/{id}/report?format=json\|csv\|md\|txt` | |

## AI processing
| Method | Path | Mô tả |
|---|---|---|
| POST | `/api/diarizations` | `source`, `engine: sortformer\|pyannote\|aws-transcribe`, `device`, `transcription_id?`, `asr_provider`, `max_speakers`, `confirm_cloud` → job |
| GET | `/api/diarizations` · `/{id}` · `/{id}/export?show_speaker=` | turns, utterances, speakers, DER (nếu có reference) |
| POST | `/api/summaries` | `provider: gemini\|bedrock`, `model?`, một trong `transcription_id/recording_id/diarization_id/text`, `extra_instructions`, `confirm_cloud` → job |
| GET | `/api/summaries` · `/{id}` | summary (schema), prompt, model, latency, usage, cost |
| GET | `/api/tts/voices` | Voice Polly (DescribeVoices) + `vietnamese_supported` |
| POST | `/api/tts` · GET `/api/tts` · `/api/tts/{id}/audio` | Tổng hợp giọng nói |

## Jobs
`GET /api/jobs/{id}` · `POST /api/jobs/{id}/cancel` · `WS /ws/jobs/{id}` (đẩy trạng thái đến khi kết thúc).
Job: `{id, kind, status, progress{done,total,message,...}, created_at, started_at, completed_at, error, result_ref, params}`.
