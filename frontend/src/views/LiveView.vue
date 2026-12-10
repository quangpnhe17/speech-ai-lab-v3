<script setup lang="ts">
// Live recognition: ONE microphone capture, N engines in parallel (one independent target per engine on the
// backend session). Each engine has its own status, configuration and result stream.
import { ref, reactive, computed, onMounted, watch, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Mic, Pause, Play, Square, Download, Copy, Gauge, RefreshCw, Info, Database, Save, Calculator, RotateCcw, Maximize, Minimize,
  ChevronDown, SlidersHorizontal, Volume2, Filter, Waves, Minus, SpellCheck, Pilcrow, Maximize2 } from 'lucide-vue-next'
import DeviceSelect from '@/components/DeviceSelect.vue'
import SaveToDatasetDialog from '@/components/SaveToDatasetDialog.vue'
import EngineResultCard from '@/components/live/EngineResultCard.vue'
import EngineIcon from '@/components/live/EngineIcon.vue'
import LiveProcessingFields from '@/components/live/LiveProcessingFields.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import Collapsible from '@/components/common/Collapsible.vue'
import ErrorNotice from '@/components/common/ErrorNotice.vue'
import HelpLink from '@/components/common/HelpLink.vue'
import { useRecorder, type TargetConfig, type TargetState } from '@/composables/useRecorder'
import { useAppStore } from '@/stores/app'
import { useSessionStore } from '@/stores/session'
import { api, apiUrl, errMsg } from '@/api/client'
import { plainText } from '@/utils/transcript'
import { setupGuide } from '@/utils/providers'
import { LIVE_ENGINES, engineLabel, baselineCfg, cloneCfg, enabledTechniques, wordCount, type LiveEngineCfg } from '@/utils/liveEngines'
import { download, fmtDuration, fmtNum, fmtBytes, fmtSeconds, fmtPercentValue, fmtPct, copyText } from '@/utils/format'

defineOptions({ name: 'LiveView' })

const store = useAppStore()
const session = useSessionStore()
const router = useRouter()
const { t } = useI18n()
const rec = useRecorder()

// ------------------------------------------------------------------ configuration (persisted locally)
const STORAGE = 'live.engines.v4'
const selected = ref<string[]>([])
const shared = ref<LiveEngineCfg>(baselineCfg())
const own = ref<Record<string, LiveEngineCfg | null>>({})
const devs = reactive<Record<string, { device: string; precision: string }>>({})
const scope = ref<string>('shared')
const cfgOpen = ref(false)
const deviceId = ref('')
const view = reactive({ times: true, chunks: true })
const expanded = ref<string | null>(null)
let restored = false

function mergeCfg(saved: any): LiveEngineCfg {
  const b = baselineCfg()
  return { live: { ...b.live, ...(saved?.live || {}) }, preprocessing: { ...b.preprocessing, ...(saved?.preprocessing || {}) },
    postprocessing: { ...b.postprocessing, ...(saved?.postprocessing || {}) } }
}
function restore() {
  try {
    const s = JSON.parse(localStorage.getItem(STORAGE) || 'null')
    if (!s) return
    selected.value = (s.selected || []).filter((id: string) => LIVE_ENGINES.some((e) => e.id === id))
    shared.value = mergeCfg(s.shared)
    for (const [k, v] of Object.entries<any>(s.own || {})) own.value[k] = v ? mergeCfg(v) : null
    Object.assign(devs, s.devs || {})
    restored = true
  } catch {
    /* ignore a corrupt entry */
  }
}
restore()
watch([selected, shared, own, () => ({ ...devs })], () => {
  try {
    localStorage.setItem(STORAGE, JSON.stringify({ selected: selected.value, shared: shared.value, own: own.value, devs }))
  } catch {
    /* storage unavailable */
  }
}, { deep: true })

const modelOf = (id: string) => store.models.find((m) => m.id === id)
const engines = computed(() => LIVE_ENGINES.map((e) => ({ ...e, model: modelOf(e.id), ready: !!modelOf(e.id)?.configured, type: modelOf(e.id)?.type })))
const runnable = computed(() => selected.value.filter((id) => modelOf(id)?.configured))
const isLocal = (id: string) => modelOf(id)?.type === 'local'

function applyDefaults() {
  if (!store.models.length) return
  for (const e of LIVE_ENGINES) {
    if (isLocal(e.id) && !devs[e.id]) devs[e.id] = { device: store.settings?.default_device || 'cpu', precision: 'fp32' }
  }
  if (!restored && !selected.value.length) {
    const ready = LIVE_ENGINES.filter((e) => modelOf(e.id)?.configured).map((e) => e.id)
    selected.value = ready.length ? ready : [LIVE_ENGINES[0].id]
    if (store.settings) {
      shared.value.live.chunk_seconds = store.settings.live_chunk_seconds
      shared.value.live.partials = store.settings.live_partials
    }
  }
}
watch(() => [store.models.length, store.settings], applyDefaults)

const cfgFor = (id: string) => own.value[id] || shared.value
function toggleOwn(id: string, on: boolean) {
  own.value = { ...own.value, [id]: on ? cloneCfg(shared.value) : null }
}
const scopeCfg = computed<LiveEngineCfg>({
  get: () => (scope.value === 'shared' ? shared.value : cfgFor(scope.value)),
  set: (v) => (scope.value === 'shared' ? (shared.value = v) : (own.value = { ...own.value, [scope.value]: v })),
})
const scopeEditable = computed(() => scope.value === 'shared' || !!own.value[scope.value])
const ownList = computed(() => selected.value.filter((id) => own.value[id]))
function openCfg(s = 'shared') {
  scope.value = s
  cfgOpen.value = true
}
function resetBaseline() {
  scopeCfg.value = baselineCfg(shared.value.live.chunk_seconds, shared.value.live.partials)
}

