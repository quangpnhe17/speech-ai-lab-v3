---
title: AI Model Internals
description: Parameters, weights, tensors, layers, matrix multiplication, training, checkpoints, forward pass, model loading, cold start, batch size, FP32/FP16/BF16/INT8/INT4 and quantization — illustrated with Parakeet measurements.
---

## Overview {#overview}

The [previous chapter](/knowledge/ai-fundamentals) described an AI model as "architecture + learned parameters". This chapter opens the box. You will see that a model like NVIDIA Parakeet CTC 0.6B Vietnamese is, physically, **about 600 million numbers** arranged in matrices, plus a description of which arithmetic to perform with them. Everything else — training, fine-tuning, checkpoints, loading, cold start, batch size, FP16, quantization — is about how those numbers are produced, stored, moved into memory and multiplied.

The chapter is built around three questions every engineer who deploys a model has to answer:

1. **What is in the file**, and how much memory does it need?
2. **What happens when we run it** — from loading the file to producing a transcript?
3. **What can we change** (precision, batch size, quantization) and what does it cost in speed, memory and recognition quality?

Wherever possible, the answers are tied to measurements from this lab (`docs/BENCHMARK_REPORT.md`) and to the actual Parakeet checkpoint on disk.

## What problem does it solve? {#problem}

Without a mental model of what is inside, people make expensive mistakes:

- Buying a GPU that cannot hold the model, or a server with far more memory than needed.
- Expecting the first request after a restart to be as fast as the hundredth, and reporting the difference as a bug in the model.
- Switching to FP16 "because it is faster" and silently losing accuracy — exactly what happened in this lab (WER 5.76% → 8.80%).
- Assuming that every model can be quantized to INT8 or INT4, or that every runtime supports every number format.
- Measuring speed with one request at a time and concluding that a server can handle many simultaneous users.

Understanding parameters, precision and the load/inference life cycle turns those surprises into predictable engineering choices.

## Simple explanation {#simple}

::: basic
Imagine a huge **mixing console** with 600 million knobs. Sound goes in on one side, passes through rows of knobs, and comes out as text on the other side.

- Each knob is a **parameter** (also called a **weight**). Its position is just a number, for example 0.42 or −1.3.
- **Training** is the long process of turning the knobs, little by little, while listening to thousands of hours of speech with known transcripts, until the console produces the right text most of the time.
- A **pre-trained model** is a console whose knobs were already set by someone else (here: NVIDIA). **Fine-tuning** is adjusting the same knobs a bit more for your own kind of audio.
- A **checkpoint** is a photo of every knob position saved in a file, so the console can be rebuilt later. Parakeet's checkpoint is a single 2.44 GB file.
- **Inference** is simply using the console: knobs stay fixed, audio goes in, text comes out.
- **Loading** the model means reading the photo and setting all 600 million knobs in memory before the first use. That takes seconds — this is the **cold start**. After that, each new recording is fast — **warm inference**.
:::

::: basic
How precisely you write down each knob position matters:

- **FP32** writes each number with 32 bits (4 bytes): very precise, but 600 million × 4 bytes ≈ 2.4 GB.
- **FP16** and **BF16** use 16 bits (2 bytes): half the memory, slightly less precise.
- **INT8** and **INT4** use whole numbers of 8 or 4 bits plus a scale factor: much smaller files, but the knob positions are rounded, and the result can become less accurate.

Writing numbers more coarsely is called **quantization**. It is a trade-off, not free speed: in this lab, running Parakeet in a 16-bit mode was **not faster and made more mistakes**. Always measure.
:::

## Architecture {#architecture}

### Parameters, weights and bias {#parameters}

A **parameter** is any number the model learns. Google's glossary defines parameters as "the weights and biases that a model learns during training" [ref:google-ml-glossary].

- A **weight** multiplies an input: it says how strongly one input influences one output.
- A **bias** is added after the multiplication. The glossary calls it "an intercept or offset from an origin" [ref:google-ml-glossary]: it lets an output be non-zero even when all inputs are zero.

"0.6B" in Parakeet's name means about 0.6 billion such numbers; the model card states "600 million model parameters" [ref:hf-parakeet-vi].

### Tensors {#tensor}

All numbers in a model — inputs, weights, intermediate results — live in **tensors**. PyTorch defines a tensor as "a multi-dimensional matrix containing elements of a single data type" [ref:pytorch-tensors]. A scalar is a 0-D tensor, a vector 1-D, a matrix 2-D; a batch of audio features is typically 3-D: *(batch, features, time)*.

Every tensor has three properties that matter for deployment:

| Property | Meaning | Example |
|---|---|---|
| `shape` | Size of each dimension | `(1, 80, 1000)`: 1 clip, 80 mel features, 1,000 frames of 10 ms |
| `dtype` | Number format of every element | `torch.float32`, `torch.float16`, `torch.int8` |
| `device` | Where the memory lives | `cpu` (RAM) or `cuda:0` (GPU VRAM) |

