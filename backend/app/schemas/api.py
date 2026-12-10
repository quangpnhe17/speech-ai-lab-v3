"""Request/response schemas (OpenAPI is generated from these)."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ErrorBody(BaseModel):
    code: str
    message: str
    details: Any = None


class ErrorEnvelope(BaseModel):
    error: ErrorBody


class SourceRef(BaseModel):
    type: Literal["upload", "recording", "dataset"]
    id: str | None = Field(None, description="upload/recording UUID")
    name: str | None = Field(None, description="dataset name (type=dataset)")
    limit: int | None = Field(None, ge=1, description="max dataset items")


class ChunkingIn(BaseModel):
    """Audio segmentation for inference ("vad" = V2 name of "adaptive", kept for old configurations)."""
    strategy: Literal["full", "fixed", "adaptive", "overlap", "silence", "silero_vad", "hybrid", "vad"] = "full"
    chunk_seconds: float = Field(10.0, gt=0.5, le=600)
    overlap_seconds: float = Field(0.0, ge=0, le=30)
    skip_silence: bool = True
    search_window_s: float | None = Field(None, gt=0, le=30)
    min_segment_s: float = Field(4.0, gt=0, le=120)
    max_segment_s: float = Field(25.0, gt=1, le=600)
    min_pause_s: float = Field(0.3, ge=0.05, le=5)
    vad_threshold: float = Field(0.5, gt=0, lt=1)


class PreprocessIn(BaseModel):
    dc_remove: bool = False
    highpass_hz: float = Field(0.0, ge=0, le=1000)
    normalize: Literal["none", "peak", "rms"] = "none"
    target_dbfs: float = Field(-20.0, ge=-60, le=-1)


class PostprocessIn(BaseModel):
    merge: Literal["concat", "timestamp", "overlap_align"] = "overlap_align"
    repair_boundaries: bool = False
    repair_max_pause_s: float = Field(0.35, ge=0, le=5)
    paragraphs: bool = True
    paragraph_pause_s: float = Field(1.5, ge=0.2, le=30)
    max_sentences: int = Field(6, ge=1, le=100)


class TranscriptionCreate(BaseModel):
    source: SourceRef
    provider: str = "parakeet-ctc-0.6b-vi"
    device: Literal["cpu", "cuda"] | None = "cpu"
    precision: Literal["fp32", "fp16", "bf16"] = "fp32"
    batch_size: int = Field(1, ge=1, le=64)
    model: str | None = None
    chunking: ChunkingIn = ChunkingIn()
    preprocessing: PreprocessIn = PreprocessIn()
    postprocessing: PostprocessIn = PostprocessIn()
    diarization: bool = False
    max_speakers: int | None = Field(None, ge=2, le=30)
    reference_text: str | None = None
    confirm_cloud: bool = Field(False, description="Must be true to send audio to a cloud provider")
    extra: dict = Field(default_factory=dict)


class JobOut(BaseModel):
    id: str
    kind: str
    status: str
    progress: dict
    created_at: str
    started_at: str | None = None
    completed_at: str | None = None
    error: dict | None = None
    result_ref: dict | None = None
    params: dict = {}


class LiveSegmentationIn(BaseModel):
    """Live / replay segmentation: when an inference chunk is closed while audio keeps arriving."""
    strategy: Literal["endpoint", "adaptive", "fixed"] = "endpoint"
    chunk_seconds: float = Field(10.0, ge=1, le=60)  # adaptive / fixed
    min_pause_s: float = Field(0.6, ge=0.15, le=5)  # endpoint: pause that closes a speech segment
    min_segment_s: float = Field(1.5, ge=0.3, le=30)
    max_segment_s: float = Field(20.0, ge=3, le=60)
    detector: Literal["energy", "silero"] = "energy"
    partials: bool = True


class BenchmarkTarget(BaseModel):
    """One pipeline configuration. Every stage is explicit so a run can be reproduced."""
    label: str | None = Field(None, max_length=80)
    provider: str
    device: Literal["cpu", "cuda"] | None = None
    precision: Literal["fp32", "fp16", "bf16"] | None = "fp32"
    model: str | None = None
    batch_size: int = Field(1, ge=1, le=64)
    chunking: ChunkingIn = ChunkingIn()
    preprocessing: PreprocessIn = PreprocessIn()
    postprocessing: PostprocessIn = PostprocessIn()
    live: LiveSegmentationIn = LiveSegmentationIn()
    extra: dict = Field(default_factory=dict)


class BenchmarkCreate(BaseModel):
    name: str | None = None
    source: SourceRef
    reference_text: str | None = None
    targets: list[BenchmarkTarget] = Field(..., min_length=1, max_length=24)
    repeats: int = Field(1, ge=1, le=50)
    warmup_runs: int = Field(0, ge=0, le=10)
    mode: Literal["sequential", "parallel", "concurrency"] = "sequential"
    concurrency: int = Field(1, ge=1, le=32)
    measure_cold_start: bool = False
    confirm_cloud: bool = False
    execution: Literal["file", "replay"] = Field("file", description="file = as fast as possible; replay = audio "
                                                 "fed at real-time pace through the live pipeline")
    replay_speed: float = Field(1.0, ge=0.5, le=4.0, description="1.0 = real time")
    allow_unverified_reference: bool = True


class ReferenceIn(BaseModel):
    reference_text: str = Field(..., min_length=1)
    item: str | None = None


class DiarizationCreate(BaseModel):
    source: SourceRef
    engine: Literal["sortformer", "pyannote", "aws-transcribe"] = "sortformer"
    device: Literal["cpu", "cuda"] = "cpu"
    transcription_id: str | None = Field(None, description="ASR result to align with speaker turns")
    asr_provider: str | None = Field("parakeet-ctc-0.6b-vi", description="run ASR if no transcription_id")
    max_speakers: int | None = Field(None, ge=2, le=30)
    confirm_cloud: bool = False


class SummaryCreate(BaseModel):
    provider: Literal["gemini", "bedrock"] = "gemini"
    model: str | None = None
    transcription_id: str | None = None
    recording_id: str | None = None
    diarization_id: str | None = None
    text: str | None = None
    extra_instructions: str | None = Field(None, max_length=2000)
    max_direct_chars: int = Field(60000, ge=2000, le=2_000_000)
    confirm_cloud: bool = False


class TTSCreate(BaseModel):
    text: str = Field(..., min_length=1, max_length=3000)
    voice_id: str
    engine: Literal["standard", "neural", "long-form", "generative"] = "standard"
    output_format: Literal["mp3", "ogg_vorbis"] = "mp3"
    confirm_cloud: bool = False


class CostScenario(BaseModel):
    audio_hours_per_month: float = Field(100, ge=0)
    concurrent_recordings: int = Field(1, ge=1)
    sessions_per_month: int | None = Field(None, ge=1)
    server_cost_per_month: float | None = Field(None, ge=0)
    ops_cost_per_month: float | None = Field(None, ge=0)
    region: str | None = None
    cloud_unit_prices: dict[str, float | None] = Field(default_factory=dict, description="override USD per audio hour")
    measured_rtf: dict[str, float] = Field(default_factory=dict)


class RuntimeSettings(BaseModel):
    """Non-secret UI preferences (stored in data/settings.json)."""
    default_provider: str = "parakeet-ctc-0.6b-vi"
    default_device: Literal["cpu", "cuda"] = "cpu"
    sample_rate: int = 16000
    live_chunk_seconds: float = Field(10.0, gt=1, le=60)
    live_partials: bool = True
    max_concurrency: int = Field(1, ge=1, le=32)
    api_base_url: str = ""
    aws_region: str | None = None
    benchmark_repeats: int = Field(3, ge=1, le=50)
    benchmark_warmup_runs: int = Field(1, ge=0, le=10)
    storage_retention_days: int | None = Field(None, ge=1)
    cost_server_per_month: float | None = None
    cost_ops_per_month: float | None = None
    cost_audio_hours_per_month: float = 100
