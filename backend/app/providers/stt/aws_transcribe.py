"""Amazon Transcribe: batch (S3 + job polling) and streaming (official amazon-transcribe SDK).

Batch flow: upload normalized WAV to ``s3://{AWS_S3_BUCKET}/{AWS_S3_PREFIX}{uuid}/input.wav`` ->
StartTranscriptionJob (unique name ``sabl-{uuid}``, vi-VN, optional speaker labels) -> poll ->
read JSON from our own output key -> optional cleanup (deletes ONLY the objects/job this lab created).

Streaming flow (``AwsTranscribeStreamingProvider``): HTTP/2 event stream through the official SDK.
Used by live sessions as true streaming, and by benchmarks as *simulated real-time replay* of a file.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from pathlib import Path

import numpy as np

from app.audio.io import float_to_wav_bytes, pcm16_bytes
from app.core.config import get_settings
from app.core.errors import AppError, ProviderNotConfiguredError
from app.providers import aws_common
from app.providers.stt.base import Capabilities, CancelToken, STTOptions, STTProvider, STTResult

log = logging.getLogger(__name__)
LANGUAGE_CODE = "vi-VN"


def parse_transcribe_json(data: dict) -> tuple[str, list[dict], list[dict]]:
    """Parse Amazon Transcribe batch output JSON into (text, words, segments)."""
    results = data.get("results", {})
    transcripts = results.get("transcripts") or [{}]
    text = transcripts[0].get("transcript", "")
    words: list[dict] = []
    for it in results.get("items", []):
        alt = (it.get("alternatives") or [{}])[0]
        content = alt.get("content", "")
        if it.get("type") == "punctuation":
            if words:
                words[-1]["word"] += content
            continue
        w = {"word": content, "start": float(it.get("start_time", 0)), "end": float(it.get("end_time", 0)),
             "confidence": float(alt.get("confidence", 0) or 0)}
        if it.get("speaker_label"):
            w["speaker"] = it["speaker_label"]
        words.append(w)
    segments: list[dict] = []
    for seg in results.get("audio_segments", []) or []:
        segments.append({"start": float(seg.get("start_time", 0)), "end": float(seg.get("end_time", 0)),
                         "text": seg.get("transcript", ""), **({"speaker": seg["speaker_label"]}
                                                                 if seg.get("speaker_label") else {})})
    if not segments and words:
        segments = group_words_into_turns(words)
    return text, words, segments


def group_words_into_turns(words: list[dict], max_gap: float = 1.5) -> list[dict]:
    segs: list[dict] = []
    for w in words:
        spk = w.get("speaker")
        if segs and segs[-1].get("speaker") == spk and w["start"] - segs[-1]["end"] <= max_gap:
            segs[-1]["end"] = w["end"]
            segs[-1]["text"] += " " + w["word"]
        else:
            segs.append({"start": w["start"], "end": w["end"], "text": w["word"], **({"speaker": spk} if spk else {})})
    return segs


class AwsTranscribeBatchProvider(STTProvider):
    id = "aws-transcribe-batch"
    name = "Amazon Transcribe (batch)"
    vendor = "Amazon Web Services"
    provider_type = "cloud"
    model_name = "amazon-transcribe"
    model_version = "managed service (version not exposed)"
    license = "AWS Service Terms"
    docs_url = "https://docs.aws.amazon.com/transcribe/latest/dg/batch-med-transcription.html"

    def __init__(self) -> None:
        self.capabilities = Capabilities(
            batch=True, native_streaming=False, timestamps=True, word_timestamps=True, diarization=True,
            punctuation=True, notes="Requires an S3 bucket you own (AWS_S3_BUCKET). Latency includes job "
                                    "queueing + S3 transfer; not suitable for live use.")
        self.capabilities.max_request_seconds = 4 * 3600

    def is_configured(self) -> tuple[bool, str]:
        ok, reason = aws_common.credentials_status()
        if not ok:
            return ok, reason
        if not get_settings().aws_s3_bucket:
            return False, "AWS_S3_BUCKET not set (batch jobs read input from S3)"
        return True, reason

    def status(self) -> dict:
        ok, reason = self.is_configured()
        return {"configured": ok, "reason": reason, "loaded": None, "device": "cloud",
                "region": get_settings().aws_region}

    def health_check(self) -> dict:
        ok, reason = self.is_configured()
        if not ok:
            return {"ok": False, "detail": reason}
        try:
            ident = aws_common.caller_identity()
            aws_common.client("transcribe").list_transcription_jobs(MaxResults=1)
            aws_common.client("s3").head_bucket(Bucket=get_settings().aws_s3_bucket)
            return {"ok": True, "detail": "STS, Transcribe and S3 bucket reachable", "identity": ident}
        except Exception as e:
            return {"ok": False, "detail": f"{type(e).__name__}: {str(e)[:300]}"}

    def transcribe(self, audio: np.ndarray, sr: int, options: STTOptions,
                   cancel: CancelToken | None = None) -> STTResult:
        return self._run(float_to_wav_bytes(audio, sr), len(audio) / sr, sr, options, cancel)

    def transcribe_file(self, wav_path: Path, options: STTOptions,
                        cancel: CancelToken | None = None) -> STTResult | None:
        import soundfile as sf
        info = sf.info(str(wav_path))
        return self._run(wav_path.read_bytes(), info.duration, info.samplerate, options, cancel)

    def _run(self, wav: bytes, duration: float, sr: int, options: STTOptions,
             cancel: CancelToken | None) -> STTResult:
        s = get_settings()
        if not s.aws_s3_bucket:
            raise ProviderNotConfiguredError("AWS_S3_BUCKET not set")
        s3, tr = aws_common.client("s3"), aws_common.client("transcribe")
        run_id = str(uuid.uuid4())
        job_name = f"sabl-{run_id}"
        prefix = f"{s.aws_s3_prefix.rstrip('/')}/{run_id}"
        in_key, out_key = f"{prefix}/input.wav", f"{prefix}/output.json"
        t0 = time.perf_counter()
        calls = 0
        timings = {}
        try:
            s3.put_object(Bucket=s.aws_s3_bucket, Key=in_key, Body=wav, ContentType="audio/wav")
            calls += 1
            timings["upload_s"] = round(time.perf_counter() - t0, 3)
            settings = {}
            if options.diarization:
                settings = {"ShowSpeakerLabels": True, "MaxSpeakerLabels": int(options.max_speakers or 4)}
            vocab = options.extra.get("vocabulary_name")
            if vocab:
                settings["VocabularyName"] = vocab
            kwargs = dict(TranscriptionJobName=job_name, LanguageCode=LANGUAGE_CODE,
                          Media={"MediaFileUri": f"s3://{s.aws_s3_bucket}/{in_key}"}, MediaFormat="wav",
                          MediaSampleRateHertz=sr, OutputBucketName=s.aws_s3_bucket, OutputKey=out_key,
                          Tags=[{"Key": "created-by", "Value": "speech-ai-benchmark-lab"}])
            if settings:
                kwargs["Settings"] = settings
            tr.start_transcription_job(**kwargs)
            calls += 1
            t_submit = time.perf_counter()
            delay = 1.0
            while True:
                if cancel and cancel.cancelled:
                    raise AppError("Cancelled while waiting for Transcribe job", code="cancelled", status_code=409)
                job = tr.get_transcription_job(TranscriptionJobName=job_name)["TranscriptionJob"]
                calls += 1
                st = job["TranscriptionJobStatus"]
                if st == "COMPLETED":
                    break
                if st == "FAILED":
                    raise AppError(f"Transcribe job failed: {job.get('FailureReason')}", code="provider_error",
                                   status_code=502)
                time.sleep(delay)
                delay = min(delay * 1.5, 5.0)
            timings["job_s"] = round(time.perf_counter() - t_submit, 3)
            data = json.loads(s3.get_object(Bucket=s.aws_s3_bucket, Key=out_key)["Body"].read())
            calls += 1
        finally:
            if s.aws_cleanup:
                calls += self._cleanup(s3, tr, s.aws_s3_bucket, [in_key, out_key], job_name)
        text, words, segments = parse_transcribe_json(data)
        return STTResult(text=text, words=words, segments=segments, model="amazon-transcribe/" + LANGUAGE_CODE,
                         device="cloud", inference_s=time.perf_counter() - t0,
                         usage={"api_calls": calls, "audio_seconds": round(duration, 3),
                                "billed_seconds": float(np.ceil(duration)), "job_name": job_name,
                                **timings})

    @staticmethod
    def _cleanup(s3, tr, bucket: str, keys: list[str], job_name: str) -> int:
        calls = 0
        for k in keys:  # only keys under our own unique prefix
            try:
                s3.delete_object(Bucket=bucket, Key=k)
                calls += 1
            except Exception:
                log.warning("cleanup: could not delete s3://%s/%s", bucket, k)
        try:
            tr.delete_transcription_job(TranscriptionJobName=job_name)
            calls += 1
        except Exception:
            pass
        return calls


class AwsTranscribeStreamingProvider(STTProvider):
    id = "aws-transcribe-streaming"
    name = "Amazon Transcribe (streaming)"
    vendor = "Amazon Web Services"
    provider_type = "cloud"
    model_name = "amazon-transcribe-streaming"
    model_version = "managed service (version not exposed)"
    license = "AWS Service Terms"
    docs_url = "https://docs.aws.amazon.com/transcribe/latest/dg/streaming.html"

    def __init__(self) -> None:
        self.capabilities = Capabilities(
            batch=False, native_streaming=True, timestamps=True, word_timestamps=True, punctuation=True,
            notes="True streaming over HTTP/2 (amazon-transcribe SDK). File benchmarks replay audio in "
                  "simulated real time, so processing time >= audio duration by design.")

    def is_configured(self) -> tuple[bool, str]:
        try:
            import amazon_transcribe  # noqa: F401
        except ImportError:
            return False, "amazon-transcribe SDK not installed"
        return aws_common.credentials_status()

    def status(self) -> dict:
        ok, reason = self.is_configured()
        return {"configured": ok, "reason": reason, "loaded": None, "device": "cloud",
                "region": get_settings().aws_region}

    def health_check(self) -> dict:
        ok, reason = self.is_configured()
        if not ok:
            return {"ok": False, "detail": reason}
        try:
            return {"ok": True, "detail": "credentials valid", "identity": aws_common.caller_identity()}
        except Exception as e:
            return {"ok": False, "detail": f"{type(e).__name__}: {str(e)[:300]}"}

    def transcribe(self, audio: np.ndarray, sr: int, options: STTOptions,
                   cancel: CancelToken | None = None) -> STTResult:
        """Simulated real-time replay of a clip through a real streaming session."""
        realtime = options.extra.get("realtime_factor", 1.0)
        return asyncio.run(self._replay(audio, sr, realtime, cancel))

    async def _replay(self, audio: np.ndarray, sr: int, realtime: float, cancel: CancelToken | None) -> STTResult:
        session = AwsStreamingSession(sr)
        t0 = time.perf_counter()
        first_partial = None
        await session.start()
        chunk = int(sr * 0.1)
        data = pcm16_bytes(audio)
        for i in range(0, len(data), chunk * 2):
            if cancel and cancel.cancelled:
                break
            await session.send(data[i:i + chunk * 2])
            if realtime > 0:
                await asyncio.sleep(0.1 / realtime)
            if first_partial is None and session.first_event_at:
                first_partial = session.first_event_at - t0
        await session.finish()
        text = " ".join(s["text"] for s in session.final_segments)
        return STTResult(text=text, words=session.words, segments=session.final_segments,
                         model="amazon-transcribe-streaming/" + LANGUAGE_CODE, device="cloud",
                         inference_s=time.perf_counter() - t0,
                         usage={"api_calls": 1, "audio_seconds": round(len(audio) / sr, 3),
                                "billed_seconds": float(np.ceil(len(audio) / sr)),
                                "time_to_first_partial_s": round(first_partial, 3) if first_partial else None,
                                "mode": "simulated_realtime_replay"})


class AwsStreamingSession:
    """Async wrapper around one Amazon Transcribe streaming request. Events are delivered to
    ``on_event(kind, payload)`` where kind is "partial" or "final"."""

    def __init__(self, sr: int, on_event=None) -> None:
        self.sr = sr
        self.on_event = on_event
        self.final_segments: list[dict] = []
        self.words: list[dict] = []
        self.first_event_at: float | None = None
        self._stream = None
        self._reader: asyncio.Task | None = None

    async def start(self) -> None:
        from amazon_transcribe.client import TranscribeStreamingClient
        ok, reason = aws_common.credentials_status()
        if not ok:
            raise ProviderNotConfiguredError(reason)
        client = TranscribeStreamingClient(region=get_settings().aws_region,
                                           credential_resolver=_BotoCredentialResolver())
        self._stream = await client.start_stream_transcription(
            language_code=LANGUAGE_CODE, media_sample_rate_hz=self.sr, media_encoding="pcm")
        self._reader = asyncio.create_task(self._read())

    async def send(self, pcm: bytes) -> None:
        await self._stream.input_stream.send_audio_event(audio_chunk=pcm)

    async def finish(self) -> None:
        if self._stream:
            await self._stream.input_stream.end_stream()
        if self._reader:
            await self._reader

    async def _read(self) -> None:
        async for event in self._stream.output_stream:
            for res in getattr(event.transcript, "results", []) or []:
                if not res.alternatives:
                    continue
                alt = res.alternatives[0]
                if self.first_event_at is None:
                    self.first_event_at = time.perf_counter()
                seg = {"start": float(res.start_time), "end": float(res.end_time), "text": alt.transcript}
                if res.is_partial:
                    kind = "partial"
                else:
                    kind = "final"
                    self.final_segments.append(seg)
                    for it in alt.items or []:
                        if it.item_type == "pronunciation":
                            self.words.append({"word": it.content, "start": float(it.start_time),
                                               "end": float(it.end_time)})
                if self.on_event:
                    r = self.on_event(kind, seg)
                    if asyncio.iscoroutine(r):
                        await r


class _BotoCredentialResolver:
    """Bridge the boto3 credential provider chain (incl. AWS_PROFILE / SSO) into the awscrt-based SDK."""

    async def get_credentials(self):
        from amazon_transcribe.auth import Credentials
        c = aws_common.session().get_credentials().get_frozen_credentials()
        return Credentials(access_key_id=c.access_key, secret_access_key=c.secret_key, session_token=c.token)
