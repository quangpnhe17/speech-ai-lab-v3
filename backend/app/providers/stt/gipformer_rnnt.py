"""Gipformer 1.5 68M RNN-T Vietnamese on sherpa-onnx (no PyTorch at inference time).

Model repository: https://huggingface.co/g-group-ai-lab/gipformer1.5-68M-rnnt
Architecture: Zipformer Transducer (68M parameters), int8 quantized ONNX via sherpa-onnx.
"""
from __future__ import annotations

import importlib.util
import logging
import os
import threading
import time
from pathlib import Path

import numpy as np

from app.audio.chunking import Chunk, merge_chunk_words, plan_vad
from app.core.config import get_settings
from app.core.errors import AppError, ProviderUnavailableError
from app.providers.stt.base import Capabilities, CancelToken, STTOptions, STTProvider, STTResult

log = logging.getLogger(__name__)

HF_REPO_ID = "g-group-ai-lab/gipformer1.5-68M-rnnt"
MODEL_SUBDIR = Path("g-group-ai-lab__gipformer1.5-68M-rnnt")
REQUIRED = ("encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt")


def model_dir() -> Path:
    return Path(get_settings().models_dir) / MODEL_SUBDIR


class GipformerRnntProvider(STTProvider):
    id = "gipformer1.5-68m-rnnt"
    name = "Gipformer 1.5 68M RNN-T (ONNX)"
    vendor = "G-Group AI Lab (self-hosted)"
    provider_type = "local"
    model_name = HF_REPO_ID
    model_version = "1.5-68M-int8-onnx"
    license = "MIT"
    docs_url = f"https://huggingface.co/{HF_REPO_ID}"

    def __init__(self) -> None:
        self.capabilities = Capabilities(
            batch=True,
            native_streaming=False,
            buffered_streaming=True,
            timestamps=True,
            word_timestamps=True,
            diarization=False,
            punctuation=False,
            cpu=True,
            gpu=self._ort_cuda_available(),
            precisions=["int8"],
            notes="Zipformer RNN-T 68M (sherpa-onnx int8). Chunk-based / buffered inference.",
        )
        self._recognizer = None
        self._device: str | None = None
        self._load_lock = threading.Lock()
        self.metrics: dict = {"load_s": None, "last_load_at": None}

    @staticmethod
    def _ort_cuda_available() -> bool:
        try:
            import onnxruntime as ort
            return "CUDAExecutionProvider" in ort.get_available_providers()
        except Exception:  # noqa: BLE001
            return False

    def is_configured(self) -> tuple[bool, str]:
        if importlib.util.find_spec("sherpa_onnx") is None:
            return False, "sherpa-onnx chưa được cài đặt (pip install sherpa-onnx)"
        d = model_dir()
        missing = [f for f in REQUIRED if not (d / f).exists()]
        if missing:
            return False, f"Chưa tải trọng số Gipformer ({', '.join(missing)}). Bấm Tải mô hình để tải từ HuggingFace."
        return True, "Gipformer ONNX model files present"

    def status(self) -> dict:
        ok, reason = self.is_configured()
        return {
            "configured": ok,
            "reason": reason,
            "downloaded": ok,
            "loaded": self._recognizer is not None,
            "device": self._device,
            "runtime": "sherpa-onnx",
            **self.metrics,
        }

    def health_check(self) -> dict:
        ok, reason = self.is_configured()
        return {"ok": ok, "detail": reason, "loaded": self._recognizer is not None, "device": self._device}

    def download(self) -> dict:
        from huggingface_hub import hf_hub_download

        d = model_dir()
        d.mkdir(parents=True, exist_ok=True)
        files = (*REQUIRED, "bpe.model")
        for fn in files:
            hf_hub_download(HF_REPO_ID, fn, local_dir=str(d))
        return {"downloaded": True, "path": str(d), "files": list(files)}

    def _normalize_device(self, device: str | None) -> str:
        d = (device or "cpu").lower()
        if d in ("gpu", "cuda", "cuda:0"):
            if not self._ort_cuda_available():
                raise ProviderUnavailableError("CUDA requested but onnxruntime-gpu (CUDAExecutionProvider) is not installed")
            return "cuda"
        if d != "cpu":
            raise AppError(f"Unknown device {device}")
        return "cpu"

    def ensure_loaded(self, device: str | None) -> tuple[bool, float]:
        target = self._normalize_device(device or self._device or "cpu")
        if self._recognizer is not None and self._device == target:
            return False, 0.0
        with self._load_lock:
            if self._recognizer is not None and self._device == target:
                return False, 0.0
            ok, reason = self.is_configured()
            if not ok:
                raise ProviderUnavailableError(reason)
            import sherpa_onnx

            t0 = time.perf_counter()
            d = model_dir()
            n_threads = int(os.environ.get("ONNX_NUM_THREADS", "4") or 4)
            self._recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(
                encoder=str(d / "encoder.int8.onnx"),
                decoder=str(d / "decoder.int8.onnx"),
                joiner=str(d / "joiner.int8.onnx"),
                tokens=str(d / "tokens.txt"),
                num_threads=n_threads,
                provider=target,
                decoding_method="greedy_search",
            )
            self._device = target
            dt = time.perf_counter() - t0
            self.metrics.update(load_s=round(dt, 2), last_load_at=time.time())
            log.info("gipformer1.5-68m-rnnt loaded on %s in %.1fs", target, dt)
            return True, dt

    def load(self, device: str | None = None) -> dict:
        _, dt = self.ensure_loaded(device)
        return {"device": self._device, "load_s": round(dt, 2)}

    def unload(self) -> dict:
        with self._load_lock:
            was = self._recognizer is not None
            self._recognizer = None
            self._device = None
            return {"unloaded": was}

    def _decode_clip(self, clip: np.ndarray, sr: int, want_words: bool) -> dict:
        if len(clip) < int(0.05 * sr):
            return {"text": "", "words": [], "segments": []}
        stream = self._recognizer.create_stream()
        stream.accept_waveform(sr, clip)
        self._recognizer.decode_stream(stream)
        res = stream.result
        text = (res.text or "").strip()
        words: list[dict] = []
        if want_words and res.tokens and res.timestamps:
            cur_word = ""
            cur_start: float | None = None
            cur_end = 0.0
            for idx, (tok, ts) in enumerate(zip(res.tokens, res.timestamps)):
                next_ts = res.timestamps[idx + 1] if idx + 1 < len(res.timestamps) else ts + 0.08
                if tok.startswith(" ") and cur_word:
                    words.append({"word": cur_word.strip(), "start": round(cur_start or 0.0, 3), "end": round(cur_end, 3)})
                    cur_word = tok
                    cur_start = float(ts)
                    cur_end = float(next_ts)
                else:
                    if cur_start is None:
                        cur_start = float(ts)
                    cur_word += tok
                    cur_end = float(next_ts)
            if cur_word.strip():
                words.append({"word": cur_word.strip(), "start": round(cur_start or 0.0, 3), "end": round(cur_end, 3)})
        segments = (
            [{"start": words[0]["start"], "end": words[-1]["end"], "text": text}]
            if text and words
            else ([{"start": 0.0, "end": round(len(clip) / sr, 3), "text": text}] if text else [])
        )
        return {"text": text, "words": words, "segments": segments}

    def transcribe(
        self,
        audio: np.ndarray,
        sr: int,
        options: STTOptions,
        cancel: CancelToken | None = None,
    ) -> STTResult:
        if sr != 16000:
            raise AppError(f"Gipformer expects 16 kHz audio, got {sr} Hz (resample first)", code="bad_sample_rate")
        self.ensure_loaded(options.device)
        chunk_s = get_settings().parakeet_chunk_seconds
        duration = len(audio) / sr
        x = np.asarray(audio, dtype=np.float32)
        t0 = time.perf_counter()
        if duration <= chunk_s * 1.2:
            res = self._decode_clip(x, sr, options.timestamps)
            text, words, segments = res["text"], res["words"], res["segments"]
        else:
            plan = plan_vad(x, sr, target_s=chunk_s)
            results: list[tuple[Chunk, dict]] = []
            for c in plan:
                if cancel:
                    cancel.raise_if_cancelled()
                results.append((c, self._decode_clip(x[int(c.start_s * sr):int(c.end_s * sr)], sr, options.timestamps)))
            text, words, segments = merge_chunk_words(results)
        return STTResult(
            text=text,
            words=words,
            segments=segments,
            model=self.model_name,
            device=self._device,
            inference_s=time.perf_counter() - t0,
            usage={"api_calls": 0, "audio_seconds": round(duration, 3), "precision": "int8", "runtime": "sherpa-onnx"},
        )
