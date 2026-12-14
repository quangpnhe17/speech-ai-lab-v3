# AI Knowledge Research Log

Research record for the **AI Knowledge Center** (`/knowledge`, 12 chapters) and the **User Guide** (`/guide`, 12 articles).
All content was researched on **2026-12-09** with web search and the official documentation listed below; every article's
`sources` metadata (rendered as *References / Tài liệu tham khảo* in the app) carries the URL and verification date.

## Method

1. **Sources** — official vendor documentation and model cards (NVIDIA, NeMo, Hugging Face, PyTorch, Google AI for Developers,
   AWS), original papers (CTC, RNN-T, FastConformer, TDT, Whisper, PhoWhisper), official repositories (openai/whisper,
   faster-whisper, CTranslate2, PhoWhisper, silero-vad, pyannote), MDN, FFmpeg, jiwer. A claim is marked *verified* only when
   the page was actually opened and the fact checked on the date shown. Pages that could not be opened are listed in each log
   and were **not** cited.
2. **Project facts** — all project numbers come from `docs/BENCHMARK_REPORT.md` (with run ids) or were re-checked against the
   code / raw `data/benchmarks/*/results.json`. Some facts were checked directly on the development machine (contents of the
   `.nemo` archive, the bundled tokenizer output, `model_config.yaml`, `nvidia-smi`), read-only.
3. **Four kinds of statements are kept apart in the text**: general technical knowledge (plain text), vendor-published
   information (`Thông tin do nhà cung cấp công bố / Vendor-published` callouts with citations), measurements of this project
   (`Kết quả đo trong dự án / Measured in this project`), assumptions (`Giả định / chưa kiểm chứng / Assumption`).
4. **Not done** — no paid API was called; Gemini, Amazon Transcribe, Bedrock and Polly remain **untested** in this project and
   the articles say so. No benchmark number was invented.

## Cross-cutting findings worth knowing

- `docs/BENCHMARK_REPORT.md` labels binary units (1024³ bytes) as "GB" (e.g. 2,541,817,344 B → 2.37 GB). The app uses the same
  convention (documented in `docs/I18N_GUIDE.md`).
- The pyannote.metrics `collar` is the **total** width removed around boundaries: the lab's `collar=0.25` ignores ±0.125 s.
- Live transcription is not a blind 10 s cut: `session.py` cuts each live chunk at the quietest point of its last 2 s, so the
  B5 "fixed 10 s" result is a worst case, not exactly what the Live screen does.
- PhoWhisper's paper shows the VIVOS **train** split was in its training data (test split held out) plus 585.9 h of private data,
  so the 0.64 % WER measured on VIVOS test cannot be explained and must not be used for ranking.
- Gemini docs (`ai.google.dev`) now redirect to `aistudio.google.com/docs`; the cited URLs are the current ones.
- From `ap-southeast-1`, Amazon Nova Lite is reachable only via the `apac.amazon.nova-lite-v1:0` inference profile; Nova Lite
  does not support Bedrock "structured outputs", which is why the project forces a tool call and validates with Pydantic.
- Gemini API terms (effective 2026-03-23) do not allow apps likely used by people under 18 — flagged for legal review for a
  classroom product.
- Amazon Polly has no `vi-VN` voice (41 languages); Amazon Transcribe supports `vi-VN` for batch and streaming.

## Per-topic research logs

The logs below are the authors' records: every source opened, what it was used to verify, and claims left unverified.


---

## Research log — Knowledge chapters 01 (ai-fundamentals) and 02 (model-internals)

Author: content agent · Date of all checks: 2026-12-09

Files written:
- `frontend/src/content/knowledge/meta/01-ai-fundamentals.json`, `vi/01-ai-fundamentals.md`, `en/01-ai-fundamentals.md`
- `frontend/src/content/knowledge/meta/02-model-internals.json`, `vi/02-model-internals.md`, `en/02-model-internals.md`

### 1. Web sources (all opened on 2026-12-09)

| Source id | Title | URL | Publisher | Used to verify | Status |
|---|---|---|---|---|---|
| hf-parakeet-vi | nvidia/parakeet-ctc-0.6b-Vietnamese — model card | https://huggingface.co/nvidia/parakeet-ctc-0.6b-Vietnamese | NVIDIA / Hugging Face | FastConformer-CTC, "8x depthwise-separable convolutional downsampling with CTC loss", "600 million model parameters", NVIDIA Open Model License, "ready for commercial/non-commercial use", ~2,000 h from 10 public datasets, VIVOS blind-test WER 5.96, mono input, NeMo 2.6; no description of FP16/BF16/quantized/ONNX/streaming; "model tree" lists third-party quantized variants | verified |
| bommasani-foundation | On the Opportunities and Risks of Foundation Models | https://arxiv.org/abs/2108.07258 | arXiv / Stanford CRFM | Foundation model definition: "trained on broad data at scale … adaptable to a wide range of downstream tasks" | verified |
| google-ml-glossary | Machine Learning Glossary | https://developers.google.com/machine-learning/glossary | Google for Developers | Definitions quoted: parameter, bias, activation function, batch size, checkpoint, deep model, neural network, fine-tuning, foundation model, generative AI ("no formal definition"), inference, large language model, layer, hidden layer, loss, gradient descent | verified (page read in 100k-char segments) |
| pytorch-docs | PyTorch documentation 2.15 (index) | https://docs.pytorch.org/docs/2.15/index.html | PyTorch Foundation | "PyTorch is an optimized tensor library for deep learning using GPUs and CPUs" | verified (the `/stable/` URLs redirect to `/2.15/`) |
| pytorch-tensors | torch.Tensor | https://docs.pytorch.org/docs/2.15/tensors.html | PyTorch Foundation | Tensor definition; `element_size()` | verified |
| pytorch-dtypes | Tensor Attributes (torch.dtype) | https://docs.pytorch.org/docs/2.15/tensor_attributes.html | PyTorch Foundation | float16 1-5-10, bfloat16 1-8-7, int8, FP8/FP4 "shell" dtypes with limited op support | verified |
| pytorch-linear | torch.nn.Linear | https://docs.pytorch.org/docs/2.15/generated/torch.nn.Linear.html | PyTorch Foundation | y = xAᵀ + b, weight shape (out, in), bias (out) | verified |
| pytorch-amp | Automatic Mixed Precision package | https://docs.pytorch.org/docs/2.15/amp.html | PyTorch Foundation | "ops run in an op-specific dtype chosen by autocast"; CUDA float16 ops (linear, matmul, mm, addmm, conv2d) vs float32 ops (softmax, log_softmax, layer_norm, exp, sum); "should not call half() or bfloat16()…"; CPU default bfloat16 | verified |
| pytorch-no-grad | torch.no_grad | https://docs.pytorch.org/docs/2.15/generated/torch.no_grad.html | PyTorch Foundation | Disables gradients, reduces memory, useful for inference | verified |
| nvidia-mixed-precision | Train With Mixed Precision | https://docs.nvidia.com/deeplearning/performance/mixed-precision-training/index.html | NVIDIA | FP16 max 65,504; FP32 primary copy of weights; loss scaling; "up to 8x more half precision arithmetic throughput" | verified (first 100k chars read) |
| hf-quantization-overview | Quantization — Overview | https://huggingface.co/docs/transformers/main/en/quantization/overview | Hugging Face | Quantization definition; 8B model ≈ 16 GB bf16 / 8 GB 8-bit / 4–5 GB 4-bit | verified |
| hf-quantization-concepts | Quantization concepts | https://huggingface.co/docs/transformers/main/en/quantization/concept_guide | Hugging Face | 256 / 16 levels; affine formulas (scale, zero point); symmetric; per-tensor/channel/group; weight-only vs W8A8; PTQ vs QAT; int4 packing | verified |
| nemo-checkpoints | NeMo Framework — Checkpoints | https://docs.nvidia.com/nemo-framework/user-guide/latest/nemotoolkit/checkpoints/intro.html | NVIDIA | ".nemo … a tar file that bundles the model configurations (specified inside a YAML file)" + weights `.ckpt` + tokenizer artifacts | verified |
| nemo-asr-docs | NeMo Framework — ASR | https://docs.nvidia.com/nemo-framework/user-guide/latest/nemotoolkit/asr/intro.html | NVIDIA | `ASRModel.from_pretrained()`, `transcribe()`, timestamps | verified (page does not mention `restore_from`; that call is cited from the project code instead) |
| nemo-github | NVIDIA/NeMo repository | https://github.com/NVIDIA/NeMo | NVIDIA | "built for researchers and PyTorch developers working on Speech models"; works with chosen Python/PyTorch/CUDA; Apache-2.0 | verified |
| fastconformer-paper | Fast Conformer with Linearly Scalable Attention for Efficient Speech Recognition | https://arxiv.org/abs/2305.05084 | arXiv | "2.8x faster than the original Conformer" | verified (abstract only) |
| sentencepiece | google/sentencepiece | https://github.com/google/sentencepiece | Google | Self-description; subword units BPE/unigram; vocabulary fixed before training | verified |
| gemini-audio | Gemini API — Audio understanding | https://aistudio.google.com/docs/audio | Google | Transcription/translation, describe/summarize audio; 32 tokens per second; up to 9.5 h per prompt | verified (ai.google.dev URL 301-redirects here) |
| gemini-models | Gemini API — Models | https://aistudio.google.com/docs/models | Google | `gemini-3.5-flash-lite` listed: "fastest, most cost-effective 3.5 model for high-throughput execution" (modalities not listed for it) | verified |
| aws-transcribe-what-is | What is Amazon Transcribe? | https://docs.aws.amazon.com/transcribe/latest/dg/what-is.html | AWS | ASR service using ML models; streaming vs batch (S3); pay-as-you-go per second, 1-second increments; region table (ap-southeast-1 batch + streaming) | verified |
| aws-transcribe-product | Amazon Transcribe product page | https://aws.amazon.com/transcribe/ | AWS | "fully managed, automatic speech recognition (ASR) service"; speaker diarization | verified |
| aws-bedrock-product | Amazon Bedrock product page | https://aws.amazon.com/bedrock/ | AWS | "access to hundreds of foundation models from leading AI companies" (page does not call Bedrock itself "fully managed"; the article does not quote such a phrase) | verified |
| oracle-hotspot | Java Virtual Machine Technology Overview (Java SE 21) | https://docs.oracle.com/en/java/javase/21/vm/java-virtual-machine-technology-overview.html | Oracle | HotSpot adaptive compiler detects hot spots and compiles performance-critical code | verified |
| (not cited) | PyTorch home page | https://pytorch.org/ | PyTorch Foundation | Page content was marketing/layout only; replaced by the docs index | opened, not used |

### 2. Local verification (project files, 2026-12-09)

- `tar -tvf backend/models/nvidia__parakeet-ctc-0.6b-Vietnamese/parakeet-ctc-0.6b-vi.nemo`: `file` reports "POSIX tar archive"; entries `model_config.yaml` (17,460 B), `model_weights.ckpt` (2,435,852,259 B), `…_tokenizer.model` (252,904 B), `…_tokenizer.vocab` (12,025 B), `…_vocab.txt` (5,873 B). Total file 2,436,157,440 B. (Read-only listing; config and tokenizer were extracted to the session scratchpad only, not into the repo.)
- `model_config.yaml`: sample_rate 16000; preprocessor features 80, window_size 0.025, window_stride 0.01, n_fft 512; encoder ConformerEncoder n_layers 24, d_model 1024, n_heads 8, subsampling dw_striding factor 8, ff_expansion_factor 4, att_context_size [-1, -1], dropout 0.1; spec_augment freq_masks 2, time_masks 10; decoder ConvASRDecoder num_classes 1024; tokenizer type bpe (vocab 1024); target EncDecCTCModelBPE; decoding strategy greedy_batch.
- Tokenizer test (sentencepiece in backend venv): "Hôm nay chúng ta học về trí tuệ nhân tạo." → pieces and ids exactly as printed in chapter 02.
- Python snippets in chapter 02 executed with the backend venv (numpy, torch 2.8.0+cu126): linear-layer example ([-1.4, 2.0] → ReLU [0, 2.0]); fp16/bf16 values (1/3 → 0.333251953125 / 0.333984375; 70000 → inf / 70144.0); finfo(float16).max 65504; element sizes 4/2/2/1; INT8 symmetric example (S = 0.010236, q = [41, -127, 3, 86], max error ≈ 0.0003); autocast on the RTX 3050 Ti: weight float32, output float16.
- `backend/app/providers/stt/parakeet.py`: restore_from + eval + to(device); `_cuda_warmup` + `empty_cache`; autocast fp16/bf16 only on CUDA; capability note "fp16/bf16 = torch.autocast on CUDA, not weight quantization"; status reports `parameters` and `param_memory_bytes`; `TORCH_NUM_THREADS`.
- `docs/BENCHMARK_REPORT.md`: all numbers quoted (B1 `984090bf`, B4 `200595e8`, B5 `833a2770`, B8 `b5605240`/`92b1074b`, section 6 warm-up fix) copied verbatim.

