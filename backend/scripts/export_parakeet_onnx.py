"""Export NVIDIA Parakeet CTC 0.6B Vietnamese (.nemo, PyTorch) to ONNX and verify parity.

Produces in ``models/nvidia__parakeet-ctc-0.6b-Vietnamese/onnx/``:
  model.onnx + model.onnx.data  log-mel features -> CTC log-probs (encoder + decoder, NeMo's ``export``)
  featurizer.npz                mel filterbank + window + scalars copied from the trained featurizer
                                (features are computed in NumPy: torch.onnx cannot export NeMo's complex STFT)
  vocab.json                    CTC vocabulary (index -> SentencePiece piece); blank id = len(vocab)
  tokenizer.model               SentencePiece model used to turn CTC ids into text
  export_meta.json              source, versions, parity results

Usage (from backend/):  .venv/Scripts/python scripts/export_parakeet_onnx.py [--force]
Requires nemo_toolkit[asr], torch, onnx, onnxruntime. Peak RAM ~6-8 GB: run with no other model loaded.
"""
from __future__ import annotations

import glob
import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
MODEL_DIR = ROOT / "models" / "nvidia__parakeet-ctc-0.6b-Vietnamese"
NEMO = MODEL_DIR / "parakeet-ctc-0.6b-vi.nemo"
OUT = MODEL_DIR / "onnx"
SAMPLES = sorted(glob.glob(str(ROOT.parent / "data" / "datasets" / "vivos-test" / "audio" / "*.wav")))[:8]


def greedy(logp: np.ndarray, vocab: list[str]) -> str:
    blank, out, prev = len(vocab), [], -1
    for i in logp.argmax(-1):
        if i != prev and i != blank:
            out.append(vocab[i])
        prev = i
    return "".join(out).replace("▁", " ").strip()


def save_featurizer(model) -> None:
    fz = model.preprocessor.featurizer
    assert fz.log_zero_guard_type == "add", fz.log_zero_guard_type
    assert getattr(fz, "stft_pad_amount", None) is None and not getattr(fz, "exact_pad", False)
    assert int(getattr(fz, "frame_splicing", 1)) == 1
    guard = fz.log_zero_guard_value_fn(torch.zeros(1))
    np.savez(
        OUT / "featurizer.npz",
        fb=fz.fb.detach().cpu().numpy().reshape(fz.fb.shape[-2], fz.fb.shape[-1]),
        window=fz.window.detach().cpu().numpy(),
        n_fft=fz.n_fft, hop_length=fz.hop_length,
        preemph=np.nan if fz.preemph is None else float(fz.preemph),
        mag_power=float(fz.mag_power), log_guard=float(guard), normalize=str(fz.normalize),
        pad_value=float(fz.pad_value),
    )


def consolidate(path: Path) -> None:
    """NeMo/torch write one external file per tensor; repack into model.onnx + model.onnx.data."""
    import onnx

    m = onnx.load(str(path))  # loads all external tensors
    tmp = OUT / "_packed"
    tmp.mkdir(exist_ok=True)
    onnx.save_model(m, str(tmp / "model.onnx"), save_as_external_data=True, all_tensors_to_one_file=True,
                    location="model.onnx.data", size_threshold=1024)
    del m
    keep = {"featurizer.npz", "vocab.json", "export_meta.json", "tokenizer.model", "_packed"}
    for p in OUT.iterdir():
        if p.name not in keep:
            p.unlink()
    for p in tmp.iterdir():
        shutil.move(str(p), str(OUT / p.name))
    tmp.rmdir()


def main() -> int:
    import nemo.collections.asr as nemo_asr
    import onnxruntime as ort

    from app.providers.stt.parakeet_features import Featurizer

    force = "--force" in sys.argv
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    model = nemo_asr.models.ASRModel.restore_from(str(NEMO), map_location="cpu")
    model.eval()
    print(f"restored in {time.time() - t0:.1f}s")
    vocab = list(model.decoder.vocabulary)
    (OUT / "vocab.json").write_text(json.dumps(vocab, ensure_ascii=False), encoding="utf-8")
    save_featurizer(model)
    # SentencePiece model: decoding with it reproduces NeMo's text exactly (spacing around punctuation)
    shutil.copy(model.tokenizer.tokenizer_model if hasattr(model.tokenizer, "tokenizer_model")
                else model.cfg.tokenizer.model_path, OUT / "tokenizer.model")

    if force or not (OUT / "model.onnx.data").exists():
        if force or not (OUT / "model.onnx").exists():
            t1 = time.time()
            model.export(str(OUT / "model.onnx"))
            print(f"model.onnx exported in {time.time() - t1:.1f}s")
        consolidate(OUT / "model.onnx")
        print("external data packed into model.onnx.data")

    fz = Featurizer.load(OUT / "featurizer.npz")
    sess = ort.InferenceSession(str(OUT / "model.onnx"), providers=["CPUExecutionProvider"])
    names = [i.name for i in sess.get_inputs()]
    print("model.onnx inputs:", names, "outputs:", [o.name for o in sess.get_outputs()])

    results = []
    for f in SAMPLES:
        x, sr = sf.read(f, dtype="float32")
        assert sr == 16000
        with torch.no_grad():
            feats, flen = model.preprocessor(input_signal=torch.from_numpy(x)[None], length=torch.tensor([len(x)]))
            enc, _ = model.encoder(audio_signal=feats, length=flen)
            lp_t = model.decoder(encoder_output=enc)[0].numpy()
        f_np, valid = fz(x)
        feat_diff = float(np.abs(feats.numpy()[0, :, :valid] - f_np[0, :, :valid]).max())
        lp_o = sess.run(None, {names[0]: f_np, names[1]: np.array([valid], np.int64)})[0][0]
        n = min(len(lp_t), len(lp_o))
        tt, to = greedy(lp_t, vocab), greedy(lp_o[:n], vocab)
        results.append({"file": Path(f).name, "feature_max_abs_diff": feat_diff,
                        "logprob_max_abs_diff": float(np.abs(lp_t[:n] - lp_o[:n]).max()),
                        "same_text": tt == to, "torch": tt, "onnx": to})
        print(f"{Path(f).name}: feat={feat_diff:.1e} logp={results[-1]['logprob_max_abs_diff']:.1e} "
              f"same={tt == to} | {to}")

    meta = {
        "source": NEMO.name, "exported_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "torch": torch.__version__, "onnxruntime": ort.__version__,
        "subsampling_factor": 8, "frame_shift_s": float(model.cfg.preprocessor.window_stride) * 8,
        "blank_id": len(vocab), "model_inputs": names, "parity": results,
    }
    (OUT / "export_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    ok = all(r["same_text"] for r in results)
    print("PARITY", "OK" if ok else "MISMATCH")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