function cfgSummary(id: string, c: LiveEngineCfg = cfgFor(id)): string {
  const l = c.live
  const seg = l.strategy === 'endpoint' ? `endpoint ${l.min_pause_s}s/${l.max_segment_s}s` : `${l.strategy} ${l.chunk_seconds}s`
  const tech = enabledTechniques(c)
  const dev = isLocal(id) ? ` · ${(devs[id]?.device || 'cpu').toUpperCase()}` : ''
  return `${seg} · ${tech.length ? tech.join(', ') : t('liveX.baseline')}${own.value[id] ? ` · ${t('liveX.ownCfg')}` : ''}${dev}`
}
function cfgTag(id: string): string {
  const n = enabledTechniques(cfgFor(id)).length
  if (own.value[id]) return t('liveX.ownCfg')
  return n ? t('liveX.techCount', { n }) : t('liveX.baseline')
}

// ------------------------------------------------------------------ recording
const canvas = ref<HTMLCanvasElement>()
const audioEl = ref<HTMLAudioElement>()
const resultsEl = ref<HTMLElement>()
const isFs = ref(false)
const res = ref<any>(null)
const startError = ref<unknown>(null)
const startedCfg = ref<Record<string, { summary: string; tag: string }>>({})
let resTimer: number | undefined

function onKey(e: KeyboardEvent) {
  if (!(e.shiftKey && e.code === 'Space')) return
  const el = e.target as HTMLElement | null
  if (el && (el.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName))) return
  e.preventDefault()
  if (['recording', 'paused'].includes(rec.recState.value)) stop()
  else if (!running.value) start()
}
const onFsChange = () => (isFs.value = !!resultsEl.value && document.fullscreenElement === resultsEl.value)
async function toggleFs() {
  if (document.fullscreenElement) await document.exitFullscreen().catch(() => undefined)
  else await resultsEl.value?.requestFullscreen?.().catch(() => undefined)
}

onMounted(async () => {
  applyDefaults()
  window.addEventListener('keydown', onKey)
  document.addEventListener('fullscreenchange', onFsChange)
  if (!navigator.mediaDevices?.getUserMedia) {
    rec.micState.value = 'error'
    rec.micError.value = t('live.mic.noApi')
    return
  }
  const perm = await (navigator.permissions as any)?.query?.({ name: 'microphone' }).catch(() => null)
  if (perm?.state === 'granted') rec.micState.value = 'ready'
  else if (perm?.state === 'denied') rec.micState.value = 'denied'
  await rec.listDevices()
  resTimer = window.setInterval(async () => {
    if (['recording', 'paused', 'stopping'].includes(rec.recState.value)) res.value = await api.get('/api/system/resources').catch(() => res.value)
  }, 2000)
})
onBeforeUnmount(() => {
  window.clearInterval(resTimer)
  window.removeEventListener('keydown', onKey)
  document.removeEventListener('fullscreenchange', onFsChange)
  session.live = null
})

watch(() => rec.levels.value.length, () => {
  const c = canvas.value
  if (!c || !c.clientWidth) return
  const g = c.getContext('2d')!
  const w = (c.width = c.clientWidth)
  const h = (c.height = c.clientHeight)
  g.clearRect(0, 0, w, h)
  const lv = rec.levels.value
  const bw = 4
  const n = Math.floor(w / bw)
  const first = Math.max(0, lv.length - n)
  for (let i = first; i < lv.length; i++) {
    const bh = Math.max(2, lv[i] * h * 0.9)
    // older bars fade, the newest are solid (live meter)
    g.fillStyle = rec.recState.value === 'paused' ? '#94a3b8' : `rgba(37, 99, 235, ${0.35 + 0.65 * ((i - first) / Math.max(1, lv.length - first))})`
    g.fillRect((i - first) * bw, (h - bh) / 2, bw - 1.5, bh)
  }
})

const running = computed(() => ['connecting', 'loading', 'recording', 'paused', 'stopping'].includes(rec.recState.value))
const phase = computed(() => (rec.lastError.value && rec.recState.value === 'idle' ? 'error' : rec.recState.value))
watch([() => rec.recState.value, () => rec.durationS.value], ([s, d]) => {
  session.live = ['connecting', 'loading', 'recording', 'paused', 'stopping'].includes(s) ? { state: s, durationS: d } : null
})

function targetFor(id: string): TargetConfig {
  const c = cloneCfg(cfgFor(id))
  const local = isLocal(id)
  return { id, label: engineLabel(id), provider: id, device: local ? devs[id]?.device || 'cpu' : null, precision: local ? devs[id]?.precision || 'fp32' : 'fp32',
    live: { ...c.live, partials: c.live.partials && local }, preprocessing: c.preprocessing, postprocessing: c.postprocessing }
}

