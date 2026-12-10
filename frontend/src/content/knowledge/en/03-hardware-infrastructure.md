---
title: AI Hardware & Infrastructure
description: How CPU, GPU, RAM, VRAM, PCIe and CUDA work together when running a speech recognition model, applied to a Ryzen 7 5800H and an RTX 3050 Ti Laptop 4 GB.
---

## Overview {#overview}

An AI model is just a file holding hundreds of millions of numbers (weights). To turn that file into a transcript, the computer has to read it from the SSD, place the numbers in memory, and let the CPU or GPU perform billions of multiply–add operations on the audio data. This chapter explains every hardware component involved, why each one determines the speed and the limits of the system, and how the Speech AI Benchmark Lab uses them.

Every example in this chapter is applied to the project's real development machine:

| Component | Value on the development machine |
|---|---|
| CPU | AMD Ryzen 7 5800H, 8 cores / 16 threads |
| RAM | 27.9 GB visible to the OS (two DDR4-3200 16 GB modules according to Windows hardware info) |
| GPU | NVIDIA GeForce RTX 3050 Ti Laptop GPU, 4 GB VRAM, driver 546.30, WDDM mode |
| OS | Windows 11 (native, no WSL) |
| Runtime | Python 3.11.17, torch 2.8.0+cu126, nemo_toolkit 2.6.2 |
| Main model | NVIDIA Parakeet CTC 0.6B Vietnamese, 2.44 GB `.nemo` file |

The chapter answers seven recurring questions: how CPUs and GPUs compute; what RAM and VRAM hold; why AI models need so much memory; why a 2.44 GB model occupies more than 2.44 GB of RAM; why a GPU is usually faster than a CPU; why a GPU with more VRAM is not necessarily faster; and why many users do not mean many copies of the model.

## What problem does it solve? {#problem}

The infrastructure problem in AI is not "does it run" but whether it runs **fast enough, reliably enough and cheaply enough** for the real workload. For speech recognition the practical questions are:

1. **Speed**: how long does 30 minutes of audio take? In live mode, does a 10-second chunk finish before the next one arrives?
2. **Capacity**: how many files or live sessions can one machine serve at once before the queue keeps growing?
3. **Stability**: does the system run out of memory, slow down unexpectedly, or hang when another model is loaded?

Understanding the hardware lets you answer these with measurements rather than intuition, and lets you read the CPU, RAM, GPU and VRAM figures in the **Technical details** panel of [File Transcription](/file) and [Benchmark](/benchmark) correctly.

## Simple explanation {#simple}

::: basic
Think of the computer as a **restaurant kitchen**:

