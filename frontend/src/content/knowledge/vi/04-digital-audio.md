---
title: Xử lý âm thanh số
description: Từ sóng âm đến mel spectrogram: lấy mẫu, bit depth, PCM, định dạng, resampling, FFmpeg, Web Audio API và cách ứng dụng đưa audio micro thành PCM 16 kHz cho mô hình.
---

## Tổng quan {#overview}

Mô hình nhận diện giọng nói không "nghe" được. Nó chỉ nhận một dãy số. Mọi thứ xảy ra trước khi dãy số đó tới mô hình — micro thu âm, trình duyệt lấy mẫu, chuyển tần số lấy mẫu, nén thành MP3 hay giữ nguyên WAV, giải mã bằng FFmpeg, biến thành mel spectrogram — đều ảnh hưởng tới chất lượng nhận diện, dung lượng lưu trữ và tốc độ xử lý.

Chương này đi từ khái niệm cơ bản (sóng âm, tần số, biên độ) đến đúng đường đi của audio trong Speech AI Benchmark Lab:

- **Nhận diện trực tiếp**: micro → AudioWorklet trong trình duyệt → PCM 16 kHz, 16 bit, mono → WebSocket → backend.
- **Nhận diện file ghi âm**: file MP3/WAV/M4A/FLAC/OGG/WEBM/OPUS → FFmpeg giải mã và resample → WAV 16 kHz mono PCM16 → mô hình.
- **Bên trong mô hình Parakeet**: PCM → pre-emphasis → STFT → 80 dải mel → log → chuẩn hóa → encoder.

Các hình sóng và spectrogram trong chương là **hình minh họa** dựng từ tín hiệu tổng hợp (sóng sin tính bằng công thức), không phải dữ liệu đo. Số liệu đo thật được đánh dấu rõ trong khung "Đo trong dự án".

## Công nghệ giải quyết vấn đề gì? {#problem}

Âm thanh trong thế giới thực là dao động liên tục của áp suất không khí. Máy tính chỉ lưu và tính toán được trên những con số rời rạc. Xử lý âm thanh số giải quyết ba vấn đề:

1. **Số hóa trung thực**: biến sóng liên tục thành dãy số mà không làm mất phần thông tin cần cho lời nói.
2. **Thống nhất đầu vào**: người dùng tải lên đủ loại định dạng, tần số lấy mẫu và số kênh; micro của mỗi máy lại khác nhau. Mô hình thì yêu cầu một chuẩn duy nhất — với Parakeet là 16 kHz, mono.
3. **Biểu diễn phù hợp cho mô hình**: dãy mẫu thô rất dài và khó học; biểu diễn tần số – thời gian (mel spectrogram) gọn hơn và gần với cách tai người cảm nhận.

Nếu khâu này sai — ví dụ đổi tần số lấy mẫu bằng cách sửa header thay vì resample thật, hoặc trộn hai kênh có hai người nói thành một — mô hình sẽ cho kết quả kém mà không báo lỗi.

## Giải thích đơn giản {#simple}

::: basic
Hãy hình dung việc **quay phim một chiếc xích đu** để sau này biết nó chuyển động thế nào:

- **Âm thanh analog** là chính chuyển động liên tục của xích đu.
- **Lấy mẫu (sampling)** là chụp ảnh xích đu đều đặn. **Sample rate** là số ảnh mỗi giây: 16 kHz nghĩa là 16.000 "ảnh" mỗi giây.
- **Bit depth** là độ chi tiết của thước đo vị trí trong mỗi ảnh. 16 bit cho 65.536 nấc đo.
- **PCM** là cách lưu đơn giản nhất: ghi lần lượt tất cả các số đo, không nén.
- **Mono** là một máy quay; **stereo** là hai máy quay ở hai bên.

Nếu chụp quá thưa, chuyển động nhanh sẽ bị ghi sai — giống bánh xe ô tô trong phim đôi khi trông như quay ngược. Với âm thanh, quy tắc là: muốn ghi được âm cao tới tần số f thì phải chụp **nhiều hơn 2f lần mỗi giây**. Giọng nói chứa phần lớn thông tin dưới 8 kHz, nên 16 kHz là đủ cho nhận diện giọng nói.

Sau khi có dãy số, mô hình không đọc trực tiếp từng số. Nó chuyển audio thành một **"bản nhạc phổ"** (mel spectrogram): trục ngang là thời gian, trục dọc là cao độ, độ sáng là độ to. Lời nói hiện lên thành các vệt và dải đặc trưng mà mô hình học cách nhận ra.
:::

::: technical
Chuỗi xử lý tổng quát của một hệ thống ASR (Automatic Speech Recognition — nhận diện giọng nói tự động): tín hiệu áp suất $p(t)$ → transducer (micro) → tiền khuếch đại → lọc chống aliasing → ADC lấy mẫu ở $f_s$ và lượng tử hóa $N$ bit → PCM $x[n]$ → (tùy chọn) nén/giải nén → resample về $f_s$ của mô hình → trích đặc trưng (log-mel) → mạng nơ-ron. Mỗi bước có tham số định lượng được; phần lớn lỗi thực tế đến từ **không khớp tham số** giữa các bước (tần số lấy mẫu, số kênh, dải biên độ, kiểu dữ liệu).
:::

## Kiến trúc {#architecture}

### Từ sóng âm đến số {#arch-analog-digital}

```mermaid
flowchart LR
  A["Sóng âm: áp suất liên tục"] --> B["Micro: tín hiệu điện analog"]
  B --> C["Tiền khuếch đại và lọc chống aliasing"]
  C --> D["ADC: lấy mẫu theo thời gian, lượng tử hóa biên độ"]
  D --> E["PCM: dãy số nguyên, ví dụ 48.000 mẫu mỗi giây"]
  E --> F["Hệ điều hành và trình duyệt: Float32 trong khoảng -1 đến 1"]
```

### Đường đi audio trong ứng dụng {#arch-app-pipeline}

```mermaid
flowchart TD
  subgraph LIVE["Nhận diện trực tiếp"]
    M["Micro"] --> G["getUserMedia: AGC bật, khử vọng và khử ồn tắt"]
    G --> AC["AudioContext ở sample rate mặc định của thiết bị, thường 48 kHz"]
    AC --> W["AudioWorklet: trộn mono, resample sinc về 16 kHz, Float32 sang Int16, khung 100 ms"]
    W --> MT["Luồng chính: số thứ tự uint32 và bộ đệm chờ ACK 120 s"]
    MT --> WS["WebSocket nhị phân"]
    WS --> PCM["Backend: ghi audio.pcm, cắt chunk tại điểm lặng"]
  end
  subgraph FILE["Nhận diện file ghi âm"]
    U["File tải lên: MP3, WAV, M4A, FLAC, OGG, WEBM, OPUS"] --> P["ffprobe: thời lượng, sample rate, số kênh, codec"]
    P --> FF["FFmpeg: -ac 1, aresample 16000, s16, WAV"]
    FF --> NW["normalized_16k.wav, file gốc giữ nguyên"]
  end
  PCM --> R["Đọc thành Float32 16 kHz mono"]
  NW --> R
  R --> FE["Parakeet: pre-emphasis, STFT, 80 dải mel, log, chuẩn hóa"]
  FE --> ENC["Encoder FastConformer và giải mã CTC"]
```