### 3. Claims deliberately left unverified / caveated

- Why FP16 autocast raised Parakeet WER (5.76% → 8.80%) and was not faster — hypotheses only, in a `::: unverified` block (ch02).
- Third-party quantized Parakeet variants listed in the Hugging Face model tree — origin/quality not checked (`::: unverified`, ch02).
- BF16 autocast, INT8/INT4, batch-size sweep, fine-tuning — stated as **not measured** in this lab.
- Gemini and Amazon Transcribe — stated as **not tested** (no credentials); Gemini/Transcribe/Bedrock internals stated as "not disclosed".
- The CTC "blank" class is described as a general property of CTC; the exact NeMo implementation detail (num_classes + 1) was not checked against NeMo source.
- "AI engine" is explicitly flagged as having no standard definition; the handbook's own meaning is given.
- The concept-map diagram in ch01 is labelled as a teaching simplification.
- Project sources in meta use repository-relative paths in `url` (`docs/BENCHMARK_REPORT.md`, `backend/app/providers/stt/parakeet.py`), not https links; the renderer may show them as plain text.

---

## Research log — Knowledge chapters 03 (hardware-infrastructure) and 04 (digital-audio)

Date of all checks: 2026-12-09. "Verified" means the page was opened and the cited fact was found on it.

### Files written

- `frontend/src/content/knowledge/meta/03-hardware-infrastructure.json`, `vi/03-hardware-infrastructure.md`, `en/03-hardware-infrastructure.md`
- `frontend/src/content/knowledge/meta/04-digital-audio.json`, `vi/04-digital-audio.md`, `en/04-digital-audio.md`

### External sources

| Title | URL | Publisher | Opened | Used to verify | Status |
|---|---|---|---|---|---|
| CUDA semantics | https://docs.pytorch.org/docs/stable/notes/cuda.html (redirects to 2.15) | PyTorch | 2026-12-09 | Caching allocator; memory_allocated vs memory_reserved; empty_cache does not free tensor memory and releases unused cache to other GPU apps; nvidia-smi shows cached memory as used; async execution and synchronize for timing; PYTORCH_ALLOC_CONF alias, expandable_segments | verified |
| CUDA Programming Guide — Introduction | https://docs.nvidia.com/cuda/cuda-programming-guide/01-introduction/introduction.html | NVIDIA | 2026-12-09 | CPU vs GPU design (serial speed vs thousands of threads, throughput, transistor allocation) | verified |
| CUDA Programming Guide — Programming model | https://docs.nvidia.com/cuda/cuda-programming-guide/01-introduction/programming-model.html | NVIDIA | 2026-12-09 | SMs, warps of 32, thread blocks on one SM, host/device memory, kernel | verified |
| GeForce RTX 30 Series Laptops — compare | https://www.nvidia.com/en-us/geforce/laptops/compare/30-series/ | NVIDIA | 2026-12-09 | RTX 3050 Ti Laptop: 2560 CUDA cores, boost 1035–1695 MHz, 4 GB GDDR6, 128-bit, 35–80 W GPU subsystem power, 3rd-gen Tensor cores, Ampere | verified |
| Compare Professional Laptop GPUs (TGP footnote) | https://www.nvidia.com/en-us/products/workstations/professional-laptops/compare/ | NVIDIA | 2026-12-09 | "For system specific GPU TGP, please consult your OEM" (used for the general statement that laptop TGP is OEM-specific) | verified |
| CUDA GPUs — compute capability | https://developer.nvidia.com/cuda-gpus | NVIDIA | 2026-12-09 | RTX 3050 Ti listed under compute capability 8.6 | verified |
| NVIDIA Ampere Architecture | https://www.nvidia.com/en-us/data-center/ampere-architecture/ | NVIDIA | 2026-12-09 | 3rd-gen Tensor cores: TF32, FP16, BF16, INT8, INT4 (data-centre page; FP64 deliberately omitted from the chapter because it is a data-centre feature) | verified |
| NVIDIA Ampere laptops press release | https://nvidianews.nvidia.com/news/nvidia-ampere-architecture-powers-record-70+-new-geforce-rtx-laptops | NVIDIA | 2026-12-09 | Checked for TGP statements — none for RTX 3050 Ti; not cited | opened, not cited |
| AMD Ryzen 7 5800H product page | https://www.amd.com/en/products/processors/laptop/ryzen/5000-series/amd-ryzen-7-5800h.html | AMD | 2026-12-09 | — | could not open (timeout, twice; driver page also timed out) |
| AMD Ryzen 7 5800H — Benchmarks and Specs | https://www.notebookcheck.net/AMD-Ryzen-7-5800H-Processor-Benchmarks-and-Specs.512759.0.html | Notebookcheck | 2026-12-09 | 8C/16T, 3.2/4.4 GHz, L2 4 MB, L3 16 MB, 45 W default, cTDP 35–54 W, 7 nm, Zen 3 Cezanne-H, DDR4-3200, PCIe 3 | verified (third-party; marked in the chapter) |
| cudaMalloc with sysmem fallback (reply) | https://forums.developer.nvidia.com/t/cudamalloc-with-sysmem-fallback/347791/2 | NVIDIA Developer Forums | 2026-12-09 | On Windows WDDM, memory is managed by WDDM and may page between device and system memory; expected behaviour; TCC/Linux as alternatives | verified (forum, type other) |
| NVIDIA support article on CUDA Sysmem Fallback Policy | https://nvidia.custhelp.com/app/answers/detail/a_id/5490 | NVIDIA | 2026-12-09 | — | could not open (HTTP 403) → claim in `::: unverified` |
| PCI Express (bandwidth table) | https://en.wikipedia.org/wiki/PCI_Express | Wikipedia | 2026-12-09 | PCIe 3.0: 8 GT/s, 128b/130b, 0.985 GB/s per lane, 15.754 GB/s x16 | verified (type other; pcisig.com not reachable by the fetch tool) |
| TechPowerUp RTX 3050 Ti Mobile | https://www.techpowerup.com/gpu-specs/geforce-rtx-3050-ti-mobile.c3778 | TechPowerUp | 2026-12-09 | — | could not open (HTTP 403) |
| AnandTech RTX 3050 laptop launch | https://www.anandtech.com/show/16671 | AnandTech | 2026-12-09 | — | could not open (redirects to forum, site closed) |
| parakeet-ctc-0.6b-Vietnamese model card | https://huggingface.co/nvidia/parakeet-ctc-0.6b-Vietnamese | NVIDIA / Hugging Face | 2026-12-09 | 600M params, FastConformer-CTC, mono required, NVIDIA Open Model License, max audio length depends on GPU memory | verified |
| Digital audio concepts | https://developer.mozilla.org/en-US/docs/Web/Media/Guides/Formats/Audio_concepts | MDN | 2026-12-09 | Sample rate, Nyquist (> 2f, Nyquist = fs/2), 2^N levels, PCM definition, frames/channels, 192,000 B/s and 34.56 MB example, lossless 40–50% / lossy 5–20%, hearing to 20 kHz, CD 44.1 kHz | verified |
| Web audio codec guide | https://developer.mozilla.org/en-US/docs/Web/Media/Guides/Formats/Audio_codecs | MDN | 2026-12-09 | MP3 lossy, 32–320 kbps, ≥128 kbps at 48 kHz stereo, ≥192 kbps recommended; FLAC lossless, 40–50% reduction | verified |
| Web Audio API | https://developer.mozilla.org/en-US/docs/Web/API/Web_Audio_API | MDN | 2026-12-09 | Audio context, modular routing, audio routing graph | verified |
| AudioContext() constructor | https://developer.mozilla.org/en-US/docs/Web/API/AudioContext/AudioContext | MDN | 2026-12-09 | Default sampleRate = output device preferred rate; range 3,000–768,000 Hz | verified |
| AudioWorklet | https://developer.mozilla.org/en-US/docs/Web/API/AudioWorklet | MDN | 2026-12-09 | Separate Web Audio thread, low latency, secure contexts only | verified |
| AudioWorkletProcessor.process() | https://developer.mozilla.org/en-US/docs/Web/API/AudioWorkletProcessor/process | MDN | 2026-12-09 | Render quantum currently 128 frames, must check length, inputs[n][m][i] in [-1,1], return true keeps node alive | verified |
| Secure contexts | https://developer.mozilla.org/en-US/docs/Web/Security/Secure_Contexts | MDN | 2026-12-09 | HTTPS or loopback (localhost, 127.0.0.0/8) are secure contexts | verified |
| MediaTrackConstraints | https://developer.mozilla.org/en-US/docs/Web/API/MediaTrackConstraints | MDN | 2026-12-09 | autoGainControl, echoCancellation, noiseSuppression, channelCount, sampleRate are "preferred and/or required" constraints | verified |
| ffmpeg documentation | https://ffmpeg.org/ffmpeg.html | FFmpeg | 2026-12-09 | -i, -y, -vn, -af alias of -filter:a, -ar, -ac, -sample_fmt | verified |
| FFmpeg filters — aresample | https://ffmpeg.org/ffmpeg-filters.html#aresample-1 | FFmpeg | 2026-12-09 | aresample resamples using libswresample, syntax `[sample_rate:]resampler_options` | verified |
| FFmpeg resampler | https://ffmpeg.org/ffmpeg-resampler.html | FFmpeg | 2026-12-09 | libswresample; resampler swr (default) / soxr "where available"; soxr precision 20 default; cutoff 0.97 swr / 0.91 soxr | verified |
| torchaudio.transforms.MelSpectrogram | https://docs.pytorch.org/audio/stable/generated/torchaudio.transforms.MelSpectrogram.html | PyTorch | 2026-12-09 | Defaults n_fft=400, n_mels=128, mel_scale='htk', norm=None; 'slaney' options | verified |
| librosa.hz_to_mel (0.11.0) | https://librosa.org/doc/0.11.0/generated/librosa.hz_to_mel.html | librosa | 2026-12-09 | htk=False default → Slaney formula ("use HTK formula instead of Slaney") | verified (the `/doc/main/` and `/doc/latest/` URLs returned 404) |
| NeMo features.py | https://github.com/NVIDIA/NeMo/blob/main/nemo/collections/asr/parts/preprocessing/features.py | NVIDIA NeMo | 2026-12-09 | librosa.filters.mel with norm=mel_norm (default "slaney"), preemph 0.97, log_zero_guard_value 2**-24, per_feature normalisation, dither only in training | verified (also cross-checked in installed nemo_toolkit 2.6.2 source) |
| NeMo ASR API docs | https://docs.nvidia.com/nemo-framework/user-guide/latest/nemotoolkit/asr/api.html | NVIDIA | 2026-12-09 | Page rendered only headings; preprocessor parameters not visible | opened, not usable → used source code instead |

### Local / project verification

