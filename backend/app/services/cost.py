"""Cost estimation.

Rules: only prices marked ``verified`` in configs/pricing.json are used automatically; users can
override any unit price. Self-hosted cost is never reported as zero: it is the user supplied server
cost (amortised) plus operations cost, separated from API fees.
"""
from __future__ import annotations

import math
from functools import lru_cache

from app.core.config import get_settings
from app.storage.store import read_json


@lru_cache
def pricing_catalog() -> dict:
    return read_json(get_settings().configs_dir / "pricing.json", {"items": []})


def price_item(item_id: str) -> dict | None:
    for it in pricing_catalog().get("items", []):
        if it["id"] == item_id:
            return it
    return None


def gemini_item_for(model: str) -> dict | None:
    return price_item(model) if model else None


def estimate_request_cost(provider_id: str, usage: dict, region: str | None = None, model: str | None = None) -> dict:
    """Cost of a single request from its *measured* usage. Returns {usd, basis, source} or usd=None."""
    region = region or get_settings().aws_region
    if provider_id.startswith("parakeet") or provider_id.startswith("faster-whisper") or provider_id.startswith("phowhisper") \
            or provider_id.startswith("sortformer") or provider_id.startswith("pyannote"):
        return {"usd": 0.0, "basis": "no per-request API fee (self-hosted). Infrastructure cost is "
                                     "estimated separately in Cost Analysis.", "source": None, "api_fee": False}
    if provider_id.startswith("aws-transcribe"):
        item = price_item("aws-transcribe-streaming" if "streaming" in provider_id else "aws-transcribe-batch")
        rate = (item or {}).get("regions", {}).get(region)
        secs = usage.get("billed_seconds") or math.ceil(usage.get("audio_seconds") or 0)
        if rate is None:
            return {"usd": None, "basis": f"no verified price for region {region}", "source": (item or {}).get("source")}
        return {"usd": round(secs * rate, 6), "basis": f"{secs:.0f} s x ${rate}/s ({region})", "source": item["source"]}
    if provider_id.startswith("gemini"):
        item = gemini_item_for(model or "")
        if not item:
            return {"usd": None, "basis": f"no verified price for model {model}", "source": None}
        audio_tok = usage.get("input_audio_tokens")
        in_tok = usage.get("input_tokens") or 0
        out_tok = (usage.get("output_tokens") or 0) + (usage.get("thinking_tokens") or 0)
        if audio_tok is None:  # fall back to documented 32 tokens/s
            audio_tok = round((usage.get("audio_seconds") or 0) * item.get("audio_tokens_per_second", 32))
        text_tok = max(0, in_tok - audio_tok)
        text_rate = item.get("input_text_per_mtok") or item.get("input_audio_per_mtok")
        usd = audio_tok / 1e6 * item["input_audio_per_mtok"] + text_tok / 1e6 * text_rate + out_tok / 1e6 * item["output_per_mtok"]
        return {"usd": round(usd, 6), "basis": f"{audio_tok} audio tok, {text_tok} text tok, {out_tok} output tok "
                                              f"({item['id']})", "source": item["source"]}
    if provider_id.startswith("bedrock"):
        for it in pricing_catalog()["items"]:
            ids = it.get("model_ids", {})
            if model and model in ids.values():
                r = it["regions"].get(region)
                if not r:
                    break
                usd = (usage.get("input_tokens") or 0) / 1e6 * r["input_per_mtok"] + \
                      (usage.get("output_tokens") or 0) / 1e6 * r["output_per_mtok"]
                return {"usd": round(usd, 6), "basis": f"{it['id']} {region}", "source": it["source"]}
        return {"usd": None, "basis": f"no verified price for {model} in {region}", "source": None}
    if provider_id.startswith("polly"):
        item = price_item(f"aws-polly-{usage.get('engine', 'standard')}")
        if not item:
            return {"usd": None, "basis": "unknown Polly engine", "source": None}
        chars = usage.get("characters", 0)
        return {"usd": round(chars / 1e6 * item["per_million"], 6), "basis": f"{chars} chars x ${item['per_million']}/1M",
                "source": item["source"]}
    return {"usd": None, "basis": "unknown provider", "source": None}


