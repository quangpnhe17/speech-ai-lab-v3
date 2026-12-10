"""Transcript summarization with Gemini or Amazon Bedrock.

* Structured output validated with Pydantic (``MeetingSummary``). Gemini: response_schema JSON mode.
  Bedrock: Converse API with a forced tool whose input schema is the summary schema (works with Nova,
  which lacks native structured outputs); falls back to JSON parsing of plain text.
* The raw transcript is never modified; summaries are stored separately with prompt, model, latency,
  token usage and cost.
* Long transcripts: hierarchical (map-reduce) summarization when the transcript exceeds
  ``max_direct_chars`` - chunks are summarized into notes, then notes are summarized.
"""
from __future__ import annotations

import json
import re
import time
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from app.core.config import get_settings
from app.core.errors import AppError, ProviderNotConfiguredError
from app.providers import aws_common


class MeetingSummary(BaseModel):
    topic: str = Field(description="Chủ đề thảo luận")
    overview: str = Field(description="Tổng quan ngắn gọn")
    key_points: list[str] = Field(default_factory=list, description="Các nội dung chính")
    differing_opinions: list[str] = Field(default_factory=list, description="Các ý kiến khác nhau")
    agreements: list[str] = Field(default_factory=list, description="Nội dung đã thống nhất")
    conclusion: str = Field(default="", description="Kết luận; rỗng nếu transcript không có kết luận")
    next_actions: list[str] = Field(default_factory=list, description="Công việc tiếp theo nếu có")
    open_issues: list[str] = Field(default_factory=list, description="Các vấn đề chưa giải quyết")


SYSTEM_PROMPT = (
    "Bạn là trợ lý tóm tắt biên bản thảo luận tiếng Việt. Chỉ sử dụng thông tin CÓ TRONG transcript. "
    "Không suy đoán, không thêm kết luận, ý kiến hay công việc không được nói ra. Nếu một mục không có "
    "trong transcript thì để danh sách rỗng hoặc chuỗi rỗng. Transcript được tạo tự động bởi ASR nên có "
    "thể có lỗi nhận dạng; không sửa nghĩa của câu. Viết bằng tiếng Việt."
)
MAP_PROMPT = ("Ghi chú ngắn gọn (gạch đầu dòng) các ý chính, ý kiến, thống nhất, việc cần làm và vấn đề "
              "còn mở trong ĐOẠN transcript sau. Chỉ dùng thông tin có trong đoạn.")


def _schema() -> dict:
    return MeetingSummary.model_json_schema()


def _parse_summary(text: str) -> MeetingSummary:
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        raise AppError("Model did not return JSON", code="invalid_model_output", status_code=502,
                       details={"raw": (text or "")[:500]})
    try:
        return MeetingSummary.model_validate(json.loads(m.group(0)))
    except (ValidationError, ValueError) as e:
        raise AppError(f"Summary failed schema validation: {e}", code="invalid_model_output", status_code=502,
                       details={"raw": text[:500]}) from e


def _split(text: str, size: int) -> list[str]:
    parts, cur = [], ""
    for sent in re.split(r"(?<=[\.\!\?\n])\s+", text):
        if len(cur) + len(sent) > size and cur:
            parts.append(cur)
            cur = ""
        cur += sent + " "
    if cur.strip():
        parts.append(cur)
    return parts


class _Base:
    id: str
    name: str

    def summarize(self, transcript: str, *, model: str | None = None, max_direct_chars: int = 60000,
                  chunk_chars: int = 20000, extra_instructions: str | None = None) -> dict:
        if not transcript or not transcript.strip():
            raise AppError("Transcript is empty", code="empty_transcript")
        t0 = time.perf_counter()
        usage = {"input_tokens": 0, "output_tokens": 0, "api_calls": 0}
        mode: Literal["direct", "hierarchical"] = "direct"
        source = transcript
        notes = None
        if len(transcript) > max_direct_chars:
            mode = "hierarchical"
            notes = []
            for part in _split(transcript, chunk_chars):
                txt, u, used_model = self._text_call(MAP_PROMPT, part, model)
                notes.append(txt)
                self._acc(usage, u)
            source = "\n\n".join(f"Phần {i + 1}:\n{n}" for i, n in enumerate(notes))
        user = ("Transcript:\n<<<\n" + source + "\n>>>" if mode == "direct"
                else "Ghi chú tổng hợp từ các phần của transcript:\n<<<\n" + source + "\n>>>")
        if extra_instructions:
            user += "\nYêu cầu bổ sung: " + extra_instructions
        summary, u, used_model = self._structured_call(user, model)
        self._acc(usage, u)
        return {"summary": summary.model_dump(), "mode": mode, "model": used_model, "provider": self.id,
                "latency_s": round(time.perf_counter() - t0, 3), "usage": usage,
                "prompt": {"system": SYSTEM_PROMPT, "map": MAP_PROMPT if mode == "hierarchical" else None,
                           "extra_instructions": extra_instructions},
                "intermediate_notes": notes}

    @staticmethod
    def _acc(total: dict, u: dict) -> None:
        for k in ("input_tokens", "output_tokens"):
            total[k] += int(u.get(k) or 0)
        total["api_calls"] += 1


