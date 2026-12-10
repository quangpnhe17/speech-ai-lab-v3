// Locale-aware formatting (Intl). All functions read the current UI locale, so templates that call them
// re-render automatically when the language changes. Missing values render as an em dash.
import { currentLocale, intlTag, t } from '@/i18n'

export const NA = '—'

const isMissing = (v: unknown) => v === null || v === undefined || v === '' || (typeof v === 'number' && !isFinite(v))

/** Plain number with up to `digits` fraction digits (trailing zeros trimmed). */
export function fmtNum(v: unknown, digits = 3, minDigits = 0): string {
  if (isMissing(v)) return NA
  const n = Number(v)
  if (isNaN(n)) return String(v)
  return new Intl.NumberFormat(intlTag(), { maximumFractionDigits: digits, minimumFractionDigits: Math.min(minDigits, digits) }).format(n)
}

/** Integer with grouping. */
export function fmtInt(v: unknown): string {
  return fmtNum(v, 0)
}

/** A fraction (0.0576) as a percentage (5,76%). */
export function fmtPct(v: unknown, digits = 1): string {
  if (isMissing(v)) return NA
  return new Intl.NumberFormat(intlTag(), { style: 'percent', minimumFractionDigits: digits, maximumFractionDigits: digits }).format(Number(v))
}

/** A value already in percent units (e.g. CPU 764 → 764%). */
export function fmtPercentValue(v: unknown, digits = 0): string {
  if (isMissing(v)) return NA
  return fmtPct(Number(v) / 100, digits)
}

/** Bytes using binary multiples (1 KB = 1024 B), labelled KB/MB/GB as Windows does. */
export function fmtBytes(b?: number | null): string {
  if (isMissing(b)) return NA
  const u = ['B', 'KB', 'MB', 'GB', 'TB']
  let i = 0
  let v = Number(b)
  while (Math.abs(v) >= 1024 && i < u.length - 1) {
    v /= 1024
    i++
  }
  return `${fmtNum(v, i ? 1 : 0)} ${u[i]}`
}

/** Clock style (mm:ss or h:mm:ss) for timestamps and the recording timer. */
export function fmtDuration(s?: number | null): string {
  if (isMissing(s) || isNaN(Number(s))) return NA
  const v = Math.max(0, Number(s))
  const h = Math.floor(v / 3600)
  const m = Math.floor((v % 3600) / 60)
  const sec = Math.floor(v % 60)
  const mm = String(m).padStart(2, '0')
  const ss = String(sec).padStart(2, '0')
  return h ? `${h}:${mm}:${ss}` : `${mm}:${ss}`
}

/** Human readable duration: "30 phút", "2 phút 03 giây", "6,4 giây" / "30 min", "2 min 03 s". */
export function fmtDurationHuman(s?: number | null): string {
  if (isMissing(s) || isNaN(Number(s))) return NA
  const v = Math.max(0, Number(s))
  const vi = currentLocale() === 'vi'
  const U = vi ? { h: 'giờ', m: 'phút', s: 'giây' } : { h: 'h', m: 'min', s: 's' }
  if (v < 60) return `${fmtNum(v, v < 10 ? (v < 1 ? 2 : 1) : 0)} ${U.s}`
  const total = Math.round(v)
  const h = Math.floor(total / 3600)
  const m = Math.floor((total % 3600) / 60)
  const sec = total % 60
  if (h) return m ? `${h} ${U.h} ${String(m).padStart(2, '0')} ${U.m}` : `${h} ${U.h}`
  return sec ? `${m} ${U.m} ${String(sec).padStart(2, '0')} ${U.s}` : `${m} ${U.m}`
}

/** Seconds as a compact technical value: "0,95 s". */
export function fmtSeconds(s: unknown, digits = 2): string {
  if (isMissing(s)) return NA
  return `${fmtNum(s, digits)} s`
}

/** Real-time factor → "gấp 6,7 lần thời gian thực" / "6.7× faster than real time". RTF is processing ÷ audio duration. */
export function fmtSpeed(rtf: unknown): string {
  if (isMissing(rtf) || Number(rtf) <= 0) return NA
  const r = Number(rtf)
  if (r <= 1) return t('metrics.speedFaster', { x: fmtNum(1 / r, 1) })
  return t('metrics.speedSlower', { x: fmtNum(r, 1) })
}

export function fmtDate(iso?: string | null): string {
  if (!iso) return NA
  const d = new Date(iso)
  if (isNaN(d.getTime())) return String(iso)
  return new Intl.DateTimeFormat(intlTag(), { dateStyle: 'medium', timeStyle: 'short' }).format(d)
}

export function fmtTime(d: Date = new Date()): string {
  return new Intl.DateTimeFormat(intlTag(), { timeStyle: 'medium' }).format(d)
}

/** USD with code display ("36,50 USD" / "USD 36.50"); tiny amounts keep more digits. */
export function fmtUsd(v: unknown): string {
  if (isMissing(v)) return NA
  const n = Number(v)
  const digits = n !== 0 && Math.abs(n) < 0.01 ? 5 : 2
  return new Intl.NumberFormat(intlTag(), { style: 'currency', currency: 'USD', currencyDisplay: 'code', minimumFractionDigits: digits, maximumFractionDigits: digits }).format(n)
}

export function download(filename: string, content: string | Blob, type = 'text/plain;charset=utf-8') {
  const blob = content instanceof Blob ? content : new Blob([content], { type })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = filename
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}

export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text)
    return true
  } catch {
    // fallback for non-secure contexts
    const ta = document.createElement('textarea')
    ta.value = text
    ta.style.position = 'fixed'
    ta.style.opacity = '0'
    document.body.appendChild(ta)
    ta.select()
    const ok = document.execCommand('copy')
    ta.remove()
    return ok
  }
}