def monthly_scenario(*, audio_hours_per_month: float, concurrent_recordings: int, server_cost_per_month: float | None,
                     ops_cost_per_month: float | None, region: str, cloud_unit_prices: dict | None = None,
                     measured_rtf: dict | None = None, sessions_per_month: int | None = None) -> dict:
    """Compare monthly cost of providers for a usage scenario.

    ``cloud_unit_prices`` may override $/audio-hour per provider. ``measured_rtf`` (provider -> RTF)
    is used to check whether one self-hosted server can keep up with the concurrency.
    """
    rows = []
    overrides = cloud_unit_prices or {}

    def per_hour(provider_id: str) -> tuple[float | None, str]:
        if provider_id in overrides and overrides[provider_id] is not None:
            return float(overrides[provider_id]), "user supplied unit price"
        if provider_id.startswith("aws-transcribe"):
            item = price_item(provider_id)
            rate = (item or {}).get("regions", {}).get(region)
            return (rate * 3600, item["source"]) if rate else (None, f"no verified price for {region}")
        item = price_item(provider_id)
        if item and item.get("unit") == "tokens" and "audio_tokens_per_second" in item:
            # audio input only; output tokens depend on speech density -> assume 1 output token per 0.15 s
            # of speech (measured Vietnamese speech density should replace this via overrides).
            audio_cost = 3600 * item["audio_tokens_per_second"] / 1e6 * item["input_audio_per_mtok"]
            out_cost = (3600 / 0.15) / 1e6 * item["output_per_mtok"]
            return audio_cost + out_cost, item["source"] + " (output tokens assumed ~6.7/s, override with measured)"
        return None, "no verified price"

    for pid in ["aws-transcribe-batch", "aws-transcribe-streaming", "gemini-3.5-flash-lite", "gemini-2.5-flash-lite",
                "gemini-3.8-flash", *[k for k in overrides if k not in ("aws-transcribe-batch", "aws-transcribe-streaming")]]:
        if any(r["provider"] == pid for r in rows):
            continue
        rate, src = per_hour(pid)
        rows.append({"provider": pid, "type": "cloud", "usd_per_audio_hour": round(rate, 4) if rate is not None else None,
                     "api_usd_per_month": round(rate * audio_hours_per_month, 2) if rate is not None else None,
                     "infra_usd_per_month": 0.0, "source": src})
    self_host = {"provider": "parakeet-ctc-0.6b-vi (self-hosted)", "type": "self-hosted", "usd_per_audio_hour": None,
                 "api_usd_per_month": 0.0, "infra_usd_per_month": None, "source": "user supplied server/ops cost"}
    if server_cost_per_month is not None:
        infra = server_cost_per_month + (ops_cost_per_month or 0.0)
        self_host["infra_usd_per_month"] = round(infra, 2)
        if audio_hours_per_month > 0:
            self_host["usd_per_audio_hour"] = round(infra / audio_hours_per_month, 4)
    if measured_rtf:
        cap = {k: (math.floor(1 / v) if v and v > 0 else None) for k, v in measured_rtf.items()}
        self_host["capacity_note"] = {k: f"RTF {measured_rtf[k]:.3f} -> ~{c} concurrent real-time streams per "
                                         f"worker (theoretical, single model instance, excludes queueing)"
                                      for k, c in cap.items() if c is not None}
        self_host["meets_concurrency"] = {k: (c is not None and c >= concurrent_recordings) for k, c in cap.items()}
    rows.append(self_host)
    for r in rows:
        total = None
        if r["api_usd_per_month"] is not None and r["infra_usd_per_month"] is not None:
            total = r["api_usd_per_month"] + r["infra_usd_per_month"]
        r["total_usd_per_month"] = round(total, 2) if total is not None else None
        if sessions_per_month and total is not None:
            r["usd_per_session"] = round(total / sessions_per_month, 4)
    return {"assumptions": {"audio_hours_per_month": audio_hours_per_month, "concurrent_recordings": concurrent_recordings,
                            "server_cost_per_month": server_cost_per_month, "ops_cost_per_month": ops_cost_per_month,
                            "region": region, "sessions_per_month": sessions_per_month,
                            "pricing_verified_at": pricing_catalog().get("verified_at")},
            "rows": rows,
            "notes": ["Self-hosting has no per-request API fee but is NOT free: server, power, maintenance and "
                      "engineering time are real costs (enter them as server/ops cost).",
                      "Gemini cost depends on output tokens; replace the default assumption with measured usage "
                      "from a benchmark run (Benchmark -> cost column)."]}