| What | How | Result |
|---|---|---|
| Parakeet preprocessor config | Read `model_config.yaml` from inside `backend/models/.../parakeet-ctc-0.6b-vi.nemo` (tarfile, read-only) | AudioToMelSpectrogramPreprocessor, sample_rate 16000, window_size 0.025, window_stride 0.01, hann, features 80, n_fft 512, log true, normalize per_feature, dither 1e-05, pad_to 0; encoder 24 layers, d_model 1024, subsampling_factor 8, att_context_size [-1, -1] |
| Checkpoint size | tar member listing | `.nemo` 2,436,157,440 B; `model_weights.ckpt` 2,435,852,259 B |
| NeMo defaults not in config | installed NeMo 2.6.2 `audio_preprocessing.py` / `features.py` | preemph 0.97, mel_norm "slaney", mag_power 2.0, log guard 2**-24; STFT and mel matmul run with autocast disabled; dither only in training |
| librosa mel filter defaults | `inspect.signature(librosa.filters.mel)` (librosa 0.11.0) | htk=False, norm='slaney'; band-centre distribution for 80 bands 0–8 kHz: 26 / 36 / 18 (below 1 kHz / 1–4 kHz / above 4 kHz) |
| GPU facts on dev machine | `nvidia-smi -q` | Driver 546.30, CUDA 12.3 (driver), WDDM, PCIe Device Max 4 / Host Max 3, link width max 16x current 8x, 4096 MiB, default power limit 60 W, max memory clock 6001 MHz |
| CPU / RAM on dev machine | `Win32_Processor`, `Win32_PhysicalMemory` | 8 cores / 16 logical, L2 4096 KB, L3 16384 KB; 2 × 16 GB DDR4 (SMBIOS type 26) at 3200 MT/s |
| PyTorch default threads | `torch.get_num_threads()` with torch 2.8.0 | 8 (intra-op) and 8 (inter-op) without TORCH_NUM_THREADS |
| Benchmark raw metrics | `data/benchmarks/984090bf…/results.json`, `200595e8…/results.json` | Report's "GB" = GiB (e.g. 2,541,817,344 B = 2.37 GiB); NVML peak 2,857,922,560 B; GPU util avg 26.9% (B1 GPU fp32), 65.5% (B4 GPU) |
| Log-mel example code | Ran the chapter's torchaudio snippet on a synthetic 10 s 440 Hz tone in the scratchpad | Output shape (1, 80, 1001); peak band index 11 (≈ 447 Hz centre) |
| Code paths described | Read `pcm-worklet.ts`, `resampler.ts`, `useRecorder.ts`, `recording/session.py`, `audio/ffmpeg.py`, `audio/io.py`, `services/transcription.py`, `providers/registry.py`, `providers/stt/parakeet.py`, `core/config.py`, `jobs/manager.py`, `views/LiveView.vue` | Matches the chapter descriptions |

### Claims deliberately left unverified (marked `::: unverified` or worded as estimates)

1. Ryzen 7 5800H clocks/TDP/PCIe: AMD's official page could not be opened; values from Notebookcheck, partly cross-checked with WMI and nvidia-smi.
2. RTX 3050 Ti Laptop memory bandwidth 192 GB/s: derived from nvidia-smi memory clock assuming 2 bits per reported clock for GDDR6; not on any NVIDIA page opened.
3. NVIDIA "CUDA – Sysmem Fallback Policy" setting: support article returned 403; not tested in the project.
4. Exact causes of high process CPU (~7.7 cores) during GPU inference and of higher RSS on the GPU target: not profiled; candidates listed as hypotheses.
5. Mechanism of the WDDM spill (allocator reusing spilled blocks): the project's explanation in `parakeet.py`, consistent with before/after numbers but not directly observable.
6. Live capacity estimate (~10 sessions theoretical, ~7 at ρ ≈ 0.7): computed from B6's 3 latency samples; multi-session live is NOT VERIFIED in the report.
7. Theoretical bandwidth lower bounds (47 ms / 12.5 ms per weight read) and PCIe/VRAM ratio (~24×): illustrative calculations, not measurements.
8. Effect of lossy codecs and of browser noise suppression/AGC on WER: not measured.
9. Little-endian byte order assumption for the Int16Array buffer: stated as an assumption valid on common x86/ARM platforms.

---

## Research log — Knowledge chapters 05 (speech-recognition) and 06 (nvidia-parakeet)

Date of all checks: 2026-12-09. Files written:
`frontend/src/content/knowledge/{meta,vi,en}/05-speech-recognition.*`, `frontend/src/content/knowledge/{meta,vi,en}/06-nvidia-parakeet.*`.

### External sources

| Source | URL | Publisher | Opened | Used to verify | Status |
|---|---|---|---|---|---|
| nvidia/parakeet-ctc-0.6b-Vietnamese model card (rendered + raw README) | https://huggingface.co/nvidia/parakeet-ctc-0.6b-Vietnamese | NVIDIA / Hugging Face | 2026-12-09 | Name "Parakeet-CTC-0.6B Unified Vietnamese–English CS", version "…Vietnamese_1.1", FastConformer-CTC with "8x depthwise-separable convolutional downsampling", 600M params, license "NVIDIA Open Model License Agreement" + "commercial and non-commercial use", input formats + mono required + max length depends on GPU memory, output text / PnC generated by Qwen3 / "does not handle special characters", timestamps word/segment/char, KenLM + Flashlight params (beam 64, alpha 0.3, beta 0.5, beam_size_token 32, threshold 20.0), LM text sources, training data list (~2,000 h, 10 datasets), tokenizer from training transcripts + `speech_to_text_ctc_bpe.py`, WER tables (blind avg 9.30 incl. VIVOS 5.96; in-domain avg 9.73), PnC excluded from WER, GPUs/OS/NeMo 2.6, fine-tuning supported. Card does NOT state: sample rate, greedy vs LM for the WER table, streaming, ONNX, quantization, code-switching evaluation, layer counts, vocab size | verified |
| Model repo file listing | https://huggingface.co/nvidia/parakeet-ctc-0.6b-Vietnamese/tree/main | NVIDIA / Hugging Face | 2026-12-09 | `.nemo` 2.44 GB, KenLM `.bin` 174 MB, lexicon 9.1 MB | verified |
| NVIDIA Open Model License Agreement | https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license | NVIDIA | 2026-12-09 | Exact title, last modified 2025-10-24, "Models are commercially usable", "NVIDIA claims no ownership rights in outputs" | verified |
| NeMo ASR Models | https://docs.nvidia.com/nemo-framework/user-guide/latest/nemotoolkit/asr/models.html | NVIDIA | 2026-12-09 | Parakeet = FastConformer encoder + CTC/RNN-T/TDT decoder; listed checkpoints; FastConformer 8x subsampling 256 channels, kernel 9, "about 2.4x faster"; cache-aware streaming description; Canary = FastConformer + Transformer decoder | verified (page calls the subsampling "depthwise convolutional"; "separable" comes from the paper and model card) |
| NeMo Speech ASR inference | https://docs.nvidia.com/nemo/speech/latest/asr/inference.html | NVIDIA | 2026-12-09 | `transcribe()` accepts paths / numpy / tensors, "Audio must be 16 kHz mono-channel", batch_size, timestamps for Parakeet CTC/RNNT/TDT, `time_stride = 8 * window_stride`, buffered vs cache-aware pipelines, local attention via `change_attention_model("rel_pos_local_attn", att_context_size=[128,128])` | verified |
| NeMo N-gram LM fusion (legacy page) | https://docs.nvidia.com/nemo/speech/latest/asr/asr_customization/legacy_language_modeling_and_customization.html | NVIDIA | 2026-12-09 | `final_score = acoustic_score + beam_alpha*lm_score + beam_beta*seq_length`, negative beta favours shorter outputs, engines beam/flashlight/pyctcdecode, lexicon path for flashlight, KenLM/decoders not installed by default, `eval_beamsearch_ngram_ctc.py` | verified |
| Fast Conformer paper (arXiv 2305.05084, abstract + HTML body) | https://arxiv.org/abs/2305.05084 (body: https://arxiv.org/html/2305.05084) | arXiv / ASRU 2023 | 2026-12-09 | 8x downsampling 10 ms → 80 ms with 3 depthwise-separable conv layers, 256 channels, kernel 31 → 9, 2.9x fewer MACs / 2.8x faster, limited-context attention + global token, 11 h long-form | verified |
| CTC paper (Graves, Fernández, Gomez, Schmidhuber, ICML 2006) | https://www.cs.toronto.edu/~graves/icml_2006.pdf | IDSIA / ICML | 2026-12-09 | Blank label, path probability product, map B removing repeats then blanks, example B(a−ab−)=B(−aa−−abb)=aab (text extracted locally from the PDF) | verified |
| RNN-T paper (Graves 2012) | https://arxiv.org/abs/1211.3711 | arXiv / ICML 2012 Workshop | 2026-12-09 | Transcription network F, prediction network G, null output "output nothing" (text extracted locally from the PDF) | verified |
| TDT paper (Xu et al. 2023) | https://arxiv.org/abs/2304.06795 | arXiv | 2026-12-09 | Token + duration, two independently normalized outputs, frame skipping, "up to 2.82X faster inference than conventional Transducers" | verified (venue not on the abstract page; not stated in the chapters) |
| Distill "Sequence Modeling with CTC" (Hannun 2017) | https://distill.pub/2017/ctc/ | Distill | 2026-12-09 | Conditional independence, greedy = best path vs best labelling, prefix beam search, LM formula with α/β, original CTC bibliographic data | verified |
| NeMo-text-processing ITN folders | https://github.com/NVIDIA/NeMo-text-processing/tree/main/nemo_text_processing/inverse_text_normalization | NVIDIA / GitHub | 2026-12-09 | A `vi` inverse-text-normalization folder exists | verified (quality of the Vietnamese ITN grammar not evaluated) |
| nvidia/parakeet-tdt-0.6b-v3 model card | https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3 | NVIDIA / Hugging Face | 2026-12-09 | FastConformer-TDT 0.6B, 25 European languages (no Vietnamese), CC BY 4.0, PnC, local attention up to 3 h, chunked streaming script | verified |
| nvidia/parakeet-ctc-1.1b model card | https://huggingface.co/nvidia/parakeet-ctc-1.1b | NVIDIA / Hugging Face | 2026-12-09 | FastConformer-CTC ~1.1B, English lowercase, CC-BY-4.0, NVIDIA + Suno.ai, 16 kHz mono | verified |
| NVIDIA docs WFST text normalization page | https://docs.nvidia.com/nemo-framework/user-guide/latest/nemotoolkit/nlp/text_normalization/wfst/wfst_text_normalization.html | NVIDIA | 2026-12-09 | — | could not open (HTTP 404); not cited |
| ACM DL page for the CTC paper | https://dl.acm.org/doi/10.1145/1143844.1143891 | ACM | 2026-12-09 | — | could not open (HTTP 403); the author PDF was used instead |

### Project sources (read in full)

| File | Used for |
|---|---|
| `docs/BENCHMARK_REPORT.md` | All project numbers: B1 `984090bf`, B2 `fd902f58`, B4 `200595e8`, B5 `833a2770`, B6 `8ee99e68`, B7 `8d9ae82b`, B8 `b5605240`/`92b1074b`, section 6 bug table (warm-up/empty_cache, overlap merge, GPU exclusivity, PhoWhisper timestamp tokens) |
| `docs/AI_MODEL_RESEARCH.md` | `sample_rate: 16000` in the checkpoint preprocessor config; restore_from offline loading; LM not integrated |
| `backend/app/providers/stt/parakeet.py` | Download path, restore_from, eval/to, TORCH_NUM_THREADS, CUDA warm-up, `_move`, unload, `_decode` with autocast, `_hyp_to_dict`, long-audio `plan_vad` + batch + `merge_chunk_words`, 16 kHz check, capabilities flags |
| `backend/app/providers/stt/base.py` | Capabilities / STTOptions / STTResult contract |
| `backend/app/providers/registry.py` | Lazy single instance per provider; `make_room_on_gpu` + `LOCAL_GPU_EXCLUSIVE` |
| `backend/app/api/models.py` | Download as job, load/unload/reload endpoints, health check never runs paid inference |
| `backend/app/recording/session.py` | Live chunk scheduler (cut at quietest point of last 2 s), bounded queue + overflow backlog, silence skip, partial loop |
| `backend/app/core/config.py` | `parakeet_chunk_seconds` = 30.0, `live_partial_interval_seconds` = 2.0, `live_sample_rate` = 16000 |
| `backend/app/benchmark/accuracy.py` (docstring only) | NFC, whitespace tokenization = 1 Vietnamese syllable, strict vs normalized |

### Claims deliberately marked unverified or not made

