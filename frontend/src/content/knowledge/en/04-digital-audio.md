---
title: Digital Audio Processing
description: From sound waves to mel spectrograms: sampling, bit depth, PCM, formats, resampling, FFmpeg, the Web Audio API and how the app turns microphone audio into 16 kHz PCM for the model.
---

## Overview {#overview}

A speech recognition model cannot "hear". It only receives a sequence of numbers. Everything that happens before those numbers reach the model — the microphone capturing sound, the browser sampling it, sample-rate conversion, compressing to MP3 or keeping WAV, decoding with FFmpeg, turning audio into a mel spectrogram — affects recognition quality, storage size and processing speed.

This chapter goes from the basics (sound waves, frequency, amplitude) to the exact path audio takes in the Speech AI Benchmark Lab:

- **Live Transcription**: microphone → AudioWorklet in the browser → 16 kHz, 16-bit, mono PCM → WebSocket → backend.
- **File Transcription**: MP3/WAV/M4A/FLAC/OGG/WEBM/OPUS file → FFmpeg decode and resample → 16 kHz mono PCM16 WAV → model.
- **Inside the Parakeet model**: PCM → pre-emphasis → STFT → 80 mel bands → log → normalisation → encoder.

The waveforms and spectrograms in this chapter are **illustrations** built from synthetic signals (sine waves computed from formulas), not measured data. Real measurements are clearly marked in "Measured in this project" boxes.

## What problem does it solve? {#problem}

Real-world sound is a continuous oscillation of air pressure. Computers can only store and compute on discrete numbers. Digital audio processing solves three problems:

1. **Faithful digitisation**: turn a continuous wave into numbers without losing the information speech needs.
2. **A single input standard**: users upload all kinds of formats, sample rates and channel counts, and every machine's microphone is different. The model requires one standard — for Parakeet, 16 kHz mono.
3. **A representation suited to the model**: raw samples are very long and hard to learn from; a time–frequency representation (mel spectrogram) is more compact and closer to how human hearing works.

If this stage is wrong — for example changing the sample rate by editing the header instead of really resampling, or mixing two channels with two different speakers into one — the model produces poor results without raising any error.

## Simple explanation {#simple}

::: basic
Imagine **filming a swing** so you can later see how it moved:

- **Analog audio** is the continuous movement of the swing itself.
- **Sampling** is taking photos of the swing at regular intervals. The **sample rate** is the number of photos per second: 16 kHz means 16,000 "photos" per second.
- **Bit depth** is how fine the ruler is that measures the position in each photo. 16 bits give 65,536 marks.
- **PCM** is the simplest way to store it: write down every measurement in order, no compression.
- **Mono** is one camera; **stereo** is two cameras, left and right.

If you take photos too rarely, fast movement is recorded wrongly — like car wheels in films that sometimes appear to spin backwards. For sound, the rule is: to capture tones up to frequency f you must take **more than 2f samples per second**. Speech carries most of its information below 8 kHz, so 16 kHz is enough for speech recognition.

Once you have the numbers, the model does not read them one by one. It converts the audio into a kind of **"sound picture"** (a mel spectrogram): time on the horizontal axis, pitch on the vertical axis, brightness for loudness. Speech shows up as characteristic streaks and bands that the model learns to recognise.
:::

::: technical
The generic processing chain of an ASR (Automatic Speech Recognition) system: pressure signal $p(t)$ → transducer (microphone) → pre-amplifier → anti-aliasing filter → ADC sampling at $f_s$ and quantising to $N$ bits → PCM $x[n]$ → (optional) compression/decompression → resampling to the model's $f_s$ → feature extraction (log-mel) → neural network. Every step has quantifiable parameters; most real-world bugs come from **parameter mismatches** between steps (sample rate, channel count, amplitude range, data type).
:::

## Architecture {#architecture}

### From sound wave to numbers {#arch-analog-digital}

```mermaid
flowchart LR
  A["Sound wave: continuous pressure"] --> B["Microphone: analog electrical signal"]
  B --> C["Pre-amplifier and anti-aliasing filter"]
  C --> D["ADC: sample in time, quantise amplitude"]
  D --> E["PCM: integer sequence, e.g. 48,000 samples per second"]
  E --> F["OS and browser: Float32 in the range -1 to 1"]
```

### Audio path in the app {#arch-app-pipeline}

```mermaid
flowchart TD
  subgraph LIVE["Live Transcription"]
    M["Microphone"] --> G["getUserMedia: AGC on, echo cancellation and noise suppression off"]
    G --> AC["AudioContext at the device default sample rate, often 48 kHz"]
    AC --> W["AudioWorklet: mono mix, sinc resample to 16 kHz, Float32 to Int16, 100 ms frames"]
    W --> MT["Main thread: uint32 sequence number and 120 s un-ACKed buffer"]
    MT --> WS["Binary WebSocket"]
    WS --> PCM["Backend: append audio.pcm, cut chunks at quiet points"]
  end
  subgraph FILE["File Transcription"]
    U["Uploaded file: MP3, WAV, M4A, FLAC, OGG, WEBM, OPUS"] --> P["ffprobe: duration, sample rate, channels, codec"]
    P --> FF["FFmpeg: -ac 1, aresample 16000, s16, WAV"]
    FF --> NW["normalized_16k.wav, original kept unchanged"]
  end
  PCM --> R["Read as Float32 16 kHz mono"]
  NW --> R
  R --> FE["Parakeet: pre-emphasis, STFT, 80 mel bands, log, normalisation"]
  FE --> ENC["FastConformer encoder and CTC decoding"]
```