Memory of a tensor = number of elements × bytes per element. PyTorch exposes the latter as `element_size()`, "the size in bytes of an individual element" [ref:pytorch-tensors].

### Layers and activation {#layers}

A **layer** is "a set of neurons in a neural network" [ref:google-ml-glossary]; in code it is a function with its own parameters. The most basic one is the linear (fully connected) layer. PyTorch's `nn.Linear` "applies an affine linear transformation to the incoming data" [ref:pytorch-linear]:

$$
y = xW^{\top} + b
$$

with a weight matrix $W$ of shape *(out_features, in_features)* and a bias $b$ of shape *(out_features)* [ref:pytorch-linear].

A stack of only linear layers would collapse into one linear function, however deep it is. That is why each layer is followed by a non-linear **activation function**, "a function that enables neural networks to learn nonlinear (complex) relationships between features and the label" [ref:google-ml-glossary]. The simplest is ReLU: $\mathrm{ReLU}(z) = \max(0, z)$.

```mermaid
flowchart LR
  X["Input x (vector)"] --> L1["Linear: x times W1 plus b1"]
  L1 --> A1["Activation (e.g. ReLU)"]
  A1 --> L2["Linear: times W2 plus b2"]
  L2 --> A2["Activation"]
  A2 --> O["Output scores"]
  P1[("Parameters W1, b1")] -.-> L1
  P2[("Parameters W2, b2")] -.-> L2
```

Real models add other layer types — convolution, attention, normalization — but all of them are, at their core, tensors of parameters combined with matrix multiplications and element-wise functions.

### Inside Parakeet {#parakeet-architecture}

The checkpoint in this lab contains a `model_config.yaml` that describes the architecture exactly. The relevant values (read on 2026-12-09):

```mermaid
flowchart LR
  A["Audio 16 kHz mono"] --> M["Log-mel features: 80 per 10 ms frame"]
  M --> S["Conv subsampling x8 (80 ms per frame)"]
  S --> E["24 Conformer layers, d_model 1024, 8 attention heads"]
  E --> D["CTC decoder: scores over 1024 BPE tokens + blank"]
  D --> G["Greedy CTC decoding"]
  G --> T["Text + word timestamps"]
```

| Config key | Value | Meaning |
|---|---|---|
| `preprocessor.features` | 80 | 80 mel-frequency features per frame |
| `preprocessor.window_stride` | 0.01 | One frame every 10 ms (100 frames per second) |
| `encoder.subsampling_factor` | 8 | Encoder runs at 1/8 of the frame rate: 12.5 frames per second |
| `encoder.n_layers` / `d_model` / `n_heads` | 24 / 1024 / 8 | Depth, width and attention heads of the encoder |
| `encoder.ff_expansion_factor` | 4 | Feed-forward blocks expand 1024 → 4096 → 1024 |
| `decoder.num_classes` | 1024 | Size of the output token vocabulary |
| `tokenizer.type` | `bpe` | SentencePiece BPE tokenizer bundled in the `.nemo` |
| `decoding.strategy` | `greedy_batch` | Default decoding: best token per frame, then collapse |

The model card describes this as FastConformer-CTC with "8x depthwise-separable convolutional downsampling" [ref:hf-parakeet-vi]. The FastConformer paper reports the redesigned downsampling makes the model "2.8x faster than the original Conformer" [ref:fastconformer-paper]. Chapter [NVIDIA Parakeet](/knowledge/nvidia-parakeet) covers the architecture in depth.

## How it works {#how-it-works}

### Matrix multiplication, by hand {#matmul}

Take a tiny layer with 2 inputs and 2 outputs. It has 2 × 2 = 4 weights and 2 biases, so **6 parameters**.

$$
x = \begin{bmatrix} 1 & 2 \end{bmatrix},\quad
W = \begin{bmatrix} 0.5 & -1 \\ 2 & 0.25 \end{bmatrix},\quad
b = \begin{bmatrix} 0.1 & -0.5 \end{bmatrix}
$$

Each output is a dot product of the input with one row of $W$, plus a bias:

$$
y_1 = 1 \cdot 0.5 + 2 \cdot (-1) + 0.1 = -1.4
$$

$$
y_2 = 1 \cdot 2 + 2 \cdot 0.25 - 0.5 = 2.0
$$

After ReLU, $\max(0, y)$ gives $\begin{bmatrix} 0 & 2.0 \end{bmatrix}$. That is the entire mechanism; a real model repeats it with matrices of thousands of rows and columns, millions of times per second.

```python
import numpy as np

x = np.array([1.0, 2.0], dtype=np.float32)          # input
W = np.array([[0.5, -1.0],
              [2.0, 0.25]], dtype=np.float32)       # weights (out, in)
b = np.array([0.1, -0.5], dtype=np.float32)         # bias (out,)

z = x @ W.T + b          # same formula as torch.nn.Linear
y = np.maximum(z, 0)     # ReLU activation
print(z, y)              # [-1.4  2. ] [0. 2.]
```

