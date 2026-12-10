"""Unit & Integration tests for Speech AI Lab V3 backend (DB, Crypto, Techniques, Alignment, Datasets, Benchmark, HTML Report, Dashboard)."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.audio.denoise import spectral_denoise
from app.benchmark import html_report
from app.core.crypto import (
    decrypt_credentials,
    encrypt_credentials,
    mask_secret,
    validate_endpoint_url,
)
from app.core.errors import BadRequestError
from app.db.database import ensure_db_initialized, get_conn, reset_init_cache
from app.main import app
from app.services import connections, dashboard, datasets_v3, experiments, model_catalog, techniques


@pytest.fixture(autouse=True)
def _reset_v3_db():
    reset_init_cache()
    ensure_db_initialized()
    yield
    reset_init_cache()


def test_crypto_encryption_masking_and_ssrf():
    secret_payload = {"api_key": "AIzaSySecretKey1234567890"}
    token = encrypt_credentials(secret_payload)
    assert "AIzaSySecretKey" not in token
    assert decrypt_credentials(token) == secret_payload
    assert mask_secret("AIzaSySecretKey1234567890") == "AIza••••••7890"

    # SSRF protection blocks localhost & metadata IP
    with pytest.raises(BadRequestError):
        validate_endpoint_url("http://127.0.0.1:8080/api", allow_local=False)
    with pytest.raises(BadRequestError):
        validate_endpoint_url("https://169.254.169.254/latest/meta-data", allow_local=False)
    assert validate_endpoint_url("http://127.0.0.1:8080/v1", allow_local=True) == "http://127.0.0.1:8080/v1"


def test_spectral_denoise_preserves_shape_and_attenuates_noise():
    rng = np.random.default_rng(42)
    sr = 16000
    t = np.linspace(0, 1.0, sr, dtype=np.float32)
    noise = (0.05 * rng.standard_normal(sr)).astype(np.float32)
    speech_burst = np.zeros(sr, dtype=np.float32)
    speech_burst[sr // 3 : 2 * sr // 3] = 0.4 * np.sin(2 * np.pi * 440 * t[: sr // 3])
    noisy = np.clip(noise + speech_burst, -1.0, 1.0)
    cleaned = spectral_denoise(noisy, sr, strength=0.7)
    assert cleaned.shape == noisy.shape
    assert cleaned.dtype == np.float32
    # Quiet region energy should drop significantly
    assert float(np.mean(cleaned[: sr // 4] ** 2)) < float(np.mean(noisy[: sr // 4] ** 2))


def test_technique_combinations_counts_and_compatibility():
    # AC-08: 3 independent techniques -> 4 for single_each (RAW + A, B, C), 8 for all_combinations
    single = techniques.generate_combinations(
        "parakeet-ctc-0.6b-vi",
        ["denoise_spectral", "audio_normalize", "vad_chunking"],
        combo_mode="single_each",
    )
    assert single["count"] == 4
    assert [s["config_code"] for s in single["solutions"]] == ["RAW", "A", "B", "C"]

    all_c = techniques.generate_combinations(
        "parakeet-ctc-0.6b-vi",
        ["denoise_spectral", "audio_normalize", "vad_chunking"],
        combo_mode="all_combinations",
    )
    assert all_c["count"] == 8
    assert "A+B+C" in [s["config_code"] for s in all_c["solutions"]]

    # AC-20: Incompatible technique for azure-speech (chunk_overlap not supported) is excluded
    az = techniques.generate_combinations(
        "azure-speech",
        ["denoise_spectral", "chunk_overlap"],
        combo_mode="all_combinations",
    )
    assert az["count"] == 2  # RAW and A only
    assert len(az["incompatible"]) == 1


def test_alignment_diff_and_wer_cer_math():
    # AC-05: Exact S/D/I alignment
    res = experiments.compute_alignment_and_metrics(
        "hôm nay trời rất đẹp lắm",
        "hôm nay trời đẹp lắm quá",
    )
    assert res["ref_words"] == 6
    assert res["deletions"] == 1
    assert res["insertions"] == 1
    assert res["wer"] == round((2 / 6) * 100.0, 2)
    ops = [t["op"] for t in res["alignment"]]
    assert "delete" in ops and "insert" in ops

    sub_res = experiments.compute_alignment_and_metrics("xin chào việt nam", "xin chào việt năm")
    assert sub_res["substitutions"] == 1
    assert sub_res["wer"] == 25.0
    assert any(t["op"] == "replace" and t["hyp"] == "năm" and t["ref"] == "nam" for t in sub_res["alignment"])

    # Empty reference does not divide by zero
    empty_res = experiments.compute_alignment_and_metrics("", "xin chào")
    assert empty_res["wer"] is None


def test_connection_api_never_leaks_secret():
    # AC-17: API key stored encrypted, never leaked in response
    client = TestClient(app)
    resp = client.post(
        "/api/v3/connections",
        json={"provider": "google_ai", "name": "Test Gemini", "api_key": "AIzaSuperSecretToken9999"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "AIzaSuperSecretToken9999" not in json.dumps(body)
    assert body["masked_key"].startswith("AIza")
    assert body["has_credentials"] is True

    list_resp = client.get("/api/v3/connections")
    assert "AIzaSuperSecretToken9999" not in list_resp.text


def test_dataset_gating_versioning_and_multi_membership(tmp_path: Path):
    # AC-04, AC-07, AC-21: Unevaluated audio cannot enter dataset; evaluated audio can belong to 2 datasets without duplicating file
    wav = tmp_path / "sample.wav"
    wav.write_bytes(b"RIFF0000WAVEfmt ")
    sample = experiments.register_audio_sample(
        source_type="upload",
        source_ref_id="u-test-1",
        filename="sample.wav",
        original_path=str(wav),
        normalized_path=str(wav),
        duration_s=3.5,
    )
    # Unevaluated sample does not appear in evaluated repository
    assert all(x["id"] != sample["id"] for x in experiments.list_audio_samples(evaluated_only=True))

    # Cannot add unevaluated sample to dataset
    with pytest.raises(BadRequestError):
        datasets_v3.create_dataset({"name": "Bad DS", "audio_sample_ids": [sample["id"]]})

    # Insert a successful recognition run, then verify reference -> evaluates & unlocks dataset promotion
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO recognition_runs (
                id, audio_sample_id, model_config_id, provider_id, model_version,
                solution_key, solution_label, pipeline_json, pipeline_hash,
                mode, streaming_kind, status, raw_text, processed_text, rtf, created_at
            ) VALUES ('run-1', ?, 'parakeet-ctc-0.6b-vi', 'parakeet-ctc-0.6b-vi', 'v1.0',
                      'k1', 'Parakeet · RAW', '{}', 'h1', 'batch', 'batch', 'success',
                      'xin chào việt nam', 'xin chào việt nam', 0.12, '2026-12-09T00:00:00Z')
            """,
            (sample["id"],),
        )
    saved = experiments.save_reference_and_evaluate(sample["id"], text="xin chào việt nam", status="verified")
    assert saved["can_add_to_dataset"] is True

    ds1 = datasets_v3.create_dataset({"name": "DS One", "audio_sample_ids": [sample["id"]]})
    ds2 = datasets_v3.create_dataset({"name": "DS Two", "audio_sample_ids": [sample["id"]]})
    assert ds1["audio_count"] == 1
    assert ds2["audio_count"] == 1
    # Unique audio count in KPIs is 1 for this sample (no physical file duplication)
    assert ds1["samples"][0]["original_path"] == ds2["samples"][0]["original_path"]


