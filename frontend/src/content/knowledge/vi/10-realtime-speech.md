---
title: Xử lý giọng nói thời gian thực
description: Batch, streaming, buffered streaming và chunk-based; frame, chia chunk, VAD, endpointing, partial/final, ghép transcript, WebSocket, hàng đợi, backpressure, lưu audio bền vững, người nói — và vì sao chunk cứng 10 giây làm tăng WER trong dự án.
---

## Tổng quan {#overview}

"Thời gian thực" trong nhận diện giọng nói nghĩa là văn bản xuất hiện **trong lúc** người ta đang nói, chứ không phải sau khi có cả file ghi âm. Để làm được việc đó, hệ thống phải giải quyết cùng lúc nhiều bài toán: thu âm liên tục, cắt luồng audio thành phần xử lý được, gửi qua mạng không mất dữ liệu, xếp hàng khi AI xử lý chậm, ghép các mảnh kết quả thành một transcript liền mạch, và biết ai đang nói.

Bài này giải thích các khái niệm đó và đối chiếu với **đúng những gì dự án đã cài đặt**:

| Chế độ | Ví dụ trong dự án | Kết quả xuất hiện khi nào |
|---|---|---|
| Batch (cả file) | Nhận diện file ghi âm, chunking "full file" | Sau khi xử lý xong cả file |
| Chunk-based (theo đoạn) | Nhận diện trực tiếp với Parakeet, PhoWhisper, Gemini | Cuối mỗi đoạn, mặc định khoảng 10 giây |
| Buffered streaming | Kết quả tạm (partial) khi đoạn chưa đóng, chỉ với model local | Khoảng 2 giây một lần nếu worker rảnh |
| Native streaming | Amazon Transcribe streaming | Liên tục, partial và final do dịch vụ gửi |

::: project Điều đã đo và chưa đo
Đã đo: ảnh hưởng của cách chia chunk lên WER (B5, run `833a2770`), độ trễ phiên live với Parakeet CPU (B6, phiên `8ee99e68`), diarization (B7), concurrency (B8) [ref:project-report]. Chưa đo: Amazon Transcribe streaming (chưa có credentials), Silero VAD (chưa cài), nhiều phiên live song song.
:::

## Công nghệ giải quyết vấn đề gì? {#problem}

Phần lớn model ASR mạnh hiện nay, kể cả Parakeet CTC 0.6B Vietnamese mà dự án dùng, là **model offline**: chúng nhận một đoạn audio hoàn chỉnh rồi trả văn bản. Muốn dùng chúng cho ghi âm trực tiếp, ta phải tự cắt luồng âm thanh thành đoạn. Cách cắt quyết định ba thứ:

1. **Độ trễ**: đoạn càng dài, chữ càng xuất hiện muộn.
2. **Độ chính xác**: cắt ngang một từ làm model mất từ đó hoặc đoán sai.
3. **Độ ổn định**: nếu AI xử lý chậm hơn tốc độ nói, hàng đợi phình ra; nếu mạng chập chờn, audio có thể bị mất.

Một hệ thống thời gian thực tốt phải cân bằng ba yếu tố này, và **không bao giờ** được làm mất audio của người dùng chỉ vì AI chậm hoặc mạng rớt.

## Giải thích đơn giản {#simple}

::: basic
Hãy tưởng tượng một thư ký chép biên bản cuộc họp:

- **Batch**: thư ký nghe lại toàn bộ băng ghi âm sau buổi họp rồi mới chép. Chép tốt nhất vì nghe được cả câu, nhưng phải chờ.
- **Chunk-based**: cứ mỗi 10 giây thư ký dừng lại chép đoạn vừa nghe. Bạn thấy chữ sau khoảng 10–11 giây. Nếu thư ký dừng đúng lúc người nói đang giữa chữ "giáo viên", rất dễ chép thiếu hoặc sai chữ đó.
- **Cắt theo khoảng lặng**: thư ký vẫn dừng khoảng 10 giây một lần, nhưng chọn lúc người nói **ngừng lấy hơi** để dừng. Ít bị cắt ngang chữ hơn.
- **Native streaming**: thư ký chép liên tục, viết nháp bằng bút chì (kết quả tạm — *partial*) rồi tô mực khi chắc chắn (kết quả cuối — *final*).

Một vài thuật ngữ:

- **VAD** (Voice Activity Detection — phát hiện tiếng nói): công cụ đoán chỗ nào có tiếng nói, chỗ nào im lặng. VAD không biết ai nói, cũng không biết nói gì.
- **Partial / Final**: chữ tạm có thể còn thay đổi / chữ chốt không đổi nữa.
- **Hàng đợi**: các đoạn audio xếp hàng chờ AI xử lý, giống khách xếp hàng ở quầy.
- **Backpressure**: tín hiệu "chậm lại, quầy đang quá tải".

Điều quan trọng nhất của màn hình Nhận diện trực tiếp: audio luôn được **ghi xuống ổ đĩa trước**, AI xử lý sau. Nếu AI chậm, chữ hiện ra muộn hơn nhưng bản ghi âm không mất. Nếu mạng rớt ngắn, trình duyệt giữ audio chưa được xác nhận và gửi lại.
:::

## Kiến trúc {#architecture}

Đường đi của audio trong chế độ chunk-based (Parakeet, PhoWhisper, Gemini) — mỗi khối tương ứng một đoạn code thật [ref:project-worklet] [ref:project-recorder] [ref:project-session]:

