# Tri Duc Legacy Baseline — status: **BLOCKED**

Inspected 2026-12-09 (read-only; nothing copied, nothing modified). Live status: `GET /api/benchmarks/legacy-status`
(`backend/app/legacy/triduc.py`, search root `D:\triduc` or `TRIDUC_SOURCE_DIR`).

## Source found

| Path | Content | Version |
|---|---|---|
| `D:\triduc\triduc-backend-develop\...` | Spring Boot microservice skeleton: api-gateway (`ApiGatewayApplication`, `SecurityConfig`), sample-service (Sample CRUD), Docker/Grafana/Loki/Prometheus config, `application.properties` | No Git metadata; zip dated 2025-09-04 |
| `D:\triduc\triduc-frontend-develop\...` | Vue/Vite app: Login, Users, layouts, icons, `Test.vue` | No Git metadata; zip dated 2025-09-04 |

No Speech-to-Text code exists in this snapshot (searched `.java`, `.vue`, `.ts`, `.js`, `.yml`, `.properties` for
gemini / speech / websocket / AudioContext / getUserMedia / pcm).

## Missing files (needed to reproduce Phase 1 exactly)

`SpeechToTextDialog.vue`, `Discussion.vue`, `constants.ts`, `MultiTypeWebSocketHandler.java`, `GeminiService.java`,
`AudioConstants.java`, `WebSocketConfig.java`, the `application.yml` with the Gemini model id, and the original prompt.

## What the lab does meanwhile

- No target is called "Tri Duc Legacy Baseline".
- The *Legacy comparison* preset contains a **Phase-1-style approximation** (Gemini, fixed 10 s, concatenation) built from
  the business description, explicitly labelled as an approximation. It cannot run either (no `GEMINI_API_KEY`).
- The improved pipelines (pause-driven segmentation, alignment merge) are measured with Parakeet; their gain over
  fixed 10 s on the same engine is reported in `BENCHMARK_REPORT.md` — this is the *pipeline* effect, not a comparison with
  the real Phase 1 system.

## Model availability (Gemini lifecycle, official deprecations page, read 2026-12-09)

gemini-2.0-flash family shut down 2026-06-01; gemini-2.5-flash and 2.5-pro shut down 2026-12-01 (requests routed to newer
models). If Phase 1 used one of these, an exact reproduction is impossible; it would have to be named **Reproduced Legacy
Baseline** with the replacement model stated, and the same replacement model used for the "Improved Gemini" pipeline.

## To unblock

1. Provide the Tri Duc STT source (files above) in `TRIDUC_SOURCE_DIR`; the status endpoint switches to
   `AVAILABLE_FOR_AUDIT`.
2. Provide `GEMINI_API_KEY` and confirm that recordings may be sent to Google.
3. Audit, extract the original behaviour (sample rate, PCM/WAV encoding, chunk size, prompt, context, merge, retry), record
   differences, implement as a provider pipeline, run experiment group G.
