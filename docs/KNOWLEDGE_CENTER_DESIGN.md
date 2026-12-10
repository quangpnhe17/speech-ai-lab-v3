# Knowledge Center & User Guide — Design and Content Authoring Spec

This document is both the design record of the in-app documentation modules (`/guide`, `/knowledge`)
and the **authoring contract** every content file must follow. The renderer
(`frontend/src/docs/markdown.ts`) implements exactly the syntax below; anything else is rendered as plain text.

## 1. Modules

| Module | Route | Purpose | Content folder |
|---|---|---|---|
| User Guide / Hướng dẫn sử dụng | `/guide/:slug?` | *How to use* the app (task oriented, step by step) | `frontend/src/content/guide/` |
| AI Knowledge Center / Kiến thức AI | `/knowledge/:slug?` | *Why it works* — mini handbook on Speech AI & Applied AI Engineering | `frontend/src/content/knowledge/` |
| Interactive tools | `/knowledge/tools` | Six calculators (also embeddable inside articles) | Vue components in `frontend/src/components/knowledge/calculators/` |

Both modules share one documentation layout (3 columns on desktop: article list with search · article · on-page table of contents;
drawer + collapsible TOC on small screens). Knowledge articles additionally have a **Basic / Technical** reading level switch.

Content is version-controlled Markdown, bundled at build time (`import.meta.glob(..., { query: '?raw' })`).
No CMS, no database, no runtime LLM, no runtime machine translation.

## 2. File layout (per article)

```
frontend/src/content/knowledge/
  meta/NN-slug.json        # shared metadata (language independent)
  vi/NN-slug.md            # Vietnamese body
  en/NN-slug.md            # English body (same structure and depth as vi)
frontend/src/content/guide/
  meta/NN-slug.json
  vi/NN-slug.md
  en/NN-slug.md
```

`NN` = two-digit order (`01`…`12`). The slug is the part after `NN-` and is the URL: `/knowledge/nvidia-parakeet`.

### 2.1 Metadata JSON

```json
{
  "id": "06",
  "slug": "nvidia-parakeet",
  "category": "models",
  "level": "basic+technical",
  "title": { "vi": "NVIDIA Parakeet", "en": "NVIDIA Parakeet" },
  "description": { "vi": "Một câu mô tả ngắn.", "en": "One short sentence." },
  "related": ["speech-recognition", "hardware-infrastructure"],
  "features": [{ "to": "/live", "label": { "vi": "Thử nhận diện trực tiếp", "en": "Try live transcription" } }],
  "lastVerified": "2026-12-09",
  "models": ["nvidia/parakeet-ctc-0.6b-Vietnamese"],
  "sources": [
    {
      "id": "hf-parakeet-vi",
      "title": "nvidia/parakeet-ctc-0.6b-Vietnamese — model card",
      "publisher": "NVIDIA / Hugging Face",
      "url": "https://huggingface.co/nvidia/parakeet-ctc-0.6b-Vietnamese",
      "type": "official",
      "verified": "2026-12-09"
    }
  ]
}
```

- `category` (knowledge): `foundations` (01–03) · `audio` (04–05) · `models` (06–09) · `engineering` (10–12).
  `category` (guide): `start` · `features` · `setup` · `help`.
- `related`: slugs **in the same module** (rendered as "Related articles / Kiến thức liên quan").
- `features`: links to app screens (`/`, `/live`, `/file`, `/benchmark`, `/history`, `/diarization`, `/summary`, `/tts`, `/models`, `/settings`) or to the other module (`/guide/setup-aws`, `/knowledge/nvidia-parakeet`).
- `sources.type`: `official` (vendor documentation / model card) · `paper` · `repo` · `standard` · `project` (a file of this repository) · `other`.
- `sources.verified`: the date the URL was **actually opened** and the cited fact checked. If a source could not be opened, keep it out of `sources` and mark the claim as unverified in the body.
- The **References / Tài liệu tham khảo** section and **Related** section are rendered automatically from metadata: do **not** write them in the Markdown body.

### 2.2 Markdown body

The body starts with a short front matter (title and description in that language — must match meta):

```markdown
---
title: NVIDIA Parakeet
description: One short sentence.
---
```

Then normal CommonMark + GFM tables. **Raw HTML is disabled** (it is shown as text), so never write HTML tags.

