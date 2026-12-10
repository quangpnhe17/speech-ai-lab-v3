"""NumPy re-implementation of NeMo ``FilterbankFeatures.forward`` (eval mode) for Parakeet ONNX inference.

torch.onnx cannot export NeMo's featurizer (complex STFT), so the ONNX runtime path computes log-mel features
here. The mel filterbank and analysis window are NOT recomputed: they are copied from the trained model at
export time (``featurizer.npz``), so only the arithmetic below has to match NeMo:

  pre-emphasis -> |STFT|^mag_power (center=True, zero padding n_fft//2) -> mel (fb @ spec)
  -> log(x + guard) -> per-feature mean/std normalisation over valid frames (+1e-5) -> zero beyond seq_len
Dither is a training-only step in NeMo and is therefore not applied.
Parity with the PyTorch featurizer is checked by scripts/export_parakeet_onnx.py and tests.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

NORM_CONSTANT = 1e-5  # nemo.collections.asr.parts.preprocessing.features.CONSTANT


@dataclass
class Featurizer:
    fb: np.ndarray  # (n_mels, n_fft//2 + 1)
    window: np.ndarray  # (win_length,)
    n_fft: int
    hop_length: int
    preemph: float | None
    mag_power: float
    log_guard: float
    normalize: str
    pad_value: float = 0.0

    @classmethod
    def load(cls, path: Path) -> "Featurizer":
        d = np.load(str(path), allow_pickle=False)
        pre = float(d["preemph"])
        return cls(
            fb=d["fb"].astype(np.float32), window=d["window"].astype(np.float32), n_fft=int(d["n_fft"]),
            hop_length=int(d["hop_length"]), preemph=None if np.isnan(pre) else pre,
            mag_power=float(d["mag_power"]), log_guard=float(d["log_guard"]), normalize=str(d["normalize"]),
            pad_value=float(d["pad_value"]),
        )

    def seq_len(self, n_samples: int) -> int:
        # NeMo get_seq_len with center=True: floor((len + 2*(n_fft//2) - n_fft) / hop)
        return (n_samples + (self.n_fft // 2) * 2 - self.n_fft) // self.hop_length

    def __call__(self, audio: np.ndarray) -> tuple[np.ndarray, int]:
        """audio: mono float32 at 16 kHz -> (features (1, n_mels, frames) float32, valid frame count)."""
        x = np.asarray(audio, dtype=np.float32)
        n = len(x)
        valid = max(0, self.seq_len(n))
        if self.preemph is not None and n > 1:
            x = np.concatenate([x[:1], x[1:] - self.preemph * x[:-1]]).astype(np.float32)

        # torch.stft(center=True, pad_mode="constant"): zero-pad n_fft//2 on both sides
        pad = self.n_fft // 2
        xp = np.pad(x, (pad, pad), mode="constant")
        n_frames = 1 + (len(xp) - self.n_fft) // self.hop_length
        # window shorter than n_fft is zero-padded on both sides (torch.stft behaviour)
        w = np.zeros(self.n_fft, dtype=np.float32)
        lw = (self.n_fft - len(self.window)) // 2
        w[lw:lw + len(self.window)] = self.window
        idx = np.arange(self.n_fft)[None, :] + self.hop_length * np.arange(n_frames)[:, None]
        frames = xp[idx] * w[None, :]
        spec = np.abs(np.fft.rfft(frames, n=self.n_fft, axis=1)).astype(np.float32)  # (frames, bins)
        if self.mag_power != 1.0:
            spec = spec ** self.mag_power
        mel = self.fb @ spec.T  # (n_mels, frames)
        mel = np.log(mel + self.log_guard)

        if self.normalize == "per_feature" and valid > 0:
            v = mel[:, :valid]
            mean = v.mean(axis=1, keepdims=True)
            std = np.sqrt(((v - mean) ** 2).sum(axis=1, keepdims=True) / max(valid - 1, 1)) if valid > 1 \
                else np.zeros_like(mean)
            mel = (mel - mean) / (std + NORM_CONSTANT)
        mel[:, valid:] = self.pad_value
        return mel[None].astype(np.float32), valid