::: technical
**Scale it up to Parakeet.** One feed-forward linear layer of the encoder maps 1024 → 4096 features: its weight matrix has 1024 × 4096 = 4,194,304 weights, plus 4,096 biases. A 10-second clip becomes 1,000 mel frames, and after 8× subsampling about 125 encoder frames. Multiplying a *(125 × 1024)* activation matrix by a *(1024 × 4096)* weight matrix takes 125 × 1024 × 4096 ≈ 524 million multiply-add operations — for **one** of the many linear layers in **one** of the 24 Conformer layers. This is why inference is dominated by matrix multiplication, why GPUs (thousands of parallel arithmetic units) are so much faster than CPUs at it, and why the number format of these multiplications (FP32, FP16, INT8) matters so much.
:::

### Forward pass {#forward-pass}

A **forward pass** is one evaluation of the model from input to output: the input tensor flows through every layer in order, each layer applying its parameters. For Parakeet: audio samples → mel features → subsampling → 24 encoder layers → CTC scores. No parameter changes during a forward pass.

### Training {#training}

Training is the repeated loop that *sets* the parameters:

1. **Forward pass** on a batch of examples → predictions.
2. **Loss**: "a measure of how far a model's prediction is from its label" [ref:google-ml-glossary]. Parakeet is trained with CTC loss.
3. **Backward pass** (backpropagation): compute the gradient of the loss with respect to every parameter.
4. **Update**: move each parameter a small step against its gradient (gradient descent, "a mathematical technique to minimize loss" [ref:google-ml-glossary]).

Repeat over thousands of hours of audio, many times. Training needs much more memory than inference: besides the weights, it keeps every intermediate activation for the backward pass, a gradient for every parameter, and optimizer state.

::: technical
During training, Parakeet's config also enables regularization that is switched off at inference: `dropout: 0.1` in the encoder and SpecAugment (`freq_masks: 2`, `time_masks: 10`) on the spectrogram. Calling `model.eval()` — which the lab's provider does right after loading — puts layers such as dropout and batch normalization into inference behaviour. Forgetting `eval()` is a classic bug that makes results random and worse.

NVIDIA's mixed-precision training guide describes the standard recipe for training in FP16: "Maintain a primary copy of weights in FP32", run forward and backward passes in FP16, and scale the loss so small gradients do not round to zero [ref:nvidia-mixed-precision]. This is a *training* technique; it is different from running inference in FP16.
:::

### Pre-trained model and fine-tuning {#pretrained-finetuning}

A **pre-trained model** is one whose parameters were already learned by someone else, usually on a large dataset with expensive hardware. Parakeet Vietnamese was trained by NVIDIA on about 2,000 hours of Vietnamese speech from ten public datasets [ref:hf-parakeet-vi]. Downloading it gives you the result of that training for free (subject to its license).

**Fine-tuning** is "a second, task-specific training pass performed on a pre-trained model to refine its parameters for a specific use case" [ref:google-ml-glossary]. For example, continuing to train Parakeet on recorded classroom audio with verified transcripts could adapt it to teachers' vocabulary and room acoustics. Fine-tuning needs far less data and compute than training from scratch, but it is still training: it needs labelled data, a GPU with enough memory for gradients and optimizer state, and a proper evaluation set to check it did not make things worse.

::: note Not done in this lab
This lab only runs inference. No model was fine-tuned, and no claim is made about how much fine-tuning would improve Parakeet on classroom audio.
:::

### Checkpoint {#checkpoint}

A **checkpoint** is "data that captures the state of a model's parameters either during training or after training is completed" [ref:google-ml-glossary]. NeMo packages its checkpoints as `.nemo` files: "a tar file that bundles the model configurations (specified inside a YAML file)" with the weights and auxiliary files such as the tokenizer [ref:nemo-checkpoints].

::: project
Verified on 2026-12-09 by listing the lab's checkpoint with `tar -tvf`: `parakeet-ctc-0.6b-vi.nemo` is a POSIX tar archive of 2,436,157,440 bytes containing:

| Entry | Size | Content |
|---|---|---|
| `model_config.yaml` | 17,460 bytes | Architecture, preprocessing, tokenizer and decoding settings |
| `model_weights.ckpt` | 2,435,852,259 bytes | All learned parameters |
| `…_tokenizer.model` | 252,904 bytes | SentencePiece BPE model |
| `…_tokenizer.vocab`, `…_vocab.txt` | 12,025 / 5,873 bytes | Vocabulary lists |

2,435,852,259 bytes ÷ 4 bytes per FP32 number ≈ 609 million values — consistent with "600 million parameters" stored in FP32 (the small excess includes non-learned buffers such as normalization statistics and file metadata).
:::

### Tokenization {#tokenization}

Models compute with numbers, so text must be converted into a sequence of integer IDs: **tokenization**. Modern models use **subword** tokens. SentencePiece, the library used by Parakeet's tokenizer, describes itself as "a fast, lightweight, and unsupervised text tokenizer and detokenizer" that "implements subword units" such as Byte-Pair-Encoding, with a vocabulary size "fixed prior to training" [ref:sentencepiece].

