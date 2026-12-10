<script setup lang="ts">
// Quality Benchmark (central screen). Step 1: input mode (live microphone / file / real-time replay) and audio.
// Step 2: pipeline targets (presets change one variable at a time). Step 3: run.
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Trash2, Play, Settings2, Lock } from 'lucide-vue-next'
import AudioSourcePicker, { type Source } from '@/components/AudioSourcePicker.vue'
import CostAnalysis from '@/components/CostAnalysis.vue'
import LiveBenchmarkPanel from '@/components/LiveBenchmarkPanel.vue'
import FilePipelineFields from '@/components/pipeline/FilePipelineFields.vue'
import LivePipelineFields from '@/components/pipeline/LivePipelineFields.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import Collapsible from '@/components/common/Collapsible.vue'
import ErrorNotice from '@/components/common/ErrorNotice.vue'
import HelpLink from '@/components/common/HelpLink.vue'
import StatusTag from '@/components/common/StatusTag.vue'
import { api } from '@/api/client'
import { useJob, progressPct } from '@/composables/useJob'
import { useAppStore } from '@/stores/app'
import { useSessionStore } from '@/stores/session'
import { setupGuide } from '@/utils/providers'
import { fmtDurationHuman } from '@/utils/format'

defineOptions({ name: 'BenchmarkView' })

type Mode = 'live' | 'file' | 'replay'
interface Target {
  uid: number; label: string; provider: string; device: string | null; precision: string; batch_size: number
  chunking: any; preprocessing: any; postprocessing: any; live: any; open?: boolean
}

const route = useRoute()
const router = useRouter()
const store = useAppStore()
const session = useSessionStore()
const { t, locale } = useI18n()
const tab = ref('run')
const inputMode = ref<Mode>((route.query.mode as Mode) || 'file')
const source = ref<Source | null>(route.query.recording ? { type: 'recording', id: String(route.query.recording), label: String(route.query.recording).slice(0, 8) }
  : route.query.dataset ? { type: 'dataset', name: String(route.query.dataset), label: String(route.query.dataset) } : null)
const pickerKey = ref(0)
const reference = ref('')
let uid = 0
const defaults = () => ({
  chunking: { strategy: 'silence', chunk_seconds: 10, overlap_seconds: 0, skip_silence: true, min_segment_s: 4, max_segment_s: 25 },
  preprocessing: { dc_remove: false, highpass_hz: 0, normalize: 'none', target_dbfs: -20 },
  postprocessing: { merge: 'overlap_align', repair_boundaries: false, paragraphs: true },
  live: { strategy: 'endpoint', chunk_seconds: 10, min_pause_s: 0.6, min_segment_s: 1.5, max_segment_s: 20, detector: 'energy', partials: true },
})
const newTarget = (preset: any = {}): Target => {
  const d = defaults()
  return { uid: ++uid, label: preset.label || '', provider: preset.provider || 'parakeet-ctc-0.6b-vi', device: preset.device === undefined ? 'cpu' : preset.device,
    precision: preset.precision || 'fp32', batch_size: preset.batch_size || 1,
    chunking: { ...d.chunking, ...(preset.chunking || {}) }, preprocessing: { ...d.preprocessing, ...(preset.preprocessing || {}) },
    postprocessing: { ...d.postprocessing, ...(preset.postprocessing || {}) }, live: { ...d.live, ...(preset.live || {}) } }
}
const targets = ref<Target[]>([newTarget()])
const repeats = ref(1)
const warmups = ref(0)
const mode = ref<'sequential' | 'parallel' | 'concurrency'>('sequential')
const concurrency = ref(2)
const coldStart = ref(false)
const runName = ref('')
const replaySpeed = ref(1)
const runError = ref<unknown>(null)
const presets = ref<any[]>([])
const presetId = ref('')
const legacy = ref<any>(null)
const liveRunning = ref(false)
const { job, follow, cancel } = useJob()
const benchmarkId = ref<string | null>(null)

onMounted(async () => {
  if (store.settings) repeats.value = store.settings.benchmark_repeats
  presets.value = await api.get('/api/benchmarks/presets').catch(() => [])
  legacy.value = await api.get('/api/benchmarks/legacy-status').catch(() => null)
})
watch(() => route.query.recording, (r) => {
  if (r && route.path === '/benchmark' && source.value?.id !== r) {
    source.value = { type: 'recording', id: String(r), label: String(r).slice(0, 8) }
    pickerKey.value++
  }
})