```mermaid
flowchart LR
  MIC["Micro"] --> WK["AudioWorklet: mono, resample 16 kHz, frame 100 ms"]
  WK --> UB["Bộ đệm unacked phía trình duyệt, tối đa 1200 frame"]
  UB -->|"WebSocket nhị phân: seq uint32 + PCM16"| RX["on_audio: kiểm tra seq, loại trùng, báo gap"]
  RX --> DISK[("audio.pcm trên đĩa, flush mỗi frame")]
  RX --> CUT["Bộ cắt chunk: đủ 10 s thì cắt tại điểm lặng nhất trong 2 s cuối"]
  CUT --> Q["Hàng đợi asyncio, LIVE_QUEUE_MAX = 4"]
  CUT -->|"hàng đợi đầy"| OV["Danh sách overflow + sự kiện backpressure"]
  OV --> Q
  Q --> WRK["Inference worker"]
  DISK --> WRK
  WRK --> ASR["Provider ASR trong thread pool"]
  ASR -->|"final, stats"| RX2["Gửi về trình duyệt"]
```

Chế độ **native streaming** (Amazon Transcribe streaming) bỏ qua bộ cắt chunk và hàng đợi: mỗi frame vừa ghi xuống đĩa được chuyển ngay sang luồng HTTP/2 của dịch vụ, và kết quả partial/final do dịch vụ gửi về [ref:project-session].

```mermaid
flowchart LR
  RX["on_audio"] --> DISK[("audio.pcm")]
  RX --> ST["AwsStreamingSession.send: PCM 100 ms"]
  ST -->|"HTTP/2 event stream"| TR["Amazon Transcribe streaming"]
  TR -->|"IsPartial true"| P["partial"]
  TR -->|"IsPartial false"| F["final + timestamp từng từ"]
  P --> UI["Trình duyệt"]
  F --> UI
```

Khi kết nối WebSocket bị rớt, trình duyệt và server phối hợp như sau:

```mermaid
sequenceDiagram
  participant C as Trình duyệt
  participant S as Server
  C->>S: frame seq 0..49
  S-->>C: ack seq 45
  Note over C: xóa khỏi bộ đệm các frame seq ≤ 45
  C--xS: kết nối rớt
  Note over C: frame 50..62 tiếp tục được ghi vào bộ đệm unacked
  Note over S: giữ phiên tối đa 60 s chờ kết nối lại
  C->>S: kết nối lại sau 0,5 s × số lần thử, tối đa 5 s
  S-->>C: resumed, resume_from_seq = 50, danh sách final
  C->>S: gửi lại các frame chưa ACK có seq ≥ 50, tức 50..62
```

## Cơ chế hoạt động {#how-it-works}

### Batch, streaming, buffered streaming và chunk-based {#inference-modes}

| Chế độ | Model nhìn thấy gì | Ưu điểm | Nhược điểm |
|---|---|---|---|
| **Batch inference** | Toàn bộ file (hoặc các phần lớn do provider tự chia) | Ngữ cảnh đầy đủ, nhanh nhất tính theo giờ audio | Phải chờ có cả file |
| **Chunk-based inference** | Từng đoạn độc lập vài giây tới vài chục giây | Dùng được model offline cho live | Mất ngữ cảnh ở ranh giới, trễ bằng độ dài đoạn |
| **Buffered streaming** | Cửa sổ audio đệm, thường chồng lấn, giải mã lặp lại | Model offline cho ra chữ sớm hơn | Tính toán lặp, vẫn có khoảng cách độ chính xác |
| **Native streaming** | Từng khối nhỏ, model giữ trạng thái giữa các khối | Độ trễ thấp, mỗi frame xử lý một lần | Cần model huấn luyện cho streaming hoặc dịch vụ streaming |

::: vendor Buffered và cache-aware streaming theo tài liệu NeMo
NeMo mô tả hai kiểu pipeline streaming: *buffered* — "overlapping chunks with any offline model" — và *cache-aware* — "processes each frame once using cached activations" [ref:nemo-inference]. Buffered streaming giúp một model offline dùng được cho streaming "với độ chính xác hợp lý", nhưng "there is an accuracy gap between the offline model and the streaming one" do huấn luyện và suy luận không khớp; model cache-aware được huấn luyện với ngữ cảnh bên phải giới hạn và lưu activation trung gian để không tính lại [ref:nemo-models].
:::

Dự án dùng Parakeet CTC 0.6B Vietnamese như một **model offline** chạy theo chunk; không dùng model cache-aware nào.

### Audio frame {#frames}

**Frame** là đơn vị audio nhỏ nhất được xử lý hoặc gửi đi một lần. Trong dự án có hai loại frame khác nhau, đừng nhầm:

- **Frame truyền tải**: AudioWorklet gom 1.600 mẫu = **100 ms** ở 16 kHz thành một khối PCM16 (3.200 byte) và gửi kèm 4 byte số thứ tự (`uint32` little-endian) [ref:project-worklet] [ref:project-recorder]. Mỗi giây gửi 10 frame ≈ 32 KB, mỗi giờ khoảng 115 MB.
- **Frame phân tích**: VAD năng lượng của dự án chia audio thành khung **30 ms** để tính năng lượng [ref:project-chunking]. Model ASR lại có frame riêng của nó (cửa sổ mel spectrogram), xem [Âm thanh số](/knowledge/digital-audio).

Kích thước 100 ms nằm trong khoảng 50–200 ms mà AWS khuyến nghị cho Transcribe streaming [ref:aws-tr-streaming], nên cùng một frame dùng được cho cả chunk-based và native streaming. AudioWorklet chỉ làm DSP nhẹ (trộn mono, resample, đổi sang int16); không có mạng hay inference trong callback âm thanh.

### Chia chunk: cố định, theo khoảng lặng, chồng lấn {#chunking}

