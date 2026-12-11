import { ref, shallowRef, onBeforeUnmount } from 'vue'
import { api, wsUrl } from '@/api/client'
import { fmtTime } from '@/utils/format'
import workletUrl from '@/audio/pcm-worklet.ts?worker&url'

export type MicState = 'idle' | 'requesting' | 'ready' | 'denied' | 'error'
export type RecState = 'idle' | 'connecting' | 'loading' | 'recording' | 'paused' | 'stopping' | 'stopped'
export type WsState = 'closed' | 'connecting' | 'open' | 'reconnecting'

export interface Segment {
  index?: number
  start: number
  end: number
  text: string
  raw_text?: string
  display_text?: string
  new_paragraph?: boolean
  cut_reason?: string
  failed?: boolean
  latency_s?: number | null
  queue_wait_s?: number
  silence?: boolean
  target?: string
  words?: { word: string; start: number; end: number }[]
}

/** Per-target state of a session (Live Transcription has one target, Live Benchmark several). */
export interface TargetState {
  id: string
  label: string
  provider: string
  type?: string
  mode?: string
  device?: string | null
  partials?: boolean
  status: string
  reason?: string | null
  finals: Segment[]
  partial: Segment | null
  stats: any
  errors: { code: string; message: string }[]
  summary?: any
}

export interface TargetConfig {
  id: string
  label?: string
  provider: string
  device?: string | null
  precision?: string
  live?: Record<string, unknown>
  postprocessing?: Record<string, unknown>
  preprocessing?: Record<string, unknown>
}

const MAX_UNACKED_FRAMES = 1200 // 120 s of audio kept for resend after a reconnect

/**
 * Microphone capture (AudioWorklet, 16 kHz PCM16) streamed over WebSocket.
 * Capture never waits for the network/inference: frames are queued locally until ACKed by the
 * server and resent after a reconnect, so a slow AI or a short disconnect does not lose audio.
 */