async function start() {
  startError.value = null
  evaluation.value = null
  expanded.value = null
  const ids = LIVE_ENGINES.map((e) => e.id).filter((id) => runnable.value.includes(id))
  if (!ids.length) return ElMessage.warning(t('liveX.needEngine'))
  const cloud = ids.filter((id) => modelOf(id)?.type === 'cloud')
  let confirmCloud = false
  if (cloud.length) {
    try {
      await ElMessageBox.confirm(t('liveX.cloudConfirm', { list: cloud.map((id) => modelOf(id)?.vendor || engineLabel(id)).join(', ') }), t('common.cloudConfirmTitle'),
        { type: 'warning', confirmButtonText: t('common.continue'), cancelButtonText: t('common.cancel') })
      confirmCloud = true
    } catch {
      return
    }
  }
  cfgOpen.value = false
  startedCfg.value = Object.fromEntries(ids.map((id) => [id, { summary: cfgSummary(id), tag: cfgTag(id) }]))
  try {
    await rec.start({ deviceId: deviceId.value || undefined, confirmCloud, targets: ids.map(targetFor), name: `Live · ${ids.map(engineLabel).join(' / ')}` })
    rec.micState.value = 'ready'
  } catch (e: any) {
    rec.recState.value = 'idle'
    if (e?.name === 'NotAllowedError') rec.micState.value = 'denied'
    startError.value = e
  }
}
async function stop() {
  await rec.stop()
  ElMessage.success(t('live.saved'))
}

// ------------------------------------------------------------------ results
const sessionActive = computed(() => rec.targetOrder.value.length > 0)
interface Card { id: string; label: string; status: string; reason?: string | null; finals: any[]; partial: any; stats: any
  errors: { code: string; message: string }[]; config: string; tag: string; summary?: any }
const cards = computed<Card[]>(() => {
  if (sessionActive.value) {
    return rec.targetOrder.value.map((id) => rec.targets.value[id]).filter(Boolean).map((ts: TargetState) => ({
      id: ts.id, label: ts.label, status: ts.status, reason: ts.reason, finals: ts.finals, partial: ts.partial, stats: ts.stats, errors: ts.errors,
      config: startedCfg.value[ts.id]?.summary || '', tag: startedCfg.value[ts.id]?.tag || '', summary: ts.summary }))
  }
  return LIVE_ENGINES.filter((e) => selected.value.includes(e.id)).map((e) => ({
    id: e.id, label: e.label, status: modelOf(e.id)?.configured ? 'idle' : 'unconfigured', reason: null, finals: [], partial: null,
    stats: {}, errors: [], config: cfgSummary(e.id), tag: cfgTag(e.id) }))
})
const visibleCards = computed(() => (expanded.value ? cards.value.filter((c) => c.id === expanded.value) : cards.value))
const gridCols = computed(() => `repeat(${Math.max(1, Math.min(3, visibleCards.value.length))}, minmax(0, 1fr))`)

const audioSrc = computed(() => (rec.recState.value === 'stopped' && rec.recordingId.value ? apiUrl(`/api/recordings/${rec.recordingId.value}/audio`) : ''))
function seek(time: number) {
  if (audioEl.value) {
    audioEl.value.currentTime = time
    audioEl.value.play()
  }
}
async function copyCard(c: Card) {
  if (await copyText(plainText(c.finals))) ElMessage.success(t('common.copied'))
}
function downloadCard(c: Card) {
  const text = plainText(c.finals)
  const timed = c.finals.filter((f) => f.text).sort((a, b) => a.start - b.start).map((f) => `[${fmtDuration(f.start)} - ${fmtDuration(f.end)}] ${f.raw_text ?? f.text}`)
  const body = view.times ? `${text}\n\n---\n${timed.join('\n')}\n` : `${text}\n`
  download(`transcript_${c.id}_${rec.recordingId.value || 'live'}.txt`, body)
}

// ------------------------------------------------------------------ comparison (measured values only)
const reference = ref('')
const evaluation = ref<any>(null)
const evaluating = ref(false)
const savingRun = ref(false)
const saveOpen = ref(false)
const pick = (c: Card, k: string) => c.summary?.[k] ?? c.stats?.[k] ?? null
const statusLabel = (s: string) => (s === 'idle' ? t('liveX.ready') : s === 'unconfigured' ? t('liveX.notConfigured') : t(`lb.status.${s}`))
const rows = computed(() => cards.value.map((c) => {
  const ev = evaluation.value?.targets?.[c.id]
  return { ...c, firstText: pick(c, 'time_to_first_final_s'), latency: c.summary?.latency?.mean_s ?? c.stats?.latency_mean_s ?? null,
    rtf: pick(c, 'rtf'), words: wordCount(plainText(c.finals)),
    wer: ev?.available ? ev.normalized?.wer : null, cer: ev?.available ? ev.normalized?.cer : null }
}))
async function evaluate() {
  evaluating.value = true
  try {
    evaluation.value = await api.post(`/api/recordings/${rec.recordingId.value}/evaluate`, { reference_text: reference.value })
    ElMessage.success(t('liveX.evaluated', { n: Object.values<any>(evaluation.value.targets).filter((x) => x.available).length }))
  } catch (e) {
    ElMessage.error(errMsg(e))
  } finally {
    evaluating.value = false
  }
}
async function saveRun() {
  savingRun.value = true
  try {
    const r = await api.post('/api/benchmarks/from-live', { recording_id: rec.recordingId.value, name: null, reference_text: reference.value.trim() || null })
    ElMessage.success(t('lb.savedRun'))
    router.push(`/history/${r.benchmark_id}`)
  } catch (e) {
    ElMessage.error(errMsg(e))
  } finally {
    savingRun.value = false
  }
}
const goWith = (path: string) => router.push({ path, query: { recording: rec.recordingId.value } })
</script>

