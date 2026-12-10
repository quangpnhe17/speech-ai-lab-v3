---
title: Setting up NVIDIA Parakeet
description: Download the Parakeet model, choose CPU or GPU, load and unload it, check readiness and fix the most common problems.
---

## Overview {#overview}

**NVIDIA Parakeet CTC 0.6B Vietnamese** is the main speech recognition model of the lab. It runs **on your own computer** (local AI): audio never leaves the machine, and once the model file has been downloaded, recognition works offline.

Setting it up has four stages:

1. **Download** the model file once (about 2.44 GB).
2. **Load** it into memory on a device: CPU or GPU.
3. **Check** that it is ready.
4. **Run** a first short transcription.

On the project's development machine all four stages have been done and measured (see [Measured numbers](#measured)). If you installed the lab yourself, follow the steps below in order.

::: note Who needs this page
If [Model Management](/models) already shows Parakeet as **Ready (Sẵn sàng sử dụng)** or **Loaded (Đã nạp vào bộ nhớ)**, you can skip to [Check readiness](#readiness). The rest of this page is for first installation and for troubleshooting.
:::

## Why no API key is needed {#why-no-key}

Cloud services such as Gemini or Amazon Transcribe need an API key or credentials because every request runs on the provider's servers and is billed to an account. Parakeet is different:

- The model weights are **published openly** on Hugging Face under the NVIDIA Open Model License [ref:hf-parakeet]. Anyone can download the file; the lab downloads it without a token on the development machine [ref:readme].
- Recognition runs **inside the lab's backend process**, on your CPU or GPU. There is no remote service to authenticate against and no per-request fee.
- The optional `HF_TOKEN` setting exists only for gated models such as pyannote; Parakeet does not need it [ref:config].

"No API fee" does not mean "no cost": you still pay for the hardware, electricity and the time to operate it. The cost comparison is in [Cost estimate](/benchmark) and in the Knowledge Center.

## How it works in the app {#how-it-works}

```mermaid
flowchart LR
    A["Model Management: Download"] --> B["Hugging Face Hub"]
    B --> C["backend/models/nvidia__parakeet-ctc-0.6b-Vietnamese/parakeet-ctc-0.6b-vi.nemo"]
    C --> D{"Load on device"}
    D -->|CPU| E["Model in RAM"]
    D -->|GPU| F["Model in VRAM + CUDA warm-up"]
    E --> G["Live / File / Benchmark"]
    F --> G
```

- **Download** fetches one file from the Hugging Face repository `nvidia/parakeet-ctc-0.6b-Vietnamese` into the models folder [ref:parakeet-code].
- **Load** restores the `.nemo` checkpoint with NVIDIA NeMo and moves it to the chosen device. If the file is missing, Load downloads it first.
- Only **one inference at a time** runs per loaded model, and — with the default `LOCAL_GPU_EXCLUSIVE=true` — only **one local model is kept on the GPU**: loading Parakeet on the GPU unloads other local models from it [ref:config].

## Step 1 — Download the model {#download}

### Option A: from the app {#download-ui}

1. Start the backend and the frontend (see [Getting started](/guide/getting-started)).
2. Open [Model Management](/models).
3. Find the row **NVIDIA Parakeet CTC 0.6B Vietnamese** (id `parakeet-ctc-0.6b-vi`).
4. Click **Download (Tải mô hình)**. The status changes to **Downloading (Đang tải)**. The download runs as a background job; you can keep using other screens.
5. When it finishes, the app shows the download time. If the file was already present, the job completes in a few seconds with the note "already cached (no network transfer)".

### Option B: from the command line {#download-cli}

This is the command from the project README [ref:readme]. Run it in PowerShell from the `backend` folder:

```powershell
cd backend
.venv/Scripts/python.exe -c "from huggingface_hub import hf_hub_download as d; d('nvidia/parakeet-ctc-0.6b-Vietnamese','parakeet-ctc-0.6b-vi.nemo',local_dir='models/nvidia__parakeet-ctc-0.6b-Vietnamese')"
```

On Linux or WSL the same command uses `.venv/bin/python`.

If you already have the checkpoint (for example copied from another machine), you can simply place it at the path shown in [Where the model is stored](#storage). The app does not care how the file got there.

::: tip Check disk space first
The checkpoint is about 2.44 GB; PyTorch and NeMo add several GB more. The README lists roughly 12 GB of disk for the whole local stack [ref:readme].
:::

## Where the model is stored {#storage}

| Item | Location | Setting |
|---|---|---|
| Parakeet checkpoint | `backend/models/nvidia__parakeet-ctc-0.6b-Vietnamese/parakeet-ctc-0.6b-vi.nemo` | `MODELS_DIR` (default `backend/models`) |
| Download metadata | `backend/models/nvidia__parakeet-ctc-0.6b-Vietnamese/.cache/huggingface/` | created by `huggingface_hub` |
| Hugging Face cache for other models (PhoWhisper, Sortformer) | the folder set in `HF_HOME` (the example `.env` uses `D:/devcache/hf`) | `HF_HOME` |

Because the app downloads Parakeet with a `local_dir`, the file is written directly into the models folder with its original name. `huggingface_hub` adds a small `.cache/huggingface/` folder with metadata so that a second download is skipped when the file is unchanged [ref:hf-download]. You can delete that metadata folder; the model keeps working, but the next download check will take longer.

`HF_HOME` moves the general Hugging Face cache — useful when drive C: is small. It is exported at backend start-up only if it is set in `backend/.env` [ref:config]. The `backend/models/` folder is ignored by Git, so the 2.44 GB file is never committed [ref:readme].

## Step 2 — Choose CPU or GPU {#choose-device}

| | CPU | GPU (CUDA) |
|---|---|---|
| Needs | Enough RAM (backend about 4.4 GB peak on the dev machine) | NVIDIA GPU, NVIDIA driver, PyTorch built with CUDA |
| Speed on the dev machine | RTF 0.151 (about 6–7× faster than real time) | RTF 0.034 (about 4.4× faster than CPU) |
| Accuracy | WER 5.76% on VIVOS-50 | WER 5.76% on VIVOS-50 (identical, fp32) |
| Good for | Machines without NVIDIA GPU, small workloads | Benchmarks, long files, several live sessions |

::: project Measured in this project (run 984090bf, VIVOS-50, docs/BENCHMARK_REPORT.md section B1)
CPU fp32: WER 5.76%, RTF 0.151, cold load 50.9 s (first load in the process, includes importing NeMo). GPU fp32 on an RTX 3050 Ti Laptop 4 GB: WER 5.76%, RTF 0.034, cold load 11.4 s, VRAM peak 2.37 GB. GPU fp16 autocast: WER 8.80%, RTF 0.037 — **slower and less accurate**, not recommended [ref:bench-report]. VIVOS is clean read speech; your own recordings will behave differently.
:::

In the app, the device is chosen in two places:

- **Model Management**: the small CPU / GPU selector next to **Load (Nạp)**. GPU is disabled when the backend reports that CUDA is not available.
- On **Live**, **File** and **Benchmark**: **Inference device (Thiết bị xử lý)** under **Advanced settings (Cài đặt nâng cao)**. If the model is loaded on another device, the app moves it before running.

Leave **precision** at fp32. fp16 / bf16 in this app is `torch.autocast` on CUDA, not a smaller model, and it was measured to be worse [ref:bench-report].

## Check that PyTorch sees your GPU {#cuda-check}

Before choosing GPU, confirm that the PyTorch installed in the backend environment is a CUDA build and can see the GPU. From the `backend` folder [ref:readme]:

```powershell
.venv/Scripts/python.exe -c "import torch;print(torch.__version__, torch.cuda.is_available())"
```

Expected output on a working GPU setup looks like `2.8.0+cu126 True`. `torch.cuda.is_available()` returns a boolean telling whether CUDA is currently available [ref:torch-cuda-available]. If it prints `False`:

- a version ending in `+cpu` means a CPU-only PyTorch was installed — see [CUDA not available](#ts-cuda);
- a `+cu126` version with `False` usually points to the NVIDIA driver; run `nvidia-smi` to check that Windows sees the GPU.

To see which GPU PyTorch uses and how much memory it has:

```powershell
.venv/Scripts/python.exe -c "import torch;p=torch.cuda.get_device_properties(0);print(p.name, round(p.total_memory/2**30,1), 'GiB')"
```

## Step 3 — Load, reload and unload {#load-unload}

1. In [Model Management](/models), pick **CPU** or **GPU** in the selector of the Parakeet row.
2. Click **Load (Nạp)**. The state becomes **Loaded (Đã nạp vào bộ nhớ)** with the device shown ("on cuda" / "on cpu"). The footer of the table shows the last load time.
3. To switch device, pick the other device and click **Load** again (the model is moved), or click **Reload (Nạp lại)** to unload and load it fresh.
4. Click **Unload (Giải phóng)** to free RAM / VRAM when you need the memory for something else, for example another local model.

You do not have to load manually: the first transcription on Live, File or Benchmark loads the model automatically. That first run is then slower because it includes the **cold start**; the app measures cold start separately and does not count it in RTF.

::: technical What happens during Load
`load(device)` restores the checkpoint with `nemo.collections.asr.models.ASRModel.restore_from(..., map_location=device)`, switches it to eval mode and moves it to the device. On CUDA it first asks the registry to make room on the GPU (unloading other local models when `LOCAL_GPU_EXCLUSIVE=true`) and then runs one short **warm-up inference** on 2 s of low-level noise, followed by `torch.cuda.empty_cache()`. The warm-up exists because the first CUDA inference allocates a large one-time workspace; on a 4 GB Windows laptop GPU that spilled into shared system memory and made all later calls slow until the fix [ref:parakeet-code] [ref:bench-report]. Unload drops the model reference, runs garbage collection and empties the CUDA cache.
:::

The same actions are available on the REST API (the backend's OpenAPI page is at `http://127.0.0.1:8000/docs`) [ref:models-api]:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/models/parakeet-ctc-0.6b-vi/download
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/models/parakeet-ctc-0.6b-vi/load -ContentType "application/json" -Body '{"device":"cuda"}'
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/models/parakeet-ctc-0.6b-vi/unload
```

## Step 4 — Check readiness {#readiness}

Use **Check (Kiểm tra)** on the Parakeet row, or read the status column.

| Status | Meaning | What to do |
|---|---|---|
| **Needs download (Cần tải mô hình)** | NeMo is installed but the `.nemo` file is not in the models folder | [Download](#download) |
| **Downloading (Đang tải)** | Download job running | Wait |
| **Ready (Sẵn sàng sử dụng)** | File present, NeMo installed, not loaded yet | Load, or just start a transcription |
| **Loaded (Đã nạp vào bộ nhớ)** | In memory on the device shown | Ready to use |
| **Unavailable (Không khả dụng)** | NeMo not installed, or the last download/load failed | See the error text and [Troubleshooting](#troubleshooting) |

The Parakeet check is a **local** check: it confirms that `nemo_toolkit` can be imported and that the checkpoint file exists, and reports whether the model is loaded and on which device [ref:parakeet-code]. It does **not** load the model and does not run inference, so it is instant and free. To prove that recognition really works, do the [first test](#first-test).

::: technical Fields returned by the status endpoint
`GET /api/models` returns for Parakeet: `downloaded`, `file_size_bytes` (2,436,157,440 bytes on the dev machine), `checkpoint_path`, `state` (`not_loaded`, `downloading`, `loading`, `loaded`, `error`), `loaded`, `device`, `error`, and — when loaded — `parameters`, `param_memory_bytes` and, on CUDA, `cuda_memory_allocated_bytes`. `metrics` holds `download_s`, `import_s`, `load_s`, `move_s` and `cuda_warmup_s` from the last operations [ref:parakeet-code].
:::

## Step 5 — First test {#first-test}

1. Open [File Transcription](/file).
2. Upload a short, clear Vietnamese clip (10–30 seconds).
3. Choose **NVIDIA Parakeet** as **Recognition technology** and the device you loaded.
4. Click **Start transcription (Bắt đầu nhận diện)**.
5. Check the summary: processing time, speed versus real time, and "local" as the processing location. If you also paste a **Reference transcript**, you get WER/CER.

If the text looks right and the speed is plausible for your hardware, Parakeet is set up.

## Measured numbers on the development machine {#measured}

::: project Measured in this project (docs/BENCHMARK_REPORT.md, B1 and section 6)
Hardware: AMD Ryzen 7 5800H, 27.9 GB RAM, RTX 3050 Ti Laptop 4 GB, Windows 11, torch 2.8.0+cu126, NeMo 2.6.2. First load in a fresh process: about 50.9 s on CPU (includes importing NeMo, roughly 10–30 s); later loads 6–9 s; GPU cold load 11.4 s including CUDA warm-up. After the warm-up fix, long-audio GPU RTF is 0.0083 with VRAM peak 2.49 GB (before the fix: RTF 0.054, VRAM peak 4.69 GB) [ref:bench-report].
:::

## Troubleshooting {#troubleshooting}

### Download failed {#ts-download}

Symptom: status **Unavailable**, error text starting with `download failed:` (API code `download_failed`).

1. Check the Internet connection and any proxy. The file comes from `huggingface.co`.
2. Check free disk space on the drive of `MODELS_DIR` (2.44 GB for the file).
3. Click **Download** again. Already-downloaded data is reused when the metadata folder is intact [ref:hf-download].
4. If downloads keep failing, use the [command-line download](#download-cli) to see the full error, or copy the file from another machine into the [storage path](#storage).

### Load failed {#ts-load}

Symptom: error text starting with `load failed:` (API code `model_load_failed`).

| Cause | Fix |
|---|---|
| `nemo_toolkit not installed` | Install NeMo as in the README: PyTorch CUDA first, then `nemo_toolkit[asr]`, then re-pin PyTorch [ref:readme] |
| Truncated or corrupted `.nemo` file (for example after an interrupted copy) | Delete the file and download again; the size should be 2,436,157,440 bytes |
| Not enough RAM | Close other programs, unload other local models, then retry |
| Wrong Python version | NeMo 2.6 / PyTorch 2.8 do not support Python 3.14; the project uses Python 3.11 [ref:readme] |

### CUDA not available {#ts-cuda}

Symptom: GPU option disabled, or the error `CUDA GPU requested but torch.cuda.is_available() is False`.

1. Run the [CUDA check](#cuda-check).
2. If the version ends in `+cpu`, installing NeMo from PyPI replaced PyTorch with a CPU-only build — a problem the project actually hit. Re-install the CUDA build from the PyTorch index as in the README [ref:readme]:

```powershell
py -m uv pip install --python .venv/Scripts/python.exe torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu126
```

3. If the version is `+cu126` but CUDA is still unavailable, update the NVIDIA driver (the README notes driver 528 or newer for CUDA 12.x) and check `nvidia-smi`.
4. Restart the backend after any change: the CUDA capability is detected when the provider is created.

### GPU out of memory {#ts-oom}

Symptom: `CUDA out of memory` in the error text, or a load that fails on GPU but works on CPU.

1. **Unload** other local models in Model Management (PhoWhisper, Sortformer). Keep `LOCAL_GPU_EXCLUSIVE=true` so the app does this automatically [ref:config].
2. Close other GPU programs (games, browsers with heavy GPU use). `nvidia-smi` shows them.
3. Reduce **batch size** to 1 and use chunked processing (the default 30 s silence-aligned chunks for long audio) under **Advanced settings**.
4. Fall back to **CPU** — same accuracy, slower.

Note that `nvidia-smi` shows memory cached by PyTorch's allocator as "used" even when no tensor occupies it [ref:torch-cuda-notes]; the app empties the cache after warm-up and on unload.

### Slow first load {#ts-slow-load}

The first load in a new backend process imports NeMo and restores a 2.44 GB checkpoint: about 50.9 s on CPU and 11.4 s on GPU on the dev machine, then 6–9 s for later loads [ref:bench-report]. This is expected. To avoid paying it during a demo, click **Load** before you start. The cold start is reported separately and never included in RTF.

### GPU suddenly slow after a long session {#ts-slow-gpu}

On small Windows laptop GPUs, memory can spill into shared system memory (WDDM). If GPU runs become much slower than usual, click **Reload (Nạp lại)** on the GPU: this repeats the warm-up and frees the cache [ref:parakeet-code].

## Checklist {#checklist}

- [ ] `torch.cuda.is_available()` is `True` (only if you want GPU)
- [ ] The checkpoint exists at `backend/models/nvidia__parakeet-ctc-0.6b-Vietnamese/parakeet-ctc-0.6b-vi.nemo`
- [ ] Model Management shows **Ready** or **Loaded**
- [ ] **Check** returns OK
- [ ] A 10–30 s test clip transcribes correctly on [File Transcription](/file)
- [ ] Precision left at fp32