Dự án có bốn chiến lược chia chunk cho file (chọn trong Cài đặt nâng cao của Nhận diện file ghi âm) [ref:project-chunking]:

| Chiến lược | Cách cắt | Rủi ro |
|---|---|---|
| `full` | Gửi cả file; provider có thể tự chia bên trong (Parakeet chia khoảng 30 s theo khoảng lặng) | Tốn bộ nhớ với file rất dài |
| `fixed` | Cửa sổ N giây liên tiếp, không chồng lấn | Cắt ngang từ ở ranh giới |
| `overlap` | Cửa sổ N giây, bước N − overlap; phần trùng được ghép lại | Từ lặp hoặc mất nếu ghép sai |
| `vad` | Cắt gần độ dài mục tiêu, tại điểm có năng lượng thấp nhất | Phụ thuộc có khoảng lặng rõ |

Với `vad`, hàm `plan_vad` tìm điểm cắt trong 3 giây cuối trước độ dài mục tiêu, mỗi chunk dài ít nhất 2 giây, và chunk cuối được kéo dài thêm tối đa 2 giây thay vì tạo một mẩu quá ngắn.

**Trong phiên live**, bộ cắt không cắt cứng ở đúng 10 giây: khi đã đủ `chunk_seconds`, nó tìm **điểm lặng nhất trong 2 giây cuối** rồi cắt ở đó [ref:project-session]:

```python
# backend/app/recording/session.py — RecordingSession._maybe_cut
if not force:
    # cut at the quietest point of the last 2 s so words are not split mid-way
    win = min(2 * self.sr, pending // 2)
    tail = read_pcm16_range(self.pcm_path, self.sr, end - win, end)
    cut = chunking.find_silence_cut(tail, self.sr, 0, win / self.sr)
    end = end - win + int(cut * self.sr)
await self._enqueue(ChunkTask(self.next_index, self.chunk_start, end))
```

Như vậy một chunk live dài khoảng 8–10 giây. Khi Tạm dừng hoặc Kết thúc, đoạn còn lại được cắt luôn (`force=True`) để không bỏ sót audio cuối.

### VAD: phát hiện tiếng nói {#vad}

Dự án dùng **VAD năng lượng** tự viết, không cần thư viện thêm [ref:project-chunking]:

1. Chia audio thành khung 30 ms, tính năng lượng RMS theo dB: $E = 20 \log_{10}(\text{RMS})$.
2. Làm mượt bằng trung bình trượt 5 khung (150 ms) để ưu tiên khoảng lặng dài hơn một khung đơn lẻ.
3. Điểm cắt = khung có năng lượng thấp nhất trong vùng tìm kiếm.

Hàm `is_silence` dùng ngưỡng −50 dB: nếu dưới 2% số khung vượt ngưỡng, chunk được coi là im lặng và **không gửi cho model** — kết quả final rỗng có cờ `silence: true`. Điều này tiết kiệm tính toán và, với provider cloud, tiết kiệm phí.

VAD năng lượng đơn giản nhưng dễ nhầm tiếng ồn nền đều (quạt, điều hòa) là tiếng nói, và tiếng nói nhỏ là im lặng. **Silero VAD** là một VAD dựa trên mạng neural phổ biến.

::: vendor Silero VAD (theo README, xem ngày 2026-12-09)
Một khối audio 30 ms trở lên được xử lý dưới 1 ms trên một luồng CPU; hỗ trợ 8 kHz và 16 kHz; model JIT khoảng 2 MB; huấn luyện trên dữ liệu hơn 6.000 ngôn ngữ; cài bằng `pip install silero-vad`, dùng `get_speech_timestamps` để lấy các đoạn có tiếng nói [ref:silero-vad].
:::

::: unverified Silero VAD trong dự án
Docstring của `chunking.py` nhắc tới việc dùng Silero khi đã cài `silero-vad`, nhưng các hàm chia chunk và phiên live hiện dùng VAD năng lượng; `BENCHMARK_REPORT.md` ghi Silero VAD là NOT VERIFIED (chưa cài) [ref:project-report]. Chưa có số liệu nào cho thấy Silero tốt hơn VAD năng lượng trên dữ liệu của dự án.
:::

### Endpointing {#endpointing}

**Endpointing** là quyết định "người nói đã nói xong một phát ngôn" để chốt kết quả. VAD trả lời "có tiếng nói không"; endpointing dùng thông tin đó (cộng thời gian im lặng tối thiểu, đôi khi cả ngữ nghĩa) để đóng một đoạn.

- Amazon Transcribe streaming tự làm endpointing: nó chia luồng theo "natural speech segments" — khoảng ngừng hoặc đổi người nói — và gửi final cho mỗi đoạn [ref:aws-tr-partial].
- Chế độ chunk-based của dự án **không** có endpointing thật: đoạn được đóng theo **độ dài** (khoảng 10 giây), chỉ dời điểm cắt về chỗ lặng nhất gần đó. Một câu dài 15 giây vẫn bị chia làm hai chunk.

### Partial và final transcript {#partial-final}

- **Final**: kết quả đã chốt cho một đoạn. Trong chế độ chunk-based, mỗi chunk sinh đúng một final.
- **Partial**: kết quả tạm, có thể bị thay thế.

Với model local, dự án tạo partial bằng **buffered re-decoding**: cứ khoảng 2 giây (`live_partial_interval_seconds = 2.0`), nếu worker rảnh và hàng đợi trống, nó giải mã lại toàn bộ phần audio của chunk đang mở (ít nhất 1 giây, có thêm ít nhất 0,5 giây mới) và gửi sự kiện `partial` [ref:project-session]. Partial chỉ bật cho provider local, vì với cloud mỗi lần giải mã lại là một lần tốn phí. Phía trình duyệt, partial bị xóa khi có final phủ tới thời điểm kết thúc của nó [ref:project-recorder].

