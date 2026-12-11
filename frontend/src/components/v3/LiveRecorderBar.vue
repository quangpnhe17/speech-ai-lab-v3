<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Pause, Play } from 'lucide-vue-next'

/**
 * Live recording control, modelled on iPhone Voice Memos + speech-to-text web apps:
 * - round record button (red dot → red stop square) with a ring that grows with the real input level;
 * - scrolling waveform (newest audio enters at the red "now" line, older audio scrolls left), red while
 *   recording, grey while paused; dotted baseline ahead of the cursor;
 * - Voice-Memos style timer (mm:ss,d) driven by the captured audio duration, blinking REC dot;
 * - pause / resume; warning when the microphone delivers silence.
 * Levels come from the recorder: one RMS value per 100 ms PCM frame actually captured from the mic.
 */
const props = defineProps<{
  state: string // idle | connecting | loading | recording | paused | stopping | stopped
  levels: number[]
  level: number
  durationS: number
  levelDb?: number // live RMS level, dBFS
  peakDb?: number // peak hold, dBFS
  disabled?: boolean
}>()
const emit = defineEmits<{ start: []; stop: []; pause: []; resume: [] }>()

const FRAME_MS = 100
const BAR_W = 3
const GAP = 2
const STEP = BAR_W + GAP
const W = 300
const H = 40
const NOW_X = Math.round(W * 0.78) // red cursor position (iPhone keeps the playhead fixed while recording)
const VISIBLE = Math.ceil(NOW_X / STEP) + 2

const recording = computed(() => props.state === 'recording')
const paused = computed(() => props.state === 'paused')
const active = computed(() => recording.value || paused.value)
const starting = computed(() => props.state === 'connecting' || props.state === 'loading')
const stopping = computed(() => props.state === 'stopping')

// --- smooth scroll between 100 ms frames
const offset = ref(0) // 0..STEP px, how far the strip has slid since the last frame
let lastFrameAt = performance.now()
let raf = 0
watch(() => props.levels.length + (props.levels[props.levels.length - 1] ?? 0), () => {
  lastFrameAt = performance.now()
})
function tick() {
  if (recording.value) {
    const t = Math.min(1, (performance.now() - lastFrameAt) / FRAME_MS)
    offset.value = t * STEP
  }
  raf = requestAnimationFrame(tick)
}
onMounted(() => { raf = requestAnimationFrame(tick) })
onBeforeUnmount(() => cancelAnimationFrame(raf))

const bars = computed(() => {
  // idle: empty track (the previous recording's levels are not shown as if they were live)
  if (!active.value && !stopping.value) return []
  const src = props.levels.slice(-VISIBLE)
  const n = src.length
  return src.map((v, i) => {
    // sqrt lifts quiet speech; floor keeps a visible baseline tick
    const h = Math.max(2, Math.min(H - 4, Math.sqrt(Math.max(0, v)) * (H - 4)))
    const x = NOW_X - (n - i) * STEP + (STEP - offset.value)
    return { x, h, y: (H - h) / 2 }
  }).filter((b) => b.x > -BAR_W)
})

const silent = computed(() => {
  if (!recording.value) return false
  const recent = props.levels.slice(-30) // last 3 s
  return recent.length >= 30 && Math.max(...recent) < 0.02
})

const ringScale = computed(() => (recording.value ? 1 + Math.min(1, Math.sqrt(props.level)) * 0.55 : 1))

const timer = computed(() => {
  const t = Math.max(0, props.durationS)
  const mm = String(Math.floor(t / 60)).padStart(2, '0')
  const ss = String(Math.floor(t % 60)).padStart(2, '0')
  return `${mm}:${ss},${Math.floor((t * 10) % 10)}`
})