const providerOf = (id: string) => store.models.find((m) => m.id === id)
const isLocal = (x: Target) => providerOf(x.provider)?.type !== 'cloud'
const visiblePresets = computed(() => presets.value.filter((p) => p.modes.includes(inputMode.value)))
const lang = computed(() => (locale.value === 'vi' ? 'vi' : 'en'))
function applyPreset(id: string) {
  const p = presets.value.find((x) => x.id === id)
  if (!p) return
  targets.value = p.targets.map((x: any) => newTarget(x))
  ElMessage.success(t('bench.presetApplied', { name: p.title[lang.value] }))
}
function addTarget() {
  const last = targets.value[targets.value.length - 1]
  const copy: Target = last ? { ...JSON.parse(JSON.stringify(last)), uid: ++uid, label: '', open: true } : newTarget()
  // CPU vs GPU in one click: the copy moves to the GPU when one is available and not used yet
  if (isLocal(copy) && store.cudaAvailable && !targets.value.some((x) => x.device === 'cuda')) copy.device = 'cuda'
  targets.value.push(copy)
}
const running = computed(() => (!!job.value && ['queued', 'running'].includes(job.value.status)) || liveRunning.value)
const hasCloud = computed(() => targets.value.some((x) => !isLocal(x)))
const unconfigured = computed(() => targets.value.filter((x) => providerOf(x.provider) && !providerOf(x.provider)!.configured))
watch([() => job.value?.status, () => job.value && progressPct(job.value)], () => {
  const r = !!job.value && ['queued', 'running'].includes(job.value.status)
  session.benchmark = r ? { status: job.value!.status, pct: progressPct(job.value!) ?? null } : null
})

function summary(x: Target): string {
  if (inputMode.value === 'file') {
    const parts = [t(`pipeline.strategies.${x.chunking.strategy}`)]
    if (['fixed', 'adaptive', 'overlap'].includes(x.chunking.strategy)) parts.push(`${x.chunking.chunk_seconds} s`)
    if (x.preprocessing.normalize !== 'none' || x.preprocessing.highpass_hz > 0 || x.preprocessing.dc_remove) parts.push(t('pipeline.preprocessing'))
    if (x.postprocessing.merge !== 'overlap_align') parts.push(t(`pipeline.mergeOpts.${x.postprocessing.merge}`))
    if (x.postprocessing.repair_boundaries) parts.push(t('pipeline.repair'))
    return parts.join(' · ')
  }
  return t(`pipeline.live.${x.live.strategy}`)
}
function payloadTargets() {
  return targets.value.map((x, i) => ({
    id: `t${i + 1}`, label: x.label || null, provider: x.provider, device: isLocal(x) ? x.device : null, precision: x.precision,
    batch_size: x.batch_size, chunking: x.chunking, preprocessing: x.preprocessing, postprocessing: x.postprocessing,
    live: { ...x.live, partials: x.live.partials && isLocal(x) },
  }))
}
const liveTargets = computed(() => payloadTargets().map((x) => ({ ...x, label: x.label || `${providerOf(x.provider)?.name || x.provider}${x.device ? ' · ' + (x.device === 'cuda' ? 'GPU' : 'CPU') : ''} · ${t(`pipeline.live.${x.live.strategy}`)}` })))
const replayDuration = computed(() => source.value?.meta?.audio?.duration_s || source.value?.meta?.duration_s || source.value?.meta?.total_duration_s || null)