Với Amazon Transcribe streaming, partial/final đến từ trường `IsPartial` của dịch vụ; AWS còn có tùy chọn partial-result stabilization để các từ phía trước ổn định sớm hơn [ref:aws-tr-partial]. Dự án chưa bật tùy chọn này.

### Căn chỉnh timestamp {#timestamps}

Mỗi chunk được model xử lý độc lập nên timestamp từng từ là **tương đối** so với đầu chunk. Dự án cộng thời điểm bắt đầu chunk để có timestamp tuyệt đối:

$$
t_{\text{tuyệt đối}} = t_{\text{trong chunk}} + \frac{\text{start\_sample}}{16000}
$$

Với Transcribe streaming, khi người dùng Tạm dừng, luồng bị đóng; khi Tiếp tục, luồng mới bắt đầu từ 0 nên dự án cộng thêm `_stream_offset` (số giây audio đã nhận trước đó). Lưu ý: thời gian tạm dừng không được ghi vào `audio.pcm`, nên timestamp là thời gian **trong bản ghi**, không phải giờ đồng hồ.

Timestamp của model CTC dao động khoảng 0,1–0,3 giây ở gần biên chunk — đây là lý do cách ghép chỉ dựa trên timestamp đã gây lỗi (xem phần tiếp theo) [ref:project-report].

### Ghép transcript {#merging}

Với chunk không chồng lấn, ghép đơn giản là nối văn bản theo thứ tự thời gian. Với chunk **chồng lấn**, cùng một đoạn audio được nhận diện hai lần và phải loại phần trùng. Dự án làm như sau trong `_splice_overlap` [ref:project-chunking]:

1. Lấy các từ cuối của kết quả đã ghép và các từ đầu của chunk mới nằm trong vùng chồng lấn (mở rộng thêm 0,6 giây mỗi bên).
2. Chuẩn hóa từ (chữ thường, bỏ dấu câu ở hai đầu).
3. Tìm **chuỗi từ chung liên tiếp dài nhất** giữa hai phía.
4. Cắt ở **giữa** chuỗi chung: giữ nửa đầu từ chunk trước, nửa sau từ chunk mới.
5. Nếu không có từ chung, quay về cách cũ: mỗi chunk "sở hữu" các từ có điểm giữa nằm trong vùng của nó (ranh giới là trung điểm vùng chồng lấn).

Provider không trả timestamp từng từ dùng `dedupe_text_overlap`: bỏ ở đầu chunk mới tiền tố dài nhất (tối đa 12 từ) trùng với hậu tố của chunk trước.

::: project Cải tiến nhờ căn chỉnh văn bản (BENCHMARK_REPORT mục 6)
Ghép overlap 10 s / 2 s chỉ dựa trên timestamp: WER 12,27%, insertions 157. Sau khi chuyển sang căn chỉnh văn bản trong vùng overlap: WER **9,96%**, insertions **46** [ref:project-report].
:::

### WebSocket {#websocket}

**WebSocket** là kết nối hai chiều, giữ mở lâu giữa trình duyệt và server, gửi được cả khung văn bản lẫn khung nhị phân. Dự án dùng một WebSocket mỗi phiên ghi âm (`/ws/recordings/{id}`) với giao thức [ref:project-session]:

- Trình duyệt → server: JSON `start` (provider, device, precision, chunk_seconds, partials, sample_rate), khung nhị phân audio, JSON `pause`, `resume`, `stop`, `ping`.
- Server → trình duyệt: `ready`, `ack`, `partial`, `final`, `stats`, `backpressure`, `gap`, `error`, `stopped`, `resumed`.

Server từ chối nếu sample rate khác 16.000 Hz — trình duyệt phải tự resample.

::: vendor WebSocket API không có backpressure
MDN ghi rõ: "The WebSocket API has no way to apply backpressure"; khi tin nhắn đến nhanh hơn ứng dụng xử lý, ứng dụng sẽ đầy bộ nhớ hoặc treo CPU; `WebSocketStream` là lựa chọn thay thế có backpressure [ref:mdn-websocket].
:::

Vì vậy dự án tự cài **cơ chế xác nhận ở tầng ứng dụng** (ACK theo số thứ tự) thay vì dựa vào WebSocket.

### Hàng đợi và backpressure {#queue-backpressure}

**Hàng đợi** tách việc nhận audio khỏi việc chạy AI: vòng nhận WebSocket không bao giờ phải chờ model. Mỗi chunk chỉ là một `ChunkTask(index, start_sample, end_sample)` — vài byte, không chứa audio — vì audio đã nằm trên đĩa.

- Hàng đợi `asyncio.Queue` có giới hạn `LIVE_QUEUE_MAX = 4` [ref:project-config].
- Khi hàng đợi đầy, task chuyển vào danh sách **overflow** và server gửi sự kiện `backpressure` kèm `backlog_s` (số giây audio chưa xử lý). Không có audio nào bị bỏ; worker xử lý dần overflow khi bắt kịp.
- Sự kiện `stats` sau mỗi chunk báo `queue_size`, `overflow_chunks`, `backlog_s`, `last_latency_s`, `worker_busy`.

**Backpressure** ở đây là backpressure "mềm": server không chặn trình duyệt gửi audio (vì audio phải được lưu), mà thông báo để người dùng biết chữ sẽ đến muộn. Đây là lựa chọn có chủ đích: với ghi âm, mất dữ liệu tệ hơn nhiều so với trễ.