Hai nhánh hội tụ tại **cùng một chuẩn**: 16.000 mẫu/giây, một kênh, số thực 32 bit trong khoảng [-1, 1]. Provider Parakeet từ chối audio có sample rate khác 16 kHz (`bad_sample_rate`) thay vì âm thầm xử lý sai.

## Cơ chế hoạt động {#how-it-works}

### Âm thanh analog và âm thanh số {#analog-digital}

::: basic
**Analog** là tín hiệu liên tục: ở mọi thời điểm đều có một giá trị, và giá trị có thể là bất kỳ số nào. **Digital** (số) là tín hiệu chỉ được ghi tại những thời điểm cách đều nhau, và mỗi giá trị được làm tròn về một trong số hữu hạn nấc. Bộ chuyển đổi **ADC** (Analog-to-Digital Converter) trong card âm thanh hoặc micro USB làm việc này.
:::

::: technical
Số hóa gồm hai phép rời rạc hóa độc lập: **lấy mẫu** (rời rạc theo thời gian, chu kỳ $T_s = 1/f_s$) và **lượng tử hóa** (rời rạc theo biên độ, $2^N$ mức). MDN mô tả: ADC xuất ra một mảng số; ghi thẳng mảng đó vào tệp thì được audio PCM [ref:mdn-audio-concepts]. Lấy mẫu là thuận nghịch nếu tín hiệu được giới hạn băng tần đúng (xem Nyquist); lượng tử hóa luôn thêm một sai số nhỏ không thể khôi phục.
:::

### Dạng sóng (waveform) {#waveform}

::: basic
**Waveform** là đồ thị biên độ theo thời gian — hình "gợn sóng" quen thuộc trong các phần mềm ghi âm. Đoạn có tiếng nói thì sóng dày và cao; đoạn im lặng thì gần như phẳng. Thanh mức âm (level meter) trên màn hình [Nhận diện trực tiếp](/live) được tính từ chính các mẫu này.
:::

Hình minh họa (tín hiệu tổng hợp, không phải bản ghi thật) — một chu kỳ sóng sin:

```text
biên độ
 +1 |        * *
    |     *       *
  0 |--*-------------*-------------*--> thời gian
    |                  *        *
 -1 |                     * *
```

### Tần số và biên độ {#frequency-amplitude}

::: basic
- **Tần số** (Hz) là số dao động mỗi giây — quyết định **cao độ**. Giọng nam trầm có tần số cơ bản thấp hơn giọng nữ; các âm như "s", "x" chứa nhiều năng lượng ở tần số cao.
- **Biên độ** là độ lớn dao động — quyết định **độ to**. Trong audio số, biên độ thường được biểu diễn trong khoảng -1 đến 1; vượt quá sẽ bị cắt (clipping) và méo tiếng.
:::

::: technical
Một tín hiệu số đơn tần: $x[n] = A \sin(2\pi f n / f_s)$. Mức tín hiệu thường đo bằng dBFS (decibel so với mức tối đa): $L = 20\log_{10}(A_{rms})$ với $A_{rms}$ trong thang [-1, 1]. Worklet của dự án tính RMS và đỉnh của mỗi khung 100 ms để vẽ thanh mức âm; giao diện hiển thị `min(1, rms × 4)` [ref:project-recorder].

Bảng minh họa (tính toán, không phải đo): sóng sin 1 kHz, biên độ 0,5, lấy mẫu ở 16 kHz — mỗi chu kỳ đúng 16 mẫu. Cột cuối là giá trị Int16 theo đúng quy tắc chuyển đổi của worklet (dương nhân 32.767, âm nhân 32.768, phần lẻ bị cắt):

| n | Thời điểm (ms) | Giá trị Float32 | Int16 |
|---|---|---|---|
| 0 | 0,0000 | 0,0000 | 0 |
| 1 | 0,0625 | 0,1913 | 6.269 |
| 2 | 0,1250 | 0,3536 | 11.584 |
| 3 | 0,1875 | 0,4619 | 15.136 |
| 4 | 0,2500 | 0,5000 | 16.383 |
| 5 | 0,3125 | 0,4619 | 15.136 |
| 6 | 0,3750 | 0,3536 | 11.584 |
| 7 | 0,4375 | 0,1913 | 6.269 |
| 8 | 0,5000 | 0,0000 | 0 |
:::

### Sample rate và định lý Nyquist {#sample-rate-nyquist}

::: basic
**Sample rate** là số mẫu mỗi giây. Các giá trị thường gặp: 8 kHz (điện thoại cũ), 16 kHz (nhận diện giọng nói), 44,1 kHz (CD), 48 kHz (video và hầu hết micro máy tính). Sample rate cao hơn ghi được âm cao hơn nhưng tốn dung lượng hơn — và **không** làm mô hình 16 kHz nhận diện tốt hơn, vì audio sẽ bị đưa về 16 kHz trước khi vào mô hình.
:::

::: technical
Theo định lý Nyquist–Shannon, để tái tạo trung thực tín hiệu có thành phần tới tần số $f$, tần số lấy mẫu phải lớn hơn $2f$; một nửa tần số lấy mẫu được gọi là **tần số Nyquist**, là giới hạn trên của dải tần ghi được [ref:mdn-audio-concepts]:

$$
f_{Nyquist} = \frac{f_s}{2}, \qquad f_s = 16\,000 \text{ Hz} \Rightarrow f_{Nyquist} = 8\,000 \text{ Hz}
$$

Thành phần cao hơn $f_s/2$ không biến mất mà **gập (alias)** xuống dải thấp: một âm tần số $f$ xuất hiện ở $|f - k f_s|$ gần nhất. Ví dụ: âm 10 kHz trong audio 48 kHz, nếu đưa về 16 kHz bằng cách chỉ giữ 1 trong 3 mẫu, sẽ hiện thành âm giả $|10 - 16| = 6$ kHz — nằm ngay trong dải giọng nói. Vì thế mọi bộ chuyển đổi sample rate tử tế đều **lọc thông thấp trước khi giảm mẫu**. Tai người nghe tới khoảng 20 kHz [ref:mdn-audio-concepts], nên 44,1/48 kHz đủ cho âm nhạc; với lời nói, 16 kHz giữ được dải 0–8 kHz.

`AudioContext` tạo ra không chỉ định `sampleRate` sẽ dùng sample rate ưa thích của thiết bị đầu ra; giá trị hợp lệ từ 3.000 đến 768.000 Hz [ref:mdn-audiocontext]. Dự án tạo `new AudioContext()` không có tham số và ghi lại `ctx.sampleRate` thực tế, rồi để worklet resample về 16 kHz — cách này hoạt động với mọi sample rate của thiết bị [ref:project-recorder].
:::

### Bit depth {#bit-depth}

::: basic
**Bit depth** là số bit dùng để ghi mỗi mẫu. 8 bit cho 256 nấc, 16 bit cho 65.536 nấc, 24 bit cho khoảng 16,7 triệu nấc. Càng nhiều nấc, tiếng càng mịn và tiếng nhiễu do làm tròn càng nhỏ. 16 bit là chuẩn phổ biến nhất và dư đủ cho nhận diện giọng nói.
:::

