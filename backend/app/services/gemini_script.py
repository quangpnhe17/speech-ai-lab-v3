"""Gemini Script Studio: FFmpeg audio cleaning + silence-aware chunking + Structured JSON Output.

Implements the 3-part pipeline:
1. FFmpeg preprocessing: highpass=80Hz, lowpass=8000Hz, dynaudnorm=f=150:g=15, mono 24kHz MP3 64kbps.
2. Silence-based chunking (silencedetect) for long files (>15 min default) into 5-10 min chunks.
3. Gemini Structured Output (JSON Schema) with temperature=0.1, punctuation/pause rules,
   and speaker/topic context carry-over between chunks.
"""
from __future__ import annotations

import json
import logging
import re
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from app.audio.ffmpeg import _NO_WINDOW, _ffmpeg, probe
from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError, ProviderNotConfiguredError
from app.db.database import get_conn
from app.providers.stt.gemini import INLINE_LIMIT_BYTES, _client, call_with_retry, usage_from_response

log = logging.getLogger(__name__)


class ScriptSegment(BaseModel):
    start_time: str = Field(description="Mốc thời gian bắt đầu dạng MM:SS (hoặc HH:MM:SS)")
    end_time: str = Field(description="Mốc thời gian kết thúc dạng MM:SS (hoặc HH:MM:SS)")
    speaker: str = Field(description="Nhãn người nói, ví dụ: Giáo viên, Học sinh 1, Người nói 1")
    text: str = Field(description="Nội dung lời nói đã ngắt nghỉ tự nhiên, dùng '...' cho chỗ ngập ngừng")


class ScriptChunkResponse(BaseModel):
    topic: str = Field(description="Chủ đề ngắn gọn đang bàn luận trong đoạn này")
    speakers: list[str] = Field(description="Danh sách các người nói xuất hiện (kèm mô tả ngắn nếu nhận ra, vd: 'Giáo viên (nữ)')")
    segments: list[ScriptSegment] = Field(description="Danh sách các lượt nói theo thứ tự thời gian")


def _script_root() -> Path:
    d = Path(get_settings().data_dir) / "gemini_script"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _run_dir(run_id: str) -> Path:
    d = _script_root() / run_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_cleaned_audio_path(run_id: str) -> Path:
    p = _script_root() / run_id / "cleaned.mp3"
    if not p.exists():
        raise NotFoundError(f"Không tìm thấy file âm thanh đã xử lý cho phiên '{run_id}'.")
    return p


def _resolve_sample_path(audio_sample_id: str) -> tuple[Path, str]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT filename, original_path, normalized_path FROM audio_samples WHERE id = ?",
            (audio_sample_id,),
        ).fetchone()
    if not row:
        raise NotFoundError(f"Không tìm thấy mẫu âm thanh '{audio_sample_id}'.")
    for cand in (row["original_path"], row["normalized_path"]):
        if cand and Path(cand).exists():
            return Path(cand), row["filename"]
    raise NotFoundError(f"File âm thanh gốc của '{row['filename']}' không tồn tại trên đĩa.")


def format_mmss(seconds: float) -> str:
    sec = max(0, int(round(seconds)))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def parse_mmss(ts: str) -> float | None:
    parts = [p.strip() for p in (ts or "").split(":")]
    try:
        if len(parts) == 2:
            return int(parts[0]) * 60 + float(parts[1])
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    except ValueError:
        return None
    return None


def _detect_silences_ffmpeg(audio_path: Path, noise_db: int = -32, min_silence_s: float = 0.6) -> list[tuple[float, float]]:
    """Run FFmpeg silencedetect and return list of (silence_start, silence_end)."""
    cmd = [
        _ffmpeg(), "-hide_banner", "-i", str(audio_path),
        "-af", f"silencedetect=noise={noise_db}dB:d={min_silence_s}",
        "-f", "null", "-",
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300, creationflags=_NO_WINDOW,
                       encoding="utf-8", errors="replace")
    silences: list[tuple[float, float]] = []
    cur_start: float | None = None
    for line in (r.stderr or "").splitlines():
        m_start = re.search(r"silence_start:\s*([0-9.]+)", line)
        if m_start:
            cur_start = float(m_start.group(1))
        m_end = re.search(r"silence_end:\s*([0-9.]+)", line)
        if m_end and cur_start is not None:
            silences.append((cur_start, float(m_end.group(1))))
            cur_start = None
    return silences