### Lưu audio bền vững {#persistence}

Nguyên tắc: **ghi xuống đĩa trước, xử lý sau**.

- Server: mỗi frame hợp lệ được ghi vào `audio.pcm` và `flush()` ngay; khi Kết thúc, file chuyển thành `original.wav` [ref:project-session].
- Trình duyệt: mỗi frame được giữ trong bộ đệm `unacked` cho tới khi server ACK. Server gửi `ack` mỗi 5 frame (0,5 giây); trình duyệt xóa mọi frame có `seq ≤` số được ACK [ref:project-recorder].
- Mất kết nối: trình duyệt thử nối lại tối đa 20 lần, chờ `min(5 s, 0,5 s × số lần thử)`. Server giữ phiên `live_reconnect_grace_seconds = 60` giây; khi nối lại, server gửi `resumed` với `resume_from_seq` và danh sách final đã có; trình duyệt gửi lại các frame chưa ACK có `seq ≥ resume_from_seq`; server vẫn bỏ qua mọi frame có `seq` nhỏ hơn số đang chờ (trùng), và báo `gap` nếu nhảy số.
- Giới hạn: bộ đệm trình duyệt tối đa 1.200 frame = **120 giây**. Nếu server không liên lạc được lâu hơn, frame cũ nhất bị bỏ và giao diện **hiển thị cảnh báo** — không bao giờ mất âm thầm.

::: project Kiểm chứng (B6)
Phiên `8ee99e68` (19,6 s audio, có tạm dừng/tiếp tục): sequence gaps 0, audio bị mất 0; pytest xác nhận thời lượng lưu khớp thời lượng gửi tới 10 ms [ref:project-report].
:::

### Người nói: speaker change, diarization, identification, overlapping speech {#speakers}

Bốn khái niệm thường bị lẫn lộn; code `align.py` của dự án giữ chúng tách biệt [ref:project-align]:

| Khái niệm | Câu hỏi trả lời | Trong dự án |
|---|---|---|
| VAD | Chỗ nào có tiếng nói? | VAD năng lượng |
| Speaker change detection | Người nói đổi ở thời điểm nào? | Ngầm trong kết quả diarization |
| Speaker diarization | Ai nói khi nào (nhãn ẩn danh)? | Sortformer (≤ 4 người), pyannote (tùy chọn, chưa xác minh), Amazon Transcribe speaker labels (chưa kiểm thử) |
| Speaker identification | Nhãn đó là người thật nào? | **Không làm** |

**Overlapping speech** (hai người nói cùng lúc) là phần khó nhất. Khi ghép với ASR, dự án gán mỗi từ cho lượt nói có **thời gian chồng lấn lớn nhất** (hoặc lượt gần nhất nếu không chồng lấn), nên một từ chỉ thuộc một người dù thực tế hai người cùng nói. Với pyannote, code ưu tiên đầu ra "exclusive" (mỗi thời điểm một người) nếu có.

Diarization trong dự án chạy **sau khi ghi âm** (nút "Phân đoạn người nói" sau khi Kết thúc), không chạy trong phiên live. Sortformer có các preset streaming (`very_high_latency`, `low_latency`, tính theo frame 80 ms); phép đo B7 dùng preset `very_high_latency` trên file [ref:project-sortformer].

::: project Diarization hội thoại 2 người (B7)
Sortformer 4spk v2 + Parakeet trên cuộc gọi 5 phút: DER 8,9% (collar 0,25 s) so với RTTM gần đúng suy ra từ VAD từng kênh; phát hiện 4 người trong khi thực tế 2 (hai nhãn thừa chiếm rất ít thời lượng) [ref:project-report].
:::

## Ví dụ thực tế {#example}

### Vì sao chunk cứng 10 giây làm tăng WER {#fixed-10s}

B5 chạy cùng một model (Parakeet, GPU) trên VIVOS-long — 1.000 câu VIVOS test nối nhau với 0,4 giây lặng giữa các câu, tổng 1.804,9 giây (khoảng 30 phút) — và chỉ đổi cách chia chunk [ref:project-report]:

| Chunking | WER | CER | S / D / I | RTF |
|---|---|---|---|---|
| Fixed 5 s | 12,88% | 7,29% | 345 / 176 / 92 | 0,026 |
| **Fixed 10 s** | **11,58%** | 6,88% | 307 / **188** / 56 | 0,013 |
| Fixed 20 s | 10,38% | 5,47% | 306 / 126 / 62 | 0,009 |
| Fixed 30 s | 9,88% | 5,31% | 295 / 121 / 54 | 0,008 |
| Overlap 10 s / 2 s (ghép theo căn chỉnh từ) | 9,96% | 5,54% | 282 / 146 / 46 | 0,017 |
| **VAD 10 s (cắt tại khoảng lặng)** | **7,84%** | **4,06%** | 249 / **80** / 44 | 0,016 |
| VAD 20 s | 8,43% | 4,41% | 265 / 84 / 52 | 0,010 |
| Full file (provider tự chia ~30 s theo lặng) | 9,18% | 4,61% | 292 / 85 / 60 | 0,008 |

Đọc bảng:

- Cùng độ dài 10 giây, chỉ đổi từ cắt cứng sang cắt tại khoảng lặng: WER **11,58% → 7,84%**, tức cắt cứng làm WER cao hơn khoảng **48% tương đối** ($(11{,}58 - 7{,}84)/7{,}84 \approx 0{,}477$).
- Lỗi giảm chủ yếu ở **deletions: 188 → 80**. Đó là dấu hiệu của từ bị cắt ngang ở ranh giới: mỗi nửa từ không đủ bằng chứng âm thanh nên model bỏ qua.
- Với chunk cứng, chunk càng ngắn càng tệ (5 s: 12,88%; 30 s: 9,88%) vì càng nhiều ranh giới.
- Overlap 10 s / 2 s đỡ hơn cắt cứng (9,96%) nhưng tốn tính toán hơn (RTF 0,017) và vẫn kém cắt tại khoảng lặng.