def test_html_report_escapes_xss_and_works_offline(tmp_path: Path):
    # AC-15, AC-22: Report escapes <script> tags and contains zero CDN links
    wav = tmp_path / "xss.wav"
    wav.write_bytes(b"RIFF0000WAVEfmt ")
    sample = experiments.register_audio_sample(
        source_type="upload",
        source_ref_id="u-xss",
        filename="xss_<script>alert(1)</script>.wav",
        original_path=str(wav),
        normalized_path=str(wav),
        duration_s=2.0,
    )
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO recognition_runs (
                id, audio_sample_id, model_config_id, provider_id, model_version,
                solution_key, solution_label, pipeline_json, pipeline_hash,
                mode, streaming_kind, status, raw_text, processed_text, rtf, created_at
            ) VALUES ('run-xss', ?, 'parakeet-ctc-0.6b-vi', 'parakeet-ctc-0.6b-vi', 'v1.0',
                      'kx', 'Parakeet · RAW', '{"config_code":"RAW","steps":[]}', 'hx', 'batch', 'batch', 'success',
                      '<script>alert(1)</script> xin chào', '<script>alert(1)</script> xin chào', 0.1, '2026-12-09T00:00:00Z')
            """,
            (sample["id"],),
        )
    experiments.save_reference_and_evaluate(sample["id"], text="xin chào", status="verified")
    ds = datasets_v3.create_dataset({"name": "XSS DS", "audio_sample_ids": [sample["id"]]})

    # Seed a completed benchmark run directly to test report rendering
    with get_conn() as conn:
        ref_id = conn.execute("SELECT id FROM reference_versions WHERE audio_sample_id = ?", (sample["id"],)).fetchone()[0]
        ev_id = conn.execute("SELECT id FROM evaluations WHERE recognition_run_id = 'run-xss'").fetchone()[0]
        conn.execute(
            """
            INSERT INTO benchmark_runs (
                id, code, dataset_id, dataset_version, mode, status,
                total_items, reused_items, success_items, failed_items, running_items, pending_items, cancelled_items,
                config_json, env_json, options_json, summary_json, created_at
            ) VALUES ('bm-xss', 'BM-99999', ?, 'v1.0', 'batch', 'completed',
                      1, 0, 1, 0, 0, 0, 0,
                      '{"models":["parakeet-ctc-0.6b-vi"],"total_solutions":1}', '{"os":"test"}', '{}',
                      '{"coverage_pct":100.0,"best_wer":50.0,"best_solution":"Parakeet · RAW","solutions":[{"solution_key":"kx","solution_label":"Parakeet · RAW","wer":50.0,"cer":20.0,"time_per_60s":6.0,"avg_rtf":0.1,"valid":1,"total":1,"coverage_pct":100.0,"est_cost_usd":0.0}]}',
                      '2026-12-09T00:00:00Z')
            """,
            (ds["id"],),
        )
        conn.execute(
            """
            INSERT INTO benchmark_items (
                id, benchmark_run_id, audio_sample_id, reference_version_id,
                model_config_id, solution_key, solution_label, pipeline_json, pipeline_hash,
                status, attempts, recognition_run_id, evaluation_id
            ) VALUES ('bi-xss', 'bm-xss', ?, ?, 'parakeet-ctc-0.6b-vi', 'kx', 'Parakeet · RAW',
                      '{"config_code":"RAW","steps":[]}', 'hx', 'success', 1, 'run-xss', ?)
            """,
            (sample["id"], ref_id, ev_id),
        )

    fname, html_doc = html_report.render_html_report("bm-xss")
    assert fname.endswith(".html")
    assert "<script>alert(1)</script>" not in html_doc
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_doc
    assert "cdn.jsdelivr" not in html_doc and "unpkg.com" not in html_doc

    # Dashboard also picks up this valid completed benchmark
    dash = dashboard.get_dashboard_data(dataset_id=ds["id"])
    assert dash["has_data"] is True
    assert dash["kpis"]["unique_samples"] == 1
