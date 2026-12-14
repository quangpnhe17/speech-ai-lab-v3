"""Provider registry: single instance per provider, lazy model loading (nothing loaded at startup).

Adding a provider = implement ``STTProvider`` and add it to ``_build_stt`` - no pipeline changes.
"""
from __future__ import annotations

from functools import lru_cache

from app.core.errors import NotFoundError
from app.providers.stt.base import STTProvider


@lru_cache
def _build_stt() -> dict[str, STTProvider]:
    from app.providers.stt.aws_transcribe import AwsTranscribeBatchProvider, AwsTranscribeStreamingProvider
    from app.providers.stt.azure_speech import AzureSpeechProvider
    from app.providers.stt.gemini import GeminiProvider
    from app.providers.stt.gemini_live import GeminiLiveProvider
    from app.providers.stt.gipformer_rnnt import GipformerRnntProvider
    from app.providers.stt.openai_placeholder import OpenAIPlaceholderProvider
    from app.providers.stt.parakeet import ParakeetProvider
    from app.providers.stt.parakeet_onnx import ParakeetOnnxProvider
    from app.providers.stt.whisper import FasterWhisperProvider, PhoWhisperProvider
    providers: list[STTProvider] = [ParakeetOnnxProvider(), GipformerRnntProvider(), ParakeetProvider(),
                                    GeminiProvider(), GeminiLiveProvider(), OpenAIPlaceholderProvider(),
                                    AzureSpeechProvider(), AwsTranscribeBatchProvider(),
                                    AwsTranscribeStreamingProvider(), FasterWhisperProvider(), PhoWhisperProvider()]
    return {p.id: p for p in providers}


def stt_providers() -> dict[str, STTProvider]:
    return _build_stt()


def get_stt(provider_id: str) -> STTProvider:
    p = _build_stt().get(provider_id)
    if not p:
        raise NotFoundError(f"Unknown STT provider '{provider_id}'. Available: {list(_build_stt())}")
    return p


def local_models() -> list:
    """Providers with a manageable local model lifecycle (download/load/unload)."""
    from app.providers.diarization.sortformer import SortformerDiarizer
    from app.core.config import get_settings
    out = [p for p in _build_stt().values() if p.provider_type == "local"]
    if get_settings().enable_deferred_features:  # diarization is deferred in V3
        out.append(sortformer())
    return out


@lru_cache
def sortformer():
    from app.providers.diarization.sortformer import SortformerDiarizer
    return SortformerDiarizer()


@lru_cache
def pyannote():
    from app.providers.diarization.pyannote_diarizer import PyannoteDiarizer
    return PyannoteDiarizer()


def make_room_on_gpu(requester) -> list[str]:
    """Exclusive-GPU policy (LOCAL_GPU_EXCLUSIVE=true, default): before a local model is loaded on CUDA,
    unload every other local model resident on CUDA. Prevents several models filling a small GPU
    (4 GB laptop: Parakeet + PhoWhisper + Sortformer = 3.9 GB) which causes OOM or silent WDDM paging
    that distorts benchmark timings. Returns ids of unloaded models."""
    from app.core.config import get_settings
    if not get_settings().local_gpu_exclusive:
        return []
    unloaded = []
    for m in local_models():
        if m is requester:
            continue
        if getattr(m, "_model", None) is not None and getattr(m, "_device", None) == "cuda":
            m.unload()
            unloaded.append(m.id)
    return unloaded