**Phép tính phụ (suy ra từ bảng, không phải số đo riêng):** WER = (S + D + I) / N, nên số từ reference N ≈ 551 / 0,1158 ≈ 373 / 0,0784 ≈ 4.758 từ. Audio 1.804,9 giây cắt cứng 10 giây có khoảng 180 ranh giới; cắt tại khoảng lặng bớt 178 lỗi, tức khoảng một lỗi cho mỗi ranh giới.

::: warning Giới hạn của kết quả B5
- VIVOS-long được **ghép nhân tạo** với khoảng lặng 0,4 giây giữa mọi câu, nên VAD luôn tìm được điểm cắt sạch đúng ranh giới câu. Hội thoại tự nhiên, lớp học có nhiều người nói chồng, tiếng ồn, ít khoảng lặng rõ — mức cải thiện có thể nhỏ hơn nhiều.
- VIVOS là giọng **đọc**, sạch, một người nói; WER tuyệt đối lạc quan so với lớp học thật.
- Đây là kết quả của **Parakeet CTC**. Không được mặc định mức cải thiện này áp dụng cho Gemini, Amazon Transcribe hay model khác — cần đo lại.
:::

### Độ trễ của phiên live (B6) {#live-latency}

::: project Live transcription — Parakeet CPU, chunk 10 s (B6, phiên `8ee99e68`)
Fake mic phát VIVOS 48 kHz → AudioWorklet → 16 kHz; 19,6 giây audio, có tạm dừng/tiếp tục. Chunk latency (n = 3): mean 0,95 s, p50 0,95 s (p95 không tính được vì chưa đủ 20 mẫu). Final transcript sau khi bấm Kết thúc: 0,96 s. Gaps/audio mất: 0/0. Đây là **chunk-based**, không phải native streaming: chữ của mỗi chunk xuất hiện khoảng `chunk_seconds` + khoảng 1 giây sau khi nói [ref:project-report].
:::

Độ trễ hiển thị của một từ trong chế độ chunk-based:

$$
L_{\text{từ}} = (t_{\text{đóng chunk}} - t_{\text{nói}}) + W_{\text{hàng đợi}} + T_{\text{inference}}
$$

Từ nói ở đầu chunk chờ gần trọn độ dài chunk; từ ở cuối chunk chờ gần 0. Với chunk 10 giây và $T_{\text{inference}} \approx 0{,}95$ s, trường hợp xấu nhất khoảng 11 giây, trung bình (suy ra, giả sử lời nói phân bố đều) khoảng 6 giây. Partial giúp giảm cảm giác chờ nhưng không thay đổi thời điểm có final.

### Bao nhiêu phiên live chạy cùng lúc? {#capacity}

Với **một** inference worker (mặc định `MAX_INFERENCE_WORKERS = 1`, và chỉ một model local trên GPU), mỗi phiên tạo một chunk mỗi $T_{\text{chunk}}$ giây, mỗi chunk tốn $T_{\text{inf}}$ giây. Mức sử dụng worker:

$$
\rho = \frac{N \cdot T_{\text{inf}}}{T_{\text{chunk}}}
$$

Hệ thống chỉ ổn định khi $\rho < 1$. Khi $\rho > 1$, backlog tăng với tốc độ $N - T_{\text{chunk}} / T_{\text{inf}}$ giây audio mỗi giây.

Ví dụ với số B6 ($T_{\text{inf}} = 0{,}95$ s, $T_{\text{chunk}} = 10$ s): capacity lý thuyết ≈ 10,5 phiên. Với 12 phiên, backlog tăng ≈ 1,47 giây audio mỗi giây; sau 10 phút đã có khoảng 14,7 phút audio chờ xử lý.

::: unverified Giới hạn của phép tính capacity
- $T_{\text{inf}}$ lấy từ chỉ 3 mẫu của một phiên đơn lẻ.
- Trên CPU, Parakeet đã dùng khoảng 7,6 core (B1); khi nhiều phiên tranh CPU, $T_{\text{inf}}$ sẽ tăng. Nhiều phiên live song song là hạng mục **NOT VERIFIED** trong báo cáo.
- B8 cho thấy một instance model xử lý tuần tự: concurrency chỉ tăng latency, không tăng throughput (tuần tự ≈ 6,6 s audio/s với câu ngắn) [ref:project-report].
:::

Thử với công cụ tính concurrency (nhập độ dài chunk, thời gian inference mỗi chunk, số worker và số phiên):

```calculator
concurrency
```

## Phân tích chuyên sâu {#deep-dive}

::: technical
**Native streaming khác buffered inference ở đâu?**

| Khía cạnh | Native streaming (cache-aware / dịch vụ streaming) | Buffered / chunk-based với model offline |
|---|---|---|
| Huấn luyện | Model được huấn luyện với ngữ cảnh phải giới hạn, khớp với lúc suy luận | Model huấn luyện trên câu đầy đủ; suy luận trên mảnh → lệch phân phối |
| Tính toán | Mỗi frame encoder xử lý một lần, giữ cache activation | Vùng overlap hoặc partial bị giải mã lại nhiều lần |
| Độ trễ | Gần với lookahead của model (cỡ trăm ms tới 1–2 s) | ≥ độ dài chunk cho final |
| Ranh giới | Không có ranh giới cứng; đoạn được endpointing đóng | Ranh giới nhân tạo mỗi chunk, cần cắt khéo và ghép |
| Độ chính xác | Thường kém model offline cùng cỡ do thiếu ngữ cảnh phải | Gần offline nếu chunk dài và cắt tại khoảng lặng; tệ nếu cắt cứng |