::: technical
Với $N$ bit có $2^N$ mức [ref:mdn-audio-concepts]. Sai số lượng tử hóa nằm trong $\pm\frac{1}{2}$ bước, cho dải động xấp xỉ $6{,}02 \cdot N$ dB — khoảng 96 dB với 16 bit. Kiểu dữ liệu trong từng chặng của dự án:

| Chặng | Kiểu dữ liệu |
|---|---|
| Web Audio (bên trong trình duyệt) | Float32, khoảng [-1, 1] [ref:mdn-worklet-process] |
| Khung gửi qua WebSocket, `audio.pcm`, WAV chuẩn hóa | Int16 little-endian (PCM16) |
| Mảng đưa vào mô hình | Float32: Int16 / 32.768 (live) hoặc do `soundfile` chuyển (file) |
| Mel spectrogram trong NeMo | Float32 |
:::

### PCM {#pcm}

::: basic
**PCM** (Pulse-Code Modulation) là cách lưu âm thanh "thô": dãy số mẫu xếp liền nhau, không nén. Vì không nén nên dung lượng chỉ phụ thuộc bốn yếu tố: sample rate, bit depth, số kênh và thời lượng.
:::

::: technical
$$
\text{Kích thước (byte)} = f_s \times \frac{\text{bit depth}}{8} \times \text{số kênh} \times \text{thời lượng (s)}
$$