// Live level reading. Same zones as the post-recording assessment (app/audio/quality.py):
// good speech -28..-6 dBFS; quieter = "Nhỏ"; peaks >= -1 dBFS = about to clip.
const db = computed(() => Math.max(-90, props.levelDb ?? -100))
const pk = computed(() => Math.max(-90, props.peakDb ?? -100))
const levelZone = computed(() => {
  if (pk.value >= -1) return { cls: 'z-hot', text: 'Quá lớn' }
  if (db.value < -50) return { cls: 'z-silent', text: 'Im lặng' }
  if (db.value < -28) return { cls: 'z-low', text: 'Nhỏ' }
  return { cls: 'z-ok', text: 'Tốt' }
})
const fmtDb = (v: number) => (v <= -90 ? '−∞' : `${v < 0 ? '−' : ''}${Math.abs(v).toFixed(0)}`)

const statusText = computed(() => {
  if (starting.value) return 'Đang kết nối micro…'
  if (stopping.value) return 'Đang hoàn tất…'
  if (paused.value) return 'Tạm dừng'
  if (recording.value) return silent.value ? 'Không nghe thấy âm thanh' : 'Đang ghi'
  return 'Sẵn sàng ghi'
})

function onMain() {
  if (props.disabled || starting.value || stopping.value) return
  if (active.value) emit('stop')
  else emit('start')
}
</script>

<template>
  <div class="lrb" :class="{ 'is-rec': recording, 'is-paused': paused, 'is-silent': silent }">
    <button
      class="lrb-btn"
      :class="{ on: active }"
      :disabled="disabled || starting || stopping"
      :title="active ? 'Dừng ghi âm' : 'Bắt đầu ghi'"
      :aria-label="active ? 'Dừng ghi âm' : 'Bắt đầu ghi'"
      @click="onMain"
    >
      <span class="lrb-ring" :style="{ transform: `scale(${ringScale})` }"></span>
      <span class="lrb-core"><span :class="active ? 'lrb-square' : 'lrb-dot'"></span></span>
    </button>

    <div class="lrb-meta">
      <div class="lrb-status"><i class="lrb-rec-dot"></i>{{ statusText }}</div>
      <div class="lrb-timer">{{ timer }}</div>
    </div>

    <svg class="lrb-wave" :width="W" :height="H" :viewBox="`0 0 ${W} ${H}`" role="img" aria-label="Sóng âm micro">
      <line :x1="NOW_X" :y1="H / 2" :x2="W" :y2="H / 2" class="lrb-ahead" />
      <rect v-for="(b, i) in bars" :key="i" :x="b.x" :y="b.y" :width="BAR_W" :height="b.h" rx="1.5" class="lrb-bar" />
      <line :x1="NOW_X" y1="1" :x2="NOW_X" :y2="H - 1" class="lrb-now" />
      <circle :cx="NOW_X" cy="3" r="2.5" class="lrb-now-dot" />
    </svg>

    <div v-if="active" class="lrb-db" :class="levelZone.cls" title="Mức âm thanh micro (dBFS: 0 = mức tối đa có thể ghi; giọng nói tốt khoảng −28 đến −6)">
      <div class="lrb-db-main"><span class="lrb-db-val">{{ fmtDb(db) }}</span><span class="lrb-db-unit">dBFS</span></div>
      <div class="lrb-db-sub"><span class="lrb-db-zone">{{ levelZone.text }}</span> · Đỉnh {{ fmtDb(pk) }}</div>
    </div>

    <button
      v-if="active"
      class="lrb-pause"
      :title="paused ? 'Tiếp tục ghi' : 'Tạm dừng'"
      @click="paused ? emit('resume') : emit('pause')"
    >
      <Play v-if="paused" :size="15" />
      <Pause v-else :size="15" />
    </button>
  </div>
</template>

