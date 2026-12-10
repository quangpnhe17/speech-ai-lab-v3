// Pure functions behind the Knowledge Center calculators (unit-tested). No prices or benchmark numbers are built in.

export interface Invalid { ok: false; error: 'required' | 'positive' | 'range' | 'empty' }
const bad = (error: Invalid['error']): Invalid => ({ ok: false, error })
const num = (v: unknown) => (v === null || v === undefined || v === '' ? NaN : Number(v))

// ---------- model weights memory ----------
export const PRECISION_BITS: Record<string, number> = { FP32: 32, FP16: 16, BF16: 16, INT8: 8, INT4: 4 }

/** Weights only: parameters × bits ÷ 8. Excludes activations, runtime (CUDA context, allocator cache) and framework overhead. */
export function modelMemory(params: unknown, bitsPerParam: unknown): { ok: true; bytes: number } | Invalid {
  const p = num(params)
  const b = num(bitsPerParam)
  if (isNaN(p) || isNaN(b)) return bad('required')
  if (p <= 0 || b <= 0) return bad('positive')
  if (b > 64) return bad('range')
  return { ok: true, bytes: (p * b) / 8 }
}

// ---------- uncompressed PCM size ----------
/** sample rate × (bit depth ÷ 8) × channels × seconds. Valid for uncompressed PCM (e.g. WAV), not for MP3/AAC. */
export function pcmSize(sampleRate: unknown, bitDepth: unknown, channels: unknown, seconds: unknown): { ok: true; bytes: number; bytesPerSecond: number } | Invalid {
  const [sr, bd, ch, s] = [sampleRate, bitDepth, channels, seconds].map(num)
  if ([sr, bd, ch, s].some(isNaN)) return bad('required')
  if (sr <= 0 || bd <= 0 || ch <= 0 || s < 0) return bad('positive')
  if (!Number.isInteger(ch) || ch > 64 || bd > 64) return bad('range')
  const bps = sr * (bd / 8) * ch
  return { ok: true, bytes: bps * s, bytesPerSecond: bps }
}

// ---------- real-time factor ----------
/** RTF = processing time ÷ audio duration. speed = 1 ÷ RTF ("× faster than real time"). */
export function realTimeFactor(audioSeconds: unknown, processingSeconds: unknown): { ok: true; rtf: number; speed: number } | Invalid {
  const a = num(audioSeconds)
  const p = num(processingSeconds)
  if (isNaN(a) || isNaN(p)) return bad('required')
  if (a <= 0 || p <= 0) return bad('positive')
  return { ok: true, rtf: p / a, speed: a / p }
}

// ---------- WER / CER ----------
// Same "normalized" mode as backend/app/benchmark/accuracy.py: NFC, lowercase, punctuation removed
// (hyphens inside words kept), whitespace collapsed; Vietnamese diacritics are always preserved.
const PUNCT_RE = /[.,!?;:…"'“”‘’()[\]{}«»/\\]|(?<!\w)[-–—]|[-–—](?!\w)/gu
export function normalizeText(s: string): string {
  return s.normalize('NFC').toLowerCase().replace(PUNCT_RE, ' ').replace(/\s+/g, ' ').trim()
}

export interface EditCounts { substitutions: number; deletions: number; insertions: number; hits: number; n: number }

/** Minimum-edit alignment counts between two token sequences (Levenshtein, ties prefer hits/substitutions). */
export function editCounts<T>(ref: T[], hyp: T[]): EditCounts {
  const n = ref.length
  const m = hyp.length
  const d: number[][] = Array.from({ length: n + 1 }, (_, i) => Array.from({ length: m + 1 }, (_, j) => (i === 0 ? j : j === 0 ? i : 0)))
  for (let i = 1; i <= n; i++)
    for (let j = 1; j <= m; j++) d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (ref[i - 1] === hyp[j - 1] ? 0 : 1))
  let i = n
  let j = m
  const c = { substitutions: 0, deletions: 0, insertions: 0, hits: 0, n }
  while (i > 0 || j > 0) {
    if (i > 0 && j > 0 && d[i][j] === d[i - 1][j - 1] + (ref[i - 1] === hyp[j - 1] ? 0 : 1)) {
      if (ref[i - 1] === hyp[j - 1]) c.hits++
      else c.substitutions++
      i--
      j--
    } else if (j > 0 && d[i][j] === d[i][j - 1] + 1) {
      c.insertions++
      j--
    } else {
      c.deletions++
      i--
    }
  }
  return c
}

export function werCer(reference: string, hypothesis: string): { ok: true; words: EditCounts; chars: EditCounts; wer: number; cer: number } | Invalid {
  const r = normalizeText(reference || '')
  const h = normalizeText(hypothesis || '')
  if (!r) return bad('empty')
  const words = editCounts(r.split(' '), h ? h.split(' ') : [])
  const chars = editCounts([...r], [...h])
  return {
    ok: true,
    words,
    chars,
    wer: (words.substitutions + words.deletions + words.insertions) / words.n,
    cer: (chars.substitutions + chars.deletions + chars.insertions) / chars.n,
  }
}

// ---------- concurrency / capacity ----------
/**
 * Steady-state model for chunk-based live transcription with one model instance per worker:
 * each recording produces one chunk every `chunkSeconds`, each chunk needs `inferSeconds` of worker time.
 * Ignores burstiness, queueing variance, network and model-loading time — it is a lower bound, not a capacity promise.
 */
export function concurrency(chunkSeconds: unknown, inferSeconds: unknown, workers: unknown, recordings: unknown) {
  const [c, inf, w, r] = [chunkSeconds, inferSeconds, workers, recordings].map(num)
  if ([c, inf, w, r].some(isNaN)) return bad('required')
  if (c <= 0 || inf <= 0 || w <= 0 || r < 0) return bad('positive')
  if (!Number.isInteger(w) || !Number.isInteger(r)) return bad('range')
  const demand = (r * inf) / c // worker-seconds needed per second
  const utilization = demand / w
  const maxRecordings = Math.floor((w * c) / inf)
  const backlogGrowthPerMinute = Math.max(0, (demand - w) * 60) // seconds of unprocessed work added per minute
  return { ok: true as const, demand, utilization, maxRecordings, backlogGrowthPerMinute, stable: utilization < 1 }
}

// ---------- monthly cost ----------
/**
 * api = hours × unit price (cloud); infra = monthly infrastructure × share attributable to this workload.
 * Prices are user inputs — nothing is hardcoded.
 */
export function monthlyCost(hours: unknown, unitPrice: unknown, infraMonthly: unknown, utilizationPct: unknown) {
  const [h, u, inf, ut] = [hours, unitPrice, infraMonthly, utilizationPct].map((v) => (v === null || v === '' || v === undefined ? 0 : Number(v)))
  if ([h, u, inf, ut].some(isNaN)) return bad('required')
  if (h < 0 || u < 0 || inf < 0) return bad('positive')
  if (ut < 0 || ut > 100) return bad('range')
  const api = h * u
  const infra = inf * (ut / 100)
  const total = api + infra
  return { ok: true as const, api, infra, total, perHour: h > 0 ? total / h : null }
}