- Effect of the Parakeet KenLM / lexicon on WER (VIVOS or classroom audio) — not measured; the card does not say whether its WER table uses greedy or LM decoding. Marked `::: unverified` in both chapters.
- Installing Flashlight decoder bindings on Windows — not verified (stated in ch06 unverified block).
- Meaning of "newStyleTone" in the LM file name and the effect of "hoà"/"hòa" tone placement on WER — marked unverified in ch05.
- Whether the Vietnamese checkpoint keeps accuracy with local attention (`rel_pos_local_attn`) — stated as not verified; the lab does not use it.
- Native streaming, ONNX, TensorRT, INT8/INT4 quantization for this checkpoint — not claimed (card silent; hub lists third-party quantized derivatives, not evaluated).
- Code-switching quality — card title says "Vietnamese–English CS" but publishes no CS evaluation; stated as such.
- The explanation of why fp16 autocast increased deletions (numerical shifts flipping argmax to blank) is presented as a technical interpretation of the measured deletion counts, not as a verified root cause.
- Rough attention-memory illustration (22,500 frames → ~5×10^8 scores, ~2 GB fp32 per head per layer) is labelled as an illustration, not a measurement.
- Description of the `.nemo` format as an archive of config + weights + tokenizer artifacts is general NeMo knowledge (consistent with restore_from behaviour), not quoted from a page opened today.
- Six tones / dialect phonology / Southern hỏi–ngã merger are general linguistic knowledge, not cited to an external source.

---

## Research log — Knowledge chapters 07 (whisper-ecosystem) and 08 (gemini-multimodal)

Date of all checks: 2026-12-09. Files written:
`frontend/src/content/knowledge/{meta,vi,en}/07-whisper-ecosystem.*`, `frontend/src/content/knowledge/{meta,vi,en}/08-gemini-multimodal.*`.

### External sources

| Title | URL | Publisher | Opened | Used to verify | Status |
|---|---|---|---|---|---|
| openai/whisper README | https://github.com/openai/whisper | OpenAI | 2026-12-09 | Model sizes table (39M/74M/244M/769M/1550M/809M turbo), VRAM ~1/1/2/5/10/6 GB, relative speed (A100, English), MIT license, multitask/special tokens description, turbo not trained for translation, low-level usage example | verified |
| Robust Speech Recognition via Large-Scale Weak Supervision (abs) | https://arxiv.org/abs/2212.04356 | Radford et al. / arXiv | 2026-12-09 | Title, authors, 680,000 hours | verified |
| Whisper paper, ar5iv HTML | https://ar5iv.labs.arxiv.org/html/2212.04356 | arXiv / ar5iv | 2026-12-09 | 16 kHz, 80-channel log-mel, 25 ms / 10 ms, 30 s; conv stem (width 3, GELU, stride 2); sinusoidal / learned positions; tied embeddings; special tokens incl. 20 ms timestamp quantization, 99 languages; Table 1 (layers/width/heads); long-form: beam 5, temperature fallback 0→1.0 step 0.2, logprob −1, compression 2.4, no-speech 0.6; failure modes (loops, complete hallucination); large-v2 Vietnamese WER 18.2 (CV9) and 10.3 (FLEURS) | verified |
| whisper/audio.py | https://github.com/openai/whisper/blob/main/whisper/audio.py (read via raw.githubusercontent.com) | OpenAI | 2026-12-09 | SAMPLE_RATE 16000, N_FFT 400, HOP_LENGTH 160, N_FRAMES 3000, TOKENS_PER_SECOND 50 | verified |
| whisper/transcribe.py | https://github.com/openai/whisper/blob/main/whisper/transcribe.py (read via raw.githubusercontent.com) | OpenAI | 2026-12-09 | Defaults of temperature tuple, compression_ratio_threshold 2.4, logprob_threshold −1.0, no_speech_threshold 0.6, condition_on_previous_text, word_timestamps (cross-attention + DTW), hallucination_silence_threshold | verified |
| openai/whisper-large-v3 model card | https://huggingface.co/openai/whisper-large-v3 | OpenAI / Hugging Face | 2026-12-09 | 128 mel bins, Cantonese token; hallucination warning; 30 s chunk optimal; sequential up to 0.5% WER better | verified |
| SYSTRAN/faster-whisper README | https://github.com/SYSTRAN/faster-whisper | SYSTRAN | 2026-12-09 | "up to 4x faster", benchmark tables (large-v2 RTX 3070 Ti; small i7-12700K), compute types, cuBLAS 12 + cuDNN 9, Silero VAD filter (2 s default), word timestamps, BatchedInferencePipeline, ct2-transformers-converter supports fine-tuned models, MIT | verified (page did not state current version) |
| OpenNMT/CTranslate2 README | https://github.com/OpenNMT/CTranslate2 | OpenNMT | 2026-12-09 | Definition, Whisper support, optimizations, CPU/GPU backends, conversion step, MIT | verified |
| CTranslate2 Quantization docs | https://opennmt.net/CTranslate2/quantization.html | OpenNMT | 2026-12-09 | Quantization types, compute_type, int8_float16 meaning, implicit conversion, auto | verified |
| VinAIResearch/PhoWhisper README | https://github.com/VinAIResearch/PhoWhisper | VinAI Research | 2026-12-09 | 844 h, sizes 39M–1.55B, WER table (VIVOS small 6.33), BSD-3-Clause, ICLR 2024 Tiny Papers, usage | verified |
| PhoWhisper paper (arXiv 2406.02555), ar5iv HTML | https://ar5iv.labs.arxiv.org/html/2406.02555 | Le, Nguyen, Nguyen / arXiv | 2026-12-09 | Table 1 training data (843.79 h: CMV 3.04, VIVOS train 13.94, VLSP T1 240.91, private 585.90), test split hours, training hyper-parameters, Table 2 WER; no mention of timestamps | verified (the arxiv.org PDF itself was not machine-readable; the ar5iv rendering was used) |
| nvidia/parakeet-ctc-0.6b-Vietnamese model card | https://huggingface.co/nvidia/parakeet-ctc-0.6b-Vietnamese | NVIDIA / Hugging Face | 2026-12-09 | FastConformer-CTC, 8x downsampling, ~600M params, max length bound by GPU memory, VIVOS blind 5.96 | verified |
| Gemini API — Audio understanding | https://aistudio.google.com/docs/audio (ai.google.dev/gemini-api/docs/audio 301-redirects here) | Google | 2026-12-09 | 32 tokens/s, 9.5 h per prompt, 20 MB inline, Files API, formats, downsampling + mono, start/end offsets, supported tasks, pointers to Live API / Cloud Speech-to-Text | verified (no last-updated date shown) |
| Gemini API — Models | https://aistudio.google.com/docs/models | Google | 2026-12-09 | stable/preview/latest/experimental definitions; 3.5-flash-lite stable; gemini-3.5-transcribe described as low-latency STT with diarization + word timestamps | verified |
| Gemini API — gemini-3.5-flash-lite page | https://aistudio.google.com/docs/models/gemini-3.5-flash-lite | Google | 2026-12-09 | Input 1,048,576 / output 65,536 tokens; capabilities (structured outputs, thinking, function calling, caching, batch supported; Live API and audio generation not); latest update July 2026 | verified |
| Gemini API — Pricing | https://aistudio.google.com/docs/pricing | Google | 2026-12-09 | 3.5 Flash-Lite paid standard: input 0.30, output 2.50 USD/1M; batch 0.15/1.25; caching; free tier data used to improve products; 2.5 Flash-Lite; 3.5 Transcribe 2.00/12.00 USD/1M or 0.003/0.002 USD/min | verified (page truncated at ~100k chars; no last-updated date seen) |
| Gemini API — Deprecations | https://aistudio.google.com/docs/deprecations | Google | 2026-12-09 | 2.5-flash shutdown 2026-12-01 auto-routed to 3.5-flash-lite (billed at its rates); 2.0-flash shutdown 2026-06-01, no routing; dates are earliest possible | verified |
| Gemini API — Rate limits | https://aistudio.google.com/docs/rate-limits | Google | 2026-12-09 | RPM/TPM/RPD, per project, tiers, RPD reset midnight Pacific; no concrete 3.5-flash-lite free/tier-1 numbers listed | verified |
| Gemini API — Structured output | https://aistudio.google.com/docs/structured-output | Google | 2026-12-09 | Supported schema subset, stripped keywords, 400 on complex schemas, validate semantics with Pydantic; page describes the Interactions API (`response_format`) | verified |
| Gemini API — Tokens | https://aistudio.google.com/docs/tokens | Google | 2026-12-09 | ~4 characters per token, 32 tokens/s audio, separate input/output budgets for Gemini 3 and 2.5, usage field names (Interactions API) | verified |
| Gemini API Additional Terms of Service | https://aistudio.google.com/docs/terms (ai.google.dev/gemini-api/terms 301-redirects here) | Google | 2026-12-09 | Effective 2026-03-23; unpaid vs paid data use, human review, "do not submit sensitive… to Unpaid Services", limited-period logging for paid, 18+ and under-18 clients, EEA/UK/CH paid only | verified |

### Project files read

`docs/research/AGENT_BRIEF.md`, `docs/KNOWLEDGE_CENTER_DESIGN.md`, `SPEECH_AI_BENCHMARK_LAB_V2_MASTER_PROMPT.md (đã gỡ khỏi repo)` (lines 1167–1227, 1421–1530),
`docs/BENCHMARK_REPORT.md` (B1, B2 run `fd902f58`, section 4 cost, 5 blocked, 6 fixes), `docs/AI_MODEL_RESEARCH.md` (sections 2, 8, 9),
`backend/app/providers/stt/whisper.py`, `backend/app/providers/stt/gemini.py`, `backend/app/providers/summarization/summarizers.py`,
`backend/app/services/cost.py`, `backend/configs/pricing.json`, `backend/app/core/config.py` (GEMINI_*), `backend/.env.example`,
`backend/app/services/transcription.py` (`_prefers_file`: Files API above 9 minutes), `backend/app/audio/io.py` (PCM16 mono WAV),
`backend/app/audio/chunking.py` (`plan_vad`), `backend/app/jobs/manager.py` (cloud pool), `frontend/src/views/LiveView.vue` (cloud confirmation).

### Claims deliberately left unverified (marked `::: unverified` or stated as not verified in the body)

