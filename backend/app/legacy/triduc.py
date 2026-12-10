"""Tri Duc Legacy Baseline - provenance and availability.

The baseline may only be reproduced from the real Tri Duc source (read-only). Until the STT source files are
available this module reports BLOCKED and the benchmark offers NO "legacy" target. The Phase-1-style preset is an
approximation built from the business description (10 s chunks + Gemini + concatenation), labelled as such.
"""
from __future__ import annotations

import os
from pathlib import Path

REQUIRED = ["SpeechToTextDialog.vue", "Discussion.vue", "constants.ts", "MultiTypeWebSocketHandler.java",
            "GeminiService.java", "AudioConstants.java", "WebSocketConfig.java", "application.yml"]
SEARCH_ROOTS = [os.environ.get("TRIDUC_SOURCE_DIR") or r"D:\triduc"]
INSPECTED = "2026-12-09"


def legacy_status() -> dict:
    found: dict[str, list[str]] = {}
    roots = []
    for root in SEARCH_ROOTS:
        r = Path(root)
        if not r.is_dir():
            roots.append({"path": root, "exists": False})
            continue
        roots.append({"path": root, "exists": True})
        for dirpath, dirnames, filenames in os.walk(r):
            dirnames[:] = [d for d in dirnames if d not in ("node_modules", ".git", "target", "dist")]
            for fn in filenames:
                if fn in REQUIRED or fn.lower() in ("application.yml", "application.yaml", "application.properties"):
                    found.setdefault(fn, []).append(str(Path(dirpath) / fn))
    stt_files = [f for f in REQUIRED if f in found and f != "application.yml"]
    status = "AVAILABLE_FOR_AUDIT" if len(stt_files) >= 3 else "BLOCKED"
    return {
        "status": status, "inspected": INSPECTED, "search_roots": roots,
        "found": found, "missing": [f for f in REQUIRED if f not in found],
        "finding": "The Tri Duc source available on this machine (Sep 2025 snapshot) contains a microservice "
                   "skeleton (api-gateway, sample-service, Login/Users pages) and no Speech-to-Text code."
                   if status == "BLOCKED" else "STT source files found; audit required before reproduction.",
        "policy": ["read-only access, nothing copied (no credentials, no business data, no UI)",
                   "no implementation is called 'Legacy Baseline' until reproduced from the real source",
                   "Phase-1-style preset = approximation only"],
        "next_steps": ["provide the Tri Duc STT source (files listed under 'missing') via TRIDUC_SOURCE_DIR",
                       "provide GEMINI_API_KEY to run any Gemini-based comparison"],
    }