def plan_silence_chunks(
    audio_path: Path,
    duration_s: float,
    chunk_threshold_s: float = 900.0,
    target_chunk_s: float = 480.0,
) -> list[dict[str, Any]]:
    """Split long audio at silence midpoints so words are never cut mid-utterance."""
    if duration_s <= chunk_threshold_s or target_chunk_s <= 0:
        return [{
            "index": 0,
            "start_s": 0.0,
            "end_s": round(duration_s, 3),
            "start_mmss": format_mmss(0.0),
            "end_mmss": format_mmss(duration_s),
            "cut_reason": "single_file",
        }]

    silences = _detect_silences_ffmpeg(audio_path)
    midpoints = [(s + e) / 2.0 for s, e in silences]

    chunks: list[dict[str, Any]] = []
    cur = 0.0
    idx = 0
    min_len = max(30.0, target_chunk_s * 0.65)
    max_len = target_chunk_s * 1.25

    while cur < duration_s - 1.0:
        if duration_s - cur <= max_len:
            chunks.append({
                "index": idx,
                "start_s": round(cur, 3),
                "end_s": round(duration_s, 3),
                "start_mmss": format_mmss(cur),
                "end_mmss": format_mmss(duration_s),
                "cut_reason": "end",
            })
            break
        ideal = cur + target_chunk_s
        candidates = [m for m in midpoints if (cur + min_len) <= m <= (cur + max_len)]
        if candidates:
            cut = min(candidates, key=lambda m: abs(m - ideal))
            reason = "silence"
        else:
            cut = min(duration_s, ideal)
            reason = "fallback_max_duration"
        chunks.append({
            "index": idx,
            "start_s": round(cur, 3),
            "end_s": round(cut, 3),
            "start_mmss": format_mmss(cur),
            "end_mmss": format_mmss(cut),
            "cut_reason": reason,
        })
        cur = cut
        idx += 1

    return chunks


