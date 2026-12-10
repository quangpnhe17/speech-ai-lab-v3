---
title: Setting up Google Gemini
description: Create a Gemini API key in Google AI Studio, configure the backend, check the model and the connection, run a safe first test, and understand cost, rate limits and privacy.
---

## Overview {#overview}

Google Gemini is a multimodal large language model (LLM) that can listen to audio and write down what it hears. In this lab Gemini is used in two places:

| Where | What Gemini does | Setting that picks the model |
|---|---|---|
| Recognition technology on Live, File and Benchmark | Speech-to-text: audio is sent in chunks (or as a whole file for long audio) with a transcription prompt | `GEMINI_STT_MODEL` |
| [Summarization](/summary) | Produces a structured summary of a transcript (JSON validated against a schema) [ref:summarizers-code] | `GEMINI_SUMMARY_MODEL` |

Both use the same API key, `GEMINI_API_KEY`, which is read **only by the backend** [ref:config].

::: warning Not yet tested in this project
The Gemini integration is implemented but has **never been run against the real API** in this project, because no API key was available. No Gemini accuracy, speed or cost figures exist in `docs/BENCHMARK_REPORT.md` [ref:bench-report]. Treat your first run as the first real test: start with a short, non-sensitive clip and check the result and the bill.
:::

Setup in short:

1. Create an API key in Google AI Studio.
2. Put it in `backend/.env` as `GEMINI_API_KEY`.
3. Optionally adjust the model and timeout settings.
4. Restart the backend.
5. Click **Check (Kiểm tra)** in [Model Management](/models).
6. Run a short real test and read the token usage.

## How the request flows {#how-it-works}

```mermaid
sequenceDiagram
    participant UI as Browser (frontend)
    participant BE as Lab backend
    participant G as Gemini API
    UI->>BE: Start transcription (confirm cloud = yes)
    Note over UI,BE: The browser never sees the API key
    BE->>G: generate_content(prompt + audio chunk) with GEMINI_API_KEY
    G-->>BE: text + usage metadata (tokens)
    BE-->>UI: transcript, tokens, estimated cost
```

- The browser talks only to the lab backend. The key is attached by the backend when it calls Google, using the official `google-genai` SDK [ref:gemini-code].
- Every cloud call needs an explicit user action and a confirmation that audio will leave the computer; without the confirmation the backend answers `cloud_confirmation_required`, and with `ALLOW_CLOUD=false` all cloud providers are refused (`cloud_disabled`).
- Audio up to about 9 minutes is sent **inline** in the request (Google limits the total request to 20 MB [ref:gemini-audio]). Longer files are uploaded with the **Files API**, transcribed, and then deleted by the backend right after the request [ref:gemini-code]. Google also deletes uploaded files automatically after 48 hours [ref:gemini-files].

## Step 1 — Create an API key {#create-key}

Use only the official page. As of 2026-12-09 the steps are [ref:gemini-api-key]:

1. Sign in with a Google account and open **Google AI Studio** at [aistudio.google.com/apikey](https://aistudio.google.com/apikey) (the API Keys page is also at [aistudio.google.com/api-keys](https://aistudio.google.com/api-keys)).
2. Accept the Terms of Service if asked. New users get a default Google Cloud project and a key automatically.
3. If you already have Google Cloud projects, import the one you want first: **Dashboard → Projects → Import projects**, then create the key in that project on the API Keys page.
4. Copy the key once and store it in a password manager. Do not paste it into chats, tickets, screenshots or source files.

::: vendor Published by Google (Google AI Studio documentation, opened 2026-12-09)
Starting May 28, 2026, new keys created in AI Studio are created as "auth keys". Unrestricted standard keys must be secured or the Gemini API rejects them; the simplest fix is **Add restrictions → Restrict to Gemini API only** on the key in AI Studio [ref:gemini-api-key].
:::

Free Tier or Paid Tier? A new project starts on the **Free Tier**. To move to the **Paid Tier**, click **Set up billing** for the project in AI Studio, link a billing account and prepay [ref:gemini-billing]. The choice matters for cost, rate limits and privacy — read [Cost](#costs) and [Privacy](#privacy) before sending any real recordings.

## Step 2 — Put the key in backend/.env {#configure-env}

1. If `backend/.env` does not exist yet, create it from the template:

```powershell
cd backend
copy .env.example .env
```

2. Open `backend/.env` in a text editor and set the key on its own line (the template has a commented line `# GEMINI_API_KEY=`):

```text
GEMINI_API_KEY=paste-your-key-here
```

3. Save the file. `.env` must never be committed to Git; the template says so on its first line [ref:env-example].

::: warning Never in the frontend
Do not put the key in any file under `frontend/`, in a `VITE_...` variable, or in the browser. Anything shipped to the browser can be read by anyone who opens the page. Google's own guidance is "Do not hardcode API keys directly in web or mobile apps" and to call the API from a backend instead [ref:gemini-api-key]. The lab is designed this way: the [Settings](/settings) screen shows the key only as **set / unset** and the backend never returns its value.
:::

::: tip Environment variable or .env?
The backend reads settings from environment variables and from `backend/.env`. If a Windows environment variable `GEMINI_API_KEY` is also set, it takes precedence over the file — remove it if you want `.env` to be the single source. The app passes the key to the SDK explicitly, so a `GOOGLE_API_KEY` variable on your machine is not used by the lab.
:::

## Step 3 — Optional settings {#optional-settings}

These keys exist in `backend/app/core/config.py`; nothing else is read for Gemini [ref:config].

| Key | Default | What it changes |
|---|---|---|
| `GEMINI_API_KEY` | not set | Enables Gemini. Required |
| `GEMINI_STT_MODEL` | `gemini-3.5-flash-lite` | Model used for speech-to-text |
| `GEMINI_SUMMARY_MODEL` | `gemini-3.5-flash-lite` | Model used for summaries |
| `GEMINI_TIMEOUT_SECONDS` | `120` | Time limit of one HTTP request to Gemini |
| `GEMINI_MAX_RETRIES` | `3` | How many times a failed request is retried (only for 408, 429, 500, 502, 503, 504 and timeouts) |

::: vendor Model status (Google AI Studio documentation, opened 2026-12-09)
`gemini-3.5-flash-lite` is listed as **Stable**, accepts text, image, video, audio and PDF input, with an input limit of 1,048,576 tokens and an output limit of 65,536 tokens [ref:gemini-model-card]. `gemini-2.5-flash` is deprecated and requests to it are routed to `gemini-3.5-flash-lite` [ref:gemini-models]. Model names change: always confirm the code on the models page before changing `GEMINI_STT_MODEL`.
:::

::: technical How retries and timeouts behave
`call_with_retry` retries only retryable errors (HTTP 408, 429, 5xx, timeouts) with exponential backoff plus jitter: about 1–2 s, 2–3 s, 4–5 s …, capped at 30 s. After `GEMINI_MAX_RETRIES` failures a 429 becomes the app error `rate_limited`; other failures become `provider_error`. Each retry is a new request, so the usage of a run reports `retries` and `api_calls`. `GEMINI_TIMEOUT_SECONDS` is passed to the SDK client as the HTTP timeout. For models whose name contains `2.5-flash` the code sets the thinking budget to 0; for other models the model's default applies [ref:gemini-code].
:::

## Step 4 — Restart the backend {#restart}

Settings are read once when the backend process starts, so a new key or model name only takes effect after a restart:

```powershell
cd backend
.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Stop the running backend first (Ctrl+C in its terminal). Reloading the browser page is not enough.

## Step 5 — Check model availability {#check-availability}

1. Open [Model Management](/models).
2. Find the row **Google Gemini (LLM transcription)** (id `gemini`). Before the key is set it shows **Not configured (Chưa cấu hình dịch vụ)** with the reason `GEMINI_API_KEY not set`.
3. After the restart, click **Check (Kiểm tra)**.

What the backend really does for this check [ref:gemini-code] [ref:models-api]:

- confirms that the `google-genai` package is installed and the key is set;
- calls `models.get` for the model in `GEMINI_STT_MODEL`. This endpoint returns metadata — name, version, token limits, supported generation methods — and does not generate content [ref:gemini-models-api];
- returns `model available: models/...` with `input_token_limit` and `output_token_limit`, or the error text.

This proves three things at once: the key is accepted, the network path to Google works, and the model name exists for your key. It **does not** run any transcription, so it does not consume audio or output tokens.

::: note Summarization row
The row **Google Gemini** under summarization (id `summary-gemini`) uses a lighter check: it only confirms that `GEMINI_API_KEY` is set, without calling Google [ref:models-api]. Use the speech-to-text row's **Check** to test the key itself. If you set a different `GEMINI_SUMMARY_MODEL`, that model name is only validated at the first real summary.
:::

You can call the same check from PowerShell while the backend runs:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/models/gemini/health-check
```

## Step 6 — Test the connection end to end {#test-connection}

The check above already performs a real authenticated call. If it fails, read the `detail` text and use the table in [Troubleshooting](#troubleshooting). If you need to test outside the app (for example to rule out a backend problem), this one-liner from the `backend` folder repeats the same metadata call and prints only the model name — it reads the key from `.env` and never prints it:

```powershell
cd backend
.venv/Scripts/python.exe -c "from app.core.config import get_settings as g; from google import genai; c=genai.Client(api_key=g().gemini_api_key); print(c.models.get(model=g().gemini_stt_model).name)"
```

## Step 7 — Run a first real inference {#first-inference}

Use a **short, non-sensitive** clip: 10–30 seconds of your own voice reading a neutral sentence, or a public sample. Do not use student, customer or internal recordings for the first test.

1. Open [File Transcription](/file) and upload the clip.
2. Choose **Google Gemini** as **Recognition technology**.
3. Click **Start transcription (Bắt đầu nhận diện)** and confirm the cloud dialog.
4. Read the result summary: processing time, **API cost** and "cloud" as the location.
5. Open **Technical details (Chi tiết kỹ thuật)** and check the usage: `input_tokens`, `output_tokens`, `thinking_tokens` (if any), `api_calls` and `retries`.
6. Compare the transcript with what you actually said. Gemini is a generative model: it may paraphrase, normalise or, on silence or noise, invent text. Its timestamps are per chunk, not per word [ref:gemini-code].

To try summaries, paste a short text into [Summarization](/summary), choose Gemini and confirm.

## Cost {#costs}

Gemini is billed per **token**. Audio is converted to tokens at a fixed rate, and the transcript you get back is output tokens.

::: vendor Prices published by Google (Gemini Developer API pricing, opened 2026-12-09)
`gemini-3.5-flash-lite`, Standard **Paid Tier**, per 1 million tokens: input (text / image / video / audio) **0.30 USD**, output including thinking tokens **2.50 USD**. **Free Tier**: input and output free of charge [ref:gemini-pricing]. Audio is counted as **32 tokens per second** (1 minute = 1,920 tokens) [ref:gemini-audio]. Prices change; Google notes that billed prices may differ from the list — always re-check the pricing page.
:::

The lab's own price catalog `backend/configs/pricing.json` contains the same figures for `gemini-3.5-flash-lite` with `verified_at` 2026-12-09; it is what the **API cost** field and the [Cost estimate](/benchmark) tab use [ref:pricing-json].

### Worked example {#cost-example}

$$
\text{cost} = \frac{\text{input tokens}}{10^6}\times 0.30 + \frac{\text{output tokens}}{10^6}\times 2.50 \quad\text{(USD, paid tier)}
$$

| Audio | Audio tokens (32/s) | Input cost for audio | Output cost |
|---|---|---|---|
| 30 s test clip | 960 | 0.000288 USD | depends on output tokens |
| 1 hour | 115,200 | 0.03456 USD | assumption below |

For one hour, **assume** the transcript is 15,000 output tokens (this number is an assumption for illustration, not a measurement): 0.015 × 2.50 = 0.0375 USD, so roughly 0.072 USD per audio hour plus the prompt text. In chunked mode the transcription prompt is sent again with every chunk, so prompt tokens grow with the number of chunks. Use the real `input_tokens` / `output_tokens` from your first test to replace the assumption, and the `cost` calculator for monthly volumes:

```calculator
cost
```

::: unverified Not yet measured
No Gemini run has been billed in this project, so the real number of output and thinking tokens for Vietnamese transcripts is unknown. Whether `gemini-3.5-flash-lite` produces thinking tokens with the default configuration has not been checked; the usage field `thinking_tokens` will show it.
:::

Controls that help:

- In AI Studio you can set a **monthly spend cap per project** (experimental); billing has about 10 minutes of latency, so small overruns are possible [ref:gemini-billing].
- The lab only calls Gemini after an explicit action and confirmation, and benchmarks with cloud targets ask for confirmation of the cost.

## Rate limits {#rate-limits}

::: vendor Published by Google (Rate limits, opened 2026-12-09)
Limits are measured as requests per minute (RPM), input tokens per minute (TPM) and requests per day (RPD); exceeding any one of them triggers a rate-limit error. Limits apply **per project, not per API key**. RPD resets at midnight Pacific time. Limits depend on the model and on your usage tier, and your active limits are shown in Google AI Studio. Paid tiers 1–3 also have a rolling 10-minute spend limit that returns `429 RESOURCE_EXHAUSTED` [ref:gemini-rate-limits].
:::

What this means in the lab:

- Live transcription sends one request per chunk (10 s by default), so one live session makes about 6 requests per minute; several sessions or a benchmark with repeats multiply that.
- On a 429 the backend waits and retries up to `GEMINI_MAX_RETRIES` times, then shows a rate-limit error. Creating more keys in the same project does not raise the limit.
- Keep `MAX_CLOUD_WORKERS` (default 4) low when you benchmark on the Free Tier.

## Privacy {#privacy}

::: vendor Data use (Gemini Developer API pricing, opened 2026-12-09)
In the pricing tables, the row "Used to improve our products" is **Yes** for the Free Tier and **No** for the Paid Tier [ref:gemini-pricing]. Read the linked terms for the exact wording before deciding.
:::

Practical rules for this lab:

1. Use the Free Tier only with audio you would be comfortable publishing: your own test sentences or public datasets.
2. Do not send student, customer or internal recordings to any cloud service without the appropriate permission — the project README states the same rule.
3. Files uploaded for long audio are deleted by the lab right after use, and by Google after 48 hours at the latest [ref:gemini-files].
4. Transcripts and summaries are stored locally under `data/`; deleting them in [Benchmark History](/history) does not delete anything at Google.

## Keep the key safe {#security}

- Store the key only in `backend/.env` (or a secret manager on a server). Never commit it; never put it in the frontend [ref:gemini-api-key].
- Restrict the key to the Gemini API in AI Studio, and set billing alerts or a spend cap.
- If the key leaks: create a new key, update `backend/.env`, restart the backend, check that **Check** succeeds, then disable the old key and review usage [ref:gemini-api-key].

## Troubleshooting {#troubleshooting}

| What you see | Likely cause | What to do |
|---|---|---|
| **Not configured**, `GEMINI_API_KEY not set` | Key missing, or backend not restarted | Check `backend/.env`, then [restart](#restart) |
| `google-genai not installed` | Cloud extras not installed | From `backend`: `py -m uv pip install --python .venv/Scripts/python.exe -e ".[cloud]"` |
| Check fails with 400 / 401 / 403 / "API key not valid" | Wrong key, key disabled, or an unrestricted key that Google now rejects | Copy the key again; restrict it to the Gemini API [ref:gemini-api-key] |
| Check fails with 404 / model not found | `GEMINI_STT_MODEL` has a wrong or retired name | Confirm the model code on the models page [ref:gemini-models] |
| `rate_limited` (429) | RPM / TPM / RPD or spend limit reached | Wait, reduce parallel work, check limits in AI Studio [ref:gemini-rate-limits] |
| Timeouts on long chunks | Slow network or large request | Increase `GEMINI_TIMEOUT_SECONDS`, use shorter chunks |
| `payload_too_large` (413) | Inline audio over the request limit | Use chunking, or let file mode upload long audio |
| `cloud_confirmation_required` (412) | Cloud consent not given | Confirm the dialog |
| `cloud_disabled` (403) | `ALLOW_CLOUD=false` in `backend/.env` | Set `ALLOW_CLOUD=true` and restart, if cloud use is allowed |

## Checklist {#checklist}

- [ ] Key created in Google AI Studio and restricted to the Gemini API
- [ ] Billing tier chosen consciously (Free Tier data may be used to improve Google's products)
- [ ] `GEMINI_API_KEY` set in `backend/.env` only
- [ ] Backend restarted
- [ ] **Check** returns `model available: ...`
- [ ] A 10–30 s non-sensitive clip transcribed, tokens and cost reviewed
- [ ] Spend cap or billing alert set