| Syntax | Meaning |
|---|---|
| `## Heading {#anchor-id}` | Section with a stable anchor. Use explicit ids on every `##` and `###`; **the same ids in vi and en** (so links and the reading position survive a language switch). Ids: lowercase ascii, digits, `-`. |
| `[text](/knowledge/slug#anchor)` · `[text](/guide/slug)` · `[text](/live)` | Internal link (SPA navigation). |
| `[text](https://…)` | External link — opens in a new tab with `rel="noopener noreferrer"`. Only `https:` links are allowed. |
| `[ref:source-id]` | Inline citation → superscript link to the reference with that `id` in meta `sources`. |
| `$x^2$` / `$$ … $$` (display, on their own lines) | KaTeX formula. **Never use `$` for money** — write `0,36 USD` / `USD 0.36`. |
| ```` ```python ```` / `ts` / `java` / `bash` / `powershell` / `json` / `text` | Code block with syntax highlighting and a copy button. |
| ```` ```mermaid ```` | Diagram (Mermaid, rendered client-side, click to enlarge). Keep diagrams simple: `flowchart LR/TD`, `sequenceDiagram`. Quote labels that contain punctuation: `A["Audio 16 kHz"]`. No `click`/`href` directives. |
| ```` ```calculator ```` with one line `model-memory` / `audio-size` / `rtf` / `wer-cer` / `concurrency` / `cost` | Embeds the interactive calculator. |
| `::: basic` … `:::` | Shown **only in Basic** reading level (plain-language explanation). |
| `::: technical` … `:::` | Shown **only in Technical** reading level (mechanisms, formulas, code, trade-offs). |
| `::: note` / `::: tip` / `::: warning` … `:::` | Callouts. |
| `::: vendor` … `:::` | "Vendor-published information" — claims taken from a provider's documentation/model card. |
| `::: project` … `:::` | "Measured in this project" — numbers from `docs/BENCHMARK_REPORT.md` / `data/benchmarks`. Always state run id or report section. |
| `::: unverified` … `:::` | "Assumption / not yet verified" — anything not checked against a source or a measurement. |

Text outside `basic` / `technical` blocks is shown at **both** levels. A container may have a title: `::: warning Không tự chuyển WER thành độ chính xác`.
To put callouts inside a `technical`/`basic` block, the outer block uses **four** colons: `:::: technical` … `::::`.

### 2.3 Article structure (Knowledge Center)

Each chapter follows the content standard (adapt headings to the topic, depth over uniform length):

1. Tổng quan / Overview `{#overview}`
2. Công nghệ giải quyết vấn đề gì? / What problem does it solve? `{#problem}`
3. Giải thích đơn giản / Simple explanation `{#simple}` — mostly `::: basic`
4. Kiến trúc / Architecture `{#architecture}` — with a diagram
5. Cơ chế hoạt động / How it works `{#how-it-works}` — `::: technical` for internals
6. Ví dụ thực tế / Worked example `{#example}`
7. Phân tích chuyên sâu / Deep dive `{#deep-dive}` — `::: technical`
8. Ưu điểm / Advantages `{#advantages}`
9. Hạn chế / Limitations `{#limitations}`
10. Hiểu nhầm phổ biến / Common misconceptions `{#misconceptions}`
11. Ứng dụng trong Speech AI Benchmark Lab / In this lab `{#in-this-lab}`
12. Related & 13. References — generated from metadata.

Concept-heavy chapters (e.g. chapter 01 lists ~16 concepts) can group concepts as `###` subsections under 4–7.

**Both levels must be real content.** Basic is not a shortened Technical; Technical is not Basic with harder words.
Vietnamese and English versions must be **equivalent in content and depth** (written, not machine-translated word for word).

### 2.4 Truthfulness rules (mandatory)

- Distinguish (1) general technical knowledge, (2) vendor-published information (`::: vendor` + `[ref:…]`),
  (3) project measurements (`::: project`), (4) assumptions (`::: unverified`).
- Never invent capabilities, licenses, parameter counts, architectures, prices, limits or benchmark numbers.
- Volatile facts (model availability, supported languages, regions, limits, pricing, SDK versions, hardware requirements)
  must carry the verification date ("as of 2026-12-09 per …").
- Project numbers must match `docs/BENCHMARK_REPORT.md` exactly and keep its caveats (VIVOS is clean read speech;
  PhoWhisper 0.64% WER is suspected data contamination and must not be used for ranking; fp16 autocast was slower and less accurate;
  Gemini / AWS were **not** tested — no credentials).
- WER is not "100% − accuracy"; WER can exceed 100%; RTF is not live latency; zero API fee ≠ zero operating cost.
- Amazon Polly is TTS and is never part of the ASR benchmark.

### 2.5 Writing style

- Vietnamese: natural, professional; keep technology names and acronyms in English (CPU, GPU, VRAM, WER, RTF, CTC, FP16…),
  explain each acronym the first time it appears in Basic text.
- Short paragraphs, informative headings, tables for comparisons, one idea per paragraph. No emoji, no marketing tone.
- Do not turn every paragraph into a callout. Callouts are for vendor claims, project data, caveats and tips.

## 3. Rendering pipeline

`markdown-it` (html disabled, linkify off) → custom rules (heading ids, `[ref:]`, containers, fences) → **DOMPurify** sanitize →
`v-html` in `DocArticle.vue`. After mount: Mermaid (lazy-loaded, `securityLevel: 'strict'`) renders diagram blocks; calculators are
mounted as Vue components at their placeholders; internal links are intercepted for router navigation; copy buttons are attached
to code blocks. External links get `target="_blank" rel="noopener noreferrer"`; non-`https`/non-internal links are dropped.

Implementation notes (decided during the browser review):

- Mermaid's SVG is inserted as returned in `strict` mode. Mermaid escapes label text and removes scripts / click handlers
  itself (it uses DOMPurify internally); a second generic DOMPurify pass removed the label markup inside `<foreignObject>`,
  so it was dropped for diagrams only. Article HTML is still always sanitized.
- Sources of type `project` use repository-relative paths as `url`; the References list shows them as a file path
  (not a link). Only `https:` URLs become external links.
- The level filter removes the other level's blocks before rendering, so the table of contents and search anchors always
  match what is on screen. A link to a section that only exists in Technical switches the reader to Technical automatically.
- The documentation screens live inside the normal app layout (the global sidebar collapses to an icon rail on `/guide` and
  `/knowledge`). A separate layout component would unmount the kept-alive Live / File / Benchmark views and stop a recording.

## 6. Files

| Path | Role |
|---|---|
| `frontend/src/docs/markdown.ts` | Renderer, sanitizer, heading ids, citations, level filter, accent folding |
| `frontend/src/docs/content.ts` | Loads meta + bodies with `import.meta.glob`, categories, search index |
| `frontend/src/components/docs/DocsShell.vue` | 3-column layout, search, categories, TOC, level switch, references, prev/next, reading position |
| `frontend/src/components/docs/DocArticle.vue` | Mermaid, copy buttons, internal links, diagram zoom, calculator mounting |
| `frontend/src/components/knowledge/KnowledgeCalculator.vue` + `frontend/src/utils/calculators/` | The six calculators (pure functions are unit-tested) |
| `frontend/scripts/build-docs.mjs` | Regenerates `docs/USER_GUIDE_VI.md`, `docs/USER_GUIDE_EN.md`, `docs/GEMINI_SETUP_GUIDE.md`, `docs/AWS_SETUP_GUIDE.md`, `docs/KNOWLEDGE_CONTENT_INDEX.md` from the same content |
| `frontend/tests/unit/content.spec.ts` | Every article renders at both levels in both languages; citations, calculators, internal links, anchors, UI help links resolve; vi/en anchors identical; accent-insensitive search |

## 4. Search

Client-side index built from all articles of the current UI language (title, description, headings, plain text).
Queries and text are normalized: NFD → strip combining marks → `đ→d` → lowercase, so `nhan dien` finds `nhận diện`.
Results show the article, the matching section (anchor) and a snippet. The User Guide and the Knowledge Center have separate searches.

## 5. Reading experience

- Article width capped (~760 px), 16 px body text, 1.7 line height, clear h2/h3 hierarchy.
- Sticky TOC with active-section highlighting; anchor links on headings; previous/next article.
- Last read article + scroll position stored in `localStorage` (`kc.lastRead`), offered as "Continue reading".
- Tables scroll horizontally inside their own container; code blocks never widen the page.
- Reading level (Basic / Technical) stored in `localStorage` (`kc.level`).