- The **SSD** (solid-state drive) is the **storeroom**: huge, keeps things permanently, but fetching from it takes time. The 2.44 GB model file lives here when it is not in use.
- **RAM** (system memory) is the **shared kitchen counter**: smaller than the storeroom but far quicker to reach. Ingredients must be on the counter before anyone can cook.
- The **CPU** (central processing unit) is **a few highly skilled chefs**: each can cook any dish and is very flexible, but there are only 8 of them.
- The **GPU** (graphics processing unit) is **a very large team of kitchen assistants**: each one only does simple tasks such as chopping, but thousands chopping at once are much faster.
- **VRAM** (the GPU's own memory) is **the assistants' private workbench**. The team is only fast when the ingredients are on their bench. The bench is small: 4 GB on the project machine.
- **PCIe** is the **corridor** between the shared counter and the GPU team's bench. It is much narrower than the speed at which the team works, so running back and forth constantly is slow.

A speech recognition model is like a **giant recipe** of about 600 million numbers. Most of the work is multiplying large tables of numbers — exactly the "mass chopping" a GPU is good at. That is why, on the project machine, the GPU processes the same set of sentences about 4.4 times faster than the CPU.

But the VRAM bench is only 4 GB. Put too much on it (for example three models at once) and things spill onto the shared counter through the narrow corridor, and everything slows down dramatically. This is why the app keeps **only one local model on the GPU at a time**.
:::

::: technical
Technically, inference with a model such as Parakeet is a chain of tensor transformations: audio preprocessing into a mel spectrogram, a forward pass through the FastConformer encoder (24 layers according to the checkpoint's config), then CTC decoding. The heaviest parts are matrix multiplications (GEMM) and convolutions, which are highly data-parallel. Performance is governed by three factors: **compute throughput** (FLOP/s), **memory bandwidth** (bytes/s between memory and compute units), and **memory capacity** (whether model, activations and workspace fit). On top of that come fixed costs: library imports, checkpoint loading, CUDA context initialisation and CPU–GPU synchronisation.
:::

## Architecture {#architecture}

The diagram shows how the model and the data travel from disk to result:

```mermaid
flowchart LR
  SSD["SSD: .nemo file 2.44 GB"] -->|"read file, unpack"| RAM["System RAM: Python process, NeMo, PyTorch, audio"]
  RAM -->|"CPU inference"| CPU["CPU Ryzen 7 5800H: 8 cores, 16 threads"]
  RAM -->|"PCIe: copy weights and audio"| VRAM["VRAM 4 GB: weights, activations, workspace"]
  VRAM --> GPU["GPU RTX 3050 Ti: CUDA cores, Tensor cores"]
  CPU --> OUT["Result: transcript, timestamps"]
  GPU -->|"PCIe: copy small result back to RAM"| OUT
```

| Layer | What it holds | Characteristics |
|---|---|---|
| SSD | Checkpoint file (`backend/models/...`), original audio, results in `data/` | Persistent; orders of magnitude slower than RAM |
| RAM | Python code, PyTorch/NeMo/CUDA libraries, weights (when running on CPU), decoded audio, intermediate results | Large (27.9 GB), moderate bandwidth |
| VRAM | Weights (when running on GPU), activations, kernel workspace, PyTorch's memory cache | Small (4 GB), very high bandwidth |
| CPU | Orchestration, preprocessing, CTC decoding, I/O, and all compute when running on CPU | Few cores, each strong and flexible |
| GPU | Matrix multiplication, convolution, attention when running on GPU | Very many simple compute units in parallel |

Note: even when **Inference device = GPU** is selected, the CPU keeps working (Python orchestration, data preparation, decoding, writing results). The project's measurements show this clearly in the [Deep dive](#why-gpu-faster).

## How it works {#how-it-works}

### CPU, cores and threads {#cpu-cores-threads}

::: basic
The **CPU** is the general-purpose brain of the machine. A **core** is an independent processor inside the CPU. A **thread** is a stream of work the operating system assigns to a core. The Ryzen 7 5800H has 8 cores, and each core can run 2 threads thanks to SMT, so Windows sees 16 "logical processors". Two threads on the same core **share** that core's execution units, so 16 threads are not twice as strong as 8 cores.
:::

:::: technical
Ryzen 7 5800H specs (Zen 3 architecture, codename Cezanne-H, 7 nm): 8 cores / 16 threads, 3.2 GHz base, up to 4.4 GHz boost, 4 MB L2, 16 MB L3, 45 W default TDP with laptop makers allowed to configure 35–54 W, dual-channel DDR4-3200, PCIe generation 3 [ref:notebookcheck-5800h]. The core count, thread count and L2/L3 sizes match the `Win32_Processor` data read on the development machine on 2026-12-09.

::: unverified
AMD's official product page could not be opened during verification (2026-12-09, the server did not respond). The clock, TDP and PCIe values above come from Notebookcheck (a third-party source), partly cross-checked against Windows hardware data and `nvidia-smi`, but not against AMD's page.
:::

For matrix-heavy workloads SMT usually brings little, because the two threads compete for the same vector units (AVX2) and the same caches. PyTorch parallelises inside a single operation (intra-op) with a thread pool; on the development machine, `torch.get_num_threads()` returns 8 when `TORCH_NUM_THREADS` is not set (checked on 2026-12-09 with torch 2.8.0). The `TORCH_NUM_THREADS` setting in `backend/.env` can override this when Parakeet runs on the CPU [ref:project-config].
::::

### GPU, CUDA cores and Tensor cores {#gpu-cuda-tensor}

::: basic
The **GPU** was originally built to draw images: colouring millions of pixels at once. Neural network work is very similar — the same calculation repeated over a great many numbers — so the GPU became the main hardware for AI.

- A **CUDA core** is the basic compute unit of an NVIDIA GPU. The RTX 3050 Ti Laptop has 2,560 CUDA cores.
- A **Tensor core** is a specialised unit for small matrix multiplications, particularly fast with low-precision numbers such as FP16 (16-bit floating point).
:::

:::: technical
The CUDA programming guide describes a GPU as a collection of **Streaming Multiprocessors (SMs)**; each SM has a register file, a data cache and many functional units. Threads are grouped into **warps** of 32; all threads of a thread block execute on a single SM [ref:cuda-guide-model]. A CPU is designed to execute a sequence of operations (a thread) as fast as possible, whereas a GPU is designed to run thousands of threads in parallel, trading lower single-thread performance for much greater total throughput; a GPU devotes more transistors to data processing, a CPU more to caching and flow control [ref:cuda-guide-intro].

::: vendor
According to NVIDIA's GeForce RTX 30 Series Laptops comparison page (accessed 2026-12-09), the RTX 3050 Ti Laptop GPU has 2,560 CUDA cores, a 1,035–1,695 MHz boost clock, 4 GB GDDR6, a 128-bit memory interface, 35–80 W GPU subsystem power, 3rd-generation Tensor cores and the Ampere architecture [ref:nvidia-rtx30-laptops]. NVIDIA's compute capability table lists the RTX 3050 Ti under **compute capability 8.6** [ref:nvidia-cuda-gpus]. NVIDIA's Ampere architecture page (written for data-centre GPUs) lists TF32, FP16, BF16, INT8 and INT4 support for third-generation Tensor cores [ref:nvidia-ampere]; this chapter makes no claim about per-format throughput on the laptop chip.
:::

**Laptop GPUs do not have fixed specs.** Every laptop sold as "RTX 3050 Ti Laptop" has a power limit (TGP) and cooling chosen by its manufacturer, so real clocks and performance differ. NVIDIA publishes only a range (35–80 W) and recommends consulting the OEM for the TGP of a specific system [ref:nvidia-pro-laptops-tgp]. On the development machine, `nvidia-smi` (driver 546.30, 2026-12-09) reports a *Default Power Limit* of 60 W. The project's numbers therefore represent **this laptop**, not every RTX 3050 Ti.
::::

### Parallel computing {#parallel-computing}

::: basic
A 4-second utterance becomes a table of roughly 400 rows × 80 columns of numbers. Every layer of the model multiplies this table by weight tables. Thousands of result cells **do not depend on each other**, so they can be computed at the same time. A CPU can compute a few dozen at once; a GPU, thousands.
:::

::: technical
Three levels of parallelism matter in this project:

| Level | Example in the project | Who executes it |
|---|---|---|
| Data parallelism inside one operation | GEMM in the encoder, convolutions | CUDA kernels on the GPU, or intra-op threads + SIMD on the CPU |
| Batch parallelism | `batch_size` in Advanced settings; long audio is split into ~30 s pieces decoded in groups | One `transcribe` call with several segments |
| Request-level parallelism (concurrency) | Several benchmark requests at once (concurrency mode) | Several application threads, but only **one** inference worker for local models |

The third level is often misunderstood: concurrent requests do not automatically make the model run in parallel. [Utilization and concurrency](#utilization-concurrency) explains this with measurements.
:::

### RAM, VRAM and SSD {#ram-vram-ssd}

::: basic
- The **SSD** keeps files permanently, even when the machine is off. The model lives in `backend/models/`.
- **RAM** holds everything the program is using: loaded code, libraries, decoded audio, and the model weights if it runs on the CPU. It is cleared on shutdown.
- **VRAM** is separate memory mounted on the GPU. The GPU only computes fast on data in VRAM. When GPU is selected, the weights are copied from RAM to VRAM.
:::

::: technical
The CUDA guide calls the CPU and its directly attached memory the **host / host memory**, and the GPU and its attached memory the **device / device memory**; a function executed on the GPU is called a **kernel** [ref:cuda-guide-model]. The two memories are physically separate; data moves between them over PCIe.

While Parakeet runs on the GPU, VRAM holds four main kinds of data:

1. **Weights** (about 600 million parameters according to the model card [ref:hf-parakeet-vi]).
2. **Activations**: intermediate tensors of each layer, proportional to audio length and batch size.
3. **Library workspace** (cuBLAS, cuDNN) for some kernel algorithms.
4. **PyTorch's cache**: blocks that were released but are kept for reuse (see [Memory allocation](#memory-allocation)).

The driver also needs memory for the **CUDA context**, which does not appear in PyTorch's statistics.
:::

### Memory bandwidth and PCIe {#bandwidth-pcie}

::: basic
**Bandwidth** is how much data can move per second — like the number of lanes on a road. Capacity tells you **how much fits**; bandwidth tells you **how fast it moves**. In AI, bandwidth often matters as much as compute: the compute units are extremely fast but must wait for data.

**PCIe** is the link between the CPU and the GPU (and NVMe SSDs). It is fast for a disk but much slower than the bandwidth inside the GPU.
:::

:::: technical
The table compares the data paths on the development machine. These are **theoretical limits**, not measurements:

| Path | Calculation | Theoretical value (one direction) |
|---|---|---|
| Dual-channel DDR4-3200 RAM | 3,200 MT/s × 8 bytes × 2 channels | 51.2 GB/s |
| PCIe 3.0, per lane | 8 GT/s, 128b/130b encoding | ≈ 0.985 GB/s [ref:wiki-pcie] |
| PCIe 3.0 x8 | 8 × 0.985 | ≈ 7.9 GB/s |
| PCIe 3.0 x16 | 16 × 0.985 | ≈ 15.75 GB/s [ref:wiki-pcie] |
| GDDR6 VRAM, 128-bit | per-pin data rate × 128 / 8 | see box below |

On the development machine, `nvidia-smi -q` (2026-12-09) reports: the GPU supports PCIe generation 4 (*Device Max 4*) but the host maxes out at generation 3 (*Host Max 3*), with a maximum link width of 16x and a current width of 8x at the time of the query. This is consistent with the Ryzen 7 5800H offering PCIe 3 only [ref:notebookcheck-5800h]. In other words, any data moving between RAM and VRAM has only about 8–16 GB/s available.

::: unverified
NVIDIA does not publish memory bandwidth on its RTX 30 laptop comparison page. `nvidia-smi` reports a maximum memory clock of 6,001 MHz; if GDDR6 transfers 2 bits per reported clock (≈ 12 Gbps per pin), the theoretical bandwidth is 12 × 128 / 8 = 192 GB/s, matching the figure hardware review sites usually quote. This conversion has not been confirmed by official NVIDIA documentation.
:::

This gives an important ratio: VRAM is roughly 192 / 7.9 ≈ 24 times faster than a PCIe 3.0 x8 link (theoretical). Any data that should be in VRAM but has to be read over PCIe slows the GPU down enormously — the root of the WDDM memory spill bug the project hit.
::::

### CUDA and PyTorch {#cuda}

::: basic
**CUDA** is NVIDIA's software platform that lets programs hand computation to the GPU. PyTorch uses CUDA underneath, so the project only has to choose the `cuda` or `cpu` device. The project's PyTorch build is `2.8.0+cu126`, meaning it was compiled for CUDA 12.6.
:::

::: technical
Two properties of CUDA directly affect measurement:

- **Asynchronous execution.** GPU operations are asynchronous by default; timing without synchronisation is inaccurate. PyTorch recommends calling `torch.cuda.synchronize()` before measuring, or using `torch.cuda.Event` [ref:pytorch-cuda-notes]. The Parakeet provider calls `torch.cuda.synchronize()` before closing the `inference_s` measurement [ref:project-parakeet-provider].
- **Lazy initialisation.** The CUDA context, cuBLAS/cuDNN and kernels are initialised on first use. The first inference is therefore always slower and allocates more; the project moves this into a **warm-up** that is part of model load time and not part of RTF.

`nvidia-smi` on the machine reports CUDA 12.3 as the version supported by the driver, while PyTorch ships the CUDA 12.6 runtime. This combination works on the development machine (all GPU benchmarks completed), but this chapter makes no general claim about driver/runtime compatibility rules.
:::

### CPU inference vs GPU inference {#cpu-vs-gpu-inference}

::: project
Run `984090bf` (BENCHMARK_REPORT B1, VIVOS-50, 3 repeats + 1 warm-up, 150 samples per target) [ref:project-benchmark-report]:

| Target | WER | RTF | Latency mean / p95 (s) | Cold load (s) | Process CPU avg | RSS peak | VRAM peak (torch) |
|---|---|---|---|---|---|---|---|
| CPU fp32 | 5.76% | 0.151 | 0.644 / 0.968 | 50.9 | 764% (~7.6 cores) | 4.4 GB | — |
| GPU fp32 | 5.76% | **0.034** | 0.147 / 0.158 | 11.4 | 771% | 4.9 GB | 2.37 GB |
| GPU fp16 (autocast) | 8.80% | 0.037 | 0.157 / 0.219 | 11.5 | 754% | 5.6 GB | 2.34 GB |

The 50.9 s CPU cold load is the first load in the process, including the NeMo import (~10–30 s); later loads take 6–9 s. The GPU cold load includes CUDA warm-up. The GPU is about 4.4× faster than the CPU; **fp16 autocast is not faster and increases WER**, so it is not recommended.
:::

Both devices give **the same WER** in fp32: the device affects speed, not quality, as long as numerical precision is the same. Switching to fp16 changes the results because the arithmetic itself changes.

### Memory allocation {#memory-allocation}

::: basic
When a program needs space for a table of numbers it "requests" memory, and "returns" it when done. Requesting and returning GPU memory is relatively slow, so PyTorch **keeps** returned memory to reuse immediately next time. That is why Windows' tools or `nvidia-smi` can show the GPU "fuller" than the model really needs.
:::

::: technical
PyTorch uses a **caching memory allocator** to speed up allocations; freed memory stays in the cache and still shows as used in `nvidia-smi` [ref:pytorch-cuda-notes]. The observation functions:

| Function | Meaning per the PyTorch docs |
|---|---|
| `torch.cuda.memory_allocated()` / `max_memory_allocated()` | Memory occupied by tensors / its peak |
| `torch.cuda.memory_reserved()` / `max_memory_reserved()` | Total memory managed by the caching allocator (including idle cached blocks) |
| `torch.cuda.empty_cache()` | Releases **unused** cached memory so other GPU applications can use it; does **not** free memory occupied by tensors |

`PYTORCH_ALLOC_CONF` (legacy alias `PYTORCH_CUDA_ALLOC_CONF`) tunes the allocator; the experimental `expandable_segments` option reduces fragmentation when allocation sizes change frequently [ref:pytorch-cuda-notes]. The project does **not** set it.

The report's "VRAM peak (torch)" column is `torch.cuda.max_memory_allocated()`, i.e. tensors only. In the `results.json` of run `984090bf`, the GPU fp32 target has `torch_cuda_peak_allocated_bytes` = 2,541,817,344 bytes (≈ 2.37 GiB — the report writes "2.37 GB" using 1024³ units), while GPU memory used according to NVML peaked at 2,857,922,560 bytes (≈ 2.66 GiB) [ref:project-run-984090bf]. The ~0.3 GiB difference is the CUDA context, the allocator cache and memory of other processes on the GPU — NVML cannot separate these components.

```python
# Example: read the memory metrics after an inference (illustrative, not project code)
import torch

free, total = torch.cuda.mem_get_info()            # as seen by the driver, bytes
print("allocated", torch.cuda.memory_allocated() / 2**30, "GiB")
print("reserved ", torch.cuda.memory_reserved() / 2**30, "GiB")
print("peak     ", torch.cuda.max_memory_allocated() / 2**30, "GiB")
print("free/total", free / 2**30, "/", total / 2**30, "GiB")
torch.cuda.reset_peak_memory_stats()               # reset the peak before the next measurement
```
:::

### GPU memory spill and out-of-memory {#spill-oom}

::: basic
When VRAM is not enough, there are two outcomes:

- **Out-of-memory (OOM)**: the program reports "out of memory" and the task stops. Annoying but **easy to notice**.
- **Spill into system memory**: on Windows, the OS can borrow RAM as "extra VRAM" (Task Manager calls it *Shared GPU memory*). The program reports no error but becomes **several times slower**, because data has to travel over the narrow PCIe link. This is the **more dangerous** case because benchmark results become wrong without anyone noticing.
:::

:::: technical
On Windows with the **WDDM** driver model, device memory is managed by Microsoft's WDDM subsystem; data can be paged between device memory and system memory, and this is expected behaviour rather than a bug; the TCC driver mode or Linux are the alternatives [ref:nvidia-forum-wddm]. The project's GPU runs in WDDM (driver 546.30).

::: unverified
Newer NVIDIA drivers offer a "CUDA – Sysmem Fallback Policy" option in the NVIDIA Control Panel to prefer an error over falling back to system memory. NVIDIA's official support article about this option could not be opened during verification (2026-12-09), and the project has not tested changing it.
:::

OOM on the CPU side is rarer because RAM is large, but Windows can use the page file and slow the whole system in a similar way when RAM is nearly full. For long audio the project avoids keeping all intermediate results on the GPU: the provider splits audio into ~30 s silence-aligned pieces (`parakeet_chunk_seconds` = 30) because the encoder uses full attention and memory grows with input length [ref:project-parakeet-provider].
::::

### Model caching and model offloading {#caching-offloading}

::: basic
- **Model caching** (keeping the model in memory): load once and keep it for later requests. The first load takes tens of seconds; later requests start almost instantly. On [Model Management](/models), the status **Loaded** means the model is being kept.
- **Model offloading** (moving the model off the GPU): move the model from VRAM back to RAM or release it entirely to make room for another model. The **Unload** button does this.
:::

::: technical
The project has three cache levels:

| Level | Mechanism | Cost of a miss |
|---|---|---|
| File on SSD | `backend/models/` and the Hugging Face cache (`HF_HOME`) | Download again |
| Model in the process | Model object held by the provider (`_model`), state Loaded | Reload: 50.9 s the first time (including NeMo import), 6–9 s later (B1) |
| GPU memory cache | PyTorch's caching allocator | Calls `cudaMalloc` again — slower but results unchanged |

Offloading in the project takes two forms: (1) `make_room_on_gpu` unloads every other local model resident on CUDA before a new model is loaded onto the GPU (policy `LOCAL_GPU_EXCLUSIVE=true`) [ref:project-registry]; (2) when a model is moved from GPU to CPU, the provider calls `torch.cuda.empty_cache()` to return the cache [ref:project-parakeet-provider]. Layer-wise offloading (keeping some layers on the CPU and moving them to the GPU on demand) exists in some libraries but the project does **not** use it: with a 4 GB GPU and a 2.4 GB model, the simpler and faster option is to keep the whole model on the GPU and allow only one model.
:::

### Resource utilization and concurrency {#utilization-concurrency}

::: basic
**Utilization** is the percentage of time a resource is busy. A GPU at 30% is idle 70% of the time — usually waiting for the CPU to prepare data.

**Concurrency** means several requests are in the system at the same time. If there is only one "chef" (one model instance), requests **queue up**: the system is not faster, people just wait longer.
:::

::: project
B8 — Concurrency, VIVOS-20, CPU, 4 concurrent requests, runs `b5605240` and `92b1074b` [ref:project-benchmark-report]:

| Metric | Run 1 | Run 2 |
|---|---|---|
| Throughput | 8.30 s audio / s | 7.59 s audio / s |
| Requests/s | 2.07 | 1.90 |
| Per-request latency mean / p95 | 1.84 / 2.31 s | 2.02 / 2.50 s |
| WER | 10.61% | 10.61% |

80/80 outputs are identical to sequential runs. The report concludes: one model instance processes requests sequentially, so concurrency mainly increases latency (queueing) rather than throughput (sequential ≈ 6.6 s audio/s); higher throughput needs batching or more instances.
:::

::: technical
A simple queueing model helps reason about capacity. With $N$ live audio streams, each producing a chunk of $T_{chunk}$ seconds, each chunk needing $t_{inf}$ seconds of inference, and $W$ workers:

$$
\rho = \frac{N \cdot t_{inf}}{W \cdot T_{chunk}}
$$

The system is stable only when $\rho < 1$; at $\rho \ge 1$ the backlog grows linearly with time. Theoretical capacity:

$$
N_{max} = \left\lfloor \frac{W \cdot T_{chunk}}{t_{inf}} \right\rfloor
$$

Near $\rho = 1$ waiting time grows very quickly, so in practice $\rho$ should stay well below 1 (0.6–0.7 is a common safety margin — a rule of thumb, not a project measurement).

The project sets `MAX_INFERENCE_WORKERS=1`: one local inference thread so that models do not compete for CPU/GPU; each provider also holds a lock (`RLock`) that allows one inference at a time per loaded model [ref:project-config] [ref:project-parakeet-provider]. Live mode uses a bounded queue `LIVE_QUEUE_MAX=4`; when it is full, chunks go to a backlog and the client receives a `backpressure` event — the audio is already on disk, so nothing is lost.

GPU utilization needs careful reading too. In run `984090bf`, the GPU fp32 target had `gpu_util_avg` 26.9% (peak 52%) on short sentences; in run `200595e8` (30-minute audio), GPU fp32 averaged 65.5% (peak 80%) [ref:project-run-984090bf] [ref:project-run-200595e8]. Short sentences leave the GPU idle much of the time because fixed per-call costs (preprocessing, kernel launches, decoding, Python) dominate.
:::

## Worked example {#example}

### Example 1: How much weight memory does a 600-million-parameter model need? {#example-weights}

Weight memory is simple to compute:

$$
M_{weights} = N_{params} \times \frac{bits}{8}
$$

| Precision | Calculation | Result |
|---|---|---|
| FP32 (32-bit) | 600 × 10⁶ × 4 bytes | 2.4 × 10⁹ bytes ≈ 2.24 GiB |
| FP16 / BF16 (16-bit) | 600 × 10⁶ × 2 bytes | 1.2 × 10⁹ bytes ≈ 1.12 GiB |
| INT8 (8-bit) | 600 × 10⁶ × 1 byte | 0.6 × 10⁹ bytes ≈ 0.56 GiB |

Cross-check: `parakeet-ctc-0.6b-vi.nemo` is 2,436,157,440 bytes, of which the inner weights file (`model_weights.ckpt`) is 2,435,852,259 bytes — consistent with about 600 million FP32 parameters. The FP16 and INT8 rows are theoretical: NVIDIA does **not** publish a quantised version of this model, and the project's fp16 mode is `torch.autocast`, which does **not** change the stored weight dtype (which is why fp16 VRAM peak, 2.34 GB, is almost the same as fp32, 2.37 GB).

Try it with the calculator below (it computes weights only, not runtime or activations):

```calculator
model-memory
```

### Example 2: How many live sessions can one machine serve? {#example-concurrency}

Live mode cuts 10 s chunks by default. B6 measured per-chunk latency on Parakeet CPU: mean 0.95 s (n = 3, not enough samples for p95) [ref:project-benchmark-report]. Applying the formula with $W = 1$:

$$
N_{max} = \left\lfloor \frac{1 \times 10}{0.95} \right\rfloor = 10
$$

::: warning This is an estimate, not a measurement
The figure of 10 sessions is a theoretical limit based on 3 latency samples from a single session. The report explicitly lists "several parallel live sessions" as **NOT VERIFIED**. With many sessions the CPU is also busy receiving audio, writing to disk and decoding, so real capacity will be lower. Targeting $\rho \approx 0.7$ suggests planning for about 7 sessions.
:::

Try different chunk lengths, inference times and worker counts:

```calculator
concurrency
```

### Example 3: 30 minutes of audio on CPU and GPU {#example-long-audio}

::: project
B4, run `200595e8`, VIVOS-long 1804.9 s (≈ 30 minutes) [ref:project-benchmark-report]:

| Target | RTF | Processing time | RSS peak | VRAM peak |
|---|---|---|---|---|
| GPU fp32 | 0.0083 | 15.0 s | 6.6 GB | 2.49 GB |
| CPU fp32 | 0.068 | 123.2 s | 8.0 GB | — |

Same WER of 9.18% on both devices. 60-minute audio has **not been measured**.
:::

RTF on long audio is much lower than on short sentences (0.0083 vs 0.034 on GPU) because the fixed per-call cost is spread over many more seconds of audio and the ~30 s pieces are decoded in batches.

## Deep dive {#deep-dive}

### Why does a 2.44 GB model use more than 2.44 GB of RAM? {#why-more-ram}

::: basic
The 2.44 GB file is only the "recipe". To cook you also need the kitchen software (Python, PyTorch, NeMo — which alone take hundreds of MB to a few GB), the ingredients (decoded audio), and temporary dishes (each layer's intermediate results). That is why the process reaches about 4.4 GB when running on the CPU, and up to 8.0 GB with 30 minutes of audio.
:::

::: technical
The backend process's RSS (Resident Set Size) is the sum of many components. The table lists them; **the project has not measured each part separately**, so this is a qualitative breakdown:

| Component | In RSS on CPU? | On GPU? |
|---|---|---|
| FP32 weights (~2.27 GiB) | Yes | No (they are in VRAM), except any temporary copy kept during loading |
| Libraries: Python, PyTorch, NeMo, CUDA runtime, cuBLAS/cuDNN | Yes | Yes, and the CUDA libraries are larger |
| Decoded audio (float32: 4 bytes × 16,000 samples/s) | Yes — 30 min ≈ 115.2 MB | Yes |
| Activations and workspace | Yes | Mostly in VRAM |
| Memory retained by the Python/PyTorch allocators | Yes | Yes |
| FastAPI, system monitoring, other loaded models | Yes | Yes |

The measurements reflect this: CPU RSS peak 4.4 GB (B1) and 8.0 GB with 30-minute audio (B4). Notably, **the GPU target has higher RSS than the CPU target** (4.9 GB vs 4.4 GB in B1): even though the weights moved to VRAM, the process loads the CUDA libraries and keeps a host-side CUDA context. The model is also restored with `map_location=device` and then `.to(device)`, so a temporary copy may exist in RAM during loading — a hypothesis, not measured.

The safe RAM sizing rule is therefore **RAM ≥ weights + libraries + audio + activations + headroom**, not the file size.
:::

### Why is a GPU usually faster than a CPU? {#why-gpu-faster}

::: basic
Because the model's main job is "the same calculation repeated over very many numbers", and the GPU has thousands of compute units for exactly that, plus its own memory that is many times faster than RAM. On the project machine the CPU needs 0.151 s per second of audio; the GPU only 0.034 s.
:::

::: technical
Two factors dominate:

1. **Compute throughput.** 2,560 CUDA cores plus Tensor cores versus 8 CPU cores with AVX2 SIMD. For large GEMMs the GPU sustains far more operations per second.
2. **Memory bandwidth.** Each forward pass has to read all ~2.4 GB of weights at least once. A theoretical lower bound for reading the weights alone: $2.4 / 51.2 \approx 47$ ms from dual-channel DDR4, versus $2.4 / 192 \approx 12.5$ ms from VRAM (using the 192 GB/s figure not confirmed by NVIDIA). This is an illustrative calculation, not a measurement.

However, the GPU is **not faster at everything**. B1 shows the process still averaging 771% CPU (~7.7 cores) when running on the GPU — almost the same as on the CPU (764%). The exact cause has not been profiled; plausible candidates are preprocessing, CTC decoding, NeMo's Python code and waiting on GPU synchronisation. The practical consequence: **a GPU server still needs a good CPU**, and GPU utilization is only 26.9% on short sentences.

The speed-up depends on the workload: 4.4× on short sentences (RTF 0.151 / 0.034) and about 8.2× on 30-minute audio (RTF 0.068 / 0.0083). Larger batches let the GPU be used more efficiently.
:::

### Why is a GPU with more VRAM not necessarily faster? {#why-vram-not-speed}

::: basic
VRAM is **the size of the workbench**, not **the number of workers**. A bigger bench lets you fit a bigger model or more work at once, but if your model already fits the small bench, a bigger bench does not make anyone's hands faster. Speed depends mainly on the number of compute units, architecture generation, clock speed, memory bandwidth and the machine's power limit.
:::

::: technical
- **Capacity is necessary, not sufficient.** Parakeet fp32 needs about 2.37–2.49 GiB at peak (B1, B4). It fits on a 4 GB GPU; an 8 GB GPU with the same architecture and the same CUDA core count would give practically the same speed for a single task.
- **Bandwidth and compute decide speed.** Two GPUs with equal VRAM can differ greatly in memory bus, SM count, Tensor cores and boost clock.
- **Laptop GPUs are power-limited.** The same chip at 35 W and at 80 W TGP runs at very different clocks [ref:nvidia-rtx30-laptops].
- **When more VRAM does make things faster**: when it allows larger batches, keeping several models without offloading, or avoiding memory spill. The last case is exactly the project's lesson: VRAM spill made RTF about 6.5× worse (0.054 vs 0.0083).
:::

### Why many users do not need many model copies {#why-not-many-copies}

::: basic
The model is a read-only "recipe". One chef can cook for many guests in turn using the same recipe book; you do not print a copy for each guest. What you need is a **queue** and **batch processing**. Only when one chef cannot keep up do you hire another — and every new chef needs more space on the VRAM bench.
:::

::: technical
Weights do not change during inference, so all requests can share one instance. Per-request state (audio, activations, results) is small and temporary. There are three ways to increase throughput, in order of increasing memory cost:

| Approach | Extra memory | Notes |
|---|---|---|
| Queue + one instance | Almost none | What the project does; throughput does not increase, latency grows under load (B8) |
| Dynamic batching: group several segments in one forward pass | Activations only | Better GPU usage; the project already batches the ~30 s pieces of one long file, but does **not** batch across requests |
| Multiple instances | ~2.4 GB of weights per instance | Not feasible for Parakeet fp32 on a 4 GB GPU; on CPU it costs RAM and the instances compete for 8 cores |

With 8 physical cores, two CPU instances using 8 threads each would contend for resources; running several CPU instances calls for splitting threads (`TORCH_NUM_THREADS`) — a configuration the project **has not benchmarked**.
:::

### Lessons from the project's WDDM memory spill {#wddm-spill-case}

```mermaid
flowchart TD
  A["Load Parakeet onto CUDA: weights about 2.3 GiB"] --> B["First CUDA inference: one-time workspace allocation"]
  B --> C{"Total allocation above 4 GB VRAM?"}
  C -->|"Yes: torch peak 4.69 GB"| D["WDDM places the excess in shared system memory"]
  D --> E["Caching allocator keeps and reuses the spilled blocks"]
  E --> F["Every later inference reads data over PCIe: RTF 0.054"]
  C -->|"After the fix"| G["2 s warm-up at load time, then torch.cuda.empty_cache"]
  G --> H["Large blocks are returned, later runs allocate inside VRAM: RTF 0.0083, VRAM 2.49 GB"]
```

::: project
BENCHMARK_REPORT section 6 [ref:project-benchmark-report]:

| Problem | Before the fix | After the fix |
|---|---|---|
| First CUDA inference allocated ~4.7 GB on a 4 GB GPU → spilled into shared RAM (WDDM), allocator reused the spilled region | Long-audio GPU RTF 0.054, VRAM peak 4.69 GB | RTF **0.0083**, VRAM 2.49 GB (warm-up + `empty_cache` at load) |
| Several local models resident on the GPU together (Parakeet + PhoWhisper + Sortformer = 3.9/4.0 GB) | PhoWhisper ~40 s per sentence | One model per GPU policy (other models unloaded automatically) |

Affected runs were removed from History (copies in `data/discarded/`).
:::

::: technical
The fix lives in the provider's `_cuda_warmup()`: one `transcribe` call on 2 seconds of very quiet noise (0.01 × standard normal, 32,000 samples), `torch.cuda.synchronize()`, then `torch.cuda.empty_cache()`. Warm-up time is counted in model load time, not in RTF [ref:project-parakeet-provider]. The mechanism described in the source code — the allocator keeping the spilled blocks and continuing to use them — is the project's explanation, consistent with the before/after measurements; the physical placement of each block is decided by WDDM and cannot be observed directly from PyTorch.

Three general lessons:

1. **Measure peak memory, not only steady state.** The first run can allocate twice as much.
2. **On Windows, "no error" does not mean "enough VRAM".** Compare `max_memory_allocated()` with VRAM size and watch *Shared GPU memory* in Task Manager.
3. **Benchmarks need warm-up and a separate cold start.** The Benchmark screen lets you set warm-up runs and measure cold start separately.
:::

### Infrastructure sizing {#sizing}

::: basic
Sizing answers "what machine do I need for this workload". Start from the **audio volume** (how many hours per day, how many simultaneous live sessions), multiply by the **measured speed** (RTF) on candidate hardware, then add **headroom**. Do not start from "which GPU is the most powerful".
:::

::: technical
A suggested sizing procedure (based on the project's measurements, applicable to other machines in the same way):

1. **Memory**: VRAM ≥ measured peak (2.49 GiB with 30-minute audio) + CUDA context + headroom; RAM ≥ peak RSS (8.0 GB with 30-minute audio on CPU) + OS + other services.
2. **Batch throughput**: GPU time needed = audio hours × RTF. For example 100 hours of long audio per month × 0.0083 ≈ 0.83 GPU hours (based on B4; 60-minute audio and real conversational audio not yet measured).
3. **Live**: use the $\rho$ formula above with measured per-chunk latency and keep $\rho$ low.
4. **Validate with a benchmark on the right kind of audio**: VIVOS is clean read speech; real classroom audio may give different RTF and WER.
5. **Cost**: zero API fee does not mean zero operating cost — see the `cost` calculator in [Calculators](/knowledge/tools).

| Situation | Suggestion based on current measurements |
|---|---|
| Batch file processing, small volume | An 8-core CPU is enough: about 6–7× faster than real time (RTF 0.151) |
| Long files that must return quickly | A 4 GB GPU is enough for Parakeet fp32 if only one model is kept |
| Several local models at the same time | Needs a GPU with more VRAM, or accept unloading/reloading (6–9 s each time) |
| Many live sessions | Not measured; requires a concurrency benchmark with real parallel sessions |
:::

## Advantages {#advantages}

- **The GPU sharply cuts processing time**: 30 minutes of audio in 15.0 s instead of 123.2 s (B4), with the same WER.
- **The CPU remains a viable option**: Parakeet on 8 cores runs about 7× faster than real time without any GPU.
- **Running locally keeps data on the machine** and incurs no API fee (but there are still hardware, power and operating costs).
- **One instance serves many requests** through a queue, without duplicating memory.
- **Measurable and controllable**: the project records RSS, CPU, GPU utilization and VRAM peak for each run, so every infrastructure decision has data behind it.

## Limitations {#limitations}

- **4 GB of VRAM is a hard limit**: only one local model on the GPU at a time; switching models costs reload time.
- **WDDM on Windows** may spill memory silently instead of raising OOM; benchmark results can be wrong without warm-up and VRAM monitoring.
- **Measurements represent one laptop**: laptop GPUs depend on the OEM's TGP and cooling; temperature and power mode can make numbers fluctuate.
- **Not measured yet**: 60-minute audio, several parallel live sessions, Docker, WSL2, batching across requests.
- **Low utilization on short sentences**: the GPU is idle most of the time; batching is needed to use it fully.

## Common misconceptions {#misconceptions}

| Misconception | Reality |
|---|---|
| "A 2.44 GB model needs 2.44 GB of RAM" | It also needs libraries, audio, activations and caches; measured RSS is 4.4–8.0 GB |
| "A GPU with more VRAM is faster" | VRAM is capacity; speed comes from compute, bandwidth and power limit |
| "With a GPU the CPU does not matter" | The process still used ~7.7 CPU cores when running on the GPU (B1) |
| "No error means enough memory" | On WDDM memory can spill silently into RAM, 6.5× slower (report section 6) |
| "Many users means loading many model copies" | One instance + queue/batching; duplicate only when more throughput is needed and memory allows |
| "Sending 4 requests at once is 4× faster" | One instance processes sequentially; concurrency mainly raises latency (B8) |
| "fp16 is always faster and as accurate as fp32" | For Parakeet in this project: fp16 autocast was not faster and WER rose from 5.76% to 8.80% |
| "`nvidia-smi` tells you how much VRAM the model needs" | It includes allocator cache and CUDA context; use `max_memory_allocated()` for the tensor part |
| "`empty_cache()` frees the model's memory" | It only returns unused cache; tensors that are still referenced stay where they are |

## In this lab {#in-this-lab}

- **Choose the device**: in **Advanced settings** of [File Transcription](/file), [Live Transcription](/live) and [Benchmark](/benchmark), **Inference device** offers CPU or GPU; **precision** offers fp16/bf16 only when CUDA is available (autocast, not weight quantisation).
- **Inspect resources**: open **Technical details** to see process CPU (100% = 1 logical core), RSS, GPU utilization and VRAM peak for each run.
- **Manage memory**: [Model Management](/models) has **Load**, **Reload** and **Unload**. Loading a local model onto the GPU automatically unloads other local models resident on the GPU (`LOCAL_GPU_EXCLUSIVE=true`).
- **Measure correctly**: in [Benchmark](/benchmark), set warm-up runs and enable cold-start measurement to keep load time out of RTF; use sequential mode when comparing CPU and GPU so targets do not compete for resources.
- **Backend configuration** (`backend/.env`): `MAX_INFERENCE_WORKERS` (default 1), `LOCAL_GPU_EXCLUSIVE` (true), `TORCH_NUM_THREADS` (empty = PyTorch decides), `LIVE_CHUNK_SECONDS` (10), `LIVE_QUEUE_MAX` (4).
- **Read next**: model architecture in [NVIDIA Parakeet](/knowledge/nvidia-parakeet), how RTF and latency are measured in [Benchmark & evaluation](/knowledge/benchmark-evaluation), queueing and backpressure in live mode in [Real-time speech](/knowledge/realtime-speech).