::: project
Tokenizing a sentence with the tokenizer bundled in the lab's `.nemo` file (verified 2026-12-09, vocabulary size 1,024):

```text
"Hôm nay chúng ta học về trí tuệ nhân tạo."
pieces: ▁H | ôm | ▁nay | ▁chúng | ▁ta | ▁học | ▁về | ▁trí | ▁tu | ệ | ▁nhân | ▁tạo | .
ids:    139  405  322    168     110   278    136   667    414  908  282     537    884
```

The `▁` marks the start of a word. Frequent syllables (`▁chúng`, `▁học`) are single tokens; rarer ones are split (`▁tu` + `ệ`).
:::

For an ASR model like Parakeet, tokenization concerns the **output**: at every encoder frame the CTC decoder scores the 1,024 tokens plus a special "blank" symbol, and decoding turns the best sequence of IDs back into text. The audio input is not tokenized; it is turned into mel features. In a multimodal LLM like Gemini, audio itself is converted into tokens — Google documents 32 tokens per second of audio (see [AI Fundamentals](/knowledge/ai-fundamentals#multimodal)).

### Inference {#inference}

**Inference** is "the process of making predictions by applying a trained model to unlabeled examples" [ref:google-ml-glossary] — in practice, one or more forward passes with frozen parameters, plus decoding. Because nothing is learned, gradients are unnecessary. PyTorch's `torch.no_grad` "disables gradient calculation" and "will reduce memory consumption", which is "useful for inference" [ref:pytorch-no-grad]; the lab's provider uses the stricter `torch.inference_mode()` for the same purpose.

### Model loading {#loading}

Before the first inference, the model must be **loaded**:

```mermaid
sequenceDiagram
  participant D as SSD
  participant C as CPU + RAM
  participant G as GPU VRAM
  Note over C: Import torch and NeMo (Python modules)
  C->>D: Read .nemo archive (2.44 GB)
  D-->>C: Config, tokenizer, weights
  Note over C: Build layers from config, copy weights into tensors
  C->>G: model.to(cuda) copies parameters to VRAM
  Note over G: First CUDA inference: context, kernels, memory pool
  G-->>C: Model ready (warm)
```

In the lab this is `ASRModel.restore_from(path, map_location=device)`, then `model.eval()` and `model.to(device)` (`backend/app/providers/stt/parakeet.py`) [ref:project-parakeet-provider].

### Cold start and warm inference {#cold-start}

- **Cold start** = everything that happens before the first useful result: importing libraries, reading the checkpoint, building the model, moving weights to the device, and one-time runtime initialization.
- **Warm inference** = a request served by a model that is already loaded and initialized.

::: project
Measured in run `984090bf` (B1, VIVOS-50) [ref:project-benchmark-report]:

| | CPU fp32 | GPU fp32 |
|---|---|---|
| Cold load | 50.9 s (first load in the process, includes importing NeMo ~10–30 s; later loads 6–9 s) | 11.4 s (includes CUDA warm-up) |
| Warm latency per sentence (mean / p50 / p95) | 0.644 / 0.594 / 0.968 s | 0.147 / 0.140 / 0.158 s |

The cold start costs as much as roughly 80 warm sentence-level inferences on both CPU (50.9 / 0.644) and GPU (11.4 / 0.147). A service that loads the model per request would be unusable; the lab keeps one model resident and reports cold start separately (Benchmark option "measure cold start").
:::

::: technical
**The first CUDA inference is special.** The lab found that the first inference after loading allocated a large one-time workspace: the PyTorch peak reached 4.69 GB on the 4 GB RTX 3050 Ti. On Windows (WDDM) the excess spills into shared system memory, and PyTorch's caching allocator kept reusing the spilled blocks, so every later call was slow: RTF 0.054 instead of 0.008 on 30 minutes of audio. The fix in `_cuda_warmup()` is one short dummy inference at load time followed by `torch.cuda.empty_cache()`; after it, long-audio RTF is **0.0083** with VRAM peak 2.49 GB (report section 6). The warm-up time is counted in load time, never in RTF. Lesson: "warm" is a property of the whole runtime (allocator, kernels, caches), not only of the weights being in memory.
:::

### Batch size {#batch-size}

**Batch size** is "the number of examples in a batch" [ref:google-ml-glossary] — how many inputs go through one forward pass together. A batch turns several matrix–vector products into one larger matrix–matrix product, which keeps the GPU's parallel units busier, so total throughput usually increases. The costs: activation memory grows roughly linearly with batch size, short clips must be padded to the longest clip in the batch, and every request in the batch waits for the slowest one.

::: project
In the lab, *Batch size* (Advanced settings) controls how many silence-aligned chunks of a long recording Parakeet decodes per call. Separately, run B8 (runs `b5605240`, `92b1074b`) sent 4 concurrent requests to one CPU model instance: outputs were identical to sequential runs, throughput stayed at about 7.6–8.3 s of audio per second, and mean latency rose to 1.84–2.02 s, because one instance processes requests one after another [ref:project-benchmark-report]. **Concurrency is not batching.** A dedicated batch-size sweep has not been measured yet.
:::

## Worked example {#example}

How much memory do Parakeet's weights need in each number format? Weight memory is simply:

$$
\text{bytes} = N_{\text{params}} \times \frac{\text{bits per parameter}}{8}
$$

| Format | Bits | Bytes / param | Bit layout | Weights for 0.6 B params | Weights for an 8 B LLM |
|---|---|---|---|---|---|
| FP32 | 32 | 4 | 1 sign, 8 exponent, 23 mantissa | 2.4 GB | 32 GB |
| FP16 | 16 | 2 | 1-5-10 [ref:pytorch-dtypes] | 1.2 GB | 16 GB |
| BF16 | 16 | 2 | 1-8-7 [ref:pytorch-dtypes] | 1.2 GB | 16 GB |
| INT8 | 8 | 1 | integer −128…127 + scales | 0.6 GB + scales | 8 GB + scales |
| INT4 | 4 | 0.5 | 16 levels, 2 values packed per byte | 0.3 GB + scales | 4 GB + scales |

(GB = 10⁹ bytes. The 8 B column matches Hugging Face's figures: "about 16GB for its weights in bf16, about 8GB at 8 bits, and about 4–5GB at 4 bits" [ref:hf-quantization-overview].)

Try it yourself:

```calculator
model-memory
```

::: warning Weights are not the whole footprint
The calculator gives **weight memory only**. A running model also needs activations (they grow with audio length and batch size), framework and CUDA context overhead, the caching allocator's reserve, and the Python process itself. Measured in run `984090bf`: GPU fp32 VRAM peak 2.37 GB but process RSS peak 4.9 GB; CPU fp32 RSS peak 4.4 GB — for 2.4 GB of weights [ref:project-benchmark-report].
:::

```python
def weight_memory_gb(n_params: float, bits: int) -> float:
    """Weights only - no activations, no runtime overhead."""
    return n_params * bits / 8 / 1e9

for name, bits in [("FP32", 32), ("FP16", 16), ("BF16", 16), ("INT8", 8), ("INT4", 4)]:
    print(f"{name}: {weight_memory_gb(0.6e9, bits):.1f} GB")
# FP32: 2.4 GB, FP16: 1.2 GB, BF16: 1.2 GB, INT8: 0.6 GB, INT4: 0.3 GB
```

For a loaded model, the backend status of the Parakeet provider reports the real values: `parameters` (sum of `numel()` over all parameter tensors) and `param_memory_bytes` (sum of `numel() × element_size()`).

## Deep dive {#deep-dive}

### Number formats: range versus precision {#precision-formats}

::: technical
A floating-point number stores a sign, an exponent (the range: how big or small) and a mantissa (the precision: how many significant digits). FP16 and BF16 both use 16 bits but split them differently [ref:pytorch-dtypes]:

- **FP16** (1-5-10): more mantissa bits, small range. NVIDIA's guide gives a maximum normal value of 65,504 [ref:nvidia-mixed-precision]; tiny values underflow to zero.
- **BF16** (1-8-7): the same 8-bit exponent as FP32, so the same range (max ≈ 3.39 × 10³⁸), but only about 2–3 significant decimal digits.

```python
import torch

for v in [1/3, 70000.0]:
    print(v,
          torch.tensor(v, dtype=torch.float16).item(),
          torch.tensor(v, dtype=torch.bfloat16).item())
# 0.333... -> fp16 0.333251953125  | bf16 0.333984375   (bf16 less precise)
# 70000.0  -> fp16 inf (overflow)  | bf16 70144.0       (bf16 keeps range)

print(torch.finfo(torch.float16).max)    # 65504.0
for dt in [torch.float32, torch.float16, torch.bfloat16, torch.int8]:
    print(dt, torch.empty(1, dtype=dt).element_size(), "bytes")
# 4, 2, 2, 1 bytes
```

These outputs were checked with the lab's torch 2.8.0 on 2026-12-09. INT8 and INT4 are not floating point at all: they are evenly spaced integers that only become meaningful together with a scale factor (next section). PyTorch also lists FP8 and packed FP4 dtypes, some of them "shell" dtypes with limited operator support [ref:pytorch-dtypes] — another reminder that a dtype existing does not mean every operation, model or GPU supports it.
:::

### Mixed precision (autocast) is not quantization {#autocast}

::: technical
There are two very different ways to "use FP16":

1. **Autocast (mixed precision).** Weights stay in FP32. Inside an autocast region, "ops run in an op-specific dtype chosen by autocast" [ref:pytorch-amp]: on CUDA, operations such as `linear`, `matmul`, `mm`, `addmm` and `conv2d` run in float16, while numerically sensitive ones such as `softmax`, `log_softmax`, `layer_norm`, `exp` and `sum` run in float32 [ref:pytorch-amp]. PyTorch's documentation says you "should not call half() or bfloat16() on your model(s) or inputs when using autocasting" [ref:pytorch-amp]. Weight memory does not shrink; low-precision copies are made on the fly.
2. **Converting / quantizing the weights.** The stored parameters themselves become FP16, INT8 or INT4. Weight memory shrinks; the model must tolerate the rounding.

```python
import torch

lin = torch.nn.Linear(1024, 4096).cuda()           # parameters in float32
x = torch.randn(125, 1024, device="cuda")
with torch.inference_mode(), torch.autocast("cuda", dtype=torch.float16):
    y = lin(x)
print(lin.weight.dtype, y.dtype)   # torch.float32 torch.float16
```

The lab's provider implements the *Precision* option exactly like this: `torch.autocast("cuda", dtype=torch.float16 / torch.bfloat16)` around `model.transcribe(...)`, only on CUDA; CPU always runs FP32. Its capability note says: "fp16/bf16 = torch.autocast on CUDA, not weight quantization" [ref:project-parakeet-provider].
:::

::: project
Run `984090bf` (B1, VIVOS-50, 150 samples per target) [ref:project-benchmark-report]:

| Target | WER | CER | RTF | Latency mean / p95 | VRAM peak (torch) |
|---|---|---|---|---|---|
| GPU fp32 | 5.76% | 2.78% | 0.034 | 0.147 / 0.158 s | 2.37 GB |
| GPU fp16 (autocast) | 8.80% | 6.23% | 0.037 | 0.157 / 0.219 s | 2.34 GB |

FP16 autocast was **not faster** (slightly slower) and **less accurate**: deletions rose from 21 to 78. VRAM barely changed — as expected, because autocast keeps the FP32 weights. The report's recommendation: do not use fp16 autocast for Parakeet. BF16 autocast is offered in the UI on CUDA but has **not been measured**.
:::

::: unverified Why did FP16 hurt accuracy here?
The project has not diagnosed the cause. Plausible hypotheses: some intermediate values exceed or lose precision in FP16's narrow range inside the encoder, or the CTC output distribution is shifted enough to drop low-confidence tokens (which would match the rise in deletions). On the speed side, a 0.6 B model on short sentences may be limited by overheads other than matrix multiplication, so cheaper matmuls do not show. None of this is verified; the model card does not document FP16 or BF16 inference behaviour.
:::

### Quantization {#quantization}

**Quantization** stores weights — and sometimes activations — "in fewer bits so the model needs less memory" [ref:hf-quantization-overview]. A quantized number can take only a few values, "256 for int8 and 16 for int4, so every quantization method introduces rounding error" [ref:hf-quantization-concepts].

::: technical
**Affine mapping.** With scale $S$ and zero point $Z$ [ref:hf-quantization-concepts]:

$$
q = \mathrm{round}\!\left(\frac{x}{S} + Z\right), \qquad x \approx S\,(q - Z)
$$

**Symmetric** quantization fixes $Z = 0$ and picks $S = \max|x| / 127$ for INT8. Worked example with four weights:

```python
import numpy as np

w = np.array([0.42, -1.30, 0.031, 0.88], dtype=np.float32)
S = np.abs(w).max() / 127              # 0.010236
q = np.round(w / S).astype(np.int8)    # [ 41 -127   3  86]  -> 1 byte each
w_hat = q * S                          # [ 0.41969 -1.3  0.03071  0.88031]
print(np.abs(w_hat - w).max())         # ~0.0003 rounding error
```

4 bytes per weight become 1 byte plus one shared scale. The error looks tiny, but it is applied to hundreds of millions of weights and accumulates through 24 layers.

**Granularity.** One scale per tensor is cheap but an outlier stretches the range for everyone; per-channel (one scale per row) and per-group (e.g. one per 128 weights) keep more accuracy at a small storage cost [ref:hf-quantization-concepts].

**What gets quantized.** *Weight-only* methods store low-bit weights and dequantize them before each matmul; they "save memory but don't always run faster". *Weight-and-activation* methods (e.g. W8A8) run the matmul itself in low precision, which "needs hardware that supports the low-precision matmul" [ref:hf-quantization-concepts].

**When.** *Post-training quantization* (PTQ) quantizes an already trained model, with or without calibration data; *quantization-aware training* (QAT) simulates rounding during training so the model learns to tolerate it [ref:hf-quantization-concepts].
:::

::: vendor
As of 2026-12-09 the Parakeet model card does not describe any quantized, FP16 or BF16 inference configuration [ref:hf-parakeet-vi]. The lab therefore runs Parakeet only in FP32 weights, with optional autocast on CUDA.
:::

::: unverified Third-party quantized variants
The Hugging Face "model tree" of the Parakeet page lists quantized variants created by other users. Their origin, method, runtime requirements and accuracy on Vietnamese have not been checked; none is used or recommended by this lab.
:::

### Model optimization: the toolbox {#optimization}

::: technical
| Technique | What it changes | Typical gain | Typical cost / risk | Status in this lab |
|---|---|---|---|---|
| Run on GPU instead of CPU | Hardware for matmuls | Parakeet: RTF 0.151 → 0.034 (≈ 4.4×) | Needs VRAM, CUDA stack | Measured (B1) |
| Inference mode / no grad | Skip gradient bookkeeping | Less memory, less overhead | None for inference | Used by the provider |
| Keep model resident + warm-up | Avoid repeated cold start | Removes 6–50 s per request | Occupies RAM/VRAM permanently | Used; one local model per GPU |
| Batching | More inputs per forward pass | Higher throughput | Latency, padding, memory | Option exists; not swept |
| Mixed precision (autocast) | Op dtype at runtime | Faster on some GPUs/models | Accuracy loss possible | Measured: not faster, WER up |
| Weight quantization (INT8/INT4) | Stored weight format | 2–8× smaller weights | Rounding error, needs supported kernels | Not available for Parakeet here |
| Export to another runtime (ONNX Runtime, TensorRT) | Graph compiled for target | Fused kernels, lower overhead | Conversion effort, op coverage | Not done |
| Better engine settings (chunking) | How audio is cut | Parakeet WER 11.58% → 7.84% (B5) | None measurable | Measured (B5) |

Note the last row: the largest accuracy gain measured in the lab came from **engine settings**, not from changing the model's numbers.
:::

### A Java/JVM analogy for developers {#java-analogy}

::: technical
If you think in Java, most of this chapter maps onto concepts you already use:

| AI concept | Java / JVM analogy | Where the analogy breaks |
|---|---|---|
| `.nemo` checkpoint (tar of config + weights + tokenizer) | A `.jar` (zip of classes + resources) | The `.nemo` holds **data** (numbers), not executable bytecode; the code is in NeMo/PyTorch |
| `model_config.yaml` | Class definition: which fields and in which structure | Config is interpreted by NeMo to build modules |
| Weights in `model_weights.ckpt` | A serialized object graph: field values of a huge immutable object | 600 M primitive floats, not objects |
| `restore_from()` + `to("cuda")` | Class loading + deserialization into heap objects | GPU VRAM is separate device memory — closer to off-heap `ByteBuffer.allocateDirect` than to the Java heap |
| `model.eval()` + `inference_mode()` | Using the object read-only; `forward()` as a pure method | Training is "mutating all fields at once" |
| `float` / `double` | FP32 / FP64 | No native FP16/BF16/INT4 arithmetic in plain Java |
| INT8 weight + scale | `BigDecimal`: unscaled integer + scale | Quantization scale is shared by a group of weights |
| Cold start | JVM start-up + class loading + interpreted code before JIT | Also includes reading 2.4 GB from disk and copying to VRAM |
| Warm inference | JIT-compiled hot path | PyTorch eager does not JIT your model; "warm" means libraries, kernels and memory pools are initialized |
| PyTorch caching allocator keeps freed VRAM | JVM heap that does not shrink back to the OS | `torch.cuda.empty_cache()` returns cached blocks |
| Batch of inputs | JDBC batch insert vs one-by-one `executeUpdate` | Batching also changes memory use and padding |

Oracle's documentation describes the HotSpot JVM's adaptive compiler: "When the application runs, the code is analyzed to detect performance bottlenecks, or hot spots", and the VM "compiles the performance-critical portions of the code for a boost in performance" [ref:oracle-hotspot]. The practical lesson is the same for both worlds: **never benchmark the first call**. Use warm-up runs (the Benchmark screen has a *warm-up runs* option) and report cold start separately.

The lab itself is Python (FastAPI); a Java application would talk to it over HTTP as to any service — see [System Design](/knowledge/system-design).
:::

### Trade-offs: speed, memory, quality {#tradeoffs}

```mermaid
flowchart TD
  Q["Need: faster or smaller?"] --> M{"Bottleneck?"}
  M -->|"Does not fit in VRAM"| MEM["Reduce weight memory: smaller model or quantized weights"]
  M -->|"Too slow per request"| SPD["GPU, warm resident model, better runtime"]
  M -->|"Too many users"| THR["Batching or more model instances"]
  MEM --> V["Re-measure WER/CER on your own data"]
  SPD --> V
  THR --> V
  V --> D{"Quality still acceptable?"}
  D -->|"Yes"| OK["Adopt and document"]
  D -->|"No"| BACK["Revert: precision is not free"]
```

::: technical
- **Speed vs quality**: lower precision can speed up math-limited layers — NVIDIA cites "up to 8x more half precision arithmetic throughput" on its GPUs [ref:nvidia-mixed-precision] — but only if the model tolerates it and the workload is actually limited by those layers. For Parakeet in this lab, it was neither faster nor as accurate.
- **Memory vs quality**: INT8/INT4 cut weight memory 4–8× versus FP32, at the cost of rounding error; per-group scales and calibration reduce, but do not eliminate, the loss.
- **Latency vs throughput**: larger batches raise throughput and raise per-request latency; concurrency without batching only adds queueing (B8).
- **Cold start vs resource cost**: keeping the model resident removes cold starts but holds 2–5 GB of RAM/VRAM even when idle; on a 4 GB GPU this is why the lab allows only one local model on the GPU at a time (`LOCAL_GPU_EXCLUSIVE`).
- **Support matrix**: a precision is only usable if the model was validated in it, the framework implements it, the runtime has kernels for it, and the hardware accelerates it. Never assume all four.
:::

## Advantages {#advantages}

Understanding the internals gives you:

- **Capacity planning from first principles**: parameters × bytes per parameter gives a lower bound on memory before any download.
- **Correct benchmarks**: cold start, warm-up and steady state are measured and reported separately.
- **Informed optimization**: you know which knob (device, precision, batch, chunking, quantization) addresses which bottleneck, and that each must be validated against WER/CER.
- **Better conversations with vendors and teams**: "0.6 B parameters in FP32" or "weight-only INT4" are precise statements whose consequences you can compute.

## Limitations {#limitations}

- **Weight memory is a lower bound.** Real memory includes activations, runtime context and allocator caches; only measurement gives the true footprint.
- **Parameter count is not quality.** A bigger model is not automatically more accurate on your data, and FLOP estimates do not predict latency exactly (memory bandwidth, kernel launch overheads and CPU/GPU transfers also matter).
- **Precision support is model-, framework- and hardware-specific.** Parakeet is documented and used here in FP32; autocast FP16 degraded it; BF16 and INT8/INT4 are unmeasured.
- **Managed services hide all of this.** For Gemini or Amazon Transcribe you cannot inspect or change parameters, precision or batch size; only end-to-end behaviour can be measured.

## Common misconceptions {#misconceptions}

| Misconception | Reality |
|---|---|
| "The model file contains code that runs." | It contains numbers and configuration. The framework and runtime contain the code. |
| "2.4 GB file → 2.4 GB of memory." | Weights are a lower bound; measured process RSS was 4.4–4.9 GB. |
| "FP16 is always twice as fast." | Only if the model tolerates it and math dominates. Parakeet fp16 autocast: RTF 0.037 vs 0.034, WER 8.80% vs 5.76%. |
| "Autocast FP16 halves VRAM." | Autocast keeps FP32 weights; measured VRAM peak 2.34 GB vs 2.37 GB. |
| "BF16 is just FP16 with another name." | Same size, different split: BF16 keeps FP32's range with fewer significant digits. |
| "Every model can be quantized to INT4 without loss." | Quantization always introduces rounding error; methods, kernels and hardware support vary. |
| "Slow first request = slow model." | That is cold start. Measure warm latency separately. |
| "More concurrent requests = more throughput." | One instance processes sequentially; throughput needs batching or more instances (B8). |
| "Tokenization is only for chatbots." | ASR models also output tokens; Parakeet predicts IDs from a 1,024-token BPE vocabulary. |

## In this lab {#in-this-lab}

- **[Model Management](/models)**: *Tải mô hình / Download* fetches the 2.44 GB `.nemo` checkpoint; *Nạp / Load* runs `restore_from`, `eval()`, `to(device)` and, on GPU, the CUDA warm-up; *Giải phóng / Unload* releases RAM/VRAM. For a loaded model, the backend status also reports its parameter count and parameter memory. Only one local model is kept on the GPU at a time.
- **[File Transcription](/file)** → *Advanced settings*: *Inference device* (CPU / GPU), *precision* (fp32; fp16/bf16 autocast only on CUDA), *chunking*, *batch size*. The *Technical details* panel shows RTF, latency, CPU/RAM/GPU/VRAM.
- **[Benchmark](/benchmark)** → *Advanced settings*: *repeats*, *warm-up runs*, *measure cold start* — use them to separate cold and warm behaviour, and compare fp32 vs fp16 vs bf16 on your own reference audio before changing precision.
- **[Calculators](/knowledge/tools)**: `model-memory` for weight memory at each precision.
- Environment key `TORCH_NUM_THREADS` sets the number of CPU threads PyTorch uses for CPU inference; `LOCAL_GPU_EXCLUSIVE` keeps one local model on the GPU. See [Model Management and Settings](/guide/models-settings).

::: project
Summary of what this lab has measured about Parakeet internals (`docs/BENCHMARK_REPORT.md`, 2026-12-09): FP32 on GPU is the recommended configuration (WER 5.76%, RTF 0.034 on VIVOS-50; RTF 0.0083 on 30 minutes); FP16 autocast is not recommended (not faster, WER 8.80%); a CUDA warm-up at load time is required on the 4 GB laptop GPU; BF16, INT8/INT4 and batch-size effects are not measured.
:::

Next: [AI Hardware & Infrastructure](/knowledge/hardware-infrastructure) explains where these tensors physically live (RAM, VRAM, PCIe) and why GPUs multiply matrices so much faster than CPUs.
