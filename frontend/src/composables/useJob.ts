import { ref, onBeforeUnmount } from 'vue'
import { api, wsUrl } from '@/api/client'

export interface Job {
  id: string
  kind: string
  status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled' | 'interrupted'
  progress: { done: number | null; total: number | null; message: string | null; [k: string]: any }
  error: { code: string; message: string; details?: any } | null
  result_ref: any
  started_at?: string
  completed_at?: string
}

const TERMINAL = ['completed', 'failed', 'cancelled', 'interrupted']

/** Follows a backend job via WebSocket (/ws/jobs/{id}); falls back to polling if WS fails. */
export function useJob() {
  const job = ref<Job | null>(null)
  let ws: WebSocket | null = null
  let timer: number | null = null
  let resolver: ((j: Job) => void) | null = null

  function stop() {
    ws?.close()
    ws = null
    if (timer) window.clearInterval(timer)
    timer = null
  }

  function update(j: Job) {
    job.value = j
    if (TERMINAL.includes(j.status)) {
      stop()
      resolver?.(j)
      resolver = null
    }
  }

  function poll(id: string) {
    if (timer) return
    timer = window.setInterval(async () => {
      try {
        update(await api.get(`/api/jobs/${id}`))
      } catch {
        /* keep polling */
      }
    }, 1000)
  }

  function follow(initial: Job): Promise<Job> {
    stop()
    job.value = initial
    const done = new Promise<Job>((r) => (resolver = r))
    if (TERMINAL.includes(initial.status)) {
      update(initial)
      return done
    }
    try {
      ws = new WebSocket(wsUrl(`/ws/jobs/${initial.id}`))
      ws.onmessage = (ev) => {
        const d = JSON.parse(ev.data)
        if (d.error && !d.id) return
        update(d)
      }
      ws.onerror = () => poll(initial.id)
      ws.onclose = () => {
        if (job.value && !TERMINAL.includes(job.value.status)) poll(initial.id)
      }
    } catch {
      poll(initial.id)
    }
    return done
  }

  async function cancel() {
    if (job.value) update(await api.post(`/api/jobs/${job.value.id}/cancel`))
  }

  onBeforeUnmount(stop)
  return { job, follow, cancel, stop }
}

export function progressPct(j: Job | null): number | null {
  if (!j || !j.progress.total || j.progress.done === null) return null
  return Math.round((j.progress.done / j.progress.total) * 100)
}