class GeminiSummarizer(_Base):
    id = "gemini"
    name = "Google Gemini"

    def is_configured(self) -> tuple[bool, str]:
        return (True, "API key present") if get_settings().gemini_api_key else (False, "GEMINI_API_KEY not set")

    def _client(self):
        from app.providers.stt.gemini import _client
        return _client()

    def _text_call(self, instruction: str, text: str, model: str | None):
        from google.genai import types
        from app.providers.stt.gemini import call_with_retry, usage_from_response
        model = model or get_settings().gemini_summary_model
        resp, _ = call_with_retry(lambda: self._client().models.generate_content(
            model=model, contents=[instruction, text],
            config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT, temperature=0.2)),
            retries=get_settings().gemini_max_retries, what="Gemini summary")
        return resp.text or "", usage_from_response(resp), model

    def _structured_call(self, user: str, model: str | None):
        from google.genai import types
        from app.providers.stt.gemini import call_with_retry, usage_from_response
        model = model or get_settings().gemini_summary_model
        resp, _ = call_with_retry(lambda: self._client().models.generate_content(
            model=model, contents=[user],
            config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT, temperature=0.2,
                                               response_mime_type="application/json",
                                               response_schema=MeetingSummary)),
            retries=get_settings().gemini_max_retries, what="Gemini summary")
        parsed = getattr(resp, "parsed", None)
        summary = parsed if isinstance(parsed, MeetingSummary) else _parse_summary(resp.text)
        return summary, usage_from_response(resp), model


class BedrockSummarizer(_Base):
    id = "bedrock"
    name = "Amazon Bedrock (Converse)"

    def is_configured(self) -> tuple[bool, str]:
        return aws_common.credentials_status()

    def _converse(self, model: str, messages: list, tool: bool):
        kw = dict(modelId=model, messages=messages, system=[{"text": SYSTEM_PROMPT}],
                  inferenceConfig={"temperature": 0.2, "maxTokens": 4096})
        if tool:
            kw["toolConfig"] = {"tools": [{"toolSpec": {"name": "save_summary", "description": "Lưu bản tóm tắt",
                                                        "inputSchema": {"json": _schema()}}}],
                                "toolChoice": {"tool": {"name": "save_summary"}}}
        try:
            return aws_common.client("bedrock-runtime").converse(**kw)
        except ProviderNotConfiguredError:
            raise
        except Exception as e:
            raise AppError(f"Bedrock call failed: {type(e).__name__}: {str(e)[:400]}", code="provider_error",
                           status_code=502) from e

    def _text_call(self, instruction: str, text: str, model: str | None):
        model = model or get_settings().bedrock_model_id
        r = self._converse(model, [{"role": "user", "content": [{"text": instruction + "\n\n" + text}]}], tool=False)
        out = "".join(c.get("text", "") for c in r["output"]["message"]["content"])
        u = r.get("usage", {})
        return out, {"input_tokens": u.get("inputTokens"), "output_tokens": u.get("outputTokens")}, model

    def _structured_call(self, user: str, model: str | None):
        model = model or get_settings().bedrock_model_id
        r = self._converse(model, [{"role": "user", "content": [{"text": user}]}], tool=True)
        u = r.get("usage", {})
        usage = {"input_tokens": u.get("inputTokens"), "output_tokens": u.get("outputTokens")}
        for c in r["output"]["message"]["content"]:
            if "toolUse" in c:
                try:
                    return MeetingSummary.model_validate(c["toolUse"]["input"]), usage, model
                except ValidationError as e:
                    raise AppError(f"Summary failed schema validation: {e}", code="invalid_model_output",
                                   status_code=502) from e
        text = "".join(c.get("text", "") for c in r["output"]["message"]["content"])
        return _parse_summary(text), usage, model


SUMMARIZERS = {"gemini": GeminiSummarizer(), "bedrock": BedrockSummarizer()}