1. Cause of the PhoWhisper 0.64% WER on VIVOS-50 (contamination hypothesised; private 585.90 h and the released checkpoint's exact training data cannot be checked).
2. That PhoWhisper was fine-tuned without timestamp tokens (project inference from behaviour; the paper is silent).
3. faster-whisper: installation on Windows, PhoWhisper conversion to CTranslate2, and whether PhoWhisper via faster-whisper (adapter uses `word_timestamps=True`) reproduces the timestamp-token loop. faster-whisper is not installed in this project.
4. Whether large Whisper models (fp16 or int8) fit the project's 4 GB GPU — not tried.
5. Gemini: `response_schema` parameter of `generate_content` and the `usage_metadata` field names used by the code are not described on the current docs pages (which describe the Interactions API).
6. Which audio-length limit binds for gemini-3.5-flash-lite (9.5 h on the audio page vs 1,048,576 input tokens ≈ 9.1 h).
7. Output-token density (~6.7 tokens per second of Vietnamese speech in `cost.py`), prompt size (~100 tokens) and thinking-token usage of gemini-3.5-flash-lite — all assumptions; no Gemini call was made (no API key).
8. Concrete RPM/TPM/RPD for gemini-3.5-flash-lite (not listed on the rate-limit page).
9. Gemini internal architecture (audio encoder, parameters) — not published in the pages opened; described only conceptually.

No Gemini benchmark numbers exist; the integration is implemented but untested. No paid API was called while writing.

---

## Research log — Knowledge chapters 09 (aws-speech-genai) and 10 (realtime-speech)

Author: content agent. Date of all web access: **2026-12-09**.

Files written:
- `frontend/src/content/knowledge/meta/09-aws-speech-genai.json`, `vi/09-aws-speech-genai.md`, `en/09-aws-speech-genai.md`
- `frontend/src/content/knowledge/meta/10-realtime-speech.json`, `vi/10-realtime-speech.md`, `en/10-realtime-speech.md`

### 1. External sources

| # | Title | URL | Publisher | Opened | Used to verify | Status |
|---|---|---|---|---|---|---|
| 1 | Amazon Transcribe — Supported languages | https://docs.aws.amazon.com/transcribe/latest/dg/supported-languages.html | AWS | 2026-12-09 | `vi-VN` data input = batch, streaming (no `*` regional exception); number transcription batch only; CLM / redaction / Call Analytics = no for vi-VN; streaming SDK list (Python = amazon-transcribe streaming SDK; CLI and PHP not supported) | verified |
| 2 | Amazon Transcribe — Feature summary | https://docs.aws.amazon.com/transcribe/latest/dg/feature-matrix.html | AWS | 2026-12-09 | Diarization, custom vocabularies available in batch and streaming and not flagged as language-specific | verified |
| 3 | Transcribing streaming audio | https://docs.aws.amazon.com/transcribe/latest/dg/streaming.html | AWS | 2026-12-09 | Streaming options (SDK, HTTP/2, WebSocket); formats FLAC / Ogg-Opus / PCM s16le (not WAV); chunk 50–200 ms and size formula; send silence; 16 kHz recommended; LimitExceededException causes (quota, hard max session duration, ramp-up) | verified |
| 4 | Streaming and partial results | https://docs.aws.amazon.com/transcribe/latest/dg/streaming-partial-results.html | AWS | 2026-12-09 | IsPartial semantics; segmentation by natural speech segments (pause / speaker change); partial-result stabilization low/medium/high; `Stable` flag | verified |
| 5 | StartStreamTranscription API | https://docs.aws.amazon.com/transcribe/latest/APIReference/API_streaming_StartStreamTranscription.html | AWS | 2026-12-09 | Bidirectional HTTP/2 or WebSocket; vi-VN in LanguageCode list; sample rate 8000–48000; ShowSpeakerLabel; SessionId reconnect within 35 s; SessionResumeWindow 1–300 min | verified |
| 6 | Partitioning speakers (diarization) | https://docs.aws.amazon.com/transcribe/latest/dg/diarization.html | AWS | 2026-12-09 | Max 30 speakers, labels spk_0..spk_29; batch ShowSpeakerLabels + MaxSpeakerLabels; streaming show-speaker-label | verified |
| 7 | API Settings | https://docs.aws.amazon.com/transcribe/latest/APIReference/API_Settings.html | AWS | 2026-12-09 | MaxSpeakerLabels range 2–30, required with ShowSpeakerLabels; extra speakers merged; VocabularyName | verified |
| 8 | API TranscriptionJob | https://docs.aws.amazon.com/transcribe/latest/APIReference/API_TranscriptionJob.html | AWS | 2026-12-09 | Status values QUEUED / IN_PROGRESS / FAILED / COMPLETED; FailureReason values; MediaFormat list; sample rate 8000–48000 | verified |
| 9 | Custom vocabularies | https://docs.aws.amazon.com/transcribe/latest/dg/custom-vocabulary.html | AWS | 2026-12-09 | 100 per account, 50 KB, 256 chars per entry, same Region, list format deprecated | verified |
| 10 | Amazon Transcribe endpoints and quotas | https://docs.aws.amazon.com/general/latest/gr/transcribe.html | AWS | 2026-12-09 | ap-southeast-1 batch and streaming endpoints; quotas: 28,800 s max length, 2 GB, 500 ms min (not adjustable), 250 concurrent jobs, 25 concurrent streams, StartTranscriptionJob 25 TPS, 90-day job records | verified |
| 11 | Transcribe identity-based policy examples | https://docs.aws.amazon.com/transcribe/latest/dg/security_iam_id-based-policy-examples.html | AWS | 2026-12-09 | Role calling Transcribe needs S3 access; s3:GetObject/ListBucket input, s3:PutObject output | verified |
| 12 | Amazon Transcribe pricing | https://aws.amazon.com/transcribe/pricing/ | AWS | 2026-12-09 | Standard US East batch USD 0.006/min, streaming USD 0.01/min; per-second billing, no minimum; free tier 60 min/month for 12 months (tier table did not load — only first tier used) | verified (partial page) |
| 13 | Polly — Languages | https://docs.aws.amazon.com/polly/latest/dg/supported-languages.html | AWS | 2026-12-09 | 41 language codes; **no vi-VN** | verified |
| 14 | Polly — Voice engines | https://docs.aws.amazon.com/polly/latest/dg/voice-engines-polly.html | AWS | 2026-12-09 | Four engines: Generative, Long-form, Neural, Standard | verified |
| 15 | Polly — Generative voices | https://docs.aws.amazon.com/polly/latest/dg/generative-voices.html | AWS | 2026-12-09 | Billion-parameter transformer + convolution decoder; Regions incl. ap-southeast-1; sampling rates; no Vietnamese voice in list | verified |
| 16 | Polly — Supported SSML tags | https://docs.aws.amazon.com/polly/latest/dg/supportedtags.html | AWS | 2026-12-09 | Per-engine SSML support (emphasis, whispered not on Neural/Long-form/Generative) | verified |
| 17 | Polly — Quotas | https://docs.aws.amazon.com/polly/latest/dg/limits.html | AWS | 2026-12-09 | SynthesizeSpeech 3,000 billed / 6,000 total chars, 10-min output cap; StartSpeechSynthesisTask 100,000 billed chars; `<break>` ≤ 10 s; unsupported SSML tags | verified |
| 18 | Polly endpoints and quotas | https://docs.aws.amazon.com/general/latest/gr/pol.html | AWS | 2026-12-09 | ap-southeast-1 endpoint; SynthesizeSpeech TPS standard 80, neural/long-form/generative 8 | verified |
| 19 | Amazon Polly pricing | https://aws.amazon.com/polly/pricing/ | AWS | 2026-12-09 | Per 1M chars: Standard 4, Neural 16, Generative 30, Long-Form 100 (USD); free-tier amounts | verified |
| 20 | Bedrock — Converse API | https://docs.aws.amazon.com/bedrock/latest/userguide/conversation-inference.html | AWS | 2026-12-09 | Consistent API across models; Converse needs bedrock:InvokeModel, ConverseStream needs bedrock:InvokeModelWithResponseStream; tool use and guardrails via Converse | verified |
| 21 | Bedrock API — ToolChoice | https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_ToolChoice.html | AWS | 2026-12-09 | `tool` choice only supported by Anthropic Claude 3 and Amazon Nova | verified |
| 22 | Bedrock — Structured outputs | https://docs.aws.amazon.com/bedrock/latest/userguide/structured-output.html | AWS | 2026-12-09 | outputConfig.textFormat / strict tool use; schema limits | verified |
| 23 | Bedrock — Nova Lite model card | https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-lite.html | AWS | 2026-12-09 | `apac.amazon.nova-lite-v1:0`; ap-southeast-1 In-Region = no, Geo = yes; destinations from ap-southeast-1; no Global profile; 300K context, 10K output; Structured outputs not supported; tool calling + guardrails supported | verified |
| 24 | Bedrock — Inference profiles support | https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles-support.html | AWS | 2026-12-09 | Source/destination Region concept; geo vs global; don't rely on prefix for residency | verified |
| 25 | Bedrock — Cross-Region inference | https://docs.aws.amazon.com/bedrock/latest/userguide/cross-region-inference.html | AWS | 2026-12-09 | No extra routing cost; priced at source Region; data on AWS network, encrypted; CloudTrail in source Region with inferenceRegion | verified |
| 26 | Bedrock — Request access to models | https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html | AWS | 2026-12-09 | Default access with Marketplace permissions; Amazon models not sold via Marketplace; Anthropic FTU form before Claude Opus 4.7 | verified |
| 27 | Bedrock Guardrails | https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails.html | AWS | 2026-12-09 | Safeguard types; ApplyGuardrail | verified |
| 28 | Bedrock Guardrails — Languages | https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-supported-languages.html | AWS | 2026-12-09 | Vietnamese "Optimized and supported" for Standard-tier content filters, denied topics, contextual grounding, and sensitive information filters; word filters en/fr/es only; Classic tier en/fr/es | verified |
| 29 | AWS Price List API — AmazonBedrock ap-southeast-1 | https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonBedrock/current/ap-southeast-1/index.json | AWS | 2026-12-09 | Downloaded and parsed locally: APS1-NovaLite-input-tokens 0.000081 USD/1K, output 0.000324 USD/1K (= 0.081 / 0.324 per 1M); Nova Micro 0.047 / 0.188 per 1M | verified |
| 30 | Amazon Bedrock pricing page | https://aws.amazon.com/bedrock/pricing/ | AWS | 2026-12-09 | Nova price tables did not render in the fetched text | could not verify prices (replaced by #29; not cited) |
| 31 | NeMo Speech — ASR Inference | https://docs.nvidia.com/nemo/speech/latest/asr/inference.html | NVIDIA | 2026-12-09 | Long audio: overlapping chunks and merge; buffered pipelines (overlapping chunks with any offline model) vs cache-aware (each frame once, cached activations) | verified |
| 32 | NeMo Framework 26.02 — ASR Models | https://docs.nvidia.com/nemo-framework/user-guide/26.02/nemotoolkit/asr/models.html | NVIDIA | 2026-12-09 | Buffered streaming accuracy gap; cache-aware trained with limited right context and caches activations | verified (the `nemo/speech/latest/asr/models.html` and nightly URLs returned 404) |
| 33 | snakers4/silero-vad README | https://github.com/snakers4/silero-vad | Silero | 2026-12-09 | < 1 ms per 30+ ms chunk on one CPU thread; 8/16 kHz; ~2 MB JIT; 6000+ languages; pip package and get_speech_timestamps | verified (license statement inconsistent in README badge vs text — not cited) |
| 34 | MDN — WebSocket | https://developer.mozilla.org/en-US/docs/Web/API/WebSocket | MDN | 2026-12-09 | API purpose; note "The WebSocket API has no way to apply backpressure"; WebSocketStream alternative | verified |

### 2. Project sources (read in full)

`docs/BENCHMARK_REPORT.md` (B1, B4, B5, B6, B7, B8, sections 4–7), `backend/app/providers/stt/aws_transcribe.py`,
`backend/app/providers/aws_common.py`, `backend/app/providers/tts/polly.py`,
`backend/app/providers/summarization/summarizers.py`, `backend/configs/pricing.json`, `backend/app/recording/session.py`,
`backend/app/audio/chunking.py`, `frontend/src/composables/useRecorder.ts`, `frontend/src/audio/pcm-worklet.ts`,
`backend/app/providers/diarization/{align,sortformer,pyannote_diarizer}.py`, `backend/app/api/ai.py` (diarization/TTS routes),
`backend/app/core/config.py` (AWS and live settings), `backend/.env.example`.

Project numbers used (all copied from BENCHMARK_REPORT.md): B5 table complete (fixed 10 s WER 11.58%, S/D/I 307/188/56;
VAD 10 s 7.84%, 249/80/44; other rows), B6 (session 8ee99e68, 19.6 s, chunk latency n=3 mean/p50 0.95 s, final after stop
0.96 s, 0 gaps / 0 loss), B7 (DER 8.9%, 4 vs 2 speakers), B8 (sequential ≈ 6.6 s audio/s), B1 (CPU ≈ 7.6 cores), B4 (RTF 0.0083),
section 6 (overlap merge 12.27% / 157 insertions → 9.96% / 46), section 4 costs (0.36 / 0.60 USD per audio hour).

### 3. Derived calculations (labelled as such in the text)

- Transcribe: 45-min lesson batch 0.27 USD, streaming ≈ 0.45 USD; 100 h/month 36 / 60 USD; VIVOS-50 ≈ 0.02 USD; WAV 86.4 MB.
- Polly: 3,000 chars → Standard 0.012, Neural 0.048, Generative 0.09 USD.
- B5: relative increase (11.58 − 7.84)/7.84 ≈ 47.7%; implied reference words ≈ 4,758; ≈ 180 boundaries; ≈ 1 error removed per boundary.
- Live latency worst case ≈ 11 s, average ≈ 6 s (uniform-speech assumption); utilization ρ = N·T_inf/T_chunk; capacity ≈ 10.5 sessions with B6 numbers; backlog growth example.
- Partial re-decode cost ≈ T²/4 s of audio per chunk.
- Minimal IAM policy for the project — derived from the API calls in code, not tested.

### 4. Claims deliberately left unverified (`::: unverified` blocks)

1. Exact maximum duration of one Transcribe streaming session (docs only say "hard limit").
2. Token count of a 45-minute Vietnamese transcript for Nova Lite (illustrative 20,000 in / 1,000 out).
3. Silero VAD use in the project (docstring mentions it; code paths use energy VAD; report: NOT VERIFIED).
4. Live capacity estimate (n = 3 samples; parallel sessions NOT VERIFIED; CPU contention).

### 5. Notes for the integrator

- Nothing about AWS was tested (no credentials); both chapters say so explicitly and contain no AWS measurements.
- Polly is described only as TTS and is never placed in the ASR benchmark.
- English word counts slightly exceed 5,000 when tables and code blocks are counted by `wc -w`; prose alone is within range.

---

## Research log — Knowledge chapters 11 (benchmark-evaluation) and 12 (system-design)

Date of all checks: 2026-12-09. Files written:
`frontend/src/content/knowledge/{meta,vi,en}/11-benchmark-evaluation.*`, `frontend/src/content/knowledge/{meta,vi,en}/12-system-design.*`.

### External sources

| # | Title | URL | Publisher | Opened | Used to verify | Status |
|---|---|---|---|---|---|---|
| 1 | JiWER documentation (home) | https://jitsi.github.io/jiwer/ | Jitsi | 2026-12-09 | Measures WER/MER/WIL/WIP/CER; edit distance via RapidFuzz; since 4.0 empty references are defined (`wer('', 'silence') == 1`) | verified |
| 2 | JiWER API — process | https://jitsi.github.io/jiwer/reference/process/ | Jitsi | 2026-12-09 | `process_words` / `process_characters` signatures, `reference_transform` / `hypothesis_transform`; WordOutput fields (wer, hits, substitutions, insertions, deletions, alignments, references, hypotheses); CharacterOutput has `cer`; AlignmentChunk types `equal/substitute/insert/delete` and index fields | verified |
| 3 | JiWER API — transformations | https://jitsi.github.io/jiwer/reference/transformations/ | Jitsi | 2026-12-09 | `wer_default` = RemoveMultipleSpaces, Strip, ReduceToListOfListOfWords (no lowercasing / punctuation removal); `cer_default` = Strip, ReduceToListOfListOfChars | verified |
| 4 | JiWER API — alignment | https://jitsi.github.io/jiwer/reference/alignment/ | Jitsi | 2026-12-09 | `visualize_alignment`, `collect_error_counts`, `visualize_error_counts` exist | verified |
| 5 | jiwer release history (web search: PyPI mirror, GitHub releases summary) | https://pypi.org/project/jiwer/ | PyPI / Jitsi | 2026-12-09 (search result only) | jiwer 4.0.0 is the latest release found; 4.0 renamed `compute_measures` → `process_words`, lifted the non-empty-reference requirement. Only used for the version note (project uses 3.1.0) | search result, page not opened directly — used only for context; the empty-reference behaviour itself is from source 1 |
| 6 | pyannote.metrics reference | https://pyannote.github.io/pyannote-metrics/reference.html | pyannote | 2026-12-09 | DER = (false alarm + missed detection + confusion) / total; definitions of each term; `collar` = total width removed around reference boundaries (0.5 s ⇒ 250 ms each side), default 0; `skip_overlap` default False | verified |
| 7 | Google SRE book, ch. 6 Monitoring Distributed Systems | https://sre.google/sre-book/monitoring-distributed-systems/ | Google | 2026-12-09 | Mean vs tail latency (100 ms mean, 1% at 5 s), 99th percentile of a backend becoming frontend median, histogram buckets, four golden signals (latency, traffic, errors, saturation), P99 over short window as saturation signal | verified |
| 8 | scikit-learn — Common pitfalls (data leakage) | https://scikit-learn.org/stable/common_pitfalls.html | scikit-learn | 2026-12-09 | Definition of data leakage and its effect (over-optimistic estimates) | verified |
| 9 | Amazon Transcribe pricing | https://aws.amazon.com/transcribe/pricing/ | AWS | 2026-12-09 | Billing in one-second increments, no minimum; free tier 60 min/month for 12 months. The tier table was not in the captured text; examples on the page use 0.006 USD/min (batch) and 0.01 USD/min (streaming), consistent with `pricing.json` (0.0001 and 0.0001667 USD/s = 0.36 and 0.60 USD/h) | verified (unit prices taken from the project's `pricing.json`, verified 2026-12-09 per its own note) |
| 10 | Amazon Transcribe — supported languages | https://docs.aws.amazon.com/transcribe/latest/dg/supported-languages.html | AWS | 2026-12-09 | vi-VN: data input batch + streaming; transcribing numbers batch only; acronyms batch + streaming; custom language models no; redaction no; call analytics no | verified |
| 11 | Gemini API pricing | https://aistudio.google.com/docs/pricing | Google | 2026-12-09 | Gemini 3.5 Flash-Lite paid standard: input (text/image/video/audio) 0.30 USD / 1M tokens; output incl. thinking 2.50 USD / 1M tokens | verified |
| 12 | Gemini API — audio understanding | https://aistudio.google.com/docs/audio | Google | 2026-12-09 | 32 tokens per second of audio (1 minute = 1,920 tokens) | verified |
| 13 | FastAPI — Background Tasks | https://fastapi.tiangolo.com/tutorial/background-tasks/ | FastAPI | 2026-12-09 | BackgroundTasks run after the response; recommendation of bigger tools (Celery + RabbitMQ/Redis) for heavy computation in other processes/servers | verified |
| 14 | FastAPI — WebSockets | https://fastapi.tiangolo.com/advanced/websockets/ | FastAPI | 2026-12-09 | `@app.websocket`, `accept()`, `receive_text`/`send_text`, `WebSocketDisconnect`; in-memory connection manager only works in a single process | verified |
| 15 | Spring Framework — WebClient | https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html | Spring | 2026-12-09 | WebClient: functional fluent API based on Reactor, fully non-blocking, supports streaming | verified |
| 16 | Spring Framework — WebClient configuration (timeouts) | https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html | Spring | 2026-12-09 | `ChannelOption.CONNECT_TIMEOUT_MILLIS`; `HttpClient.create().responseTimeout(Duration)`; per-request `responseTimeout` via `httpRequest(...)` | verified |
| 17 | IETF Internet-Draft — The Idempotency-Key HTTP Header Field (draft-ietf-httpapi-idempotency-key-header-09) | https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/ | IETF HTTPAPI WG | 2026-12-09 | Header purpose (make POST/PATCH retryable), UUID recommended, 400/422/409 semantics; status: Internet-Draft (not an RFC) | verified |
| 18 | NVIDIA Triton — Model configuration | https://docs.nvidia.com/deeplearning/triton-inference-server/user-guide/docs/user_guide/model_configuration.html | NVIDIA | 2026-12-09 | Dynamic batcher; instance groups (multiple instances handle requests simultaneously; default one instance per GPU, can place several per GPU) | verified |

### Project sources (read in full)

`docs/research/AGENT_BRIEF.md`, `docs/KNOWLEDGE_CENTER_DESIGN.md`, master prompt lines 1326–1530, `docs/BENCHMARK_REPORT.md`,
`docs/BENCHMARK_PLAN.md`, `docs/TECHNICAL_DESIGN.md`, `docs/REQUIREMENTS.md`, `backend/app/benchmark/accuracy.py`,
`backend/app/benchmark/runner.py`, `backend/app/services/cost.py`, `backend/configs/pricing.json`, `backend/app/providers/registry.py`,
`backend/app/providers/stt/base.py`, `backend/app/jobs/manager.py`; plus targeted reads of `backend/app/services/transcription.py`
(`latency_stats`), `backend/app/providers/stt/gemini.py` (`call_with_retry`), provider `Capabilities` in `parakeet.py`, `gemini.py`,
`aws_transcribe.py`, `backend/app/providers/diarization/align.py` (DER with `collar=0.25, skip_overlap=False`),
`backend/app/monitoring/system.py` (sampler docstrings), `backend/.env.example` (model ids), `frontend/src/views/BenchmarkView.vue`
(`addPhase1Baseline`: Gemini, fixed 10 s chunks).

### Local verification runs (no app, no tests, no cloud calls)

Executed small scripts with the project's own venv (`backend/.venv`, jiwer 3.1.0) in the session scratchpad to check every worked example:

- `các em mở sách trang mười hai` → `em mở sạch trang mười hai nhé`: S=1, D=1, I=1, H=5, WER 0.4286, CER 0.3103 (char S1/D4/I4 over 29).
- `vâng` → `vâng ạ em hiểu rồi`: I=4, WER 4.0 (400%).
- Corpus vs mean: two pairs → corpus WER 0.5, mean of per-utterance WER 2.0.
- `hôm nay lớp mình học bài mới` → `hôm nay lớp minh học mới nhé`: jiwer reports S=3, D=0, I=0 (tie with S1/D1/I1 — used to illustrate non-unique alignment).
- NFC vs NFD "hoà": WER 1.0 before NFC, 0.0 after.
- `accuracy.evaluate("Hôm nay, lớp mình học bài mới.", "hôm nay lớp mình học bài mới")`: strict WER 0.3333 (S1, D2, 9 tokens), normalized WER 0.0.
- `normalize_text` on a sample with quotes and "2-3": hyphen inside word kept in normalized mode.

### Derived calculations (from verified inputs)

- RTF B4: 15.0/1804.9 = 0.0083 (≈120×); 123.2/1804.9 = 0.068 (≈14.7×). B1 GPU 1/0.034 ≈ 29×.
- DER B7: (16.0 + 3.1 + 1.9)/236.4 = 8.88% ≈ 8.9%.
- Gemini 3.5 Flash-Lite estimate: 3600 × 32 = 115,200 tokens × 0.30/1M = 0.0346 USD; assumed output (cost.py: 1 token / 0.15 s) 24,000 × 2.50/1M = 0.06 USD; ≈ 0.095 USD/h, matching the report's "~0.09".
- Transcribe: 0.0001 × 3600 = 0.36 USD/h; 0.0001667 × 3600 ≈ 0.60 USD/h.
- Live capacity: 10 / 0.95 ≈ 10.5 streams (B6, n=3), 1/0.151 ≈ 6.6 (B1 CPU).

### Claims deliberately marked unverified or caveated in the text

- Gemini cost per audio hour is an estimate (output tokens assumed; prompt tokens per request and thinking tokens excluded; Gemini never run) — `::: unverified` in ch. 11 and stated in ch. 12.
- Benefit of silence-aligned chunks for Gemini (measured only with Parakeet) — `::: unverified` in ch. 12.
- GPU capacity of ~29 live streams per instance is theoretical; parallel live sessions are NOT VERIFIED per the report.
- Why process CPU stays ~7.6 cores in GPU mode (B1) — not explained in the report; the text explicitly does not speculate.
- B8 throughput (7.59–8.30) vs sequential ≈ 6.6 compares different utterance sets; the text notes this and does not claim a speed-up.
- Privacy/legal: no specific Vietnamese regulation is cited (not verified); the text says to follow applicable personal-data rules and that it is not legal advice.
- Java and FastAPI job-service snippets are labelled "illustrative example, not project code"; endpoint paths and DTOs are assumptions. `Retry.backoff` (reactor-core) is from general knowledge and was not opened in Spring docs.
- Speaker-diarization support of Amazon Transcribe for vi-VN was not checked against the feature matrix; the text only says the lab implements speaker labels (untested).

### Notes for the integrator

- `docs/BENCHMARK_REPORT.md` writes money with a dollar sign; the chapters write `0,36 USD` / `0.36 USD` as required.
- Project sources in meta use repository paths as `url` (type `project`), as no https URL exists for them.

---

## Research log — User Guide feature articles

Author scope: guide articles 01 getting-started, 02 live-transcription, 03 file-transcription, 04 benchmark,
05 benchmark-history, 06 ai-tools, 07 models-settings, 11 faq, 12 troubleshooting (module `guide`, vi + en + meta).
Date: 2026-12-09.

### External sources (opened with WebFetch)

| Title | URL | Publisher | Opened | Used to verify | Status |
|---|---|---|---|---|---|
| MediaDevices: getUserMedia() method | https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia | MDN Web Docs (Mozilla) | 2026-12-09 | Secure context requirement (HTTPS or localhost); meaning of NotAllowedError, NotFoundError, NotReadableError; browser must prompt for permission | verified |
| Use your camera and microphone in Chrome | https://support.google.com/chrome/answer/2693767?hl=en | Google Chrome Help | 2026-12-09 | Steps to change a site's microphone permission (Settings → Privacy and security → Site settings → Microphone) | verified |
| Languages in Amazon Polly | https://docs.aws.amazon.com/polly/latest/dg/supported-languages.html | Amazon Web Services | 2026-12-09 | Vietnamese (vi-VN) is not in Polly's supported language list | verified |

### Project sources (repository files read)

| File | Used to verify |
|---|---|
| docs/research/AGENT_BRIEF.md | UI vocabulary, routes, slugs, config keys |
| docs/KNOWLEDGE_CENTER_DESIGN.md | Authoring contract |
| SPEECH_AI_BENCHMARK_LAB_V2_MASTER_PROMPT.md (đã gỡ khỏi repo) (lines 621–782) | User Guide requirements, FAQ list |
| README.md | Start commands, FFmpeg install and lookup order, torch CUDA reinstall, driver requirement, cloud setup keys, data folders, troubleshooting table |
| docs/BENCHMARK_REPORT.md | All numbers quoted (runs 984090bf, fd902f58, 200595e8, 833a2770, B6 live session 8ee99e68, B7 diarization 8d9ae82b), prices verified 2026-12-09, caveats (VIVOS clean speech, PhoWhisper contamination, cloud untested, fp16 slower) |
| docs/TEST_PLAN.md (đã gỡ khỏi repo) | Reconnect logic exists but has no automated E2E test; interrupted-run recovery |
| frontend/src/views/LiveView.vue, frontend/src/composables/useRecorder.ts | Chunk length range 2–30 s, partials only for local, pause sends no audio, 120 s resend buffer (1200 frames × 0.1 s), up to 20 reconnect attempts, cloud confirmation |
| frontend/src/views/FileView.vue, frontend/src/components/AudioSourcePicker.vue | Accepted extensions, upload/previous upload/recording sources, chunking strategies, full-file mode has no intermediate progress, cancel, TXT/SRT/JSON export |
| frontend/src/views/BenchmarkView.vue, BenchmarkDetailView.vue | Repeats, warm-up, modes, cold start, cloud confirmation text (repeats + warm-up × concurrency), result columns, p95 only with ≥ 20 samples, export JSON/CSV/MD/TXT, cost tab |
| frontend/src/views/HistoryView.vue | Re-run, compare (≥ 2), delete confirmation |
| frontend/src/views/DiarizationView.vue, SummaryView.vue, TtsView.vue | Engines, ASR alignment, max speakers, export TXT, summary inputs, cloud confirmation texts, 3,000-character limit |
| frontend/src/views/ModelsView.vue, SettingsView.vue | Model actions, health check never runs paid inference, storage usage and cleanup confirmation, secrets set/unset |
| backend/app/api/media.py, backend/app/audio/ffmpeg.py, backend/app/services/transcription.py | ALLOWED_EXTENSIONS, MAX_UPLOAD_MB check, invalid_audio / audio_too_long / ffmpeg_missing errors |
| backend/app/api/benchmarks.py, backend/app/benchmark/runner.py, backend/app/jobs/manager.py | Re-run uses saved configuration, report not_ready (409), delete blocked while running, cancelled keeps partial results, interrupted status after restart |
| backend/app/api/ai.py, backend/app/providers/summarization/summarizers.py, backend/app/providers/tts/polly.py | Summary schema sections, prompt "only use transcript information", Polly MAX_CHARS 3000 |
| backend/app/api/models.py, backend/app/providers/registry.py | Download/load/unload/reload/health-check, one local model on GPU (LOCAL_GPU_EXCLUSIVE) |
| backend/app/api/system.py, backend/app/storage/store.py | Cleanup kinds, storage limit error, settings.json |
| backend/app/core/config.py | Defaults: MAX_UPLOAD_MB 500, MAX_AUDIO_MINUTES 120, STORAGE_LIMIT_GB 20, LIVE_CHUNK_SECONDS 10, live_reconnect_grace_seconds 60, ALLOW_CLOUD, DATA_DIR |
| backend/app/recording/session.py | Server-side reconnect grace period, backlog/overflow queue |

### Claims not confirmed from the current code

- Labels of the relabelled UI (Vietnamese/English button and status names) were taken from AGENT_BRIEF.md; the views read
  still carried the older English labels (e.g. "Transcribe", "Rerun", "Open", "Health"). Behaviour was checked against the code.
- "Data-based observations" on the benchmark results page and the "Copy" buttons (live, file, summary) come from AGENT_BRIEF.md;
  they are not present in the view code that was read.
- Exact grouping of Settings fields into General / Language / Recording / AI technologies / Benchmark / Cost / Storage / Advanced
  is inferred from the brief and the existing fields; the old view had "Defaults / Benchmark / Cost / Storage / Backend configuration".
- Re-running a benchmark that contains a cloud target: the old History view calls the re-run endpoint without a new confirmation
  dialog (the saved configuration carries the earlier confirmation). The guide only warns that fees apply again.
- WebSocket reconnect/resend is implemented but has no automated end-to-end test (TEST_PLAN.md, đã gỡ khỏi repo: NOT VERIFIED).
- No claims were placed in `::: unverified` blocks; numbers are only from BENCHMARK_REPORT.md.

---

## Research log — User Guide, provider setup (articles 08, 09, 10)

Author: content agent for `guide/setup-parakeet`, `guide/setup-gemini`, `guide/setup-aws`.
All sources below were opened on **2026-12-09**. Nothing was run against a paid API; no credentials exist in this project.

Files written:

- `frontend/src/content/guide/meta/08-setup-parakeet.json`, `vi/08-setup-parakeet.md`, `en/08-setup-parakeet.md`
- `frontend/src/content/guide/meta/09-setup-gemini.json`, `vi/09-setup-gemini.md`, `en/09-setup-gemini.md`
- `frontend/src/content/guide/meta/10-setup-aws.json`, `vi/10-setup-aws.md`, `en/10-setup-aws.md`

### 1. Project code read (source of truth for behaviour and config keys)

| File | Used to verify |
|---|---|
| `backend/app/core/config.py` | Only keys used: MODELS_DIR, HF_HOME, HF_TOKEN, LOCAL_GPU_EXCLUSIVE, MAX_CLOUD_WORKERS, ALLOW_CLOUD, GEMINI_API_KEY, GEMINI_STT_MODEL, GEMINI_SUMMARY_MODEL (both default `gemini-3.5-flash-lite`), GEMINI_TIMEOUT_SECONDS (120), GEMINI_MAX_RETRIES (3), AWS_REGION (`ap-southeast-1`), AWS_PROFILE, AWS_S3_BUCKET, AWS_S3_PREFIX (`speech-ai-benchmark-lab/`), AWS_CLEANUP (true), BEDROCK_MODEL_ID (`apac.amazon.nova-lite-v1:0`). Settings cached per process (`lru_cache`) → restart needed. |
| `backend/.env.example` | Template lines, "never commit .env" |
| `backend/app/providers/aws_common.py` | boto3 Session(profile_name=AWS_PROFILE, region_name=AWS_REGION) cached; credentials_status only checks presence; botocore Config retries 3 standard, connect 10 s, read 120 s; caller_identity = STS GetCallerIdentity |
| `backend/app/providers/stt/aws_transcribe.py` | Batch: s3.put_object(input.wav) → start_transcription_job (name `sabl-<uuid>`, vi-VN, MediaFormat wav, OutputBucketName/OutputKey same bucket, Tags created-by=speech-ai-benchmark-lab, optional ShowSpeakerLabels/MaxSpeakerLabels, optional VocabularyName) → get_transcription_job polling (1 s ×1.5 up to 5 s) → s3.get_object(output.json) → finally cleanup if AWS_CLEANUP: delete_object ×2 + delete_transcription_job. Batch health check: STS + list_transcription_jobs(MaxResults=1) + head_bucket. Streaming: amazon-transcribe SDK start_stream_transcription (pcm, vi-VN), 100 ms chunks, boto credentials bridged; streaming health check = STS only. |
| `backend/app/providers/tts/polly.py` | describe_voices (paginated), synthesize_speech; MAX_CHARS 3000; default engine standard, mp3 |
| `backend/app/providers/summarization/summarizers.py` | Bedrock: `bedrock-runtime` `converse` only (no ConverseStream), forced toolChoice with summary JSON schema; Gemini: `models.generate_content` with response_schema |
| `backend/app/providers/stt/gemini.py` | SDK `google-genai`, `genai.Client(api_key=GEMINI_API_KEY, http_options timeout)`; retry on 408/429/5xx/timeouts with backoff min(30, 2^n + jitter); health check = `models.get` (metadata); Files API upload + delete for file mode; thinking_budget 0 only for `2.5-flash` names; inline limit 19 MB |
| `backend/app/services/transcription.py` | Gemini uses file mode when audio > 9 min; Transcribe batch always file mode |
| `backend/app/api/transcriptions.py` | `cloud_disabled` (403) when ALLOW_CLOUD=false, `cloud_confirmation_required` (412) |
| `backend/app/api/models.py` | health-check endpoint: `summary-*` → only is_configured (no network); `polly` → DescribeVoices count; others → provider.health_check() |
| `backend/app/providers/stt/parakeet.py` | hf_hub_download(local_dir=MODELS_DIR/nvidia__parakeet-ctc-0.6b-Vietnamese, token=HF_TOKEN); load/restore_from/warm-up/empty_cache; unload; health check = nemo importable + checkpoint exists (no load, no inference); status fields |
| `backend/app/api/system.py` | `/api/settings/server` reports `gemini_api_key` and `hf_token` only as set/unset |
| `README.md` | PyTorch CUDA install order, CUDA check command, model download command, driver ≥ 528 note, Python 3.11, disk ~12 GB |
| `docs/BENCHMARK_REPORT.md` | Run 984090bf numbers (WER 5.76%, RTF 0.151 / 0.034, cold load 50.9 s / 11.4 s, VRAM 2.37 GB, fp16 worse), section 6 warm-up fix (RTF 0.054 → 0.0083, VRAM 4.69 → 2.49 GB) |
| `backend/configs/pricing.json` | Same prices as the official sources below (verified_at 2026-12-09) |
| Disk check | `backend/models/nvidia__parakeet-ctc-0.6b-Vietnamese/parakeet-ctc-0.6b-vi.nemo` = 2,436,157,440 bytes, plus `.cache/` metadata folder |

### 2. External sources

| # | Title | URL | Publisher | Used to verify | Status |
|---|---|---|---|---|---|
| 1 | nvidia/parakeet-ctc-0.6b-Vietnamese model card | https://huggingface.co/nvidia/parakeet-ctc-0.6b-Vietnamese | NVIDIA / Hugging Face | NVIDIA Open Model License, 600M params, mono input; no gating mentioned | verified (file name and gating not stated on the card; file name from repo/disk) |
| 2 | Download files from the Hub | https://huggingface.co/docs/huggingface_hub/guides/download | Hugging Face | `local_dir` behaviour, `.cache/huggingface/` metadata folder, HF_HOME, `hf download` CLI | verified |
| 3 | torch.cuda.is_available | https://docs.pytorch.org/docs/2.15/generated/torch.cuda.is_available.html | PyTorch | returns a bool "if CUDA is currently available" | verified |
| 4 | CUDA semantics | https://docs.pytorch.org/docs/2.15/notes/cuda.html | PyTorch | caching allocator memory still shown as used in nvidia-smi; empty_cache | verified |
| 5 | PyTorch Get Started (locally) | https://pytorch.org/get-started/locally/ | PyTorch | — | could not read (page rendered as template markup); not cited. CUDA check command taken from README instead |
| 6 | Using Gemini API keys | https://aistudio.google.com/docs/api-key (redirect from ai.google.dev/gemini-api/docs/api-key) | Google | Create key at aistudio.google.com/apikey; import projects; auth keys since 2026-05-28; unrestricted keys must be restricted; SDK env vars GEMINI_API_KEY/GOOGLE_API_KEY precedence; never in client-side code; leak procedure | verified |
| 7 | Gemini models | https://aistudio.google.com/docs/models | Google | `gemini-3.5-flash-lite` stable; `gemini-2.5-flash` deprecated → routes to 3.5 Flash-Lite | verified |
| 8 | Gemini 3.5 Flash-Lite model page | https://aistudio.google.com/docs/models/gemini-3.5-flash-lite | Google | audio input supported; 1,048,576 / 65,536 token limits; Stable | verified |
| 9 | Gemini Developer API pricing | https://aistudio.google.com/docs/pricing | Google | 3.5 Flash-Lite paid: 0.30 USD/M input (incl. audio), 2.50 USD/M output incl. thinking; free tier free; "Used to improve our products" Yes (free) / No (paid) | verified |
| 10 | Billing | https://aistudio.google.com/docs/billing | Google | Set up billing to move to Paid Tier (prepay); per-project monthly spend cap (experimental, ~10 min latency) | verified |
| 11 | Rate limits | https://aistudio.google.com/docs/rate-limits | Google | RPM/TPM/RPD, per project not per key, RPD reset midnight Pacific, spend-based 429 for paid tiers 1–3, view in AI Studio | verified |
| 12 | Audio understanding | https://aistudio.google.com/docs/audio | Google | 32 tokens/s, 20 MB max request, Files API for larger, 9.5 h per prompt | verified |
| 13 | Files API | https://aistudio.google.com/docs/files | Google | 48 h retention, 20 GB/project, 2 GB/file, manual delete, free | verified |
| 14 | API reference — models | https://aistudio.google.com/api-reference/models | Google | `models.get` returns metadata (token limits, supported methods) | verified (page does not literally say "no charge"; stated in the guide as "metadata, does not generate content") |
| 15 | Transcribe supported languages | https://docs.aws.amazon.com/transcribe/latest/dg/supported-languages.html | AWS | vi-VN: batch, streaming; streaming exceptions list | verified |
| 16 | Transcribe endpoints and quotas | https://docs.aws.amazon.com/general/latest/gr/transcribe.html | AWS | ap-southeast-1 batch + streaming endpoints; 28,800 s / 2 GB / 500 ms; 25 concurrent streams; job records retained 90 days | verified |
| 17 | Actions, resources, condition keys — Transcribe | https://docs.aws.amazon.com/service-authorization/latest/reference/list_amazontranscribe.html | AWS | StartTranscriptionJob also authorises transcribe:TagResource (and iam:PassRole when a role is passed); no resource type for Start*/List*/StartStreamTranscription; transcriptionjob ARN for Get/Delete; condition key transcribe:OutputBucketName | verified |
| 18 | Transcribe identity-based policy examples | https://docs.aws.amazon.com/transcribe/latest/dg/security_iam_id-based-policy-examples.html | AWS | input bucket (GetObject + ListBucket), output bucket (PutObject), KMS note | verified |
| 19 | Transcribing streaming audio | https://docs.aws.amazon.com/transcribe/latest/dg/streaming.html | AWS | PCM recommended, 50–200 ms chunks, LimitExceededException causes | verified |
| 20 | Amazon Transcribe pricing | https://aws.amazon.com/transcribe/pricing/ | AWS | 1-second billing, no minimum; free tier 60 min/month 12 months; (US East example rates 0.006/0.01 USD per min) | verified (region tier tables did not render) |
| 21 | AWS Price List API — Transcribe ap-southeast-1 | https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/transcribe/current/ap-southeast-1/index.json | AWS | APS1-TranscribeAudio 0.0001 USD/s; APS1-StreamingAudio 0.0001667 USD/s; publication 2026-11-21 | verified (downloaded and parsed) |
| 22 | AWS Price List API — Bedrock ap-southeast-1 | https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonBedrock/current/ap-southeast-1/index.json | AWS | Nova Lite input 0.000081 USD/1K, output 0.000324 USD/1K; publication 2026-12-04 | verified (downloaded and parsed) |
| 23 | Amazon Bedrock pricing page | https://aws.amazon.com/bedrock/pricing/ | AWS | — | opened, but Nova price tables did not render; not cited |
| 24 | Bedrock Converse API | https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html | AWS | requires bedrock:InvokeModel "on both the inference target and the project" (default project when omitted); modelId may be an inference profile id | verified |
| 25 | Prerequisites for inference profiles | https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles-prereq.html | AWS | must allow profile ARN and the foundation model in each destination region; bedrock:InferenceProfileArn condition pattern | verified |
| 26 | Supported Regions and models for inference profiles | https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles-support.html | AWS | source/destination regions; use GetInferenceProfile to check destinations; data residency advice | verified |
| 27 | Nova Lite model card | https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-lite.html | AWS | ap-southeast-1: no In-Region, Geo yes; APAC profile destinations from Singapore: ap-northeast-1/2/3, ap-south-1, ap-southeast-1/2; Converse + client-side tool calling yes, structured outputs no | verified |
| 28 | Request access to models | https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html | AWS | default access / enable on first use; Marketplace perms for Marketplace models; Amazon models have no product key; Anthropic FTU form for some models | verified |
| 29 | Service authorization reference JSON — Bedrock | https://servicereference.us-east-1.amazonaws.com/v1/bedrock/bedrock.json | AWS | InvokeModel resources include `project`, `inference-profile`, `foundation-model`; ARN formats (`project/${ResourceId}`) | verified (downloaded and parsed) |
| 30 | Service Authorization Reference — Bedrock (HTML) | https://docs.aws.amazon.com/service-authorization/latest/reference/list_amazonbedrock.html | AWS | Converse → bedrock:InvokeModel | partially read (page too long; JSON #29 used instead) |
| 31 | Languages in Amazon Polly | https://docs.aws.amazon.com/polly/latest/dg/supported-languages.html | AWS | no Vietnamese in the list | verified |
| 32 | Actions — Amazon Polly | https://docs.aws.amazon.com/service-authorization/latest/reference/list_amazonpolly.html | AWS | DescribeVoices (no resource), SynthesizeSpeech (optional lexicon/voice resources) | verified |
| 33 | Amazon Polly pricing | https://aws.amazon.com/polly/pricing/ | AWS | Standard 4, Neural 16, Long-Form 100, Generative 30 USD per 1M chars; free tier amounts | verified |
| 34 | S3 HeadBucket | https://docs.aws.amazon.com/AmazonS3/latest/API/API_HeadBucket.html | AWS | requires s3:ListBucket | verified |
| 35 | Blocking public access to S3 | https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html | AWS | new buckets not public by default; recommend all four settings | verified |
| 36 | s3api create-bucket | https://docs.aws.amazon.com/cli/latest/reference/s3api/create-bucket.html | AWS | LocationConstraint needed outside us-east-1 | verified |
| 37 | S3 Lifecycle configuration examples | https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-configuration-examples.html | AWS | prefix filter, Expiration Days, AbortIncompleteMultipartUpload | verified |
| 38 | STS GetCallerIdentity | https://docs.aws.amazon.com/STS/latest/APIReference/API_GetCallerIdentity.html | AWS | "No permissions are required to perform this operation" | verified |
| 39 | Boto3 credentials | https://docs.aws.amazon.com/boto3/latest/guide/credentials.html (redirect from boto3.amazonaws.com) | AWS | provider chain order; AWS_PROFILE / profile_name; SSO provider | verified |
| 40 | AWS CLI — IAM Identity Center | https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html | AWS | `aws configure sso` prompts, `aws sso login --profile`, `aws sts get-caller-identity --profile`, `aws sso logout` | verified |
| 41 | Security best practices in IAM | https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html | AWS | temporary credentials via federation, protect root, least privilege, access key rotation, Access Analyzer validation | verified |

### 3. Recommended IAM policy (as published in article 10)

Placeholders: `YOUR-LAB-BUCKET`, `111122223333`, region `ap-southeast-1`, prefix `speech-ai-benchmark-lab/`.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    { "Sid": "LabS3ObjectsUnderPrefix", "Effect": "Allow", "Action": ["s3:PutObject", "s3:GetObject", "s3:DeleteObject"], "Resource": "arn:aws:s3:::YOUR-LAB-BUCKET/speech-ai-benchmark-lab/*" },
    { "Sid": "LabS3BucketLevel", "Effect": "Allow", "Action": "s3:ListBucket", "Resource": "arn:aws:s3:::YOUR-LAB-BUCKET" },
    { "Sid": "TranscribeStartListStream", "Effect": "Allow", "Action": ["transcribe:StartTranscriptionJob", "transcribe:TagResource", "transcribe:ListTranscriptionJobs", "transcribe:StartStreamTranscription"], "Resource": "*" },
    { "Sid": "TranscribeOwnJobsOnly", "Effect": "Allow", "Action": ["transcribe:GetTranscriptionJob", "transcribe:DeleteTranscriptionJob"], "Resource": "arn:aws:transcribe:ap-southeast-1:111122223333:transcription-job/sabl-*" },
    { "Sid": "PollyVoicesAndSynthesis", "Effect": "Allow", "Action": ["polly:DescribeVoices", "polly:SynthesizeSpeech"], "Resource": "*" },
    { "Sid": "BedrockNovaLiteProfile", "Effect": "Allow", "Action": "bedrock:InvokeModel", "Resource": ["arn:aws:bedrock:ap-southeast-1:111122223333:inference-profile/apac.amazon.nova-lite-v1:0", "arn:aws:bedrock:ap-southeast-1:111122223333:project/*"] },
    { "Sid": "BedrockNovaLiteOnlyThroughProfile", "Effect": "Allow", "Action": "bedrock:InvokeModel", "Resource": "arn:aws:bedrock:*::foundation-model/amazon.nova-lite-v1:0", "Condition": { "StringLike": { "bedrock:InferenceProfileArn": "arn:aws:bedrock:ap-southeast-1:111122223333:inference-profile/apac.amazon.nova-lite-v1:0" } } }
  ]
}
```

Mapping: every action corresponds to a call in the code (section 1) or to a documented dependency (TagResource for tagged StartTranscriptionJob; ListBucket for HeadBucket and the Transcribe input-bucket example; project resource for Converse). No STS statement (GetCallerIdentity needs none).

### 4. Claims deliberately left unverified (marked `::: unverified` or worded as assumptions)

1. Whether the Bedrock `project/*` resource is actually needed for accounts without Bedrock projects (included because the Converse reference says so; untested).
2. Whether Transcribe needs any S3 permission from the caller beyond GetObject/PutObject/ListBucket under the prefix (the policy grants these; untested end to end).
3. Custom vocabulary (`vocabulary_name`) permissions — not included.
4. S3 storage/request prices — not checked.
5. How geo cross-region Bedrock requests are priced (source-region price or otherwise) — Bedrock pricing page tables did not render.
6. Free-tier eligibility for Transcribe/Polly on a given account.
7. Whether `gemini-3.5-flash-lite` emits thinking tokens by default; real Vietnamese output token counts (the 15,000-token per hour figure and the 20,000/1,000 Bedrock token figures are labelled as assumptions).
8. That Transcribe requires the bucket to be in the same region as the job — written only as a recommendation ("the backend uses a single region for all clients"), not as an AWS rule.
9. Polly voice availability in ap-southeast-1 — the guide relies on the app's live DescribeVoices list.
10. The exact frontend mapping of backend status to the labels "Unavailable / Not configured" for Parakeet when NeMo is missing (taken from the brief's UI vocabulary).
11. All Gemini and AWS flows: never executed in this project (stated at the top of articles 09 and 10).

### 5. Notes for maintainers

- The live UI at the time of writing (`ModelsView.vue`) labels the check buttons "Health" / "Test connection"; the articles use the updated vocabulary from the brief: **Kiểm tra / Check**.
- If `AWS_S3_PREFIX`, `AWS_REGION` or `BEDROCK_MODEL_ID` defaults change in `config.py`, update the policy ARNs and lifecycle rule in article 10.
- Re-verify all prices before using them in a proposal; Gemini 3.8 Flash pricing is scheduled to double on 2027-01-01 (pricing page), which does not affect the default model.