async function run() {
  if (!source.value) return ElMessage.warning(t('benchmark.needSource'))
  runError.value = null
  let confirm = false
  if (hasCloud.value) {
    try {
      const n = mode.value === 'concurrency' ? concurrency.value : 1
      await ElMessageBox.confirm(t('benchmark.cloudConfirm', { runs: repeats.value + warmups.value, n }), t('common.cloudConfirmTitle'),
        { type: 'warning', confirmButtonText: t('common.continue'), cancelButtonText: t('common.cancel') })
      confirm = true
    } catch {
      return
    }
  }
  try {
    const r = await api.post('/api/benchmarks', {
      name: runName.value || null, execution: inputMode.value, replay_speed: replaySpeed.value,
      source: { type: source.value.type, id: source.value.id, name: source.value.name },
      reference_text: source.value.type === 'dataset' ? null : reference.value || null,
      targets: payloadTargets(), repeats: repeats.value, warmup_runs: inputMode.value === 'replay' ? 0 : warmups.value,
      mode: inputMode.value === 'replay' ? 'sequential' : mode.value, concurrency: concurrency.value,
      measure_cold_start: coldStart.value, confirm_cloud: confirm,
    })
    benchmarkId.value = r.benchmark_id
    const done = await follow(r.job)
    if (done.status === 'completed') router.push(`/history/${r.benchmark_id}`)
    else if (done.error) runError.value = done.error
  } catch (e) {
    runError.value = e
  }
}
const targetStatus = computed(() => (job.value?.progress?.targets || {}) as Record<string, string>)
</script>