Chi phí giải mã lại của partial trong dự án: chunk đang mở dài $\ell$ giây được giải mã lại khoảng mỗi 2 giây, nên tổng audio được giải mã cho một chunk $T$ giây xấp xỉ $\sum_{k} 2k \approx T^2/4$ giây (với $T = 10$: khoảng 2+4+6+8 = 20 giây audio cho partial, cộng 10 giây cho final). Đó là lý do partial chỉ chạy khi worker rảnh và hàng đợi trống, và bị tắt với provider cloud.

**Vì sao cắt cứng gây deletions với CTC?** Model CTC gán xác suất ký tự cho từng frame encoder rồi gộp. Một từ bị cắt đôi chỉ còn một phần phổ âm ở mỗi chunk; frame ở rìa chunk cũng có ít ngữ cảnh hơn trong self-attention của FastConformer. Kết quả thường là model không phát ra ký tự nào cho phần đó (deletion) hoặc phát ra một mảnh từ khác (substitution). Số liệu B5 khớp với lập luận này: deletions giảm mạnh nhất (188 → 80), substitutions giảm vừa (307 → 249), insertions gần như không đổi (56 → 44).

**Tìm điểm cắt lặng nhất — code thật:**

```python
# backend/app/audio/chunking.py
def frame_energy_db(samples, sr, frame_ms=30):
    hop = max(1, int(sr * frame_ms / 1000))
    n = len(samples) // hop
    x = samples[: n * hop].astype(np.float32).reshape(n, hop)
    rms = np.sqrt(np.mean(x * x, axis=1) + 1e-12)
    return 20 * np.log10(rms + 1e-12)

def find_silence_cut(samples, sr, search_from_s, search_to_s, frame_ms=30):
    a = max(0, int(search_from_s * sr)); b = min(len(samples), int(search_to_s * sr))
    if b - a < sr * frame_ms / 1000 * 2:
        return search_to_s
    e = frame_energy_db(samples[a:b], sr, frame_ms)
    if len(e) >= 5:  # smooth to prefer longer pauses over single quiet frames
        e = np.convolve(e, np.ones(5) / 5, mode="same")
    k = int(np.argmin(e))
    return (a / sr) + (k + 0.5) * frame_ms / 1000
```

(Đã rút gọn vài dòng kiểm tra trường hợp rỗng.) Độ phức tạp O(n) theo số mẫu trong vùng tìm kiếm; với 2 giây ở 16 kHz chỉ 32.000 mẫu, không đáng kể so với inference. Điểm yếu: `argmin` luôn trả một điểm, kể cả khi vùng tìm kiếm **không có** khoảng lặng nào (nói liền) — lúc đó điểm cắt vẫn có thể rơi giữa từ. Một VAD mạnh hơn (Silero) hoặc endpointing theo thời lượng im lặng tối thiểu sẽ cho biết "không có chỗ cắt tốt" để chờ thêm.

**Thiết kế tách capture khỏi inference.** Vòng nhận WebSocket chỉ làm việc O(1): kiểm tra seq, ghi đĩa, có thể tạo `ChunkTask`. Inference chạy trong thread pool (`local_pool` hoặc `cloud_pool`) qua `run_in_executor`, nên event loop không bị chặn. `ChunkTask` chỉ chứa chỉ số mẫu; worker đọc lại audio từ `audio.pcm` khi tới lượt (`read_pcm16_range`). Hệ quả: bộ nhớ không tăng theo backlog, chỉ đĩa tăng (32 KB/s mỗi phiên).

**Thứ tự và tính nhất quán.** Final được gửi theo thứ tự worker xử lý, vốn là thứ tự chunk vì chỉ có một worker và hàng đợi FIFO (overflow cũng FIFO). Khi kết thúc, transcript được sắp theo `start` trước khi ghi `transcript.txt` để an toàn. Một lỗi provider ở một chunk (timeout, mạng) được báo bằng sự kiện `error` cho chunk đó nhưng **không** làm dừng phiên.

**Native streaming và tạm dừng.** AWS khuyên gửi im lặng khi không có tiếng nói để giữ luồng [ref:aws-tr-streaming]. Dự án chọn đóng luồng khi Tạm dừng để không trả phí cho thời gian dừng, đổi lại phải mở luồng mới và bù offset. AWS cũng cho phép nối lại cùng `SessionId` trong 35 giây sau khi rớt kết nối [ref:aws-tr-stream-api]; dự án chưa dùng cơ chế này — nếu kết nối tới AWS rớt giữa phiên, phiên sẽ báo lỗi.

**Đo đúng độ trễ.** RTF không phải độ trễ live: B4 cho RTF 0,0083 trên GPU với file 30 phút, nhưng chữ trong live vẫn đến sau khoảng 10 giây vì phải chờ chunk đóng. Các chỉ số đúng cho live là: `latency_s` của từng chunk (thời gian inference), `queue_wait_s`, `time_to_first_final_s`, `time_to_final_after_stop_s` (trong summary của phiên) và `backlog_s` (trong các sự kiện `stats`).
:::

## Ưu điểm {#advantages}

