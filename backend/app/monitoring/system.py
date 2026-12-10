"""System information and low-overhead resource sampling.

CPU utilisation definitions (also shown in the UI):
  * ``process_cpu_percent``: psutil Process.cpu_percent - CPU time of this backend process over the
    interval, where 100% = one logical core fully busy (so it can exceed 100% on multi-core).
  * ``process_cpu_cores``: process_cpu_percent / 100 = average logical cores in use.
  * ``system_cpu_percent``: whole machine, 0-100% across all logical cores.
GPU metrics come from NVML (nvidia-ml-py) for utilisation/total VRAM, and torch.cuda peak allocator
stats for the backend process. For cloud providers these numbers describe the LOCAL client only.
"""
from __future__ import annotations

import os
import platform
import shutil
import statistics
import sys
import threading
import time
from functools import lru_cache

import psutil

from app.core.config import get_settings

_PROC = psutil.Process(os.getpid())
psutil.cpu_percent(interval=None)  # prime: the first call always returns 0.0
_PROC.cpu_percent(interval=None)


@lru_cache
def _cpu_model() -> str:
    try:
        if sys.platform == "win32":
            import winreg
            k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            return winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
        with open("/proc/cpuinfo") as f:
            for line in f:
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except Exception:
        pass
    return platform.processor() or "unknown"


def _nvml():
    try:
        import pynvml
        pynvml.nvmlInit()
        return pynvml
    except Exception:
        return None


def gpu_snapshot() -> list[dict]:
    nv = _nvml()
    if not nv:
        return []
    out = []
    try:
        for i in range(nv.nvmlDeviceGetCount()):
            h = nv.nvmlDeviceGetHandleByIndex(i)
            mem = nv.nvmlDeviceGetMemoryInfo(h)
            try:
                util = nv.nvmlDeviceGetUtilizationRates(h).gpu
            except Exception:
                util = None
            name = nv.nvmlDeviceGetName(h)
            out.append({"index": i, "name": name.decode() if isinstance(name, bytes) else name,
                        "memory_total_bytes": int(mem.total), "memory_used_bytes": int(mem.used),
                        "utilization_percent": util})
    except Exception:
        pass
    return out


@lru_cache
def _lib_versions() -> dict:
    versions = {"python": platform.python_version()}
    import importlib.metadata as md
    for pkg in ("torch", "torchaudio", "nemo_toolkit", "fastapi", "numpy", "jiwer", "google-genai", "boto3",
                "amazon-transcribe", "faster-whisper", "pyannote.audio", "silero-vad"):
        try:
            versions[pkg] = md.version(pkg)
        except md.PackageNotFoundError:
            versions[pkg] = None
    return versions


def system_info() -> dict:
    from app.audio.ffmpeg import ffmpeg_version
    vm = psutil.virtual_memory()
    s = get_settings()
    cuda = {"available": False}
    try:
        import torch
        cuda = {"available": torch.cuda.is_available(), "torch_cuda_version": torch.version.cuda,
                "cudnn": torch.backends.cudnn.version() if torch.cuda.is_available() else None,
                "device_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
                "torch_threads": torch.get_num_threads()}
    except Exception as e:
        cuda["error"] = str(e)
    disk = shutil.disk_usage(s.data_dir if s.data_dir.exists() else ".")
    return {
        "os": f"{platform.system()} {platform.release()} ({platform.version()})", "machine": platform.machine(),
        "hostname_hash": hex(abs(hash(platform.node())) % (1 << 32)),
        "cpu_model": _cpu_model(), "physical_cores": psutil.cpu_count(logical=False),
        "logical_cores": psutil.cpu_count(logical=True),
        "ram_total_bytes": vm.total, "ram_available_bytes": vm.available,
        "disk_total_bytes": disk.total, "disk_free_bytes": disk.free,
        "gpus": gpu_snapshot(), "cuda": cuda, "versions": _lib_versions(), "ffmpeg": ffmpeg_version(),
        "runtime": {"executable": sys.executable, "pid": os.getpid(), "wsl": "microsoft" in platform.release().lower()},
    }