Both branches converge on **the same standard**: 16,000 samples per second, one channel, 32-bit floats in [-1, 1]. The Parakeet provider rejects audio whose sample rate is not 16 kHz (`bad_sample_rate`) instead of silently processing it wrongly.

## How it works {#how-it-works}

### Analog and digital audio {#analog-digital}

::: basic
**Analog** is a continuous signal: it has a value at every instant, and the value can be any number. **Digital** is a signal recorded only at evenly spaced instants, with each value rounded to one of a finite number of levels. The **ADC** (Analog-to-Digital Converter) in the sound card or USB microphone does this.
:::

::: technical
Digitisation consists of two independent discretisations: **sampling** (discrete in time, period $T_s = 1/f_s$) and **quantisation** (discrete in amplitude, $2^N$ levels). MDN describes it this way: the ADC outputs an array of numbers; put them straight into a file and you get PCM audio [ref:mdn-audio-concepts]. Sampling is reversible if the signal is properly band-limited (see Nyquist); quantisation always adds a small, unrecoverable error.
:::

### Audio waveform {#waveform}

::: basic
A **waveform** is a graph of amplitude over time — the familiar "wiggly line" in recording software. Speech appears dense and tall; silence is nearly flat. The level meter on [Live Transcription](/live) is computed from these very samples.
:::

Illustration (synthetic signal, not a real recording) — one cycle of a sine wave:

```text
amplitude
 +1 |        * *
    |     *       *
  0 |--*-------------*-------------*--> time
    |                  *        *
 -1 |                     * *
```

### Frequency and amplitude {#frequency-amplitude}

::: basic
- **Frequency** (Hz) is the number of oscillations per second — it determines **pitch**. A deep male voice has a lower fundamental frequency than a female voice; sounds like "s" and "x" carry a lot of high-frequency energy.
- **Amplitude** is the size of the oscillation — it determines **loudness**. In digital audio, amplitude is usually represented in the range -1 to 1; going beyond it causes clipping and distortion.
:::

::: technical
A single-tone digital signal: $x[n] = A \sin(2\pi f n / f_s)$. Signal level is commonly measured in dBFS (decibels relative to full scale): $L = 20\log_{10}(A_{rms})$ with $A_{rms}$ on the [-1, 1] scale. The project's worklet computes the RMS and peak of every 100 ms frame to drive the level meter; the UI displays `min(1, rms × 4)` [ref:project-recorder].

Illustrative table (computed, not measured): a 1 kHz sine, amplitude 0.5, sampled at 16 kHz — exactly 16 samples per cycle. The last column is the Int16 value following the worklet's conversion rule (positive × 32,767, negative × 32,768, fraction truncated):

| n | Time (ms) | Float32 value | Int16 |
|---|---|---|---|
| 0 | 0.0000 | 0.0000 | 0 |
| 1 | 0.0625 | 0.1913 | 6,269 |
| 2 | 0.1250 | 0.3536 | 11,584 |
| 3 | 0.1875 | 0.4619 | 15,136 |
| 4 | 0.2500 | 0.5000 | 16,383 |
| 5 | 0.3125 | 0.4619 | 15,136 |
| 6 | 0.3750 | 0.3536 | 11,584 |
| 7 | 0.4375 | 0.1913 | 6,269 |
| 8 | 0.5000 | 0.0000 | 0 |
:::

### Sample rate and the Nyquist theorem {#sample-rate-nyquist}

::: basic
The **sample rate** is the number of samples per second. Common values: 8 kHz (old telephony), 16 kHz (speech recognition), 44.1 kHz (CD), 48 kHz (video and most computer microphones). A higher sample rate captures higher tones but costs more storage — and does **not** make a 16 kHz model recognise better, because the audio is brought down to 16 kHz before it reaches the model.
:::

::: technical
By the Nyquist–Shannon theorem, faithfully reconstructing a signal with components up to frequency $f$ requires a sample rate greater than $2f$; half the sampling frequency is called the **Nyquist frequency**, the upper bound of the band that can be captured [ref:mdn-audio-concepts]:

$$
f_{Nyquist} = \frac{f_s}{2}, \qquad f_s = 16\,000 \text{ Hz} \Rightarrow f_{Nyquist} = 8\,000 \text{ Hz}
$$

Components above $f_s/2$ do not disappear; they **fold (alias)** into the lower band: a tone at frequency $f$ appears at the nearest $|f - k f_s|$. Example: a 10 kHz tone in 48 kHz audio, brought to 16 kHz by keeping only every third sample, shows up as a false $|10 - 16| = 6$ kHz tone — right inside the speech band. That is why every decent sample-rate converter **low-pass filters before decimating**. Humans hear up to about 20 kHz [ref:mdn-audio-concepts], so 44.1/48 kHz suits music; for speech, 16 kHz keeps the 0–8 kHz band.

An `AudioContext` created without a `sampleRate` uses the output device's preferred sample rate; valid values range from 3,000 to 768,000 Hz [ref:mdn-audiocontext]. The project calls `new AudioContext()` without options, records the actual `ctx.sampleRate`, and lets the worklet resample to 16 kHz — this works with any device sample rate [ref:project-recorder].
:::

### Bit depth {#bit-depth}

::: basic
**Bit depth** is the number of bits used to store each sample. 8 bits give 256 levels, 16 bits 65,536 levels, 24 bits about 16.7 million. More levels mean smoother sound and less rounding noise. 16 bits is the most common standard and more than enough for speech recognition.
:::

::: technical
$N$ bits give $2^N$ levels [ref:mdn-audio-concepts]. Quantisation error lies within $\pm\frac{1}{2}$ step, giving a dynamic range of roughly $6.02 \cdot N$ dB — about 96 dB for 16 bits. Data types at each stage of the project:

| Stage | Data type |
|---|---|
| Web Audio (inside the browser) | Float32, range [-1, 1] [ref:mdn-worklet-process] |
| Frames sent over WebSocket, `audio.pcm`, normalised WAV | Int16 little-endian (PCM16) |
| Array passed to the model | Float32: Int16 / 32,768 (live) or converted by `soundfile` (file) |
| Mel spectrogram inside NeMo | Float32 |
:::

### PCM {#pcm}

::: basic
**PCM** (Pulse-Code Modulation) is "raw" audio storage: sample values laid out one after another, uncompressed. Because nothing is compressed, the size depends on only four things: sample rate, bit depth, channel count and duration.
:::

::: technical
$$
\text{Size (bytes)} = f_s \times \frac{\text{bit depth}}{8} \times \text{channels} \times \text{duration (s)}
$$

MDN gives the most common web configuration as an example: stereo, 16-bit, 48 kHz → 2 × 2 × 48,000 = 192,000 bytes per second; a 3-minute song takes 34.56 MB uncompressed [ref:mdn-audio-concepts]. With several channels, PCM is interleaved by **frame**: each frame holds one sample per channel. This formula **only applies to uncompressed PCM**; detailed calculations are in the [Worked example](#example).
:::

### Mono and stereo {#mono-stereo}

::: basic
**Mono** has one channel; **stereo** has two (left and right). Parakeet requires mono, so stereo audio must be mixed into one channel by averaging. For speech this usually loses nothing important — unless each channel holds a different speaker.
:::

::: technical
Parakeet's model card states that "a mono channel is required" [ref:hf-parakeet-vi]. The project downmixes in three places: the worklet averages all input channels [ref:project-worklet]; FFmpeg uses `-ac 1` [ref:project-ffmpeg]; and the WAV reader averages across channels if the file has several. The two-person conversation dataset in BENCHMARK_REPORT is a phone call with one speaker per stereo channel; mixing to mono merges both speakers into one signal, while the reference RTTM was derived from per-channel VAD — so separate channels are valuable for speaker diarization and should not be thrown away before they are needed [ref:project-benchmark-report].
:::

### WAV, MP3, FLAC and other formats {#wav-mp3-flac}

::: basic
- **WAV** is a "box" that usually holds uncompressed PCM. Easy to read, large.
- **MP3** uses **lossy** compression: it drops detail the ear barely notices, making files many times smaller.
- **FLAC** uses **lossless** compression: it decompresses to exactly the original, but is only about half the size.
- **M4A, OGG, WEBM, OPUS** are other common formats; the app accepts all of them and converts them to 16 kHz WAV.
:::

::: technical
| Format | Type | Notes |
|---|---|---|
| WAV | RIFF container, usually holding PCM | Size follows the PCM formula plus a small header |
| MP3 | Lossy codec | MPEG-1: 32–320 kbps; MDN recommends at least 128 kbps at 48 kHz for stereo and ≥ 192 kbps if possible [ref:mdn-audio-codecs] |
| FLAC | Lossless codec | 40–50% size reduction, decompresses identical to the original [ref:mdn-audio-codecs] |
| M4A | MPEG-4 container, usually AAC | Common on phones |
| OGG, WEBM | Containers | Usually hold Opus or Vorbis |
| OPUS | Lossy codec | Designed for voice and real-time transport |

The accepted extensions are in the backend's `ALLOWED_EXTENSIONS`: `.mp3`, `.wav`, `.m4a`, `.flac`, `.ogg`, `.webm`, `.opus` [ref:project-ffmpeg].
:::

### Audio compression: lossless and lossy {#lossless-lossy}

::: basic
**Lossless** compression is like a ZIP file: smaller, nothing lost. **Lossy** compression is like a JPEG photo: much smaller, but some detail is gone for good. Converting an MP3 to WAV does **not** bring back what was lost — it only makes the file bigger.
:::

::: technical
According to MDN, lossless compression usually yields files of about 40–50% of the original size, while modern lossy codecs reach 5–20% depending on the audio's complexity; lossy codecs strip rarely-used frequencies and tolerate precision loss [ref:mdn-audio-concepts] [ref:mdn-audio-codecs]. For ASR, low bit rates can remove high-frequency consonant detail and add coding artefacts; the effect on WER depends on codec and bit rate — **the project has not measured it**. All audio, lossy or lossless, is decoded to PCM before reaching the model; the model never reads an MP3 bitstream directly.
:::

### Resampling {#resampling}

::: basic
**Resampling** changes the sample rate, for example from 48 kHz to 16 kHz. Done properly, it is not simply "drop two of every three samples": high tones must be filtered out first, or they turn into false sounds mixed into the speech. Editing the sample rate in the header without changing the data makes audio play at the wrong speed and pitch.
:::

::: technical
Proper resampling means low-pass filtering below the new Nyquist frequency, then interpolating at the new sample positions. The ideal filter is a sinc function; in practice a **windowed sinc** (sinc multiplied by a finite window) is used. The project has two resamplers:

| Where | Resampler | Parameters |
|---|---|---|
| Browser (live) | Custom `SincResampler`, Blackman-windowed sinc | Cutoff 0.45 × 16 kHz = 7.2 kHz; kernel half-width 24 samples × decimation ratio [ref:project-worklet] |
| Backend (files) | FFmpeg `aresample` filter (libswresample), using the `soxr` engine if the FFmpeg build has libsoxr | soxr defaults: 20-bit precision, cutoff 0.91 [ref:ffmpeg-resampler] |

The algorithm of `SincResampler` is detailed in the [Deep dive](#sinc-resampler).
:::

### Audio normalisation {#normalization}

::: basic
"Normalisation" has two easily confused meanings:

1. **Loudness normalisation**: making recordings evenly loud (for example bringing the peak to a set level).
2. **Format normalisation**: bringing every file to the same sample rate, channel count and data type. The app's `normalized_16k.wav` is normalised in this sense — it does **not** change the volume.
:::

::: technical
Three kinds of normalisation appear in the pipeline:

| Kind | Formula / mechanism | Used by the project? |
|---|---|---|
| Peak normalisation | $x' = x \cdot \frac{A_{target}}{\max\lvert x\rvert}$ | Not applied to files |
| Automatic gain control (AGC) | The browser adjusts microphone gain over time | Yes, live: `autoGainControl: true` [ref:project-recorder] |
| Feature normalisation | Each mel band minus its mean, divided by its standard deviation over time | Yes, inside Parakeet: `normalize: per_feature` [ref:project-parakeet-config] |

Per-feature normalisation makes the model less sensitive to overall loudness and channel characteristics, so prior loudness normalisation usually matters less than people think — unless the signal is already clipped (unfixable) or so quiet that it sinks into quantisation noise.
:::

### Noise and signal-to-noise ratio (SNR) {#noise-snr}

::: basic
**Noise** is any unwanted sound: fans, traffic, room echo, overlapping voices. **SNR** (Signal-to-Noise Ratio) compares how loud the speech is with how loud the noise is, in decibels (dB). The higher the SNR, the easier recognition is. The VIVOS dataset used for benchmarking was recorded in a quiet room, so results are **optimistic** compared with a real classroom.
:::

:::: technical
$$
\text{SNR}_{dB} = 10 \log_{10}\frac{P_{signal}}{P_{noise}} = 20 \log_{10}\frac{A_{rms,signal}}{A_{rms,noise}}
$$

Illustrative example: speech RMS 0.1 and background noise RMS 0.01 → SNR = 20 dB; noise rising to 0.05 → SNR ≈ 6 dB. The project disables `echoCancellation` and `noiseSuppression` when requesting the microphone [ref:project-recorder], so the signal reaching the model does not pass through the browser's noise suppressor.

::: project
B7 (BENCHMARK_REPORT): ASR quality on phone-call audio (narrowband) is clearly worse than on VIVOS — many merged or wrong words; there is no reference transcript, so no WER [ref:project-benchmark-report]. This is a qualitative observation, not an SNR measurement.
:::
::::

### Spectrogram {#spectrogram}

::: basic
A **spectrogram** is a picture of sound: time on the horizontal axis, frequency on the vertical axis, darkness for energy. Vowels appear as horizontal bands (formants), an "s" as a haze at high frequencies, silence as an empty region.
:::

Illustration (hand-drawn from a qualitative description, not a spectrogram computed from a real recording):

```text
frequency (Hz)
 8000 |
 4000 |   ::                  ::::
 2000 |   ::   ====           ::::   ====
 1000 |        ====  ====            ====
  500 |        ====  ====            ====
    0 +--------------------------------------------> time
         "s"   vowel      silence  "x"   vowel
  ::  = broadband energy of a fricative      ==== = vowel formant bands
```

::: technical
A spectrogram is computed with the short-time Fourier transform (STFT): split the signal into overlapping frames, multiply by a window $w[n]$, then take the FFT:

$$
X[m, k] = \sum_{n=0}^{N-1} x[n + mH]\, w[n]\, e^{-j 2\pi k n / N}
$$

where $H$ is the hop size and $N$ the FFT size. The power spectrum is $\lvert X[m,k]\rvert^2$. With Parakeet's configuration ($f_s$ = 16 kHz, 400-sample = 25 ms Hann window, 160-sample = 10 ms hop, $N$ = 512): each frame has $N/2 + 1 = 257$ frequency bins spaced $16\,000 / 512 = 31.25$ Hz apart; there are 100 frames per second. A longer window gives better frequency resolution but blurs time — 25 ms is the classic compromise for speech.
:::

### Mel spectrogram {#mel-spectrogram}

::: basic
Human ears easily tell apart nearby low tones (100 Hz vs 200 Hz) but struggle with nearby high tones (7,100 Hz vs 7,200 Hz). The **mel scale** stretches the low-frequency region and compresses the high-frequency region to mimic the ear. A **mel spectrogram** groups the 257 frequency bins into a small number of "mel bands" — Parakeet uses 80 — so the data is more compact and focused on the part of the spectrum that matters for speech.
:::

::: technical
Two mel formulas are common. The **HTK** scale:

$$
m_{HTK}(f) = 2595 \log_{10}\left(1 + \frac{f}{700}\right)
$$

The **Slaney** scale (librosa's default, `htk=False`) is linear below 1 kHz and logarithmic above [ref:librosa-hz-to-mel]:

$$
m_{Slaney}(f) =
\begin{cases}
\dfrac{3f}{200} & f < 1000 \text{ Hz} \\[2mm]
15 + \dfrac{\ln(f / 1000)}{\ln(6.4)/27} & f \ge 1000 \text{ Hz}
\end{cases}
$$

The two scales give different values (at 1 kHz: HTK ≈ 1000, Slaney = 15), so they must not be mixed. NeMo builds its mel filters with `librosa.filters.mel(...)` without passing `htk`, and `mel_norm` defaults to `"slaney"` [ref:nemo-features-src] — so Parakeet uses the Slaney scale with area-normalised triangular filters. With 80 bands from 0 to 8,000 Hz (computed with librosa 0.11.0 on the development machine): 26 band centres lie below 1 kHz, 36 between 1 and 4 kHz, and 18 above 4 kHz; centres are about 37 Hz apart at the low end and about 300 Hz apart at the high end.

The mel computation is $S_{mel} = F \cdot \lvert X\rvert^2$, where $F$ is the 80 × 257 filter matrix; the log is taken afterwards.
:::

### Audio feature extraction {#feature-extraction}

::: basic
**Feature extraction** turns raw samples into a representation the model learns from more easily. For Parakeet, every 10 ms of audio becomes a column of 80 numbers (log-mel). 10 seconds of audio = 160,000 raw samples → about 1,000 columns × 80 numbers.
:::

::: technical
The `preprocessor` section of `model_config.yaml` inside the `parakeet-ctc-0.6b-vi.nemo` checkpoint (read directly on 2026-12-09) [ref:project-parakeet-config]:

| Key | Value | Meaning |
|---|---|---|
| `_target_` | `AudioToMelSpectrogramPreprocessor` | NeMo's mel preprocessor |
| `sample_rate` | 16000 | Input audio must be 16 kHz |
| `window_size` / `window_stride` | 0.025 / 0.01 | 25 ms window (400 samples), 10 ms hop (160 samples) |
| `window` | hann | Hann window |
| `n_fft` | 512 | 400-sample frames are zero-padded to 512 |
| `features` | 80 | 80 mel bands |
| `log` | true | Log energy |
| `normalize` | per_feature | Per-mel-band normalisation |
| `dither` | 1e-05 | Tiny noise — applied only in training |

Keys absent from the config take NeMo 2.6.2 defaults: `preemph` = 0.97, `mel_norm` = slaney, `mag_power` = 2.0, `log_zero_guard_value` = $2^{-24}$. NeMo's source adds dither only when `self.training`, and disables autocast while computing the STFT and applying the mel filters [ref:nemo-features-src] — so at inference the features are deterministic, and fp16 autocast mode does not change how features are computed. The config also contains `spec_augment` (randomly masking frequency bands and time spans), a data augmentation technique used only in training.

After preprocessing, the encoder subsamples by 8 (`subsampling_factor: 8`), so each encoder step covers 80 ms of audio: 10 s → 125 steps.
:::

### FFmpeg {#ffmpeg}

::: basic
**FFmpeg** is an open-source toolkit that reads and converts almost every audio/video format. The app uses it to read file information (duration, sample rate, channels) and to convert every uploaded file into a 16 kHz mono WAV copy. The original file is never modified.
:::

::: technical
The command the backend builds (shortened) [ref:project-ffmpeg]:

```bash
ffmpeg -hide_banner -loglevel error -y -i input.mp3 -vn -ac 1 \
  -af aresample=16000:resampler=soxr -ar 16000 -sample_fmt s16 -f wav normalized_16k.tmp.wav
```

| Option | Meaning per the FFmpeg documentation |
|---|---|
| `-y` | Overwrite output files without asking [ref:ffmpeg-cli] |
| `-i` | Input file [ref:ffmpeg-cli] |
| `-vn` | Drop video streams (WEBM/M4A files may contain video) [ref:ffmpeg-cli] |
| `-ac 1` | Number of output audio channels [ref:ffmpeg-cli] |
| `-af aresample=16000` | Audio filter (`-af` is an alias of `-filter:a`); `aresample` resamples using libswresample [ref:ffmpeg-filters] |
| `resampler=soxr` | Use the SoX Resampler "where available"; only added when the FFmpeg build has `--enable-libsoxr` [ref:ffmpeg-resampler] |
| `-ar 16000` | Output sampling frequency [ref:ffmpeg-cli] |
| `-sample_fmt s16` | Signed 16-bit integer sample format [ref:ffmpeg-cli] |

Before decoding, `ffprobe -show_format -show_streams -select_streams a` reads the metadata; files without an audio stream or with zero duration are rejected (`invalid_audio`), files longer than `MAX_AUDIO_MINUTES` (default 120) are rejected (`audio_too_long`). Output is written to a temporary file and then renamed, so a failed decode never leaves a broken file behind.
:::

### Web Audio API {#web-audio-api}

::: basic
The **Web Audio API** is the browser's built-in audio processing toolkit. Everything happens inside an **AudioContext**; inside it, **nodes** are connected like pipes: source (microphone) → processing → destination. The app uses it to capture microphone audio without installing anything.
:::

::: technical
MDN describes it this way: audio operations happen inside an audio context, designed for modular routing; audio nodes are linked together into an **audio routing graph** [ref:mdn-web-audio-api]. The project's graph is very short:

`MediaStream (getUserMedia)` → `MediaStreamAudioSourceNode` → `AudioWorkletNode('pcm-capture', { numberOfInputs: 1, numberOfOutputs: 0 })`

The worklet node has no outputs and is not connected to `destination`, so the microphone is not played back through the speakers. Microphone constraints: `channelCount: 1`, `echoCancellation: false`, `noiseSuppression: false`, `autoGainControl: true` [ref:project-recorder]. MDN describes these as constraints that are "preferred and/or required" [ref:mdn-track-constraints] — the browser may not honour them fully, so the worklet still averages whatever channels it receives into mono.
:::

### AudioWorklet {#audioworklet}

::: basic
An **AudioWorklet** is a small piece of code running on the browser's dedicated audio thread, receiving audio in very small blocks and processing it immediately. Because it does not share a thread with the user interface, recording is not interrupted when the page is busy redrawing or waiting for the network.
:::

::: technical
AudioWorklet supplies custom audio processing scripts that run on a separate thread (the Web Audio thread shared with other audio nodes) for very low latency; the feature is available only in **secure contexts** [ref:mdn-audioworklet]. A page is a secure context when delivered over HTTPS or from a loopback address such as `http://localhost` [ref:mdn-secure-contexts] — so opening the app at `http://localhost:5173` allows recording, but opening it via a LAN IP address over plain HTTP does not.

`process(inputs)` is called synchronously from the rendering thread once per **render quantum**; blocks are currently always 128 frames long, but MDN says to always check the array length rather than assume it. `inputs[n][m][i]` is sample i of channel m of input n, with values in [-1, 1]. Returning `true` keeps the node alive [ref:mdn-worklet-process]. The project's processor reads `chans[0].length` instead of a hard-coded 128 and always returns `true` [ref:project-worklet].

At 48 kHz, each 128-frame block lasts $128 / 48\,000 \approx 2.67$ ms and yields on average $128 / 3 \approx 42.7$ samples at 16 kHz; about 37.5 calls to `process` fill one 1,600-sample (100 ms) frame.
:::

## Worked example {#example}

### Example 1: PCM size from sample rate, bit depth, channels and duration {#example-pcm-size}

Applying $f_s \times \frac{\text{bit depth}}{8} \times \text{channels} \times \text{seconds}$:

| Configuration | Calculation | Bytes | Approx. |
|---|---|---|---|
| 16 kHz, 16-bit, mono, 30 min | 16,000 × 2 × 1 × 1,800 | 57,600,000 | 57.6 MB (≈ 54.9 MiB) |
| 48 kHz, 16-bit, stereo, 30 min | 48,000 × 2 × 2 × 1,800 | 345,600,000 | 345.6 MB (≈ 329.6 MiB) |
| 44.1 kHz, 16-bit, stereo, 1 min | 44,100 × 2 × 2 × 60 | 10,584,000 | 10.6 MB |
| 16 kHz, Float32 (4 bytes), mono, 30 min — array in RAM | 16,000 × 4 × 1 × 1,800 | 115,200,000 | 115.2 MB |

Observations: a 48 kHz stereo recording is 6× larger than a 16 kHz mono one of the same length, yet after normalisation both give the model **the same amount of data**. The same audio held in RAM as Float32 takes twice as much as PCM16 on disk. A WAV file adds a small header on top of the PCM data.

Try it with the calculator below:

```calculator
audio-size
```

### Example 2: The PCM formula does not apply to MP3 {#example-mp3-size}

MP3 is a compressed format; its size depends on the **bit rate** chosen at encoding time, not directly on sample rate × bit depth:

$$
\text{Size} \approx \frac{\text{bit rate (bit/s)} \times \text{duration (s)}}{8}
$$

A 128 kbps, 30-minute MP3: 128,000 × 1,800 / 8 = 28,800,000 bytes ≈ 28.8 MB (excluding metadata; with VBR the bit rate varies, so this is only an estimate). When FFmpeg decodes it to 16 kHz mono PCM16, the normalised WAV is 57.6 MB — **larger** than the original MP3, though it holds no extra information.

### Example 3: Live transcription data rate {#example-live-frames}

| Quantity | Value | Calculation |
|---|---|---|
| Samples per frame | 1,600 | 100 ms × 16,000 samples/s |
| PCM bytes per frame | 3,200 | 1,600 × 2 bytes |
| Bytes per WebSocket message | 3,204 | 4-byte sequence number + 3,200 bytes PCM |
| Frames per second | 10 | |
| Data rate | 32,040 bytes/s ≈ 256 kbit/s | Excluding WebSocket/TCP framing |
| One 10 s chunk on disk | 320,000 bytes | 160,000 samples × 2 bytes |
| Maximum un-ACKed buffer | 1,200 frames = 120 s ≈ 3.84 MB | Constant `MAX_UNACKED_FRAMES` |

For comparison, sending raw Float32 48 kHz stereo would be 48,000 × 4 × 2 = 384,000 bytes/s — 12 times more. Converting in the browser reduces bandwidth and keeps the backend simple.

## Deep dive {#deep-dive}

### The live audio path in this project {#live-pipeline}

```mermaid
sequenceDiagram
  participant Mic as Microphone
  participant WK as AudioWorklet
  participant UI as Main thread
  participant WS as WebSocket
  participant BE as Backend
  Mic->>WK: 128-frame Float32 blocks at the device sample rate
  WK->>WK: Mono mix, sinc resample to 16 kHz, Float32 to Int16
  WK->>UI: 1,600-sample frame with RMS and peak, buffer transferred without copy
  UI->>UI: Assign sequence number, keep in un-ACKed buffer
  UI->>WS: uint32 LE sequence + PCM16 LE
  WS->>BE: Binary message
  BE->>BE: Check sequence, append to audio.pcm and flush
  BE-->>UI: ack every 5 frames
  BE->>BE: When 10 s is buffered, cut at the quietest point of the last 2 s
```

:::: technical
Notable design decisions [ref:project-worklet] [ref:project-recorder] [ref:project-session]:

1. **No network or inference in the audio callback.** The worklet does only cheap DSP; frames go to the main thread through `postMessage` with the buffer marked *transferable* (no copy).
2. **Pause does not stop the microphone.** When *Paused*, the level meter keeps running but frames are not sent; the backend also ignores audio while paused.
3. **No audio loss on a flaky network.** Every frame carries a little-endian `uint32` sequence number. The backend drops duplicates (number lower than expected), reports a `gap` on a jump, appends PCM to `audio.pcm` and flushes immediately, and sends an `ack` every 5 frames. The client keeps un-ACKed frames for up to 120 s and resends them after reconnecting.
4. **Capture and inference are decoupled.** Once `chunk_seconds` is buffered, the scheduler creates a task containing only start/end sample indices (no audio), cut at the quietest point of the last 2 s so words are not split, and puts it on a bounded queue (`LIVE_QUEUE_MAX`).
5. **Little-endian assumption.** The worklet sends the raw `Int16Array` buffer, which uses the platform's byte order; the backend reads it as `<i2` (little-endian). This holds on today's common x86 and ARM platforms.

::: project
B6 (BENCHMARK_REPORT), session `8ee99e68`: Parakeet CPU, 10 s chunks, fake microphone playing VIVOS at 48 kHz → AudioWorklet → 16 kHz, 19.6 s of audio with pause/resume. Chunk latency (n = 3) mean 0.95 s, p50 0.95 s (p95 not available below 20 samples); final transcript after Stop 0.96 s; 0 sequence gaps, 0 audio lost (pytest: stored duration matches sent duration to within 10 ms). This is chunk-based, not native streaming [ref:project-benchmark-report].
:::
::::

### The in-browser sinc resampler {#sinc-resampler}

::: technical
`SincResampler` is a streaming resampler: it accepts block after block and keeps enough history to compute output samples across block boundaries [ref:project-worklet]. With ratio $r = f_{in} / f_{out}$ (3 for 48 kHz → 16 kHz), the output sample at real position $p$ (in input-sample units) is:

$$
y = \sum_{k=-K+1}^{K} x[c + k] \cdot h(k - \phi), \quad c = \lfloor p \rfloor,\ \phi = p - c
$$

$$
h(d) = 2 f_c \,\mathrm{sinc}(2 f_c d) \cdot w_{Blackman}\!\left(\frac{d}{K+1}\right), \quad f_c = \frac{0.45 \cdot \min(f_{in}, f_{out})}{f_{in}}
$$

with $w_{Blackman}(u) = 0.42 + 0.5\cos(\pi u) + 0.08\cos(2\pi u)$. After each output sample, $p$ advances by $r$.

| Parameter | 48 kHz → 16 kHz | 44.1 kHz → 16 kHz |
|---|---|---|
| Ratio $r$ | 3 | 2.75625 |
| Half-width $K = \lceil 24 \cdot \max(1, r) \rceil$ | 72 | 67 |
| Taps per output sample | 144 | 134 |
| Cutoff | 7.2 kHz | 7.2 kHz |

The 7.2 kHz cutoff sits below the new Nyquist frequency (8 kHz) to leave a transition band for the filter, so content above 8 kHz is removed instead of folding down as false tones. The kernel widens with $r$ so the filter spans the same time interval regardless of input sample rate. Cost: about 16,000 × 144 ≈ 2.3 million multiply–adds per second, negligible for a modern CPU.

`floatToInt16` clamps to [-1, 1], then multiplies negative values by 32,768 and positive values by 32,767, using the full Int16 range ($-32\,768 \ldots 32\,767$) without overflow.
:::

### File normalisation in the backend {#backend-ffmpeg}

::: technical
The file transcription service's `validate_and_normalize` flow: check extension → `ffprobe` → check duration → `decode_to_wav(..., sample_rate=16000)` exactly once into `normalized_16k.wav` (reused afterwards). For whole-file transcription the WAV is read entirely as Float32; for chunked transcription only the needed segment is read with `soundfile` (`seek` then `read`), so long audio never has to sit fully in RAM [ref:project-ffmpeg].

Two points worth noting:

- **Resampling is real.** The source states that resampling uses `aresample` (with low-pass filtering) and never just rewrites a WAV header.
- **Decoding takes time and is reported separately.** Decode time is returned on its own, not mixed into inference time — important when computing RTF.
:::

### Python example: computing a log-mel spectrogram {#python-logmel}

::: technical
The code below is an **illustrative example** that approximately reproduces the steps of Parakeet's preprocessor with torchaudio. It does **not** match NeMo bit for bit (padding, normalisation and log-guard details differ), and it is not project code. It was run with torch/torchaudio 2.8.0 on the development machine: 10 s of audio gives a `(1, 80, 1001)` tensor.

```python
import numpy as np
import soundfile as sf
import torch
import torchaudio

# 1) Read the normalised WAV (16 kHz, mono, PCM16) as Float32 in [-1, 1]
audio, sr = sf.read("normalized_16k.wav", dtype="float32")
assert sr == 16000, "Resample to 16 kHz first (e.g. with FFmpeg)"
if audio.ndim > 1:                       # in case the file is stereo
    audio = audio.mean(axis=1)
x = torch.from_numpy(audio).unsqueeze(0)  # (1, samples)

# 2) Pre-emphasis 0.97: boost high frequencies
x = torch.cat([x[:, :1], x[:, 1:] - 0.97 * x[:, :-1]], dim=1)

# 3) STFT + 80 mel filters (Slaney scale, like librosa's default)
mel_tf = torchaudio.transforms.MelSpectrogram(
    sample_rate=16000, n_fft=512, win_length=400, hop_length=160,
    window_fn=torch.hann_window, power=2.0,
    n_mels=80, f_min=0.0, f_max=8000.0, mel_scale="slaney", norm="slaney",
)
mel = mel_tf(x)                          # (1, 80, frames)

# 4) Log with a guard constant, then normalise each mel band over time
log_mel = torch.log(mel + 2**-24)
mean = log_mel.mean(dim=-1, keepdim=True)
std = log_mel.std(dim=-1, keepdim=True)
features = (log_mel - mean) / (std + 1e-5)
print(features.shape)                    # 10 s of audio -> torch.Size([1, 80, 1001])
```

Parameter note: `torchaudio.transforms.MelSpectrogram` defaults to `n_fft=400`, `n_mels=128`, `mel_scale="htk"`, `norm=None` [ref:torchaudio-melspec] — different from Parakeet's configuration, so they must be passed explicitly as above. The frame count is $1 + \lfloor N / 160 \rfloor$ because the STFT pads both ends by default (`center=True`).
:::

### Audio length, memory and chunking {#length-memory-chunking}

:::: technical
Three quantities grow with audio length:

| Quantity | 10 s | 30 min |
|---|---|---|
| 16 kHz samples | 160,000 | 28,800,000 |
| Log-mel frames (10 ms) | ≈ 1,001 | ≈ 180,001 |
| Float32 log-mel size (80 bands) | ≈ 0.32 MB | ≈ 57.6 MB |
| Encoder steps (80 ms) | 125 | 22,500 |

Parakeet's encoder uses full attention (`att_context_size: [-1, -1]` in the config), so attention cost grows with the square of the number of steps. That is why the provider splits long audio into ~30 s silence-aligned pieces (375 encoder steps each) and decodes them in batches. How you cut has a large effect on quality:

::: project
B5 (BENCHMARK_REPORT, run `833a2770`, VIVOS-long 30 min, GPU): hard 10 s cuts gave WER 11.58%, silence-aligned cuts with a 10 s target gave WER 7.84%; the errors were mostly deletions at chunk boundaries (188 → 80). VIVOS-long has 0.4 s of silence between sentences, which favours silence-based cutting; natural conversation has fewer clear pauses [ref:project-benchmark-report].
:::
::::

## Advantages {#advantages}

- **One input standard** (16 kHz, mono, PCM16/Float32) for every source: microphone, files in many formats, earlier recordings.
- **Conversion at the source in the browser** cuts the uploaded data rate about 12× compared with Float32 48 kHz stereo and keeps the backend simple.
- **Proper resampling** on both sides (windowed sinc, FFmpeg aresample/soxr) avoids aliasing.
- **No audio loss** on a flaky network thanks to sequence numbers, ACKs, resending and immediate disk writes.
- **Originals stay untouched**; the normalised file is a separate, reproducible copy.
- **Deterministic features at inference**: dither and SpecAugment are training-only, so the same audio always yields the same features.

## Limitations {#limitations}

- **0–8 kHz bandwidth**: 16 kHz discards everything above 8 kHz; fine for speech, unsuitable for music analysis.
- **Mono mixing discards channel information**: recordings with one speaker per channel get merged.
- **No noise suppression**: the project disables the browser's noise suppression and echo cancellation; noisy audio goes straight to the model. The effect of turning them on has not been measured.
- **Browser AGC** can change loudness over time; the exact behaviour differs between browsers.
- **The effect of lossy codecs** (low-bit-rate MP3/Opus) on WER has not been measured.
- **Microphone access needs a secure context**: opening the app via a LAN IP over plain HTTP prevents recording.

## Common misconceptions {#misconceptions}

| Misconception | Reality |
|---|---|
| "A higher sample rate gives more accurate recognition" | Audio is brought to 16 kHz before Parakeet; content above 8 kHz is removed |
| "Changing the sample rate in the header is enough" | You must really resample (filter + interpolate), otherwise speed and pitch are wrong |
| "Downsampling just means dropping samples" | Without a filter you get aliasing: a 10 kHz tone becomes a false 6 kHz tone at 16 kHz |
| "Converting MP3 to WAV improves quality" | Lost information cannot be recovered; the file just gets bigger |
| "The PCM formula gives the MP3 file size" | MP3 size depends on bit rate: 128 kbps × 30 min ≈ 28.8 MB |
| "Stereo is always better than mono for recognition" | Parakeet requires mono; stereo is mixed down, and if each channel is one speaker, mixing loses information useful for diarization |
| "A mel spectrogram is an image the model treats like a photo" | It is a matrix of energy over time × mel bands with physical meaning; pictures of it are for humans |
| "Normalised WAV means the volume was adjusted" | In this app, "normalised" means format normalisation (16 kHz, mono, PCM16), not loudness |
| "AudioWorklet blocks are always 128 samples" | They are 128 frames today, but MDN says to always check the length; the project's code does exactly that |

## In this lab {#in-this-lab}

- **[Live Transcription](/live)**: click **Check microphone permission** before **Start recording**. **Technical details** shows the AudioContext's actual input sample rate, WebSocket state, backlog and the event log (ack, gap, backpressure). The default chunk length is 10 s (`LIVE_CHUNK_SECONDS`).
- **[File Transcription](/file)**: accepts MP3, WAV, M4A, FLAC, OGG, WEBM, OPUS; limits are `MAX_UPLOAD_MB` (500) and `MAX_AUDIO_MINUTES` (120). In **Advanced settings**, choose the chunking strategy (full file / fixed / overlap / silence-aligned).
- **FFmpeg**: install FFmpeg or set `FFMPEG_PATH` / `FFPROBE_PATH` in `backend/.env`; without FFmpeg the backend returns `ffmpeg_missing`. See [Troubleshooting](/guide/troubleshooting).
- **Storage**: live recordings are kept in `data/recordings/<id>/audio.pcm` (PCM16, 16 kHz, mono) and wrapped as WAV when needed; uploads go to `data/uploads`.
- **Read next**: how the model uses log-mel features in [Speech recognition](/knowledge/speech-recognition) and [NVIDIA Parakeet](/knowledge/nvidia-parakeet); chunking, VAD and latency in [Real-time speech](/knowledge/realtime-speech); storage and memory in [AI Hardware & Infrastructure](/knowledge/hardware-infrastructure).