<template>
  <div class="page live-page">
    <PageHeader :title="t('live.title')" :description="t('liveX.description')" help="/guide/live-transcription" :help-label="t('live.helpLabel')" />
    <div class="layout">
      <div class="main-col">
        <!-- Recorder: one capture for every engine -->
        <section class="panel recorder">
          <div class="rec-top">
            <div class="rec-status" data-testid="rec-state" :data-state="rec.recState.value" role="status">
              <span class="rec-dot" :class="phase" aria-hidden="true" />
              <span class="rec-label">{{ t(`live.state.${phase}`) }}<template v-if="phase === 'recording'">…</template></span>
            </div>
            <span class="spacer" />
            <span class="timer" :class="{ on: rec.recState.value === 'recording' }" data-testid="duration" :aria-label="t('live.duration')">{{ fmtDuration(rec.durationS.value) }}</span>
            <template v-if="['recording', 'paused'].includes(rec.recState.value)">
              <el-tooltip :content="t('live.stop')" placement="top">
                <button type="button" class="round stop" @click="stop" :aria-label="t('live.stop')"><Square :size="12" fill="currentColor" /></button>
              </el-tooltip>
              <el-tooltip :content="rec.recState.value === 'paused' ? t('live.resume') : t('live.pause')" placement="top">
                <button type="button" class="round" @click="rec.recState.value === 'paused' ? rec.resume() : rec.pause()" :aria-label="rec.recState.value === 'paused' ? t('live.resume') : t('live.pause')">
                  <component :is="rec.recState.value === 'paused' ? Play : Pause" :size="14" /></button>
              </el-tooltip>
            </template>
          </div>
          <canvas ref="canvas" class="wave" data-testid="waveform" :aria-label="t('live.levelAria')" role="img" />
          <div class="controls">
            <el-button v-if="!running" type="primary" size="large" @click="start" :disabled="!store.health || !runnable.length" data-testid="btn-start">
              <Mic :size="16" class="ic" aria-hidden="true" /> {{ rec.recState.value === 'stopped' ? t('live.startNew') : t('liveX.startShortcut') }}
            </el-button>
            <template v-else>
              <el-button type="primary" size="large" @click="stop" :loading="rec.recState.value === 'stopping'" :disabled="!['recording', 'paused'].includes(rec.recState.value)" data-testid="btn-stop">
                <Mic :size="16" class="ic" aria-hidden="true" /> {{ t('liveX.stopShortcut') }}
              </el-button>
              <el-button v-if="rec.recState.value === 'recording'" size="large" @click="rec.pause" data-testid="btn-pause"><Pause :size="15" class="ic" aria-hidden="true" /> {{ t('live.pause') }}</el-button>
              <el-button v-if="rec.recState.value === 'paused'" size="large" @click="rec.resume" data-testid="btn-resume"><Play :size="15" class="ic" aria-hidden="true" /> {{ t('live.resume') }}</el-button>
            </template>
            <span class="muted hint">{{ t(`live.stateHint.${phase}`, { n: shared.live.strategy === 'endpoint' ? shared.live.max_segment_s : shared.live.chunk_seconds }) }}</span>
          </div>
          <ErrorNotice v-if="startError" :error="startError" />
          <ErrorNotice v-else-if="rec.lastError.value" :error="rec.lastError.value" />
          <div v-if="rec.unackedWarning.value" class="inline-note warn" style="margin-top: 8px"><Info :size="15" aria-hidden="true" />{{ t('live.unackedWarning') }}</div>
        </section>

        <!-- Engine choice: the ONLY place where engines are selected -->
        <section class="panel engines" data-testid="engine-select">
          <div class="panel-head">
            <h2>{{ t('liveX.chooseEngines') }} <span class="h-sub">({{ t('liveX.enginesSub') }})</span></h2>
            <span class="spacer" />
            <span class="muted">{{ t('liveX.enginesCount', { n: runnable.length, total: LIVE_ENGINES.length }) }}</span>
          </div>
          <el-checkbox-group v-model="selected" :disabled="running" class="chips">
            <div v-for="e in engines" :key="e.id" class="chip" :class="{ off: !e.ready, on: selected.includes(e.id) && e.ready }" :style="{ '--accent': e.color }">
              <el-checkbox :value="e.id" :disabled="!e.ready || running" :data-testid="`engine-check-${e.id}`">
                <span class="chip-in"><EngineIcon :id="e.id" :size="22" /><span class="chip-name">{{ e.label }}</span></span>
              </el-checkbox>
              <span v-if="!e.ready" class="tag off" :title="e.model?.configured_reason">{{ t('liveX.notConfigured') }}</span>
              <span v-else-if="own[e.id] && selected.includes(e.id)" class="tag">{{ t('liveX.ownCfg') }}</span>
              <router-link v-if="!e.ready" :to="setupGuide(e.id)" class="chip-link">{{ t('liveX.setupGuide') }}</router-link>
              <el-tooltip v-else :content="t('liveX.engineSettings', { name: e.label })" placement="top">
                <button type="button" class="chip-cfg" :disabled="running || !selected.includes(e.id)" @click="openCfg(e.id)" :aria-label="t('liveX.engineSettings', { name: e.label })" :data-testid="`engine-cfg-${e.id}`">
                  <ChevronDown :size="15" /></button>
              </el-tooltip>
            </div>
          </el-checkbox-group>
        </section>

        <!-- Results: 1 / 2 / 3 columns, one per engine -->
        <section ref="resultsEl" class="panel results" :class="{ fs: isFs }" data-testid="live-results">
          <div class="panel-head">
            <h2>{{ t('liveX.results') }} <span class="h-sub">({{ t('liveX.realtime') }})</span></h2>
            <span class="spacer" />
            <el-checkbox v-model="view.times" size="small" data-testid="view-times">{{ t('natural.showTimes') }}</el-checkbox>
            <el-checkbox v-model="view.chunks" size="small" data-testid="view-chunks">{{ t('natural.showChunks') }}</el-checkbox>
            <el-button size="small" @click="toggleFs" data-testid="btn-fullscreen"><component :is="isFs ? Minimize : Maximize" :size="14" class="ic" aria-hidden="true" />{{ isFs ? t('liveX.exitFullscreen') : t('liveX.fullscreen') }}</el-button>
          </div>
          <div v-if="cards.length" class="cards" :style="{ gridTemplateColumns: gridCols }" :data-cols="visibleCards.length">
            <EngineResultCard v-for="c in visibleCards" :key="c.id" :id="c.id" :label="c.label" :status="c.status" :reason="c.reason"
              :finals="c.finals" :partial="c.partial" :stats="c.stats" :errors="c.errors" :view="view" :config="c.config" :config-tag="c.tag" :recorded-s="rec.durationS.value"
              :session-active="sessionActive" :expanded="expanded === c.id" :can-expand="cards.length > 1"
              @copy="copyCard(c)" @download="downloadCard(c)" @expand="expanded = expanded ? null : c.id" @seek="seek" />
          </div>
          <div v-else class="empty">{{ t('liveX.needEngine') }}</div>
        </section>

        <!-- Summary & comparison: measured values only, "—" when not available -->
        <section v-if="cards.length" class="panel" data-testid="live-compare">
          <div class="panel-head"><h2>{{ t('liveX.summaryTitle') }} <span class="h-sub">({{ t('liveX.summarySub') }})</span></h2></div>
          <div class="table-wrap">
            <table class="cmp">
              <thead>
                <tr>
                  <th>{{ t('liveX.col.engine') }}</th>
                  <th>{{ t('liveX.col.status') }}</th>
                  <th class="num"><el-tooltip :content="t('liveX.colHelp.firstText')" placement="top"><span class="th-help">{{ t('liveX.ttft') }}</span></el-tooltip></th>
                  <th class="num"><el-tooltip :content="t('liveX.colHelp.rtf')" placement="top"><span class="th-help">{{ t('liveX.rtfShort') }}</span></el-tooltip></th>
                  <th class="num"><el-tooltip :content="t('liveX.colHelp.wer')" placement="top"><span class="th-help">{{ t('liveX.accuracy') }}</span></el-tooltip></th>
                  <th class="num">{{ t('liveX.col.words') }}</th>
                  <th class="act">{{ t('liveX.col.actions') }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="r in rows" :key="r.id" :data-testid="`cmp-row-${r.id}`">
                  <td class="eng"><EngineIcon :id="r.id" :size="20" />{{ r.label }}</td>
                  <td><span class="st" :class="r.status">{{ statusLabel(r.status) }}</span></td>
                  <td class="num" data-col="first" :title="r.latency != null ? t('liveX.meanLatency', { v: fmtSeconds(r.latency, 2) }) : undefined">{{ r.firstText != null ? fmtSeconds(r.firstText, 2) : '—' }}</td>
                  <td class="num" data-col="rtf">{{ r.rtf != null ? `${fmtNum(r.rtf, 2, 2)}×` : '—' }}</td>
                  <td class="num" data-col="wer" :title="r.cer != null ? t('liveX.cerTip', { v: fmtPct(r.cer) }) : undefined">{{ r.wer != null ? fmtPct(r.wer) : '—' }}</td>
                  <td class="num" data-col="words">{{ r.words }}</td>
                  <td class="act">
                    <el-button size="small" :disabled="!r.words" @click="copyCard(r)" :aria-label="`${t('common.copy')} ${r.label}`"><Copy :size="13" /></el-button>
                    <el-button size="small" :disabled="cards.length < 2" @click="expanded = expanded === r.id ? null : r.id" :aria-label="`${t('lb.expand')} ${r.label}`"><Maximize2 :size="13" /></el-button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div class="muted note">{{ t('liveX.compareNote') }}</div>
        </section>

        <!-- Shared recording, reference, next steps -->
        <section v-if="rec.recState.value === 'stopped'" class="panel" data-testid="after-stop">
          <div class="panel-head"><h2>{{ t('liveX.recording') }}</h2><span class="muted">{{ t('liveX.recordingNote') }}</span></div>
          <div class="player-row">
            <audio ref="audioEl" :src="audioSrc" controls data-testid="player" />
            <a :href="audioSrc" download><el-button><Download :size="15" class="ic" aria-hidden="true" />{{ t('live.downloadAudio') }}</el-button></a>
          </div>
          <label class="f-label" for="live-reference">{{ t('liveX.reference') }}</label>
          <el-input id="live-reference" v-model="reference" type="textarea" :rows="3" :placeholder="t('liveX.referencePh')" data-testid="live-reference" />
          <div class="muted note">{{ t('lb.referenceNote') }}</div>
          <div class="actions-bar">
            <el-button type="primary" :disabled="!reference.trim()" :loading="evaluating" @click="evaluate" data-testid="btn-evaluate"><Calculator :size="15" class="ic" aria-hidden="true" />{{ t('liveX.evaluate') }}</el-button>
            <el-button :loading="savingRun" @click="saveRun" data-testid="btn-save-run"><Save :size="15" class="ic" aria-hidden="true" />{{ t('lb.saveRun') }}</el-button>
            <el-button @click="saveOpen = true" data-testid="btn-save-dataset"><Database :size="15" class="ic" aria-hidden="true" />{{ t('lb.saveDataset') }}</el-button>
            <span class="spacer" />
            <el-button text @click="goWith('/benchmark')"><Gauge :size="15" class="ic" aria-hidden="true" />{{ t('live.next.benchmark') }}</el-button>
            <el-button text @click="goWith('/file')"><RefreshCw :size="15" class="ic" aria-hidden="true" />{{ t('live.next.retranscribe') }}</el-button>
          </div>
        </section>

        <Collapsible :title="t('common.technicalDetails')" :subtitle="t('live.techSubtitle')" storage-key="live.tech">
          <dl class="kv">
            <dt>{{ t('live.tech.recState') }}</dt><dd class="mono">{{ rec.recState.value }}</dd>
            <dt>WebSocket</dt><dd data-testid="ws-state" class="mono">{{ rec.wsState.value }}</dd>
            <dt>{{ t('live.tech.micRate') }}</dt><dd>{{ rec.inputSampleRate.value ? t('live.tech.micRateValue', { hz: fmtNum(rec.inputSampleRate.value, 0) }) : '—' }}</dd>
            <template v-for="c in cards" :key="c.id">
              <dt>{{ c.label }}</dt>
              <dd>{{ c.summary?.mode || '—' }} · {{ t('live.tech.queueValue', { q: c.stats?.queue_size ?? 0, o: 0 }) }} · {{ t('live.tech.backlog') }} {{ fmtSeconds(c.stats?.backlog_s, 1) }} · {{ c.config }}</dd>
            </template>
            <dt>{{ t('live.tech.cpu') }}</dt><dd>{{ res ? fmtPercentValue(res.process_cpu_percent) + ' ' + t('common.cpuCoreNote') : '—' }}</dd>
            <dt>{{ t('live.tech.ram') }}</dt><dd>{{ res ? fmtBytes(res.process_rss_bytes) : '—' }}</dd>
            <template v-if="res?.gpus?.length"><dt>GPU / VRAM</dt><dd>{{ fmtPercentValue(res.gpus[0].utilization_percent) }} · {{ fmtBytes(res.gpus[0].memory_used_bytes) }}</dd></template>
            <template v-if="rec.summary.value">
              <dt>{{ t('live.tech.gaps') }}</dt><dd>{{ rec.summary.value.gaps?.length ?? 0 }}</dd>
              <dt>{{ t('live.tech.recordingId') }}</dt><dd class="mono">{{ rec.recordingId.value }}</dd>
            </template>
          </dl>
          <h3 style="margin-top: 14px">{{ t('live.tech.eventLog') }}</h3>
          <div class="mono log">
            <div v-for="(e, i) in rec.events.value" :key="i"><span class="muted">{{ e.t }}</span> [{{ e.type }}] {{ e.message }}</div>
            <div v-if="!rec.events.value.length" class="muted">{{ t('live.tech.noEvents') }}</div>
          </div>
        </Collapsible>
        <SaveToDatasetDialog v-model="saveOpen" :recording-id="rec.recordingId.value" />
      </div>

      <!-- Setup: short, fits without scrolling; details open in a dialog -->
      <aside class="panel setup" data-testid="live-setup">
        <h2>{{ t('live.setup') }}</h2>
        <label class="f-label" for="mic-select">{{ t('live.microphone') }}</label>
        <el-select id="mic-select" v-model="deviceId" :placeholder="t('live.defaultMic')" style="width: 100%" :disabled="running" data-testid="mic-select">
          <el-option value="" :label="t('live.defaultMic')" />
          <el-option v-for="d in rec.devices.value" :key="d.deviceId" :value="d.deviceId" :label="d.label || d.deviceId.slice(0, 12)" />
        </el-select>
        <div class="row mic-row">
          <span class="muted">{{ t('live.mic.permission') }}: <b data-testid="mic-state" :data-state="rec.micState.value">{{ t(`live.mic.${rec.micState.value}`) }}</b></span>
          <span class="spacer" />
          <el-button size="small" link type="primary" @click="rec.requestPermission(deviceId || undefined)" :disabled="running" data-testid="mic-permission">{{ t('live.mic.check') }}</el-button>
        </div>
        <div v-if="rec.micState.value === 'denied'" class="inline-note warn" style="margin-top: 6px"><Info :size="15" aria-hidden="true" /><span>{{ t('live.mic.deniedHint') }} <HelpLink to="/guide/live-transcription#browser-permission-denied" /></span></div>
        <div v-else-if="rec.micError.value" class="muted" style="margin-top: 4px">{{ rec.micError.value }}</div>

        <div class="group">
          <h3 class="g-title">{{ t('liveX.audioOpt') }}</h3>
          <div class="sw-row"><Volume2 :size="15" aria-hidden="true" /><span>{{ t('liveX.quick.normalize') }}</span>
            <el-switch :model-value="shared.preprocessing.normalize !== 'none'" @update:model-value="(v: any) => (shared.preprocessing.normalize = v ? 'peak' : 'none')" :disabled="running" data-testid="quick-normalize" /></div>
          <div class="sw-row"><Filter :size="15" aria-hidden="true" /><span>{{ t('liveX.quick.highpass') }}</span>
            <el-switch :model-value="shared.preprocessing.highpass_hz > 0" @update:model-value="(v: any) => (shared.preprocessing.highpass_hz = v ? 80 : 0)" :disabled="running" /></div>
          <div class="sw-row"><Waves :size="15" aria-hidden="true" /><span>{{ t('liveX.quick.lowpass') }}</span>
            <el-switch :model-value="shared.preprocessing.lowpass_hz > 0" @update:model-value="(v: any) => (shared.preprocessing.lowpass_hz = v ? 7000 : 0)" :disabled="running" /></div>
          <div class="sw-row"><Minus :size="15" aria-hidden="true" /><span>{{ t('liveX.quick.dc') }}</span>
            <el-switch v-model="shared.preprocessing.dc_remove" :disabled="running" /></div>
        </div>
        <div class="group">
          <h3 class="g-title">{{ t('liveX.transcriptOpt') }}</h3>
          <div class="sw-row"><SpellCheck :size="15" aria-hidden="true" /><span>{{ t('liveX.quick.repair') }}</span>
            <el-switch v-model="shared.postprocessing.repair_boundaries" :disabled="running" data-testid="quick-repair" /></div>
          <div class="sw-row"><Pilcrow :size="15" aria-hidden="true" /><span>{{ t('liveX.quick.paragraphs') }}</span>
            <el-switch v-model="shared.postprocessing.paragraphs" :disabled="running" /></div>
        </div>
        <div class="muted small">{{ t('liveX.baselineNote') }}</div>
        <div v-if="ownList.length" class="muted small">{{ t('liveX.ownNote', { list: ownList.map(engineLabel).join(', ') }) }}</div>
        <el-button class="adv-btn" @click="openCfg('shared')" :disabled="running" data-testid="btn-advanced">
          <SlidersHorizontal :size="15" class="ic" aria-hidden="true" />{{ t('liveX.advanced') }}
        </el-button>
        <div class="muted small center">{{ t('liveX.advancedHint') }}</div>
      </aside>
    </div>

    <!-- Advanced settings: shared or per engine -->
    <el-dialog v-model="cfgOpen" :title="t('liveX.config')" width="min(880px, 94vw)" align-center>
      <div class="cfg-scroll" data-testid="live-config">
        <div class="inline-note baseline-note"><Info :size="14" aria-hidden="true" />{{ t('liveX.baselineNote') }}</div>
        <div class="scope-row">
          <el-radio-group v-model="scope" size="small" :aria-label="t('liveX.scopeAria')" data-testid="cfg-scope">
            <el-radio-button value="shared">{{ t('liveX.scopeShared') }}</el-radio-button>
            <el-radio-button v-for="id in selected" :key="id" :value="id">{{ engineLabel(id) }}</el-radio-button>
          </el-radio-group>
          <el-switch v-if="scope !== 'shared'" :model-value="!!own[scope]" @update:model-value="toggleOwn(scope, !!$event)" :disabled="running" :active-text="t('liveX.useOwn')" data-testid="cfg-own" />
        </div>
        <div v-if="scope !== 'shared' && !own[scope]" class="muted small">{{ t('liveX.usingShared') }}</div>
        <div v-if="scope !== 'shared' && isLocal(scope) && devs[scope]" class="dev-row">
          <h3>{{ t('liveX.deviceTitle') }}</h3>
          <DeviceSelect :provider="scope" v-model="devs[scope]" :disabled="running" />
        </div>
        <div v-if="scopeEditable" class="cfg-body">
          <LiveProcessingFields v-model="scopeCfg" :disabled="running" :local="scope === 'shared' ? selected.some(isLocal) : isLocal(scope)" :silero="store.health?.features?.silero_vad?.available" />
        </div>
      </div>
      <template #footer>
        <el-button text :disabled="running || !scopeEditable" @click="resetBaseline"><RotateCcw :size="13" class="ic" aria-hidden="true" />{{ t('liveX.resetBaseline') }}</el-button>
        <el-button type="primary" @click="cfgOpen = false" data-testid="cfg-close">{{ t('common.close') }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.layout { display: grid; grid-template-columns: minmax(0, 1fr) 340px; gap: 16px; align-items: start; }
@media (max-width: 1100px) { .layout { grid-template-columns: 1fr; } }
.panel { border-radius: 6px; }
.ic { margin-right: 6px; }
.h-sub { font-weight: 400; color: var(--muted); font-size: 13px; }

/* recorder */
.recorder { padding: 14px 16px; }
.rec-top { display: flex; align-items: center; gap: 10px; }
.rec-status { display: flex; align-items: center; gap: 8px; font-size: 15px; }
.rec-label { font-weight: 600; }
.rec-dot { width: 10px; height: 10px; border-radius: 50%; background: #cbd5e1; }
.rec-dot.recording { background: var(--success); animation: pulse 1.4s ease-in-out infinite; }
.rec-dot.paused { background: var(--warning); }
.rec-dot.connecting, .rec-dot.loading, .rec-dot.stopping, .rec-dot.stopped { background: var(--el-color-primary); }
.rec-dot.error { background: var(--danger); }
@keyframes pulse { 50% { opacity: .35; } }
@media (prefers-reduced-motion: reduce) { .rec-dot.recording { animation: none; } }
.timer { font-size: 26px; font-weight: 600; font-variant-numeric: tabular-nums; letter-spacing: .02em; margin-right: 4px; }
.timer.on { color: var(--danger); }
.round { width: 34px; height: 34px; border-radius: 50%; border: 1px solid var(--border-strong); background: #fff; color: var(--text-2); display: inline-flex; align-items: center; justify-content: center; cursor: pointer; }
.round:hover { background: var(--hover); }
.round.stop { background: var(--danger); border-color: var(--danger); color: #fff; }
.round.stop:hover { background: #b91c1c; }
.wave { width: 100%; height: 72px; background: #fff; border: 1px solid var(--border); border-radius: 4px; margin: 12px 0; display: block; }
.controls { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.controls .el-button + .el-button { margin-left: 0; }
.hint { flex: 1 1 240px; }

/* engines */
.engines { padding: 12px 16px; }
.engines .panel-head { margin-bottom: 10px; }
.chips { display: flex; flex-wrap: wrap; gap: 10px; }
.chip { display: flex; align-items: center; gap: 6px; border: 1px solid var(--border); border-radius: 6px; padding: 3px 6px 3px 10px; background: #fff; min-height: 42px; }
.chip.on { border-color: color-mix(in srgb, var(--accent) 45%, var(--border)); }
.chip.off { background: #fafbfc; }
.chip :deep(.el-checkbox) { margin-right: 0; height: auto; }
.chip-in { display: inline-flex; align-items: center; gap: 8px; }
.chip-name { font-weight: 500; color: var(--text); }
.chip-cfg { border: 0; background: none; color: var(--muted); cursor: pointer; padding: 4px; border-radius: 4px; display: inline-flex; }
.chip-cfg:hover:not(:disabled) { background: var(--hover); color: var(--text); }
.chip-cfg:disabled { opacity: .4; cursor: default; }
.chip-link { font-size: 12px; white-space: nowrap; }
.tag { font-size: 11px; padding: 0 6px; border-radius: 3px; border: 1px solid var(--border); color: var(--muted); line-height: 18px; white-space: nowrap; }
.tag.off { color: var(--danger); border-color: #fecaca; background: #fef2f2; }

/* results */
.results .panel-head .el-checkbox { margin-right: 6px; }
.results .panel-head .el-button { margin-left: 4px; }
.cards { display: grid; gap: 12px; }
@media (max-width: 900px) { .cards { grid-template-columns: 1fr !important; } }
.results.fs { margin: 0; overflow: auto; padding: 20px; background: var(--panel); }
.results.fs :deep(.nt-body) { max-height: calc(100vh - 200px); min-height: calc(100vh - 260px); }

/* comparison */
.table-wrap { overflow-x: auto; border: 1px solid var(--border); border-radius: 4px; }
.cmp { width: 100%; border-collapse: collapse; font-size: 13px; }
.cmp th, .cmp td { padding: 8px 12px; border-bottom: 1px solid var(--border); text-align: left; white-space: nowrap; }
.cmp tbody tr:last-child td { border-bottom: 0; }
.cmp th { font-weight: 500; color: var(--text-2); font-size: 12.5px; background: #fafbfc; }
.cmp .num { text-align: center; font-variant-numeric: tabular-nums; }
.cmp .act { text-align: center; }
.cmp .act .el-button { padding: 4px 7px; margin: 0 2px; }
.th-help { border-bottom: 1px dotted var(--muted); cursor: help; }
.eng { font-weight: 500; }
.eng .ei { margin-right: 8px; vertical-align: -5px; }
.st { font-size: 12px; padding: 2px 10px; border-radius: 4px; background: var(--hover); color: var(--text-2); font-weight: 500; }
.st.running, .st.finishing { background: #dcfce7; color: #166534; }
.st.loading, .st.completed { background: #dbeafe; color: #1e40af; }
.st.failed, .st.ineligible, .st.unconfigured { background: #fee2e2; color: #991b1b; }
.note { margin-top: 8px; font-size: 12px; }
.player-row { display: flex; gap: 10px; align-items: center; margin-bottom: 14px; flex-wrap: wrap; }
.player-row audio { flex: 1 1 320px; min-width: 0; }
.f-label { font-size: 13px; font-weight: 500; color: var(--text-2); margin-bottom: 6px; display: flex; align-items: center; gap: 6px; }
.actions-bar { margin-top: 10px; }
.actions-bar .el-button + .el-button { margin-left: 0; }

/* setup */
.setup { position: sticky; top: 12px; }
.setup h2 { margin-bottom: 14px; font-size: 16px; }
.mic-row { margin-top: 6px; }
.group { margin-top: 16px; border: 1px solid var(--border); border-radius: 6px; padding: 10px 12px 4px; }
.g-title { text-transform: none; letter-spacing: 0; font-size: 13.5px; color: var(--text); margin: 0 0 6px; }
.sw-row { display: grid; grid-template-columns: 18px minmax(0, 1fr) auto; align-items: center; gap: 8px; padding: 6px 0; font-size: 13.5px; color: var(--text-2); }
.sw-row svg { color: var(--muted); }
.small { font-size: 12px; margin-top: 8px; }
.center { text-align: center; }
.adv-btn { width: 100%; margin-top: 12px; }
.log { max-height: 180px; overflow: auto; background: #f8fafc; border: 1px solid var(--border); border-radius: 4px; padding: 8px; }

/* dialog */
.baseline-note { font-size: 12.5px; padding: 8px 10px; margin-bottom: 12px; }
.scope-row { display: flex; align-items: center; gap: 16px; flex-wrap: wrap; margin-bottom: 8px; }
.dev-row { margin: 12px 0 4px; padding-bottom: 8px; border-bottom: 1px solid var(--border); }
.cfg-body { margin-top: 12px; }
.cfg-scroll { max-height: calc(100vh - 220px); overflow: auto; padding-right: 4px; }
</style>