def resources_snapshot() -> dict:
    vm = psutil.virtual_memory()
    with _PROC.oneshot():
        rss = _PROC.memory_info().rss
    snap = {"timestamp": time.time(), "system_cpu_percent": psutil.cpu_percent(interval=None),
            "process_cpu_percent": _PROC.cpu_percent(interval=None),
            "ram_used_bytes": vm.total - vm.available, "ram_total_bytes": vm.total, "ram_percent": vm.percent,
            "process_rss_bytes": rss, "gpus": gpu_snapshot()}
    try:
        import torch
        if torch.cuda.is_available():
            snap["torch_cuda_allocated_bytes"] = int(torch.cuda.memory_allocated())
            snap["torch_cuda_reserved_bytes"] = int(torch.cuda.memory_reserved())
    except Exception:
        pass
    return snap


class ResourceSampler:
    """Background sampler (default 0.5 s). Sampling psutil + NVML costs well under 1% of one core."""

    def __init__(self, interval: float = 0.5) -> None:
        self.interval = interval
        self.samples: list[dict] = []
        self._stop = threading.Event()
        self._t: threading.Thread | None = None
        self._cuda = False

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *exc):
        self.stop()

    def start(self) -> None:
        _PROC.cpu_percent(None)
        psutil.cpu_percent(None)
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.reset_peak_memory_stats()
                self._cuda = True
        except Exception:
            pass
        self._t = threading.Thread(target=self._run, daemon=True, name="resource-sampler")
        self._t.start()

    def _run(self) -> None:
        nv = _nvml()
        handle = nv.nvmlDeviceGetHandleByIndex(0) if nv and nv.nvmlDeviceGetCount() else None
        while not self._stop.wait(self.interval):
            s = {"t": time.time(), "proc_cpu": _PROC.cpu_percent(None), "sys_cpu": psutil.cpu_percent(None),
                 "rss": _PROC.memory_info().rss}
            if handle is not None:
                try:
                    s["gpu_util"] = nv.nvmlDeviceGetUtilizationRates(handle).gpu
                    s["gpu_mem_used"] = int(nv.nvmlDeviceGetMemoryInfo(handle).used)
                except Exception:
                    pass
            self.samples.append(s)

    def _sample(self) -> dict:
        s = {"t": time.time(), "proc_cpu": _PROC.cpu_percent(None), "sys_cpu": psutil.cpu_percent(None),
             "rss": _PROC.memory_info().rss}
        return s

    def stop(self) -> None:
        self._stop.set()
        if self._t:
            self._t.join(timeout=2)
        # Final sample: psutil cpu_percent(None) returns the average since the previous call, so for runs
        # shorter than one interval this single sample is the exact average over the whole run.
        final = self._sample()
        nv = _nvml()
        if nv and nv.nvmlDeviceGetCount():
            try:
                h = nv.nvmlDeviceGetHandleByIndex(0)
                final["gpu_util"] = nv.nvmlDeviceGetUtilizationRates(h).gpu
                final["gpu_mem_used"] = int(nv.nvmlDeviceGetMemoryInfo(h).used)
            except Exception:
                pass
        self.samples.append(final)

    def summary(self) -> dict:
        ss = self.samples
        out = {"samples": len(ss), "interval_s": self.interval, "logical_cores": psutil.cpu_count(),
               "cpu_definition": "process_cpu: 100% = 1 logical core; system_cpu: 0-100% of all cores"}
        if ss:
            pc = [s["proc_cpu"] for s in ss]
            out.update(process_cpu_avg=round(statistics.fmean(pc), 1), process_cpu_peak=round(max(pc), 1),
                       process_cpu_avg_cores=round(statistics.fmean(pc) / 100, 2),
                       system_cpu_avg=round(statistics.fmean(s["sys_cpu"] for s in ss), 1),
                       system_cpu_peak=round(max(s["sys_cpu"] for s in ss), 1),
                       rss_avg_bytes=int(statistics.fmean(s["rss"] for s in ss)),
                       rss_peak_bytes=max(s["rss"] for s in ss))
            g = [s["gpu_util"] for s in ss if "gpu_util" in s]
            if g:
                out.update(gpu_util_avg=round(statistics.fmean(g), 1), gpu_util_peak=max(g),
                           gpu_mem_used_peak_bytes=max(s["gpu_mem_used"] for s in ss if "gpu_mem_used" in s))
        else:
            out["note"] = "run shorter than one sampling interval; no samples"
        if self._cuda:
            try:
                import torch
                out["torch_cuda_peak_allocated_bytes"] = int(torch.cuda.max_memory_allocated())
            except Exception:
                pass
        return out