export function useRecorder() {
  const micState = ref<MicState>('idle')
  const micError = ref<string | null>(null)
  const devices = ref<MediaDeviceInfo[]>([])
  const recState = ref<RecState>('idle')
  const wsState = ref<WsState>('closed')
  const level = ref(0)
  const levels = ref<number[]>([])
  // Live input level in dBFS (0 = digital full scale), from the real RMS/peak of each 100 ms frame
  const levelDb = ref(-100) // smoothed RMS dBFS (what the reading shows)
  const peakDb = ref(-100) // peak hold (~1.5 s)
  let peakHoldUntil = 0
  const durationS = ref(0)
  const finals = ref<Segment[]>([])
  const partial = ref<Segment | null>(null)
  const stats = ref<any>({})
  const events = ref<{ t: string; type: string; message: string }[]>([])
  const recordingId = ref<string | null>(null)
  const summary = ref<any>(null)
  const mode = ref<string>('')
  const lastError = ref<{ code: string; message: string } | null>(null)
  const inputSampleRate = ref<number | null>(null)
  const unackedWarning = ref(false)
  const targets = ref<Record<string, TargetState>>({})
  const targetOrder = ref<string[]>([])

  let ctx: AudioContext | null = null
  let stream: MediaStream | null = null
  let node: AudioWorkletNode | null = null
  const ws = shallowRef<WebSocket | null>(null)
  let seq = 0
  let lastAck = -1
  let unacked: { seq: number; buf: ArrayBuffer }[] = []
  let startCfg: any = null
  let reconnectAttempts = 0
  let stopResolve: ((s: any) => void) | null = null
  let pendingTargetErrors: { target: string; code: string; message: string }[] = []

  function log(type: string, message: string) {
    events.value.unshift({ t: fmtTime(), type, message })
    if (events.value.length > 200) events.value.pop()
  }

  async function listDevices() {
    try {
      devices.value = (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === 'audioinput')
    } catch {
      devices.value = []
    }
  }

  async function requestPermission(deviceId?: string) {
    micState.value = 'requesting'
    micError.value = null
    try {
      const s = await navigator.mediaDevices.getUserMedia({
        audio: { deviceId: deviceId ? { exact: deviceId } : undefined, channelCount: 1, echoCancellation: false,
          noiseSuppression: false, autoGainControl: true },
      })
      s.getTracks().forEach((t) => t.stop())
      micState.value = 'ready'
      await listDevices()
    } catch (e: any) {
      micState.value = e?.name === 'NotAllowedError' ? 'denied' : 'error'
      micError.value = e?.message || String(e)
    }
  }

  function sendFrame(buf: ArrayBuffer, s: number) {
    const sock = ws.value
    if (sock && sock.readyState === WebSocket.OPEN) {
      const out = new Uint8Array(4 + buf.byteLength)
      new DataView(out.buffer).setUint32(0, s, true)
      out.set(new Uint8Array(buf), 4)
      sock.send(out.buffer)
    }
  }

  function onFrame(msg: any) {
    const rms = msg.rms as number
    level.value = Math.min(1, rms * 4)
    const db = rms > 1e-6 ? 20 * Math.log10(rms) : -100
    levelDb.value = levelDb.value <= -99 ? db : levelDb.value * 0.6 + db * 0.4
    const pk = typeof msg.peak === 'number' && msg.peak > 1e-6 ? 20 * Math.log10(msg.peak) : -100
    const now = performance.now()
    if (pk >= peakDb.value || now > peakHoldUntil) {
      peakDb.value = pk
      peakHoldUntil = now + 1500
    }
    levels.value.push(level.value)
    if (levels.value.length > 300) levels.value.shift()
    if (recState.value !== 'recording') return // paused: keep meter, send nothing
    const s = seq++
    unacked.push({ seq: s, buf: msg.pcm })
    if (unacked.length > MAX_UNACKED_FRAMES) {
      // never silently: tell the user audio older than 120 s may be lost if the server stays unreachable
      unackedWarning.value = true
      unacked.shift()
      log('warning', 'Server unreachable for >120 s: oldest unacknowledged audio is being discarded locally')
    }
    durationS.value = (seq * 1600) / 16000
    sendFrame(msg.pcm, s)
  }

  function tgt(id?: string): TargetState | null {
    const k = id || targetOrder.value[0]
    return (k && targets.value[k]) || null
  }
  function setTargets(list: any[]) {
    const next: Record<string, TargetState> = {}
    for (const x of list) {
      const prev = targets.value[x.id]
      next[x.id] = { id: x.id, label: x.label || x.provider, provider: x.provider, type: x.type, mode: x.mode, device: x.device,
        partials: x.partials, status: x.status, reason: x.reason, finals: prev?.finals || [], partial: null, stats: prev?.stats || {},
        errors: prev?.errors || [] }
    }
    targets.value = next
    targetOrder.value = list.map((x) => x.id)
    for (const e of pendingTargetErrors.splice(0)) targets.value[e.target]?.errors.push({ code: e.code, message: e.message })
  }
  function applyFinal(d: any) {
    const ts = tgt(d.target)
    if (!ts) return
    if (d.prev_index !== undefined && d.prev_display_text !== undefined) {
      const p = ts.finals.find((f) => f.index === d.prev_index)
      if (p) p.display_text = d.prev_display_text
    }
    ts.finals.push(d)
    if (ts.partial && ts.partial.end <= d.end + 0.01) ts.partial = null
  }

  function handleMessage(d: any) {
    switch (d.type) {
      case 'ready':
        mode.value = d.mode
        if (d.targets) setTargets(d.targets)
        recState.value = 'recording'
        log('info', `ready: ${(d.targets || []).map((x: any) => `${x.label || x.provider}=${x.status}`).join(', ') || d.provider} (${d.mode}), cold start ${d.cold_start_s}s`)
        break
      case 'target_status': {
        const ts = tgt(d.target)
        if (ts) {
          ts.status = d.status
          ts.reason = d.reason ?? ts.reason
        }
        break
      }
      case 'status':
        recState.value = recState.value === 'connecting' ? 'loading' : recState.value
        log('info', d.message)
        break
      case 'ack':
        lastAck = d.seq
        unacked = unacked.filter((f) => f.seq > d.seq)
        break
      case 'partial': {
        const ts = tgt(d.target)
        if (ts) ts.partial = d
        if (!d.target || d.target === targetOrder.value[0]) partial.value = d
        break
      }
      case 'final':
        applyFinal(d)
        if (!d.target || d.target === targetOrder.value[0]) {
          finals.value = tgt(d.target)?.finals.slice() || [...finals.value, d]
          if (partial.value && partial.value.end <= d.end + 0.01) partial.value = null
        }
        break
      case 'stats':
        if (d.targets) for (const [k, v] of Object.entries(d.targets)) { const ts = tgt(k); if (ts) ts.stats = v }
        else if (d.target) { const ts = tgt(d.target); if (ts) ts.stats = d }
        if (!d.target || d.target === targetOrder.value[0]) stats.value = d
        break
      case 'backpressure':
        stats.value = { ...stats.value, backlog_s: d.backlog_s }
        log('warning', d.message)
        break
      case 'gap':
        log('warning', `sequence gap: expected ${d.expected}, got ${d.got}`)
        break
      case 'error':
        if (d.target) {
          const ts = tgt(d.target)
          log('error', `${d.target}: ${d.code}: ${d.message}`)
          if (ts) ts.errors.push({ code: d.code, message: d.message })
          else pendingTargetErrors.push({ target: d.target, code: d.code, message: d.message }) // before 'ready'
          // an engine's error belongs to that engine (shown on its own result) and never stops the session; if no
          // engine can run at all the server sends a separate session-level error
          break
        }
        lastError.value = { code: d.code || 'provider_error', message: d.message }
        log('error', `${d.code}: ${d.message}`)
        if (recState.value === 'connecting' || recState.value === 'loading') recState.value = 'idle'
        break
      case 'resumed':
        if (d.finals) finals.value = d.finals
        if (d.targets_finals) for (const [k, v] of Object.entries(d.targets_finals)) { const ts = tgt(k); if (ts) ts.finals = v as Segment[] }
        if (typeof d.resume_from_seq === 'number') {
          for (const f of unacked) if (f.seq >= d.resume_from_seq) sendFrame(f.buf, f.seq)
          log('info', `reconnected; resent ${unacked.filter((f) => f.seq >= d.resume_from_seq).length} frames`)
        }
        break
      case 'paused':
      case 'stopping':
        log('info', d.type)
        break
      case 'stopped':
        summary.value = d
        if (d.targets) for (const [k, v] of Object.entries<any>(d.targets)) { const ts = tgt(k); if (ts) { ts.summary = v; ts.status = v.status; ts.partial = null } }
        recState.value = 'stopped'
        partial.value = null
        stopResolve?.(d)
        cleanupAudio()
        break
    }
  }

  function connect(resume = false): Promise<void> {
    return new Promise((resolve, reject) => {
      wsState.value = resume ? 'reconnecting' : 'connecting'
      const sock = new WebSocket(wsUrl(`/ws/recordings/${recordingId.value}`))
      sock.binaryType = 'arraybuffer'
      sock.onopen = () => {
        wsState.value = 'open'
        reconnectAttempts = 0
        ws.value = sock
        if (!resume) sock.send(JSON.stringify(startCfg))
        resolve()
      }
      sock.onmessage = (ev) => handleMessage(JSON.parse(ev.data))
      sock.onerror = () => reject(new Error('WebSocket error'))
      sock.onclose = () => {
        ws.value = null
        wsState.value = 'closed'
        if (['recording', 'paused', 'loading'].includes(recState.value) && reconnectAttempts < 20) {
          reconnectAttempts++
          log('warning', `WebSocket closed, reconnecting (attempt ${reconnectAttempts})`)
          setTimeout(() => connect(true).catch(() => undefined), Math.min(5000, 500 * reconnectAttempts))
        }
      }
    })
  }

  /**
   * Start capture. ``targets`` = one or more recognition pipelines fed from this single microphone stream
   * (Live Benchmark); without it the V2 single-provider form is used.
   */
  async function start(opts: { deviceId?: string; provider?: string; device?: string; precision?: string; chunkSeconds?: number; partials?: boolean;
    name?: string; targets?: TargetConfig[]; confirmCloud?: boolean; live?: Record<string, unknown>; postprocessing?: Record<string, unknown> }) {
    lastError.value = null
    pendingTargetErrors = []
    finals.value = []
    targets.value = {}
    targetOrder.value = []
    partial.value = null
    summary.value = null
    seq = 0
    lastAck = -1
    unacked = []
    unackedWarning.value = false
    durationS.value = 0
    recState.value = 'connecting'
    const rec = await api.post('/api/recordings', { name: opts.name })
    recordingId.value = rec.id
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { deviceId: opts.deviceId ? { exact: opts.deviceId } : undefined, channelCount: 1, echoCancellation: false,
        noiseSuppression: false, autoGainControl: true },
    })
    ctx = new AudioContext()
    inputSampleRate.value = ctx.sampleRate
    await ctx.audioWorklet.addModule(workletUrl)
    const src = ctx.createMediaStreamSource(stream)
    node = new AudioWorkletNode(ctx, 'pcm-capture', { numberOfInputs: 1, numberOfOutputs: 0 })
    node.port.onmessage = (ev) => ev.data.type === 'frame' && onFrame(ev.data)
    src.connect(node)
    const tlist: TargetConfig[] = opts.targets?.length
      ? opts.targets
      : [{ id: 'main', provider: opts.provider!, device: opts.device, precision: opts.precision,
          live: opts.live || { strategy: 'adaptive', chunk_seconds: opts.chunkSeconds, partials: opts.partials },
          postprocessing: opts.postprocessing }]
    startCfg = { type: 'start', targets: tlist, confirm_cloud: !!opts.confirmCloud, sample_rate: 16000, name: opts.name }
    await connect(false)
  }

  function pause() {
    if (recState.value !== 'recording') return
    recState.value = 'paused'
    ws.value?.send(JSON.stringify({ type: 'pause' }))
  }

  function resume() {
    if (recState.value !== 'paused') return
    ws.value?.send(JSON.stringify({ type: 'resume' }))
    recState.value = 'recording'
  }

  function stop(): Promise<any> {
    const done = new Promise((r) => (stopResolve = r))
    recState.value = 'stopping'
    // stop capturing first; the server flushes the last (possibly < 1 chunk) audio and the backlog
    node?.disconnect()
    ws.value?.send(JSON.stringify({ type: 'stop' }))
    return done
  }

  function cleanupAudio() {
    node?.disconnect()
    node = null
    stream?.getTracks().forEach((t) => t.stop())
    stream = null
    ctx?.close().catch(() => undefined)
    ctx = null
    ws.value?.close()
  }

  onBeforeUnmount(() => {
    if (['recording', 'paused'].includes(recState.value)) ws.value?.send(JSON.stringify({ type: 'stop' }))
    cleanupAudio()
  })

  return { micState, micError, devices, recState, wsState, level, levels, levelDb, peakDb, durationS, finals, partial, stats, events,
    recordingId, summary, mode, lastError, inputSampleRate, unackedWarning, targets, targetOrder, listDevices, requestPermission, start,
    pause, resume, stop, lastAckRef: () => lastAck }
}