<template>
  <div class="page">
    <PageHeader :title="t('benchmark.title')" :description="t('benchmark.description')" help="/guide/benchmark" :help-label="t('benchmark.helpLabel')" />
    <el-tabs v-model="tab">
      <el-tab-pane :label="t('benchmark.tabRun')" name="run">
        <!-- Step 1: input -->
        <div class="panel">
          <div class="step-title"><span class="step-num">1</span>{{ t('bench.inputMode') }} <HelpLink to="/guide/benchmark#three-modes" /></div>
          <el-radio-group v-model="inputMode" :disabled="running" data-testid="input-mode">
            <el-radio-button v-for="m in ['live', 'file', 'replay']" :key="m" :value="m" :data-testid="`mode-${m}`">{{ t(`bench.modes.${m}`) }}</el-radio-button>
          </el-radio-group>
          <div class="muted" style="margin-top: 6px">{{ t(`bench.modeHelp.${inputMode}`) }}</div>
          <template v-if="inputMode !== 'live'">
            <div style="margin-top: 12px"><AudioSourcePicker :key="pickerKey" allow-dataset :initial="source" @change="source = $event" :disabled="running" /></div>
            <div class="muted" style="margin-top: 8px">{{ t('benchmark.sameAudioNote') }}</div>
            <div v-if="source && source.type !== 'dataset'" style="margin-top: 12px">
              <div class="f-label">{{ t('benchmark.step2') }} <span class="muted">({{ t('common.optional') }})</span> <HelpLink to="/guide/benchmark#reference-transcript" :label="t('benchmark.referenceHelp')" /></div>
              <el-input v-model="reference" type="textarea" :rows="4" :placeholder="t('benchmark.referencePh')" data-testid="reference-input" :aria-label="t('benchmark.step2')" :disabled="running" />
            </div>
            <div v-else-if="source" class="muted" style="margin-top: 8px">{{ t('benchmark.datasetRefNote') }}</div>
            <div v-if="inputMode === 'replay'" class="row" style="margin-top: 12px; gap: 10px">
              <span class="f-label" style="margin: 0">{{ t('bench.replaySpeed') }}</span>
              <el-select v-model="replaySpeed" style="width: 110px" :disabled="running"><el-option v-for="s in [1, 2, 4]" :key="s" :value="s" :label="`${s}×`" /></el-select>
              <span v-if="replayDuration" class="muted">{{ t('bench.replayNote', { t: fmtDurationHuman(replayDuration / replaySpeed) }) }}</span>
            </div>
          </template>
        </div>

        <!-- Step 2: targets -->
        <div class="panel">
          <div class="step-title"><span class="step-num">2</span>{{ t('benchmark.step3') }}</div>
          <div class="row" style="gap: 10px; margin-bottom: 8px; flex-wrap: wrap">
            <el-select v-model="presetId" :placeholder="t('bench.presetPh')" style="width: 340px" :disabled="running" @change="applyPreset" data-testid="preset-select" :aria-label="t('bench.presets')">
              <el-option v-for="p in visiblePresets" :key="p.id" :value="p.id" :label="p.title[lang]">
                <span>{{ p.title[lang] }}</span><Lock v-if="p.blocked" :size="12" style="margin-left: 6px" />
              </el-option>
            </el-select>
            <span class="muted">{{ t('bench.oneVariable') }}</span>
          </div>
          <div v-if="presetId && presets.find((p) => p.id === presetId)" class="muted" style="margin-bottom: 8px">{{ presets.find((p) => p.id === presetId)!.description[lang] }}</div>
          <div v-if="legacy?.status === 'BLOCKED'" class="inline-note warn" style="margin-bottom: 10px" data-testid="legacy-blocked">
            <Lock :size="15" aria-hidden="true" />{{ t('bench.legacyBlocked', { files: legacy.missing.slice(0, 4).join(', ') }) }}
          </div>

          <div v-for="(x, i) in targets" :key="x.uid" class="target" data-testid="target-row">
            <div class="target-row">
              <span class="tnum">{{ i + 1 }}</span>
              <el-input v-model="x.label" size="small" :placeholder="t('pipeline.labelPh')" style="width: 200px" :disabled="running" />
              <el-select v-model="x.provider" size="small" style="width: 250px" :disabled="running" :aria-label="t('benchmark.col.technology')">
                <el-option v-for="p in store.sttProviders" :key="p.id" :value="p.id" :label="p.name" :disabled="!p.configured" />
              </el-select>
              <el-select v-if="isLocal(x)" v-model="x.device" size="small" style="width: 90px" :disabled="running" :aria-label="t('benchmark.col.device')">
                <el-option value="cpu" label="CPU" /><el-option value="cuda" label="GPU" :disabled="!providerOf(x.provider)?.capabilities?.gpu || !store.cudaAvailable" />
              </el-select>
              <span v-else class="muted cloud">{{ t('provider.cloud') }}</span>
              <span class="muted sum">{{ summary(x) }}</span>
              <span class="spacer" />
              <el-button size="small" link @click="x.open = !x.open" :aria-expanded="!!x.open"><Settings2 :size="14" style="margin-right: 4px" />{{ t('bench.configure') }}</el-button>
              <el-button size="small" link @click="targets.splice(i, 1)" :disabled="targets.length === 1 || running" :aria-label="t('benchmark.removeTarget')"><Trash2 :size="14" /></el-button>
            </div>
            <div v-if="x.open" class="target-cfg">
              <FilePipelineFields v-if="inputMode === 'file'" v-model:chunking="x.chunking" v-model:preprocessing="x.preprocessing" v-model:postprocessing="x.postprocessing" :disabled="running" />
              <template v-else>
                <LivePipelineFields v-model="x.live" :disabled="running" :local="isLocal(x)" :silero="store.health?.features?.silero_vad?.available" />
                <el-checkbox v-model="x.postprocessing.repair_boundaries" size="small" :disabled="running">{{ t('pipeline.repair') }}</el-checkbox>
              </template>
            </div>
          </div>
          <div class="row" style="margin-top: 10px">
            <el-button size="small" @click="addTarget" :disabled="running" data-testid="add-target"><Plus :size="14" style="margin-right: 4px" aria-hidden="true" />{{ t('benchmark.addTarget') }}</el-button>
          </div>
          <div v-if="unconfigured.length" class="inline-note warn" style="margin-top: 10px">{{ t('benchmark.unconfigured') }} <router-link :to="setupGuide(unconfigured[0].provider)">{{ t('provider.setupGuide') }}</router-link></div>
          <div v-if="hasCloud" class="inline-note warn" style="margin-top: 10px">{{ t('benchmark.cloudWarning') }}</div>
        </div>

        <!-- Step 3: execution -->
        <div class="panel">
          <div class="step-title"><span class="step-num">3</span>{{ inputMode === 'live' ? t('lb.title') : t('benchmark.run') }}</div>
          <template v-if="inputMode === 'live'">
            <div class="muted" style="margin-bottom: 8px">{{ t('lb.intro') }}</div>
            <LiveBenchmarkPanel :targets="liveTargets" :name="runName || undefined" @running="liveRunning = $event" />
          </template>
          <template v-else>
            <div class="row" style="gap: 10px">
              <el-button type="primary" size="large" :disabled="!source || running || unconfigured.length > 0" :loading="running" @click="run" data-testid="btn-run-benchmark">
                <Play :size="16" style="margin-right: 6px" aria-hidden="true" />{{ t('benchmark.run') }}</el-button>
              <el-button v-if="running" size="large" @click="cancel" data-testid="btn-cancel-benchmark">{{ t('common.cancel') }}</el-button>
              <span v-if="!source" class="muted">{{ t('benchmark.needSource') }}</span>
            </div>
            <div v-if="job" style="margin-top: 12px">
              <div class="panel-head"><h3 style="margin: 0">{{ t('benchmark.progress') }}</h3><span class="spacer" /><StatusTag :status="job.status" data-testid="bench-status" /></div>
              <el-progress v-if="progressPct(job) !== null" :percentage="progressPct(job)!" style="margin: 4px 0 8px" />
              <div class="muted mono" v-if="job.progress.message">{{ job.progress.message }}</div>
              <el-table v-if="Object.keys(targetStatus).length" :data="Object.entries(targetStatus).map(([k, v]) => ({ k, v }))" size="small" style="margin-top: 8px">
                <el-table-column prop="k" :label="t('bench.target')" /><el-table-column :label="t('common.status')" width="140"><template #default="{ row }"><StatusTag :status="row.v" /></template></el-table-column>
              </el-table>
              <ErrorNotice v-if="job.error" :error="job.error" />
              <el-button v-if="benchmarkId && !running" link type="primary" @click="router.push(`/history/${benchmarkId}`)" style="margin-top: 8px">{{ t('benchmark.openResults') }}</el-button>
            </div>
            <ErrorNotice v-if="runError && !job?.error" :error="runError" />
          </template>
        </div>

        <Collapsible :title="t('common.advancedSettings')" :subtitle="t('benchmark.advancedSubtitle')" storage-key="bench.adv">
          <el-form label-position="top">
            <el-form-item :label="t('benchmark.name')"><el-input v-model="runName" :placeholder="t('benchmark.namePh')" /></el-form-item>
            <template v-if="inputMode === 'file'">
              <div class="row">
                <el-form-item :label="t('benchmark.repeats')"><el-input-number v-model="repeats" :min="1" :max="50" style="width: 120px" /></el-form-item>
                <el-form-item :label="t('benchmark.warmups')"><el-input-number v-model="warmups" :min="0" :max="10" style="width: 120px" /></el-form-item>
              </div>
              <div class="muted" style="margin: -8px 0 12px">{{ t('benchmark.repeatsNote') }}</div>
              <el-form-item :label="t('benchmark.mode')">
                <el-radio-group v-model="mode">
                  <el-radio-button value="sequential">{{ t('benchmark.modes.sequential') }}</el-radio-button>
                  <el-radio-button value="parallel">{{ t('benchmark.modes.parallel') }}</el-radio-button>
                  <el-radio-button value="concurrency">{{ t('benchmark.modes.concurrency') }}</el-radio-button>
                </el-radio-group>
                <div class="muted">{{ t(`benchmark.modeNote.${mode}`) }}</div>
              </el-form-item>
              <el-form-item v-if="mode === 'concurrency'" :label="t('benchmark.concurrency')"><el-input-number v-model="concurrency" :min="2" :max="32" /></el-form-item>
              <el-form-item><el-checkbox v-model="coldStart">{{ t('benchmark.coldStart') }}</el-checkbox></el-form-item>
            </template>
          </el-form>
        </Collapsible>
      </el-tab-pane>
      <el-tab-pane :label="t('benchmark.tabCost')" name="cost" lazy><CostAnalysis /></el-tab-pane>
    </el-tabs>
  </div>
</template>

<style scoped>
.f-label { font-size: 13px; font-weight: 500; color: var(--text-2); margin-bottom: 6px; display: flex; align-items: center; gap: 6px; }
.target { border: 1px solid var(--border); border-radius: 6px; margin-bottom: 8px; }
.target-row { display: flex; align-items: center; gap: 8px; padding: 8px 10px; flex-wrap: wrap; }
.tnum { width: 20px; height: 20px; border-radius: 50%; background: var(--hover); font-size: 12px; display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; }
.sum { font-size: 12.5px; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 360px; }
.cloud { width: 90px; font-size: 12.5px; }
.target-cfg { border-top: 1px solid var(--border); padding: 12px; background: #fafbfc; }
</style>