- **Dùng được model offline mạnh cho live** (Parakeet đạt WER 5,76% trên VIVOS-50) mà không cần model streaming riêng.
- **Không mất audio**: ghi đĩa trước, ACK và gửi lại sau khi rớt mạng, overflow không giới hạn trên đĩa; đã kiểm chứng 0 gap / 0 mất (B6).
- **Cắt tại khoảng lặng** gần như miễn phí về tính toán nhưng giảm WER đáng kể trên dữ liệu thử (B5).
- **Giao thức đơn giản và minh bạch**: sự kiện `stats`, `backpressure`, `gap` giúp người dùng và tester thấy hệ thống đang làm gì.
- **Cùng frame 100 ms** dùng được cho cả chunk-based và Amazon Transcribe streaming.

## Hạn chế {#limitations}

- **Độ trễ final ≈ độ dài chunk + ~1 s**; không phải phụ đề tức thời.
- **Không có endpointing thật** trong chế độ chunk-based; câu dài vẫn bị chia.
- **VAD năng lượng** nhạy với tiếng ồn nền; Silero chưa được tích hợp và đo.
- **Partial tốn tính toán** do giải mã lại, chỉ có với model local.
- **Một worker**: nhiều phiên song song làm tăng hàng đợi; chưa đo trên thực tế.
- **Diarization không chạy live**, tối đa 4 người với Sortformer, không xử lý nói chồng (mỗi từ một người).
- **Bộ đệm trình duyệt 120 giây**: mất kết nối lâu hơn sẽ mất phần audio cũ nhất (có cảnh báo).
- **Số liệu B5/B6 từ VIVOS**: lạc quan so với lớp học thật.

## Hiểu nhầm phổ biến {#misconceptions}

| Hiểu nhầm | Thực tế |
|---|---|
| "Chữ hiện ra trong lúc nói nghĩa là native streaming." | Chế độ live với Parakeet là chunk-based; partial là giải mã lại buffer, không phải streaming thật. |
| "RTF 0,01 nghĩa là chữ hiện sau 0,1 giây." | RTF đo tốc độ xử lý; độ trễ live bị chi phối bởi độ dài chunk. |
| "Chunk ngắn hơn thì chính xác hơn vì nhanh hơn." | Ngược lại với chunk cứng: 5 s có WER 12,88%, 30 s có 9,88% (B5). Chunk ngắn chỉ giảm độ trễ. |
| "Cắt tại khoảng lặng luôn giảm WER 48%." | Đó là kết quả trên VIVOS-long có khoảng lặng nhân tạo, với Parakeet. Phải đo lại trên dữ liệu và provider của bạn. |
| "VAD cho biết ai đang nói." | VAD chỉ cho biết có tiếng nói hay không. Ai nói là việc của diarization; người đó là ai là identification. |
| "Overlap càng nhiều càng tốt." | Overlap tăng tính toán và cần ghép đúng; ghép chỉ bằng timestamp từng cho WER 12,27% (tệ hơn không overlap). |
| "WebSocket tự đảm bảo không mất dữ liệu." | WebSocket chạy trên TCP nhưng khi kết nối đứt, dữ liệu chưa gửi/chưa xử lý có thể mất; cần ACK và gửi lại ở tầng ứng dụng. MDN cũng lưu ý WebSocket API không có backpressure. |
| "Backpressure nghĩa là bỏ bớt audio khi quá tải." | Trong dự án, backpressure chỉ là thông báo; audio vẫn được lưu và xử lý sau. |

## Ứng dụng trong Speech AI Benchmark Lab {#in-this-lab}

**Màn hình [Nhận diện trực tiếp](/live):** chọn công nghệ, micro, bấm "Bắt đầu ghi âm". Các trạng thái Đang kết nối → Đang tải mô hình → Đang ghi âm → Đã tạm dừng → Đang xử lý phần audio cuối → Hoàn thành tương ứng với các sự kiện `ready`, `paused`, `stopping`, `stopped` trong giao thức. Trong **Cài đặt nâng cao** có độ dài chunk và bật/tắt kết quả tạm thời; trong **Chi tiết kỹ thuật** có latency từng chunk, hàng đợi, backlog và event log (cảnh báo `backpressure`, `gap`, kết nối lại). Hướng dẫn từng bước: [Nhận diện trực tiếp](/guide/live-transcription).

**Màn hình [Nhận diện file ghi âm](/file):** Cài đặt nâng cao → chunking `full`, `fixed`, `overlap`, `silence-aligned` (vad) — tái hiện được thí nghiệm B5 trên file của bạn, có văn bản chuẩn để tính WER.

**Cấu hình thật:** `LIVE_CHUNK_SECONDS` (mặc định 10), `LIVE_QUEUE_MAX` (mặc định 4), `MAX_INFERENCE_WORKERS` (1), `MAX_CLOUD_WORKERS` (4), `LOCAL_GPU_EXCLUSIVE` (true) [ref:project-config].

**Khuyến nghị rút ra** (theo `BENCHMARK_REPORT.md` mục 7): thay chunk cứng bằng chunk cắt tại khoảng lặng — cải thiện lớn nhất đo được với chi phí gần như bằng 0. Trước khi quyết định cho lớp học, cần thu 1–2 giờ audio lớp học thật có transcript (có sự đồng ý) và chạy lại B5, B6 trên đó.

Xem thêm: [NVIDIA Parakeet](/knowledge/nvidia-parakeet) về model dùng trong live, [Dịch vụ AWS](/knowledge/aws-speech-genai#transcribe-streaming) về Transcribe streaming, [Đánh giá và so sánh](/knowledge/benchmark-evaluation) về cách đọc WER và độ trễ, [Thiết kế hệ thống](/knowledge/system-design) về triển khai nhiều phiên.