<style scoped>
.lrb {
  display: inline-flex; align-items: center; gap: 12px; height: 48px; padding: 0 12px 0 6px;
  border: 1px solid var(--v3-border, #e5e7eb); border-radius: 6px; background: #fff;
}
/* round record button with level ring */
.lrb-btn { position: relative; width: 40px; height: 40px; border: 0; padding: 0; background: transparent; cursor: pointer; flex: none; }
.lrb-btn:disabled { cursor: default; opacity: 0.6; }
.lrb-ring {
  position: absolute; inset: 2px; border-radius: 50%; background: rgba(220, 38, 38, 0.16);
  transition: transform 0.09s linear; transform-origin: center;
}
.lrb-core {
  position: absolute; inset: 4px; border-radius: 50%; border: 2px solid #dc2626; background: #fff;
  display: flex; align-items: center; justify-content: center;
}
.lrb-btn.on .lrb-core { background: #dc2626; }
.lrb-dot { width: 16px; height: 16px; border-radius: 50%; background: #dc2626; }
.lrb-square { width: 11px; height: 11px; border-radius: 2px; background: #fff; }
.lrb-btn:not(.on):hover .lrb-dot { transform: scale(1.1); }

.lrb-meta { display: flex; flex-direction: column; justify-content: center; min-width: 96px; line-height: 1.15; }
.lrb-status { font-size: 11.5px; color: var(--v3-text-secondary, #64748b); display: inline-flex; align-items: center; gap: 5px; white-space: nowrap; }
.lrb-rec-dot { width: 7px; height: 7px; border-radius: 50%; background: #cbd5e1; }
.is-rec .lrb-rec-dot { background: #dc2626; animation: lrb-blink 1s steps(1) infinite; }
.is-paused .lrb-rec-dot { background: #94a3b8; }
.is-silent .lrb-status { color: #b45309; }
.is-silent .lrb-rec-dot { background: #f59e0b; }
.lrb-timer { font-size: 20px; font-weight: 600; font-variant-numeric: tabular-nums; color: #0f172a; letter-spacing: 0.2px; }
.is-rec .lrb-timer { color: #b91c1c; }

.lrb-wave { flex: none; }
.lrb-bar { fill: #cbd5e1; }
.is-rec .lrb-bar { fill: #ef4444; }
.is-paused .lrb-bar { fill: #94a3b8; }
.is-silent .lrb-bar { fill: #f59e0b; }
.lrb-ahead { stroke: #cbd5e1; stroke-width: 1; stroke-dasharray: 2 3; }
.lrb-now { stroke: #dc2626; stroke-width: 1.5; }
.lrb-now-dot { fill: #dc2626; }
.lrb:not(.is-rec):not(.is-paused) .lrb-now, .lrb:not(.is-rec):not(.is-paused) .lrb-now-dot { stroke: #94a3b8; fill: #94a3b8; }

.lrb-db { display: flex; flex-direction: column; justify-content: center; min-width: 92px; line-height: 1.15; padding-left: 10px; border-left: 1px solid var(--v3-border, #e5e7eb); }
.lrb-db-main { display: flex; align-items: baseline; gap: 3px; }
.lrb-db-val { font-size: 18px; font-weight: 700; font-variant-numeric: tabular-nums; }
.lrb-db-unit { font-size: 10.5px; color: var(--v3-text-secondary, #64748b); }
.lrb-db-sub { font-size: 11px; color: var(--v3-text-secondary, #64748b); white-space: nowrap; font-variant-numeric: tabular-nums; }
.lrb-db-zone { font-weight: 600; }
.z-ok .lrb-db-val, .z-ok .lrb-db-zone { color: #15803d; }
.z-low .lrb-db-val, .z-low .lrb-db-zone { color: #b45309; }
.z-hot .lrb-db-val, .z-hot .lrb-db-zone { color: #dc2626; }
.z-silent .lrb-db-val, .z-silent .lrb-db-zone { color: #94a3b8; }
.lrb-pause {
  width: 32px; height: 32px; border-radius: 50%; border: 1px solid var(--v3-border, #e5e7eb); background: #fff;
  color: #0f172a; display: inline-flex; align-items: center; justify-content: center; cursor: pointer; flex: none;
}
.lrb-pause:hover { background: #f3f6f8; }
@keyframes lrb-blink { 50% { opacity: 0.2; } }
@media (prefers-reduced-motion: reduce) { .lrb-ring { transition: none; } .is-rec .lrb-rec-dot { animation: none; } }
</style>