MDN lấy ví dụ cấu hình phổ biến trên web: stereo, 16 bit, 48 kHz → 2 × 2 × 48.000 = 192.000 byte/giây; một bài hát 3 phút không nén chiếm 34,56 MB [ref:mdn-audio-concepts]. Với nhiều kênh, PCM xen kẽ (interleave) theo **frame**: mỗi frame chứa một mẫu của mỗi kênh. Công thức này **chỉ đúng cho PCM không nén**; các ví dụ tính chi tiết nằm ở [Ví dụ thực tế](#example).
:::

### Mono và stereo {#mono-stereo}

::: basic
**Mono** có một kênh; **stereo** có hai kênh (trái, phải). Parakeet yêu cầu mono, nên audio stereo phải được trộn thành một kênh. Trộn là lấy trung bình hai kênh. Thường không mất gì quan trọng với lời nói — trừ trường hợp mỗi kênh là một người nói riêng.
:::

::: technical
Model card của Parakeet ghi rõ "a mono channel is required" [ref:hf-parakeet-vi]. Dự án trộn kênh ở ba chỗ: worklet cộng trung bình mọi kênh đầu vào [ref:project-worklet]; FFmpeg dùng `-ac 1` [ref:project-ffmpeg]; và hàm đọc WAV lấy trung bình theo kênh nếu tệp có nhiều kênh. Bộ dữ liệu hội thoại 2 người trong BENCHMARK_REPORT là cuộc gọi mỗi người một kênh stereo; trộn mono gộp hai người vào một tín hiệu, còn RTTM tham chiếu được suy từ VAD từng kênh — vì vậy kênh riêng có giá trị cho phân đoạn người nói và không nên vứt bỏ trước khi cần [ref:project-benchmark-report].
:::

### WAV, MP3, FLAC và các định dạng khác {#wav-mp3-flac}

::: basic
- **WAV** là "hộp đựng" thường chứa PCM không nén. Dễ đọc, dung lượng lớn.
- **MP3** nén **có mất mát**: bỏ bớt chi tiết tai người khó nhận ra để tệp nhỏ đi nhiều lần.
- **FLAC** nén **không mất mát**: giải nén ra giống hệt bản gốc, nhưng chỉ nhỏ đi khoảng một nửa.
- **M4A, OGG, WEBM, OPUS** là các định dạng phổ biến khác; ứng dụng nhận tất cả và tự chuyển về WAV 16 kHz.
:::

::: technical
| Định dạng | Loại | Ghi chú |
|---|---|---|
| WAV | Container RIFF, thường chứa PCM | Kích thước tính đúng bằng công thức PCM cộng phần header nhỏ |
| MP3 | Codec nén có mất mát | MPEG-1: 32–320 kbps; MDN khuyến nghị ít nhất 128 kbps ở 48 kHz cho stereo, nên dùng ≥ 192 kbps nếu có thể [ref:mdn-audio-codecs] |
| FLAC | Codec nén không mất mát | Giảm 40–50% kích thước, giải nén giống hệt bản gốc [ref:mdn-audio-codecs] |
| M4A | Container MPEG-4, thường chứa AAC | Phổ biến trên điện thoại |
| OGG, WEBM | Container | Thường chứa Opus hoặc Vorbis |
| OPUS | Codec nén có mất mát | Thiết kế cho thoại và truyền thời gian thực |

Danh sách đuôi tệp được chấp nhận nằm trong `ALLOWED_EXTENSIONS` của backend: `.mp3`, `.wav`, `.m4a`, `.flac`, `.ogg`, `.webm`, `.opus` [ref:project-ffmpeg].
:::

### Nén audio: lossless và lossy {#lossless-lossy}

::: basic
Nén **lossless** giống nén ZIP: nhỏ hơn mà không mất gì. Nén **lossy** giống ảnh JPEG: nhỏ hơn nhiều nhưng một phần chi tiết bị bỏ vĩnh viễn. Chuyển MP3 thành WAV **không** lấy lại được phần đã mất — chỉ làm tệp to ra.
:::

::: technical
Theo MDN, nén lossless thường cho tệp khoảng 40–50% kích thước gốc, còn lossy hiện đại cho 5–20% tùy độ phức tạp của âm thanh; lossy loại bỏ các thành phần tần số ít được dùng và chấp nhận mất độ chính xác [ref:mdn-audio-concepts] [ref:mdn-audio-codecs]. Với ASR, bit rate thấp có thể làm mất phụ âm tần số cao và tạo nhiễu nén; mức ảnh hưởng tới WER phụ thuộc codec và bit rate — **dự án chưa đo** ảnh hưởng này. Mọi audio, dù đầu vào là lossy hay lossless, đều được giải mã thành PCM trước khi vào mô hình; mô hình không bao giờ đọc trực tiếp bit stream MP3.
:::

### Resampling {#resampling}

::: basic
**Resampling** là đổi sample rate, ví dụ từ 48 kHz xuống 16 kHz. Làm đúng không đơn giản là "bỏ bớt 2 trong 3 mẫu": phải lọc bỏ âm cao trước, nếu không âm cao sẽ biến thành tiếng giả lẫn vào giọng nói. Sửa thông tin sample rate trong header mà không đổi dữ liệu thì audio sẽ phát nhanh/chậm và cao/trầm sai hoàn toàn.
:::

::: technical
Resample đúng gồm lọc thông thấp ở tần số cắt dưới Nyquist mới, rồi nội suy tại vị trí mẫu mới. Bộ lọc lý tưởng là hàm sinc; trong thực tế dùng **windowed sinc** (sinc nhân cửa sổ có độ dài hữu hạn). Dự án có hai bộ resample:

| Nơi | Bộ resample | Tham số |
|---|---|---|
| Trình duyệt (live) | `SincResampler` tự viết, sinc cửa sổ Blackman | Tần số cắt 0,45 × 16 kHz = 7,2 kHz; nửa độ rộng kernel 24 mẫu × tỉ lệ giảm mẫu [ref:project-worklet] |
| Backend (file) | Bộ lọc `aresample` của FFmpeg (libswresample), dùng engine `soxr` nếu bản FFmpeg có libsoxr | soxr mặc định precision 20 bit, cutoff 0,91 [ref:ffmpeg-resampler] |

Chi tiết thuật toán của `SincResampler` nằm ở [Phân tích chuyên sâu](#sinc-resampler).
:::

### Chuẩn hóa audio (normalization) {#normalization}

::: basic
"Chuẩn hóa" có hai nghĩa dễ nhầm:

1. **Chuẩn hóa âm lượng**: làm cho bản ghi to/nhỏ đồng đều (ví dụ đưa đỉnh về một mức nhất định).
2. **Chuẩn hóa định dạng**: đưa mọi tệp về cùng sample rate, số kênh, kiểu dữ liệu. Tệp `normalized_16k.wav` của ứng dụng là chuẩn hóa theo nghĩa này — **không** thay đổi âm lượng.
:::

::: technical
Ba loại chuẩn hóa xuất hiện trong luồng xử lý:

| Loại | Công thức / cơ chế | Dự án có dùng? |
|---|---|---|
| Peak normalization | $x' = x \cdot \frac{A_{target}}{\max\lvert x\rvert}$ | Không áp dụng cho file |
| Tự động điều chỉnh độ lợi (AGC) | Trình duyệt điều chỉnh độ lợi micro theo thời gian | Có, live: `autoGainControl: true` [ref:project-recorder] |
| Chuẩn hóa đặc trưng | Mỗi dải mel trừ trung bình, chia độ lệch chuẩn theo trục thời gian | Có, bên trong Parakeet: `normalize: per_feature` [ref:project-parakeet-config] |

Chuẩn hóa đặc trưng per-feature làm mô hình ít nhạy với độ to tổng thể và đặc tính kênh thu, nên việc chuẩn hóa âm lượng trước đó thường ít quan trọng hơn người ta nghĩ — trừ khi tín hiệu đã bị clipping (không sửa được) hoặc quá nhỏ đến mức chìm trong nhiễu lượng tử hóa.
:::

### Nhiễu và tỉ số tín hiệu trên nhiễu (SNR) {#noise-snr}

::: basic
**Nhiễu** là mọi âm thanh không mong muốn: quạt, xe cộ, tiếng vọng phòng, tiếng nói chen. **SNR** (Signal-to-Noise Ratio) so sánh độ to của giọng nói với độ to của nhiễu, tính bằng decibel (dB). SNR càng cao, mô hình càng dễ nhận diện. Bộ dữ liệu VIVOS dùng để benchmark được thu trong phòng yên tĩnh, nên kết quả **lạc quan** hơn so với lớp học thật.
:::

:::: technical
$$
\text{SNR}_{dB} = 10 \log_{10}\frac{P_{signal}}{P_{noise}} = 20 \log_{10}\frac{A_{rms,signal}}{A_{rms,noise}}
$$

Ví dụ minh họa: giọng nói RMS 0,1 và nhiễu nền RMS 0,01 → SNR = 20 dB; nhiễu tăng lên 0,05 → SNR ≈ 6 dB. Dự án tắt `echoCancellation` và `noiseSuppression` khi xin quyền micro [ref:project-recorder], nên tín hiệu tới mô hình không qua bộ khử ồn của trình duyệt.

::: project
B7 (BENCHMARK_REPORT): chất lượng ASR trên audio cuộc gọi điện thoại (băng hẹp) kém rõ rệt so với VIVOS — nhiều từ dính hoặc sai; không có transcript tham chiếu nên không có WER [ref:project-benchmark-report]. Đây là nhận xét định tính, không phải số đo SNR.
:::
::::

### Spectrogram {#spectrogram}

::: basic
**Spectrogram** là ảnh của âm thanh: trục ngang là thời gian, trục dọc là tần số, độ đậm là năng lượng. Nguyên âm hiện thành các dải ngang (formant), phụ âm "s" hiện thành vệt mờ ở tần số cao, khoảng lặng là vùng tối.
:::

Hình minh họa (vẽ tay theo mô tả định tính, không phải spectrogram tính từ bản ghi thật):

```text
tần số (Hz)
 8000 |
 4000 |   ::                  ::::
 2000 |   ::   ====           ::::   ====
 1000 |        ====  ====            ====
  500 |        ====  ====            ====
    0 +--------------------------------------------> thời gian
         "s"   nguyên âm   lặng    "x"   nguyên âm
  ::  = năng lượng trải rộng của phụ âm xát      ==== = dải formant của nguyên âm
```

::: technical
Spectrogram được tính bằng biến đổi Fourier thời gian ngắn (STFT): chia tín hiệu thành các khung chồng lên nhau, nhân cửa sổ $w[n]$, rồi lấy FFT:

$$
X[m, k] = \sum_{n=0}^{N-1} x[n + mH]\, w[n]\, e^{-j 2\pi k n / N}
$$

với $H$ là bước nhảy (hop) và $N$ là kích thước FFT. Phổ công suất là $\lvert X[m,k]\rvert^2$. Với cấu hình của Parakeet ($f_s$ = 16 kHz, cửa sổ Hann 400 mẫu = 25 ms, hop 160 mẫu = 10 ms, $N$ = 512): mỗi khung có $N/2 + 1 = 257$ bin tần số, cách nhau $16\,000 / 512 = 31{,}25$ Hz; mỗi giây có 100 khung. Cửa sổ dài hơn cho độ phân giải tần số tốt hơn nhưng làm nhòe theo thời gian — 25 ms là thỏa hiệp kinh điển cho lời nói.
:::

### Mel spectrogram {#mel-spectrogram}

::: basic
Tai người phân biệt rất rõ các âm trầm gần nhau (100 Hz và 200 Hz) nhưng khó phân biệt các âm cao gần nhau (7.100 Hz và 7.200 Hz). **Thang mel** dãn vùng tần số thấp và nén vùng tần số cao cho giống tai người. **Mel spectrogram** gom 257 bin tần số thành một số ít "dải mel" — Parakeet dùng 80 dải — nên dữ liệu gọn hơn và tập trung vào vùng quan trọng của giọng nói.
:::

::: technical
Hai công thức mel phổ biến. Thang **HTK**:

$$
m_{HTK}(f) = 2595 \log_{10}\left(1 + \frac{f}{700}\right)
$$

Thang **Slaney** (mặc định của librosa, `htk=False`) tuyến tính dưới 1 kHz và logarit phía trên [ref:librosa-hz-to-mel]:

$$
m_{Slaney}(f) =
\begin{cases}
\dfrac{3f}{200} & f < 1000 \text{ Hz} \\[2mm]
15 + \dfrac{\ln(f / 1000)}{\ln(6{,}4)/27} & f \ge 1000 \text{ Hz}
\end{cases}
$$

Hai thang cho giá trị khác nhau (ở 1 kHz: HTK ≈ 1000, Slaney = 15), nên không được trộn lẫn. NeMo dựng bộ lọc mel bằng `librosa.filters.mel(...)` không truyền `htk`, với `mel_norm` mặc định `"slaney"` [ref:nemo-features-src] — tức Parakeet dùng thang Slaney, bộ lọc tam giác chuẩn hóa theo diện tích. Với 80 dải từ 0 đến 8.000 Hz (tính bằng librosa 0.11.0 trên máy phát triển): 26 tâm dải nằm dưới 1 kHz, 36 tâm dải trong 1–4 kHz, 18 tâm dải trên 4 kHz; khoảng cách giữa các tâm khoảng 37 Hz ở vùng thấp và khoảng 300 Hz ở vùng cao.

Phép tính mel: $S_{mel} = F \cdot \lvert X\rvert^2$ với $F$ là ma trận bộ lọc kích thước 80 × 257; sau đó lấy log.
:::

### Trích xuất đặc trưng audio {#feature-extraction}

::: basic
**Trích xuất đặc trưng** là biến dãy mẫu thô thành biểu diễn mà mô hình học tốt hơn. Với Parakeet, mỗi 10 ms audio trở thành một cột 80 số (log-mel). 10 giây audio = 160.000 mẫu thô → khoảng 1.000 cột × 80 số.
:::

::: technical
Cấu hình `preprocessor` trong `model_config.yaml` bên trong checkpoint `parakeet-ctc-0.6b-vi.nemo` (đọc trực tiếp ngày 2026-12-09) [ref:project-parakeet-config]:

| Khóa | Giá trị | Ý nghĩa |
|---|---|---|
| `_target_` | `AudioToMelSpectrogramPreprocessor` | Bộ tiền xử lý mel của NeMo |
| `sample_rate` | 16000 | Audio đầu vào phải 16 kHz |
| `window_size` / `window_stride` | 0,025 / 0,01 | Cửa sổ 25 ms (400 mẫu), bước 10 ms (160 mẫu) |
| `window` | hann | Cửa sổ Hann |
| `n_fft` | 512 | Khung 400 mẫu được đệm thành 512 |
| `features` | 80 | 80 dải mel |
| `log` | true | Lấy log năng lượng |
| `normalize` | per_feature | Chuẩn hóa từng dải mel |
| `dither` | 1e-05 | Nhiễu rất nhỏ — chỉ áp dụng khi huấn luyện |

Các khóa không có trong tệp cấu hình nhận giá trị mặc định của NeMo 2.6.2: `preemph` = 0,97, `mel_norm` = slaney, `mag_power` = 2,0, `log_zero_guard_value` = $2^{-24}$. Mã nguồn NeMo chỉ cộng dither khi `self.training`, và tắt autocast khi tính STFT và nhân bộ lọc mel [ref:nemo-features-src] — vì thế khi suy luận, đặc trưng là tất định, và chế độ fp16 autocast không đổi cách tính đặc trưng. Cấu hình cũng có `spec_augment` (che ngẫu nhiên dải tần và đoạn thời gian), một kỹ thuật tăng cường dữ liệu chỉ dùng khi huấn luyện.

Sau tiền xử lý, encoder giảm mẫu 8 lần (`subsampling_factor: 8`), nên mỗi bước của encoder ứng với 80 ms audio: 10 s → 125 bước.
:::

### FFmpeg {#ffmpeg}

::: basic
**FFmpeg** là bộ công cụ mã nguồn mở đọc và chuyển đổi gần như mọi định dạng audio/video. Ứng dụng dùng nó để: đọc thông tin tệp (thời lượng, sample rate, số kênh), và chuyển mọi tệp tải lên thành một bản WAV 16 kHz mono. Tệp gốc không bao giờ bị sửa.
:::

::: technical
Lệnh mà backend tạo ra (rút gọn) [ref:project-ffmpeg]:

```bash
ffmpeg -hide_banner -loglevel error -y -i input.mp3 -vn -ac 1 \
  -af aresample=16000:resampler=soxr -ar 16000 -sample_fmt s16 -f wav normalized_16k.tmp.wav
```

| Tùy chọn | Ý nghĩa theo tài liệu FFmpeg |
|---|---|
| `-y` | Ghi đè tệp đầu ra không hỏi [ref:ffmpeg-cli] |
| `-i` | Tệp đầu vào [ref:ffmpeg-cli] |
| `-vn` | Bỏ luồng video (tệp WEBM/M4A có thể chứa video) [ref:ffmpeg-cli] |
| `-ac 1` | Số kênh âm thanh đầu ra [ref:ffmpeg-cli] |
| `-af aresample=16000` | Lọc âm thanh (`-af` là bí danh của `-filter:a`); `aresample` resample bằng libswresample [ref:ffmpeg-filters] |
| `resampler=soxr` | Dùng SoX Resampler "nếu có"; chỉ thêm khi bản FFmpeg được build với `--enable-libsoxr` [ref:ffmpeg-resampler] |
| `-ar 16000` | Tần số lấy mẫu đầu ra [ref:ffmpeg-cli] |
| `-sample_fmt s16` | Định dạng mẫu số nguyên có dấu 16 bit [ref:ffmpeg-cli] |

Trước khi giải mã, `ffprobe -show_format -show_streams -select_streams a` đọc metadata; tệp không có luồng audio hoặc thời lượng bằng 0 bị từ chối (`invalid_audio`), tệp dài hơn `MAX_AUDIO_MINUTES` (mặc định 120) bị từ chối (`audio_too_long`). Đầu ra được ghi vào tệp tạm rồi đổi tên, nên một lần giải mã thất bại không để lại tệp hỏng.
:::

### Web Audio API {#web-audio-api}

::: basic
**Web Audio API** là bộ công cụ xử lý âm thanh có sẵn trong trình duyệt. Mọi thứ diễn ra trong một **AudioContext**; bên trong là các **node** nối với nhau như ống nước: nguồn (micro) → xử lý → đích. Ứng dụng dùng nó để lấy âm thanh từ micro mà không cần cài thêm phần mềm.
:::

::: technical
MDN mô tả: các thao tác âm thanh diễn ra trong một audio context, được thiết kế cho định tuyến dạng mô-đun; các audio node nối với nhau thành **audio routing graph** [ref:mdn-web-audio-api]. Đồ thị của dự án rất ngắn:

`MediaStream (getUserMedia)` → `MediaStreamAudioSourceNode` → `AudioWorkletNode('pcm-capture', { numberOfInputs: 1, numberOfOutputs: 0 })`

Node worklet không có đầu ra và không nối tới `destination`, nên âm thanh micro không phát ra loa. Ràng buộc khi xin micro: `channelCount: 1`, `echoCancellation: false`, `noiseSuppression: false`, `autoGainControl: true` [ref:project-recorder]. Theo MDN đây là các ràng buộc "ưu tiên và/hoặc bắt buộc" [ref:mdn-track-constraints] — trình duyệt có thể không đáp ứng hoàn toàn, nên worklet vẫn tự trộn mọi kênh nhận được về mono.
:::

### AudioWorklet {#audioworklet}

::: basic
**AudioWorklet** là một đoạn mã nhỏ chạy trên luồng âm thanh riêng của trình duyệt, nhận audio theo từng khối rất nhỏ và xử lý ngay. Vì không chạy chung với giao diện, việc ghi âm không bị gián đoạn khi trang đang bận vẽ lại hay chờ mạng.
:::

::: technical
AudioWorklet cung cấp script xử lý âm thanh tùy biến chạy trên một luồng riêng (luồng Web Audio dùng chung với các audio node khác) để đạt độ trễ thấp; tính năng chỉ có trong **secure context** [ref:mdn-audioworklet]. Trang được coi là secure context khi tải qua HTTPS hoặc từ địa chỉ loopback như `http://localhost` [ref:mdn-secure-contexts] — vì vậy truy cập ứng dụng qua `http://localhost:5173` thì ghi âm được, nhưng truy cập qua địa chỉ IP mạng LAN bằng HTTP thường thì không.

Phương thức `process(inputs)` được gọi đồng bộ từ luồng render cho mỗi **render quantum**; hiện tại mỗi khối luôn dài 128 frame, nhưng MDN yêu cầu luôn kiểm tra độ dài mảng thay vì giả định. `inputs[n][m][i]` là mẫu thứ i của kênh m thuộc đầu vào n, giá trị trong [-1, 1]. Trả về `true` để giữ node hoạt động [ref:mdn-worklet-process]. Processor của dự án đọc `chans[0].length` thay vì hằng số 128 và luôn trả `true` [ref:project-worklet].

Ở 48 kHz, mỗi khối 128 frame dài $128 / 48\,000 \approx 2{,}67$ ms và cho trung bình $128 / 3 \approx 42{,}7$ mẫu 16 kHz; cần khoảng 37,5 lần gọi `process` để đủ một khung 1.600 mẫu (100 ms).
:::

## Ví dụ thực tế {#example}

### Ví dụ 1: Dung lượng PCM theo sample rate, bit depth, kênh và thời lượng {#example-pcm-size}

Áp dụng công thức $f_s \times \frac{\text{bit depth}}{8} \times \text{số kênh} \times \text{số giây}$:

| Cấu hình | Phép tính | Byte | Xấp xỉ |
|---|---|---|---|
| 16 kHz, 16 bit, mono, 30 phút | 16.000 × 2 × 1 × 1.800 | 57.600.000 | 57,6 MB (≈ 54,9 MiB) |
| 48 kHz, 16 bit, stereo, 30 phút | 48.000 × 2 × 2 × 1.800 | 345.600.000 | 345,6 MB (≈ 329,6 MiB) |
| 44,1 kHz, 16 bit, stereo, 1 phút | 44.100 × 2 × 2 × 60 | 10.584.000 | 10,6 MB |
| 16 kHz, Float32 (4 byte), mono, 30 phút — mảng trong RAM | 16.000 × 4 × 1 × 1.800 | 115.200.000 | 115,2 MB |

Nhận xét: bản ghi 48 kHz stereo lớn gấp 6 lần bản 16 kHz mono cùng thời lượng, nhưng sau khi chuẩn hóa thì cả hai đưa cho mô hình **cùng một lượng dữ liệu**. Cùng một audio khi nằm trong RAM dạng Float32 tốn gấp đôi dạng PCM16 trên đĩa. Tệp WAV có thêm một header nhỏ ngoài phần dữ liệu PCM.

Thử với máy tính bên dưới:

```calculator
audio-size
```

### Ví dụ 2: Công thức PCM không áp dụng cho MP3 {#example-mp3-size}

MP3 là định dạng nén, dung lượng phụ thuộc **bit rate** đã chọn khi mã hóa, không phụ thuộc trực tiếp vào sample rate × bit depth:

$$
\text{Kích thước} \approx \frac{\text{bit rate (bit/s)} \times \text{thời lượng (s)}}{8}
$$

MP3 128 kbps, 30 phút: 128.000 × 1.800 / 8 = 28.800.000 byte ≈ 28,8 MB (chưa tính metadata; với VBR, bit rate thay đổi theo đoạn nên chỉ ước lượng được). Khi FFmpeg giải mã tệp này về 16 kHz mono PCM16, bản WAV chuẩn hóa sẽ là 57,6 MB — **lớn hơn** tệp MP3 gốc, dù không chứa thêm thông tin nào.

### Ví dụ 3: Lưu lượng của chế độ nhận diện trực tiếp {#example-live-frames}

| Đại lượng | Giá trị | Cách tính |
|---|---|---|
| Mẫu mỗi khung | 1.600 | 100 ms × 16.000 mẫu/s |
| Byte PCM mỗi khung | 3.200 | 1.600 × 2 byte |
| Byte mỗi thông điệp WebSocket | 3.204 | 4 byte số thứ tự + 3.200 byte PCM |
| Khung mỗi giây | 10 | |
| Lưu lượng dữ liệu | 32.040 byte/s ≈ 256 kbit/s | Chưa tính phần đóng gói của WebSocket/TCP |
| Một chunk 10 s trên đĩa | 320.000 byte | 160.000 mẫu × 2 byte |
| Bộ đệm chờ ACK tối đa | 1.200 khung = 120 s ≈ 3,84 MB | Hằng `MAX_UNACKED_FRAMES` |

So sánh: nếu gửi thẳng Float32 48 kHz stereo, lưu lượng sẽ là 48.000 × 4 × 2 = 384.000 byte/s — gấp 12 lần. Chuyển đổi ngay trong trình duyệt giúp giảm băng thông và đơn giản hóa backend.

## Phân tích chuyên sâu {#deep-dive}

### Đường đi audio trực tiếp trong dự án {#live-pipeline}

```mermaid
sequenceDiagram
  participant Mic as Micro
  participant WK as AudioWorklet
  participant UI as Luồng chính
  participant WS as WebSocket
  participant BE as Backend
  Mic->>WK: Khối 128 frame Float32 ở sample rate của thiết bị
  WK->>WK: Trộn mono, resample sinc về 16 kHz, Float32 sang Int16
  WK->>UI: Khung 1.600 mẫu kèm RMS và đỉnh, chuyển buffer không sao chép
  UI->>UI: Gán số thứ tự, lưu vào bộ đệm chờ ACK
  UI->>WS: uint32 LE số thứ tự + PCM16 LE
  WS->>BE: Thông điệp nhị phân
  BE->>BE: Kiểm tra số thứ tự, ghi audio.pcm và flush
  BE-->>UI: ack mỗi 5 khung
  BE->>BE: Đủ chunk 10 s thì cắt tại điểm lặng nhất trong 2 s cuối
```

:::: technical
Các quyết định thiết kế đáng chú ý [ref:project-worklet] [ref:project-recorder] [ref:project-session]:

1. **Không có mạng hay inference trong callback âm thanh.** Worklet chỉ làm DSP rẻ; khung được gửi sang luồng chính bằng `postMessage` với buffer ở dạng *transferable* (không sao chép).
2. **Tạm dừng không ngắt micro.** Khi *Tạm dừng*, thanh mức âm vẫn chạy nhưng khung không được gửi; backend cũng bỏ qua audio khi ở trạng thái paused.
3. **Không mất audio khi mạng chập chờn.** Mỗi khung có số thứ tự `uint32` little-endian. Backend bỏ khung trùng (số nhỏ hơn mong đợi), báo `gap` nếu nhảy cóc, ghi PCM xuống `audio.pcm` và flush ngay, gửi `ack` mỗi 5 khung. Client giữ khung chưa ACK tối đa 120 s và gửi lại sau khi kết nối lại.
4. **Tách thu âm và inference.** Khi đủ `chunk_seconds`, bộ lập lịch tạo một tác vụ chỉ chứa chỉ số mẫu đầu/cuối (không chứa audio), cắt tại điểm lặng nhất trong 2 s cuối để không cắt giữa từ, rồi đưa vào hàng đợi giới hạn `LIVE_QUEUE_MAX`.
5. **Giả định little-endian.** Worklet gửi nguyên buffer của `Int16Array`, vốn theo thứ tự byte của nền tảng; backend đọc là `<i2` (little-endian). Giả định này đúng với các nền tảng x86 và ARM phổ biến hiện nay.

::: project
B6 (BENCHMARK_REPORT), phiên `8ee99e68`: Parakeet CPU, chunk 10 s, micro giả phát VIVOS 48 kHz → AudioWorklet → 16 kHz, 19,6 s audio có tạm dừng/tiếp tục. Chunk latency (n = 3) trung bình 0,95 s, p50 0,95 s (p95 chưa đủ 20 mẫu); transcript cuối sau khi Dừng 0,96 s; 0 sequence gap, 0 audio bị mất (pytest: thời lượng lưu khớp thời lượng gửi tới 10 ms). Đây là chế độ chunk-based, không phải native streaming [ref:project-benchmark-report].
:::
::::

### Bộ resample sinc trong trình duyệt {#sinc-resampler}

::: technical
`SincResampler` là bộ resample dạng luồng: nhận từng khối, giữ lại lịch sử đủ dài để tính mẫu ra ở ranh giới khối [ref:project-worklet]. Với tỉ lệ $r = f_{in} / f_{out}$ (bằng 3 khi 48 kHz → 16 kHz), mẫu ra tại vị trí thực $p$ (tính theo mẫu vào) là:

$$
y = \sum_{k=-K+1}^{K} x[c + k] \cdot h(k - \phi), \quad c = \lfloor p \rfloor,\ \phi = p - c
$$

$$
h(d) = 2 f_c \,\mathrm{sinc}(2 f_c d) \cdot w_{Blackman}\!\left(\frac{d}{K+1}\right), \quad f_c = \frac{0{,}45 \cdot \min(f_{in}, f_{out})}{f_{in}}
$$

với $w_{Blackman}(u) = 0{,}42 + 0{,}5\cos(\pi u) + 0{,}08\cos(2\pi u)$. Sau mỗi mẫu ra, $p$ tăng thêm $r$.

| Thông số | 48 kHz → 16 kHz | 44,1 kHz → 16 kHz |
|---|---|---|
| Tỉ lệ $r$ | 3 | 2,75625 |
| Nửa độ rộng $K = \lceil 24 \cdot \max(1, r) \rceil$ | 72 | 67 |
| Số hệ số mỗi mẫu ra | 144 | 134 |
| Tần số cắt | 7,2 kHz | 7,2 kHz |

Tần số cắt 7,2 kHz thấp hơn Nyquist mới (8 kHz) để chừa vùng chuyển tiếp cho bộ lọc, nên thành phần trên 8 kHz bị loại thay vì gập xuống thành âm giả. Kernel được nới rộng theo $r$ để bộ lọc bao phủ cùng một khoảng thời gian bất kể sample rate đầu vào. Chi phí: khoảng 16.000 × 144 ≈ 2,3 triệu phép nhân–cộng mỗi giây, rất nhỏ với CPU hiện đại.

Hàm `floatToInt16` cắt giá trị về [-1, 1], rồi nhân 32.768 với giá trị âm và 32.767 với giá trị dương, để tận dụng toàn bộ dải Int16 ($-32\,768 \ldots 32\,767$) mà không tràn.
:::

### Chuẩn hóa file ở backend {#backend-ffmpeg}

::: technical
Luồng `validate_and_normalize` của dịch vụ nhận diện file: kiểm tra đuôi tệp → `ffprobe` → kiểm tra thời lượng → `decode_to_wav(..., sample_rate=16000)` một lần duy nhất vào `normalized_16k.wav` (lần sau dùng lại). Khi nhận diện cả file, WAV được đọc toàn bộ thành Float32; khi chia chunk, chỉ đoạn cần thiết được đọc bằng `soundfile` (`seek` rồi `read`), nên audio dài không phải nằm trọn trong RAM [ref:project-ffmpeg].

Hai điểm cần lưu ý:

- **Resample là thật.** Mã nguồn ghi rõ resample bằng `aresample` (có lọc thông thấp), không bao giờ chỉ viết lại header WAV.
- **Giải mã tốn thời gian và được tách riêng.** Thời gian giải mã được trả về riêng, không trộn vào thời gian inference — quan trọng khi tính RTF.
:::

### Ví dụ Python: tính log-mel spectrogram {#python-logmel}

::: technical
Đoạn mã dưới đây là **ví dụ minh họa** dựng lại gần đúng các bước của bộ tiền xử lý Parakeet bằng torchaudio. Nó **không** cho kết quả giống từng bit với NeMo (khác chi tiết padding, chuẩn hóa và log guard), và không phải mã của dự án. Đã chạy thử với torch/torchaudio 2.8.0 trên máy phát triển: 10 s audio cho tensor `(1, 80, 1001)`.

```python
import numpy as np
import soundfile as sf
import torch
import torchaudio

# 1) Đọc WAV đã chuẩn hóa (16 kHz, mono, PCM16) thành Float32 trong [-1, 1]
audio, sr = sf.read("normalized_16k.wav", dtype="float32")
assert sr == 16000, "Hãy resample về 16 kHz trước (ví dụ bằng FFmpeg)"
if audio.ndim > 1:                       # phòng trường hợp tệp stereo
    audio = audio.mean(axis=1)
x = torch.from_numpy(audio).unsqueeze(0)  # (1, số mẫu)

# 2) Pre-emphasis 0,97: nhấn phần tần số cao
x = torch.cat([x[:, :1], x[:, 1:] - 0.97 * x[:, :-1]], dim=1)

# 3) STFT + 80 bộ lọc mel (thang Slaney như librosa mặc định)
mel_tf = torchaudio.transforms.MelSpectrogram(
    sample_rate=16000, n_fft=512, win_length=400, hop_length=160,
    window_fn=torch.hann_window, power=2.0,
    n_mels=80, f_min=0.0, f_max=8000.0, mel_scale="slaney", norm="slaney",
)
mel = mel_tf(x)                          # (1, 80, số khung)

# 4) Log có hằng bảo vệ, rồi chuẩn hóa từng dải mel theo trục thời gian
log_mel = torch.log(mel + 2**-24)
mean = log_mel.mean(dim=-1, keepdim=True)
std = log_mel.std(dim=-1, keepdim=True)
features = (log_mel - mean) / (std + 1e-5)
print(features.shape)                    # 10 s audio -> torch.Size([1, 80, 1001])
```

Lưu ý về tham số: mặc định của `torchaudio.transforms.MelSpectrogram` là `n_fft=400`, `n_mels=128`, `mel_scale="htk"`, `norm=None` [ref:torchaudio-melspec] — khác cấu hình của Parakeet, nên phải truyền tường minh như trên. Số khung là $1 + \lfloor N / 160 \rfloor$ vì STFT mặc định đệm hai đầu (`center=True`).
:::

### Chiều dài audio, bộ nhớ và chia chunk {#length-memory-chunking}

:::: technical
Ba con số đi theo độ dài audio:

| Đại lượng | 10 s | 30 phút |
|---|---|---|
| Mẫu 16 kHz | 160.000 | 28.800.000 |
| Khung log-mel (10 ms) | ≈ 1.001 | ≈ 180.001 |
| Kích thước log-mel Float32 (80 dải) | ≈ 0,32 MB | ≈ 57,6 MB |
| Bước encoder (80 ms) | 125 | 22.500 |

Encoder của Parakeet dùng full attention (`att_context_size: [-1, -1]` trong cấu hình), chi phí attention tăng theo bình phương số bước. Vì vậy provider chia audio dài thành các đoạn ~30 s cắt tại khoảng lặng (375 bước encoder mỗi đoạn) và giải mã theo lô. Cách cắt ảnh hưởng mạnh tới chất lượng:

::: project
B5 (BENCHMARK_REPORT, run `833a2770`, VIVOS-long 30 phút, GPU): cắt cứng 10 s cho WER 11,58%, cắt tại khoảng lặng với độ dài mục tiêu 10 s cho WER 7,84%; lỗi chủ yếu là deletion ở ranh giới chunk (188 → 80). VIVOS-long có khoảng lặng 0,4 s giữa các câu nên cắt theo khoảng lặng có lợi thế; hội thoại tự nhiên ít khoảng lặng rõ hơn [ref:project-benchmark-report].
:::
::::

## Ưu điểm {#advantages}

- **Một chuẩn đầu vào duy nhất** (16 kHz, mono, PCM16/Float32) cho mọi nguồn: micro, file nhiều định dạng, bản ghi cũ.
- **Chuyển đổi tại nguồn trong trình duyệt** giảm lưu lượng gửi đi khoảng 12 lần so với Float32 48 kHz stereo và giữ backend đơn giản.
- **Resample đúng chuẩn** ở cả hai phía (sinc có cửa sổ, FFmpeg aresample/soxr), tránh aliasing.
- **Không mất audio** khi mạng chập chờn nhờ số thứ tự, ACK, gửi lại và ghi đĩa ngay.
- **Tệp gốc được giữ nguyên**; bản chuẩn hóa là bản sao riêng, có thể tạo lại.
- **Đặc trưng tất định khi suy luận**: dither và spec augment chỉ dùng khi huấn luyện, nên cùng audio cho cùng đặc trưng.

## Hạn chế {#limitations}

- **Băng thông 0–8 kHz**: 16 kHz bỏ phần trên 8 kHz; đủ cho lời nói nhưng không phù hợp cho phân tích âm nhạc.
- **Trộn mono làm mất thông tin kênh**: bản ghi mỗi người một kênh bị gộp lại.
- **Không khử ồn**: dự án tắt khử ồn và khử vọng của trình duyệt; audio ồn đi thẳng vào mô hình. Ảnh hưởng của việc bật/tắt chưa được đo.
- **AGC của trình duyệt** có thể làm âm lượng thay đổi theo thời gian; hành vi cụ thể khác nhau giữa các trình duyệt.
- **Chưa đo ảnh hưởng của codec lossy** (MP3/Opus bit rate thấp) tới WER.
- **Micro phụ thuộc secure context**: truy cập qua HTTP bằng IP mạng LAN sẽ không ghi âm được.

## Hiểu nhầm phổ biến {#misconceptions}

| Hiểu nhầm | Thực tế |
|---|---|
| "Sample rate càng cao thì nhận diện càng chính xác" | Audio được đưa về 16 kHz trước khi vào Parakeet; phần trên 8 kHz bị loại |
| "Đổi sample rate trong header là đủ" | Phải resample thật (lọc + nội suy), nếu không audio sai tốc độ và cao độ |
| "Giảm mẫu chỉ là bỏ bớt mẫu" | Không lọc trước sẽ gây aliasing: âm 10 kHz thành âm giả 6 kHz khi về 16 kHz |
| "Chuyển MP3 sang WAV làm tăng chất lượng" | Thông tin đã mất không lấy lại được; tệp chỉ to hơn |
| "Công thức PCM tính được dung lượng MP3" | MP3 phụ thuộc bit rate: 128 kbps × 30 phút ≈ 28,8 MB |
| "Stereo luôn tốt hơn mono cho nhận diện" | Parakeet yêu cầu mono; stereo bị trộn, và nếu mỗi kênh là một người thì trộn làm mất thông tin hữu ích cho phân đoạn người nói |
| "Mel spectrogram là ảnh, mô hình xử lý như ảnh chụp" | Đó là ma trận năng lượng theo thời gian × dải mel, có ý nghĩa vật lý; hình minh họa chỉ để con người dễ nhìn |
| "Normalized WAV nghĩa là đã chỉnh âm lượng" | Trong ứng dụng, "normalized" là chuẩn hóa định dạng (16 kHz, mono, PCM16), không đổi âm lượng |
| "AudioWorklet luôn có khối 128 mẫu" | Hiện là 128 frame nhưng MDN khuyến cáo luôn kiểm tra độ dài; mã của dự án làm đúng như vậy |

## Ứng dụng trong Speech AI Benchmark Lab {#in-this-lab}

- **[Nhận diện trực tiếp](/live)**: bấm **Kiểm tra quyền micro** trước khi **Bắt đầu ghi âm**. Mục **Chi tiết kỹ thuật** hiển thị sample rate đầu vào thực tế của AudioContext, trạng thái WebSocket, backlog và nhật ký sự kiện (ack, gap, backpressure). Độ dài chunk mặc định 10 s (`LIVE_CHUNK_SECONDS`).
- **[Nhận diện file ghi âm](/file)**: chấp nhận MP3, WAV, M4A, FLAC, OGG, WEBM, OPUS; giới hạn `MAX_UPLOAD_MB` (500) và `MAX_AUDIO_MINUTES` (120). Trong **Cài đặt nâng cao**, chọn cách chia chunk (cả file / cố định / chồng lấn / theo khoảng lặng).
- **FFmpeg**: cần cài FFmpeg hoặc đặt `FFMPEG_PATH` / `FFPROBE_PATH` trong `backend/.env`; thiếu FFmpeg, backend trả lỗi `ffmpeg_missing`. Xem [Hướng dẫn xử lý sự cố](/guide/troubleshooting).
- **Lưu trữ**: bản ghi trực tiếp nằm trong `data/recordings/<id>/audio.pcm` (PCM16 16 kHz mono) và được đóng gói WAV khi cần; tệp tải lên nằm trong `data/uploads`.
- **Đọc tiếp**: cách mô hình dùng đặc trưng log-mel ở [Nhận diện giọng nói](/knowledge/speech-recognition) và [NVIDIA Parakeet](/knowledge/nvidia-parakeet); chunking, VAD và độ trễ ở [Nhận diện thời gian thực](/knowledge/realtime-speech); dung lượng và bộ nhớ ở [Phần cứng và hạ tầng AI](/knowledge/hardware-infrastructure).
