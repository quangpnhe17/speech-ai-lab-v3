import { errorText } from '@/utils/errors'
// Thin fetch wrapper. Every backend error uses {error:{code,message,details}}.
export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string, public details?: unknown) {
    super(message)
  }
}

const base = () => (localStorage.getItem('apiBaseUrl') || '').replace(/\/$/, '')

export function apiUrl(path: string): string {
  return base() + path
}

export function wsUrl(path: string): string {
  const b = base()
  if (b) return b.replace(/^http/, 'ws') + path
  const proto = location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${proto}//${location.host}${path}`
}

async function handle<T>(res: Response): Promise<T> {
  const ct = res.headers.get('content-type') || ''
  const body = ct.includes('application/json') ? await res.json() : await res.text()
  if (!res.ok) {
    const e = (body as any)?.error
    throw new ApiError(res.status, e?.code || `http_${res.status}`, e?.message || String(body).slice(0, 300), e?.details)
  }
  return body as T
}

export const api = {
  async get<T = any>(path: string): Promise<T> {
    return handle<T>(await fetch(apiUrl(path)))
  },
  async post<T = any>(path: string, data?: unknown): Promise<T> {
    return handle<T>(
      await fetch(apiUrl(path), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: data === undefined ? undefined : JSON.stringify(data),
      }),
    )
  },
  async put<T = any>(path: string, data: unknown): Promise<T> {
    return handle<T>(
      await fetch(apiUrl(path), { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) }),
    )
  },
  async del<T = any>(path: string): Promise<T> {
    return handle<T>(await fetch(apiUrl(path), { method: 'DELETE' }))
  },
  async upload<T = any>(path: string, file: File, onProgress?: (pct: number) => void): Promise<T> {
    // XHR for real upload progress (fetch has no upload progress events)
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest()
      xhr.open('POST', apiUrl(path))
      xhr.upload.onprogress = (e) => e.lengthComputable && onProgress?.(Math.round((e.loaded / e.total) * 100))
      xhr.onload = () => {
        let body: any = xhr.responseText
        try {
          body = JSON.parse(xhr.responseText)
        } catch {
          /* text */
        }
        if (xhr.status >= 200 && xhr.status < 300) resolve(body)
        else reject(new ApiError(xhr.status, body?.error?.code || 'upload_failed', body?.error?.message || 'Upload failed'))
      }
      xhr.onerror = () => reject(new ApiError(0, 'network_error', 'Network error during upload'))
      const fd = new FormData()
      fd.append('file', file)
      xhr.send(fd)
    })
  },
}

/** Localized one-line message (kept for existing call sites). */
export function errMsg(e: unknown): string {
  return errorText(e)
}

export function rawErrMsg(e: unknown): string {
  if (e instanceof ApiError) return `${e.message} (${e.code})`
  return e instanceof Error ? e.message : String(e)
}