def preprocess_audio(
    audio_sample_id: str,
    *,
    enable_ffmpeg: bool = True,
    highpass_hz: int = 80,
    lowpass_hz: int = 8000,
    dynaudnorm_f: int = 150,
    dynaudnorm_g: int = 15,
    sample_rate: int = 24000,
    bitrate_kbps: int = 64,
    chunk_threshold_s: float = 900.0,
    target_chunk_s: float = 480.0,
    run_id: str | None = None,
) -> dict[str, Any]:
    """Run FFmpeg voice-band cleaning + dynaudnorm + mono MP3 + silence chunk planning."""
    src_path, filename = _resolve_sample_path(audio_sample_id)
    rid = run_id or str(uuid.uuid4())
    out_dir = _run_dir(rid)
    dst_path = out_dir / "cleaned.mp3"

    orig_info = probe(src_path)
    t0 = time.perf_counter()

    af_parts: list[str] = []
    if enable_ffmpeg:
        if highpass_hz > 0:
            af_parts.append(f"highpass=f={highpass_hz}")
        if lowpass_hz > 0:
            af_parts.append(f"lowpass=f={lowpass_hz}")
        if dynaudnorm_f > 0 and dynaudnorm_g > 0:
            # dynaudnorm g must be odd (3..301)
            g = dynaudnorm_g if dynaudnorm_g % 2 == 1 else dynaudnorm_g + 1
            af_parts.append(f"dynaudnorm=f={dynaudnorm_f}:g={g}")

    af_str = ",".join(af_parts)
    cmd = [_ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-i", str(src_path), "-vn"]
    if af_str:
        cmd.extend(["-af", af_str])
    cmd.extend(["-ac", "1", "-ar", str(sample_rate), "-b:a", f"{bitrate_kbps}k", str(dst_path)])

    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600, creationflags=_NO_WINDOW,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0 or not dst_path.exists():
        raise AppError(f"FFmpeg xử lý âm thanh thất bại: {r.stderr.strip()[:300]}", code="ffmpeg_error")

    elapsed_s = round(time.perf_counter() - t0, 2)
    clean_info = probe(dst_path)
    chunks = plan_silence_chunks(
        dst_path,
        clean_info.duration_s,
        chunk_threshold_s=chunk_threshold_s,
        target_chunk_s=target_chunk_s,
    )

    display_cmd = (
        f'ffmpeg -i "{filename}" '
        + (f'-af "{af_str}" ' if af_str else "")
        + f"-ac 1 -ar {sample_rate} -b:a {bitrate_kbps}k output_sach.mp3"
    )

    meta = {
        "run_id": rid,
        "audio_sample_id": audio_sample_id,
        "filename": filename,
        "original_size_bytes": orig_info.size_bytes,
        "cleaned_size_bytes": clean_info.size_bytes,
        "duration_s": clean_info.duration_s,
        "sample_rate": sample_rate,
        "bitrate_kbps": bitrate_kbps,
        "af_filter": af_str,
        "ffmpeg_cmd": display_cmd,
        "elapsed_s": elapsed_s,
        "chunks": chunks,
        "cleaned_audio_url": f"/api/v3/gemini-script/{rid}/audio",
        "original_audio_url": f"/api/v3/audio/{audio_sample_id}/stream",
    }
    (out_dir / "preprocess.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def _extract_chunk_mp3(src_mp3: Path, dst_mp3: Path, start_s: float, end_s: float) -> Path:
    cmd = [
        _ffmpeg(), "-hide_banner", "-loglevel", "error", "-y",
        "-ss", f"{start_s:.3f}", "-to", f"{end_s:.3f}",
        "-i", str(src_mp3),
        "-c", "copy", str(dst_mp3),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120, creationflags=_NO_WINDOW,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0 or not dst_mp3.exists():
        # fallback to fast re-encode if stream copy fails
        cmd2 = [
            _ffmpeg(), "-hide_banner", "-loglevel", "error", "-y",
            "-ss", f"{start_s:.3f}", "-to", f"{end_s:.3f}",
            "-i", str(src_mp3),
            "-ac", "1", "-b:a", "64k", str(dst_mp3),
        ]
        subprocess.run(cmd2, capture_output=True, text=True, timeout=180, creationflags=_NO_WINDOW, check=True)
    return dst_mp3


def _build_prompt(
    *,
    chunk_index: int,
    start_s: float,
    prev_speakers: list[str],
    prev_topic: str,
    context_hint: str,
) -> str:
    lines = [
        "Bạn là chuyên gia bóc băng (transcription) tiếng Việt chuyên nghiệp theo dạng kịch bản (script).",
        "Hãy nghe kỹ đoạn âm thanh và trả về JSON đúng theo schema yêu cầu với các quy tắc BẮT BUỘC sau:",
        "1. Chia thành từng khối (segment) rõ ràng: ngắt khối mới mỗi khi đổi người nói hoặc sau khoảng lặng tự nhiên.",
        "2. Ghi dấu câu chuẩn tiếng Việt; dùng dấu '...' cho các chỗ ngập ngừng, kéo dài hoặc bỏ lửng câu.",
        "3. Bám sát 100% âm thanh thực tế: giữ nguyên từ tiếng Anh xen kẽ nếu có, KHÔNG tóm tắt, KHÔNG tự sáng tác thêm chữ.",
        "4. Ghi mốc thời gian start_time và end_time dạng MM:SS (hoặc HH:MM:SS nếu trên 1 giờ) chính xác.",
        "5. Phân biệt rõ các người nói (ví dụ: Giáo viên, Học sinh 1, Nam, Người nói 1...) và giữ nhất quán nhãn người nói xuyên suốt.",
    ]
    if context_hint.strip():
        lines.append(f"Bối cảnh bổ sung từ người dùng: {context_hint.strip()}")
    if chunk_index > 0:
        offset_str = format_mmss(start_s)
        spk_str = ", ".join(prev_speakers) if prev_speakers else "chưa xác định"
        topic_str = prev_topic or "đang tiếp nối phần trước"
        lines.append(
            f"Đây là phần tiếp theo bắt đầu từ mốc {offset_str}. "
            f"Các nhân vật đã xuất hiện ở phần trước gồm: {spk_str}. "
            f"Chủ đề đang bàn là: {topic_str}. "
            f"Hãy giữ nguyên tên nhãn người nói và cộng thêm {offset_str} vào mốc thời gian."
        )
    return "\n".join(lines)


def _normalize_chunk_segments(
    raw_segments: list[ScriptSegment],
    chunk_start_s: float,
    chunk_end_s: float,
) -> list[dict[str, Any]]:
    """Ensure timestamps are global MM:SS even if Gemini returned chunk-relative timestamps on chunk 2+."""
    chunk_dur = max(1.0, chunk_end_s - chunk_start_s)
    needs_offset = False
    if chunk_start_s >= 30.0 and raw_segments:
        first_ts = parse_mmss(raw_segments[0].start_time)
        if first_ts is not None and first_ts < chunk_start_s * 0.5 and first_ts <= chunk_dur + 15.0:
            needs_offset = True

    out: list[dict[str, Any]] = []
    for seg in raw_segments:
        s_val = parse_mmss(seg.start_time)
        e_val = parse_mmss(seg.end_time)
        if needs_offset:
            if s_val is not None:
                s_val += chunk_start_s
            if e_val is not None:
                e_val += chunk_start_s
        out.append({
            "start_s": round(s_val, 2) if s_val is not None else round(chunk_start_s, 2),
            "end_s": round(e_val, 2) if e_val is not None else round(chunk_end_s, 2),
            "start_time": format_mmss(s_val) if s_val is not None else seg.start_time,
            "end_time": format_mmss(e_val) if e_val is not None else seg.end_time,
            "speaker": seg.speaker.strip() or "Người nói",
            "text": seg.text.strip(),
        })
    return out


def _resolve_default_gemini_model() -> str:
    try:
        with get_conn() as conn:
            row = conn.execute("SELECT model_id FROM model_configs WHERE id = 'gemini'").fetchone()
            if row and row["model_id"]:
                return str(row["model_id"]).strip()
    except Exception:  # noqa: BLE001
        pass
    return get_settings().gemini_stt_model


def run_gemini_script(
    audio_sample_id: str,
    *,
    run_id: str | None = None,
    model_id: str | None = None,
    temperature: float = 0.1,
    context_hint: str = "",
    enable_ffmpeg: bool = True,
    highpass_hz: int = 80,
    lowpass_hz: int = 8000,
    dynaudnorm_f: int = 150,
    dynaudnorm_g: int = 15,
    sample_rate: int = 24000,
    bitrate_kbps: int = 64,
    chunk_threshold_s: float = 900.0,
    target_chunk_s: float = 480.0,
) -> dict[str, Any]:
    """Run full FFmpeg + Silence Chunking + Gemini Structured Output pipeline."""
    from google.genai import types

    t_total = time.perf_counter()

    # Reuse existing preprocessed folder if run_id matches, otherwise preprocess now
    prep_meta: dict[str, Any] | None = None
    if run_id:
        pjson = _script_root() / run_id / "preprocess.json"
        if pjson.exists():
            cached = json.loads(pjson.read_text(encoding="utf-8"))
            if cached.get("audio_sample_id") == audio_sample_id and (_script_root() / run_id / "cleaned.mp3").exists():
                prep_meta = cached

    if prep_meta is None:
        prep_meta = preprocess_audio(
            audio_sample_id,
            enable_ffmpeg=enable_ffmpeg,
            highpass_hz=highpass_hz,
            lowpass_hz=lowpass_hz,
            dynaudnorm_f=dynaudnorm_f,
            dynaudnorm_g=dynaudnorm_g,
            sample_rate=sample_rate,
            bitrate_kbps=bitrate_kbps,
            chunk_threshold_s=chunk_threshold_s,
            target_chunk_s=target_chunk_s,
            run_id=run_id,
        )

    rid = prep_meta["run_id"]
    out_dir = _run_dir(rid)
    cleaned_mp3 = out_dir / "cleaned.mp3"
    chunks = prep_meta["chunks"]

    chosen_model = (model_id or "").strip() or _resolve_default_gemini_model()
    client = _client(chosen_model)
    s = get_settings()

    all_segments: list[dict[str, Any]] = []
    known_speakers: list[str] = []
    last_topic = ""
    chunk_results: list[dict[str, Any]] = []
    total_input_tokens = 0
    total_output_tokens = 0

    for c in chunks:
        c_idx = int(c["index"])
        c_start = float(c["start_s"])
        c_end = float(c["end_s"])

        if len(chunks) == 1:
            chunk_file = cleaned_mp3
        else:
            chunk_file = _extract_chunk_mp3(cleaned_mp3, out_dir / f"chunk_{c_idx:03d}.mp3", c_start, c_end)

        prompt = _build_prompt(
            chunk_index=c_idx,
            start_s=c_start,
            prev_speakers=known_speakers,
            prev_topic=last_topic,
            context_hint=context_hint,
        )
        mp3_bytes = chunk_file.read_bytes()

        t_chunk = time.perf_counter()
        uploaded = None
        try:
            if len(mp3_bytes) <= INLINE_LIMIT_BYTES:
                audio_part = types.Part.from_bytes(data=mp3_bytes, mime_type="audio/mp3")
            else:
                uploaded = client.files.upload(file=str(chunk_file))
                audio_part = uploaded

            cfg = types.GenerateContentConfig(
                temperature=temperature,
                response_mime_type="application/json",
                response_schema=ScriptChunkResponse,
            )

            resp, retries_used = call_with_retry(
                lambda: client.models.generate_content(
                    model=chosen_model,
                    contents=[prompt, audio_part],
                    config=cfg,
                ),
                retries=s.gemini_max_retries,
                what=f"Gemini Script chunk {c_idx + 1}/{len(chunks)}",
            )
        finally:
            if uploaded is not None:
                try:
                    client.files.delete(name=uploaded.name)
                except Exception:  # noqa: BLE001
                    pass

        chunk_elapsed = round(time.perf_counter() - t_chunk, 2)
        usage = usage_from_response(resp)
        total_input_tokens += int(usage.get("input_tokens") or 0)
        total_output_tokens += int(usage.get("output_tokens") or 0)

        parsed = getattr(resp, "parsed", None)
        if parsed is None:
            raw_txt = (getattr(resp, "text", None) or "").strip()
            if not raw_txt:
                raise AppError("Gemini không trả về nội dung JSON.", code="provider_error", status_code=502)
            parsed = ScriptChunkResponse.model_validate_json(raw_txt)

        segs = _normalize_chunk_segments(parsed.segments, c_start, c_end)
        for spk in parsed.speakers:
            spk_clean = spk.strip()
            if spk_clean and spk_clean not in known_speakers:
                known_speakers.append(spk_clean)
        for seg in segs:
            if seg["speaker"] and not any(seg["speaker"] in ks for ks in known_speakers):
                known_speakers.append(seg["speaker"])
        if parsed.topic:
            last_topic = parsed.topic.strip()

        all_segments.extend(segs)
        chunk_results.append({
            **c,
            "elapsed_s": chunk_elapsed,
            "topic": parsed.topic,
            "speakers": parsed.speakers,
            "segment_count": len(segs),
            "usage": usage,
            "prompt_context_used": c_idx > 0,
        })

    full_script = "\n".join(
        f"[{seg['start_time']} - {seg['end_time']}] {seg['speaker']}: {seg['text']}"
        for seg in all_segments
    )
    plain_text = " ".join(seg["text"] for seg in all_segments if seg.get("text"))

    evaluation = None
    try:
        with get_conn() as conn:
            ref_row = conn.execute(
                "SELECT text FROM reference_versions WHERE audio_sample_id = ? AND is_active = 1 AND status = 'verified' ORDER BY version DESC LIMIT 1",
                (audio_sample_id,),
            ).fetchone()
        if ref_row and ref_row["text"]:
            from app.services.experiments import compute_alignment_and_metrics
            evaluation = compute_alignment_and_metrics(ref_row["text"], plain_text)
    except Exception:  # noqa: BLE001
        evaluation = None

    elapsed_total = round(time.perf_counter() - t_total, 2)
    dur_s = float(prep_meta.get("duration_s") or 0.0)

    result = {
        "run_id": rid,
        "model": chosen_model,
        "temperature": temperature,
        "preprocess": prep_meta,
        "chunks": chunk_results,
        "speakers": known_speakers,
        "topic": last_topic,
        "segments": all_segments,
        "plain_text": plain_text,
        "full_script": full_script,
        "evaluation": evaluation,
        "rtf": round(elapsed_total / dur_s, 3) if dur_s > 0 else None,
        "usage": {
            "api_calls": len(chunks),
            "input_tokens": total_input_tokens,
            "output_tokens": total_output_tokens,
        },
        "elapsed_s": elapsed_total,
    }
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result
