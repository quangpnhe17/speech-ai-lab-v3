// Backend errors come as {error:{code,message,details}}; jobs as {code,message}. The frontend owns the wording:
// errors.<code>.title = what happened, errors.<code>.action = what the user can do. The raw message is only
// shown under "technical details" (never stack traces).
import { ApiError } from '@/api/client'
import { t, te } from '@/i18n'

export interface ErrorInfo { code: string; title: string; action: string; technical: string; help?: string }

// Where to read more for a given error code.
const HELP: Record<string, string> = {
  provider_not_configured: '/guide/troubleshooting#provider-not-configured',
  cloud_confirmation_required: '/guide/troubleshooting#cloud-confirmation',
  cloud_disabled: '/guide/troubleshooting#provider-not-configured',
  ffmpeg_missing: '/guide/troubleshooting#ffmpeg-missing',
  invalid_audio: '/guide/troubleshooting#upload-rejected',
  unsupported_format: '/guide/troubleshooting#upload-rejected',
  file_too_large: '/guide/troubleshooting#upload-rejected',
  model_load_failed: '/guide/troubleshooting#model-load-failed',
  download_failed: '/guide/troubleshooting#model-load-failed',
  gpu_out_of_memory: '/guide/troubleshooting#gpu-out-of-memory',
  provider_unavailable: '/guide/troubleshooting#gpu-disabled',
  device_unavailable: '/guide/troubleshooting#gpu-disabled',
  network_error: '/guide/troubleshooting#backend-offline',
  mic_denied: '/guide/live-transcription#browser-permission-denied',
  mic_unavailable: '/guide/live-transcription#mic-not-working',
  rate_limited: '/guide/setup-gemini',
}

function normalize(e: unknown): { code: string; message: string } {
  if (e instanceof ApiError) return { code: e.code, message: e.message }
  if (e && typeof e === 'object' && 'code' in (e as any)) return { code: String((e as any).code), message: String((e as any).message ?? '') }
  if (e instanceof DOMException || (e && typeof e === 'object' && 'name' in (e as any))) {
    const name = (e as any).name
    if (name === 'NotAllowedError' || name === 'SecurityError') return { code: 'mic_denied', message: (e as any).message }
    if (name === 'NotFoundError' || name === 'NotReadableError' || name === 'OverconstrainedError') return { code: 'mic_unavailable', message: (e as any).message }
  }
  if (e instanceof TypeError && /fetch|network/i.test(e.message)) return { code: 'network_error', message: e.message }
  if (e instanceof Error) return { code: e.message === 'WebSocket error' ? 'ws_error' : 'unknown', message: e.message }
  return { code: 'unknown', message: String(e ?? '') }
}

export function describeError(e: unknown): ErrorInfo {
  const { code, message } = normalize(e)
  const key = te(`errors.${code}.title`) ? code : code.startsWith('http_') ? 'http' : 'unknown'
  return {
    code,
    title: t(`errors.${key}.title`),
    action: t(`errors.${key}.action`),
    technical: message,
    help: HELP[code],
  }
}

/** One-line text for toasts: "What happened. What to do." */
export function errorText(e: unknown): string {
  const i = describeError(e)
  return `${i.title}. ${i.action}`
}
