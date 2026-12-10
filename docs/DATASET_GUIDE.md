# Dataset Guide

Storage: `data/datasets/{name}/` — `dataset.json`, `manifest.jsonl` (NeMo-style), `audio/`, `references/{item}.json`.
UI: **Test Datasets**. API: `/api/datasets…` (see OpenAPI).

| Dataset | Content | Reference | Notes |
|---|---|---|---|
| vivos-test | 50 VIVOS test utterances, 213.7 s | corpus transcript (verified by corpus authors); punctuated `text_pnc` from mirror (origin NV) | Parakeet blind set; PhoWhisper trained on VIVOS train |
| vivos-long | 1000 VIVOS test utterances joined with 0.4 s silence, 30 min | joined, no punctuation | synthetic long-form |
| vivos-50-concat | the 50 items joined, 233 s (`scripts/make_concat_dataset.py`) | joined + punctuated | for sentence-boundary and replay experiments |
| conversation-2spk | 5 min telephone call, 2 speakers | **none** | WER not computable |

Rules: references are append-only versions with status `verified` / `unverified` / `draft`; machine output can only be a
`draft` and is never scored; metadata is never guessed; deleting an item needs `confirm=true`; built-in datasets are
read-only in the UI.

To collect (with consent, none available yet): natural speech, 2-person and multi-person discussions, North / Central /
South accents, code-switching, noise, overlapping speech, proper names, technical terms, 30–60 min recordings.
Do not download student data from unauthorized sources; do not send recordings to the cloud without permission.
