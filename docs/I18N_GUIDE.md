# Internationalization (i18n) Guide

The UI supports **Vietnamese (`vi`, default)** and **English (`en`)** with `vue-i18n` 11 (Composition API, `legacy: false`).

## 1. Where things live

| Path | Content |
|---|---|
| `frontend/src/i18n/index.ts` | `createI18n`, `setLocale()`, `currentLocale()`, `intlTag()`, storage key `uiLocale`, default `vi`, fallback `en` |
| `frontend/src/i18n/locales/vi.ts`, `en.ts` | All UI messages, grouped by screen (`nav`, `common`, `status`, `errors`, `provider`, `metrics`, `live`, `file`, `benchmark`, `history`, `diarization`, `summary`, `tts`, `models`, `settings`, `cost`, `overview`, …) |
| `frontend/src/i18n/locales/{vi,en}/docs.ts` | Strings of the documentation shell (`docs.*`) and the calculators (`calc.*`) |
| `frontend/src/utils/format.ts` | Locale-aware formatting with `Intl` |
| `frontend/src/utils/errors.ts` | Backend error code → localized explanation |
| `frontend/src/content/{guide,knowledge}/{vi,en}/*.md` | Long-form content (User Guide, Knowledge Center), written separately per language — never machine-translated at runtime |

Element Plus components follow the UI language through `<el-config-provider :locale>` in `App.vue`.

## 2. Language switcher

- Header buttons **VI / EN** (also in *Settings → Language*). `setLocale()` changes `i18n.global.locale`, stores it in
  `localStorage.uiLocale` and sets `<html lang>`.
- The switch is reactive only: no reload, no route change, no component remount. Recording, uploads, running benchmarks, results
  on screen and WebSockets are untouched (verified by the E2E test *recording survives a language switch…*).
- **UI language ≠ data language.** It never changes the transcription language, summary language, TTS voice, or the text of
  existing transcripts. Settings shows this note explicitly.

## 3. Adding or changing text

1. Add the key to **both** `vi.ts` and `en.ts` (same path, same `{placeholders}`).
2. In components use `const { t } = useI18n()`; in plain TS use `t` from `@/i18n`.
3. Run `npx vitest run tests/unit/i18n.spec.ts`. It fails when:
   - a key exists in one language only;
   - a message is empty or the `{placeholders}` differ between languages;
   - a static `t('…')` key used anywhere in `src/` is missing, or a dynamic key prefix (`t(\`live.state.${x}\`)`) does not exist;
   - an enumerated status / error / navigation key is missing.
4. The E2E test *no raw translation keys on any screen* scans every screen in both languages for leftover `group.key` text.

Not translated on purpose: product and model names (NVIDIA Parakeet, Whisper, PhoWhisper, Gemini, Amazon Transcribe/Polly/Bedrock),
technical acronyms (CPU, GPU, RAM, VRAM, CUDA, WER, CER, DER, RTF, FP32, FP16), model identifiers, file names, raw transcripts,
the live event log and backend technical messages (shown only under *Technical details*).

## 4. Vietnamese wording

Natural, professional Vietnamese following the master prompt's table: *Tổng quan, Nhận diện trực tiếp, Nhận diện file ghi âm,
So sánh hiệu năng, Lịch sử thử nghiệm, Phân đoạn người nói, Tóm tắt nội dung, Chuyển văn bản thành giọng nói, Quản lý mô hình AI,
Thiết bị xử lý, Chi tiết kỹ thuật, Hướng dẫn sử dụng, Kiến thức AI, Chưa cấu hình kết nối dịch vụ*. Acronyms appearing in the
Basic view carry a plain explanation (e.g. *Tỷ lệ lỗi nhận diện từ (WER)*, *Bộ vi xử lý (CPU)*, *Card đồ họa (GPU)*).

## 5. Locale formatting (`utils/format.ts`)

| Function | vi | en | Notes |
|---|---|---|---|
| `fmtNum(5.76, 2)` | 5,76 | 5.76 | `Intl.NumberFormat` |
| `fmtPct(0.0576, 2)` | 5,76% | 5.76% | input is a fraction |
| `fmtPercentValue(764)` | 764% | 764% | input already in percent (CPU: 100% = 1 thread) |
| `fmtBytes(4832 MiB)` | 4,7 GB | 4.7 GB | binary multiples labelled KB/MB/GB (same convention as Windows and `BENCHMARK_REPORT.md`) |
| `fmtDuration(65)` | 01:05 | 01:05 | clock style for timestamps and the timer |
| `fmtDurationHuman(123)` | 2 phút 03 giây | 2 min 03 s | `1800 → 30 phút`, `< 10 s` keeps one decimal |
| `fmtSpeed(0.15)` | nhanh gấp 6,7 lần thời gian thực | 6.7× faster than real time | `1 / RTF`; RTF > 1 → "slower than real time" |
| `fmtDate(iso)` | 13:04 9 thg 12, 2026 | Dec 9, 2026, 1:04 PM | `Intl.DateTimeFormat` medium/short |
| `fmtUsd(36)` | 36,00 USD | USD 36.00 | currency code display; tiny amounts keep 5 decimals |

Missing values render as `—`; meaningful absences get a sentence instead (e.g. *Chưa có văn bản chuẩn để đánh giá độ chính xác.*).

## 6. Backend error localization

The backend already returns `{"error": {"code", "message", "details"}}` (jobs: `{"code", "message"}`; live WebSocket:
`{"type": "error", "code", "message"}`). The frontend owns the wording:

- `errors.<code>.title` — what happened; `errors.<code>.action` — what the user can do; the backend `message` is shown only
  under *Show technical details*; stack traces are never shown (job `details` are not displayed).
- `utils/errors.ts → describeError()` also maps browser errors (`NotAllowedError` → `mic_denied`, fetch failures →
  `network_error`) and links to the matching troubleshooting section of the User Guide.
- Unknown codes fall back to `errors.unknown` (or `errors.http` for `http_*`).
- Backend change (additive, contract unchanged): `app/core/errors.py → classify_exception()` maps CUDA out-of-memory to the
  stable code `gpu_out_of_memory` in the global handler, the job manager and the live session.
