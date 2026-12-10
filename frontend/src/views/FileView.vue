<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Download, Copy, FileText, Users, Gauge, Play } from 'lucide-vue-next'
import AudioSourcePicker, { type Source } from '@/components/AudioSourcePicker.vue'
import ProviderSelect from '@/components/ProviderSelect.vue'
import DeviceSelect from '@/components/DeviceSelect.vue'
import TranscriptView from '@/components/TranscriptView.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import Collapsible from '@/components/common/Collapsible.vue'
import ErrorNotice from '@/components/common/ErrorNotice.vue'
import HelpLink from '@/components/common/HelpLink.vue'
import StatusTag from '@/components/common/StatusTag.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import { api, apiUrl } from '@/api/client'
import { useJob, progressPct } from '@/composables/useJob'
import { useAppStore } from '@/stores/app'
import { useSessionStore } from '@/stores/session'
import { fmtBytes, fmtNum, fmtPct, fmtUsd, fmtDurationHuman, fmtSpeed, fmtSeconds, fmtPercentValue, copyText, download } from '@/utils/format'

defineOptions({ name: 'FileView' })

const route = useRoute()
const router = useRouter()
const store = useAppStore()
const session = useSessionStore()
const { t } = useI18n()
const source = ref<Source | null>(route.query.recording ? { type: 'recording', id: String(route.query.recording), label: String(route.query.recording).slice(0, 8) } : null)
const provider = ref('parakeet-ctc-0.6b-vi')
const dev = ref({ device: 'cpu', precision: 'fp32' })
const chunking = ref({ strategy: 'full', chunk_seconds: 10, overlap_seconds: 2, skip_silence: true })
const batchSize = ref(1)
const reference = ref('')
const result = ref<any>(null)
const runError = ref<unknown>(null)
const evaluating = ref(false)
const { job, follow, cancel } = useJob()
const audioEl = ref<HTMLAudioElement>()
const pickerKey = ref(0)

onMounted(() => {
  if (store.settings) {
    provider.value = store.settings.default_provider
    dev.value.device = store.settings.default_device
  }
})
// opened again from another screen with a recording: switch the source (view is kept alive)
watch(() => route.query.recording, (r) => {
  if (r && route.path === '/file' && source.value?.id !== r) {
    source.value = { type: 'recording', id: String(r), label: String(r).slice(0, 8) }
    pickerKey.value++
  }
})

const audioSrc = computed(() => {
  const s = source.value
  if (!s || s.type === 'dataset') return ''
  return s.type === 'upload' ? apiUrl(`/api/uploads/${s.id}/audio`) : apiUrl(`/api/recordings/${s.id}/audio`)
})
const running = computed(() => !!job.value && ['queued', 'running'].includes(job.value.status))
const selected = computed(() => store.models.find((m) => m.id === provider.value))
watch([running, () => job.value && progressPct(job.value)], ([r, p]) => {
  session.transcription = r ? { status: job.value!.status, pct: (p as number | null) ?? null } : null
})

async function run() {
  if (!source.value) return
  runError.value = null
  let confirm = false
  if (selected.value?.type === 'cloud') {
    try {
      await ElMessageBox.confirm(t('file.cloudConfirm'), t('common.cloudConfirmTitle'), { type: 'warning', confirmButtonText: t('common.continue'), cancelButtonText: t('common.cancel') })
      confirm = true
    } catch {
      return
    }
  }
  result.value = null
  try {
    const j = await api.post('/api/transcriptions', {
      source: { type: source.value.type, id: source.value.id, name: source.value.name },
      provider: provider.value, device: dev.value.device, precision: dev.value.precision, batch_size: batchSize.value,
      chunking: chunking.value, reference_text: reference.value || null, confirm_cloud: confirm,
    })
    const done = await follow(j)
    if (done.status === 'completed') result.value = await api.get(`/api/transcriptions/${done.id}/result`)
    else if (done.error) runError.value = done.error
  } catch (e) {
    runError.value = e
  }
}
async function evaluate() {
  if (!result.value) return
  evaluating.value = true
  try {
    result.value.evaluation = await api.post(`/api/transcriptions/${result.value.metadata.id}/evaluate`, { reference_text: reference.value })
  } catch (e) {
    runError.value = e
  } finally {
    evaluating.value = false
  }
}
function seek(time: number) {
  if (audioEl.value) {
    audioEl.value.currentTime = time
    audioEl.value.play()
  }
}
const m = computed(() => result.value?.metrics)
const ev = computed(() => result.value?.evaluation)
const isCloud = computed(() => result.value?.metadata?.provider_type === 'cloud' || store.models.find((x) => x.id === result.value?.metadata?.provider)?.type === 'cloud')
async function copyTranscript() {
  if (await copyText(result.value?.text || '')) ElMessage.success(t('common.copied'))
}
// Edited copy is kept separately; the stored raw transcript and benchmark data are never overwritten.
const editing = ref(false)
const edited = ref('')
function startEdit() {
  edited.value = edited.value || result.value?.text || ''
  editing.value = true
}
function downloadEdited() {
  download(`transcript_${result.value.metadata.id}_edited.txt`, edited.value)
}
const diarizeQuery = computed(() => ({ transcription: result.value?.metadata.id, ...(source.value?.type === 'upload' ? { upload: source.value.id } : { recording: source.value?.id }) }))
</script>

<template>
  <div class="page">
    <PageHeader :title="t('file.title')" :description="t('file.description')" help="/guide/file-transcription" :help-label="t('file.helpLabel')" />
    <div class="side">
      <div>
        <div class="panel">
          <div class="step-title"><span class="step-num">1</span>{{ t('file.step1') }}</div>
          <AudioSourcePicker :key="pickerKey" :initial="source" @change="source = $event" :disabled="running" />
        </div>
        <div class="panel">
          <div class="step-title"><span class="step-num">2</span>{{ t('file.step2') }}</div>
          <ProviderSelect v-model="provider" :disabled="running" />
          <Collapsible :title="t('file.accuracyTitle')" :subtitle="t('common.optional')" flush storage-key="file.ref">
            <p class="muted" style="margin-top: 0">{{ t('file.referenceNote') }} <HelpLink to="/knowledge/benchmark-evaluation#wer" :label="t('metrics.werHelp')" /></p>
            <el-input v-model="reference" type="textarea" :rows="3" :placeholder="t('file.referencePh')" data-testid="reference-input" :aria-label="t('file.referenceLabel')" />
          </Collapsible>
          <Collapsible :title="t('common.advancedSettings')" flush storage-key="file.adv">
            <DeviceSelect :provider="provider" v-model="dev" :disabled="running" />
            <div class="field">
              <div class="f-label">{{ t('file.chunking') }} <HelpLink to="/knowledge/realtime-speech#chunking" :label="t('file.chunkingHelp')" /></div>
              <el-select v-model="chunking.strategy" style="width: 100%" data-testid="chunking-select" :disabled="running">
                <el-option value="full" :label="t('file.chunk.full')" />
                <el-option value="fixed" :label="t('file.chunk.fixed')" />
                <el-option value="overlap" :label="t('file.chunk.overlap')" />
                <el-option value="vad" :label="t('file.chunk.vad')" />
              </el-select>
              <div class="muted">{{ t(`file.chunkNote.${chunking.strategy}`) }}</div>
            </div>
            <div class="row" v-if="chunking.strategy !== 'full'" style="margin-top: 8px">
              <el-form-item :label="t('file.chunkSeconds')"><el-select v-model="chunking.chunk_seconds" style="width: 100px"><el-option v-for="c in [5, 10, 20, 30]" :key="c" :value="c" :label="c" /></el-select></el-form-item>
              <el-form-item v-if="chunking.strategy === 'overlap'" :label="t('file.overlapSeconds')"><el-input-number v-model="chunking.overlap_seconds" :min="0.5" :max="5" :step="0.5" style="width: 110px" /></el-form-item>
              <el-form-item :label="t('file.skipSilence')"><el-switch v-model="chunking.skip_silence" /></el-form-item>
            </div>
            <div class="field">
              <div class="f-label">{{ t('file.batchSize') }}</div>
              <el-input-number v-model="batchSize" :min="1" :max="32" :aria-label="t('file.batchSize')" />
              <div class="muted">{{ t('file.batchNote') }}</div>
            </div>
          </Collapsible>
        </div>
        <div class="row">
          <el-button type="primary" size="large" :disabled="!source || running || !selected?.configured" :loading="running" @click="run" data-testid="btn-transcribe">
            <Play :size="16" style="margin-right: 6px" aria-hidden="true" />{{ t('file.start') }}
          </el-button>
          <el-button v-if="running" size="large" @click="cancel">{{ t('common.cancel') }}</el-button>
          <span v-if="!source" class="muted">{{ t('file.needSource') }}</span>
        </div>
      </div>

      <div>
        <div class="panel" v-if="audioSrc"><audio ref="audioEl" :src="audioSrc" controls style="width: 100%" :aria-label="t('file.player')" /></div>
        <div class="panel" v-if="job && (running || job.status !== 'completed')">
          <div class="panel-head"><h2>{{ t('file.progress') }}</h2><span class="spacer" /><StatusTag :status="job.status" data-testid="job-status" /></div>
          <el-progress v-if="progressPct(job) !== null" :percentage="progressPct(job)!" />
          <div v-else-if="running" class="muted">{{ t('file.noProgressFull') }}</div>
          <div class="muted mono" v-if="job.progress.message">{{ job.progress.message }}</div>
        </div>
        <ErrorNotice v-if="runError" :error="runError" />

        <EmptyState v-if="!result && !job" class="panel" :title="t('file.emptyTitle')" :text="t('file.emptyText')" />

        <template v-if="result">
          <div class="panel">
            <div class="panel-head">
              <h2>{{ t('file.resultTitle') }}</h2>
              <StatusTag status="completed" data-testid="job-status" />
              <span class="spacer" />
              <span class="muted">{{ result.metadata.provider_name }}</span>
            </div>
            <div class="metric-grid" data-testid="result-summary">
              <div class="metric"><span class="m-label">{{ t('metrics.audioLength') }}</span><span class="m-value">{{ fmtDurationHuman(m.audio_duration_s) }}</span></div>
              <div class="metric"><span class="m-label">{{ t('metrics.processingTime') }}</span><span class="m-value">{{ fmtDurationHuman(m.processing_s) }}</span>
                <span class="m-note">{{ m.cold_start ? t('metrics.plusModelLoad', { s: fmtDurationHuman(m.cold_start_s) }) : t('metrics.modelWasReady') }}</span></div>
              <div class="metric"><span class="m-label">{{ t('metrics.speed') }} <HelpLink to="/knowledge/benchmark-evaluation#latency-rtf" :label="t('metrics.rtfHelp')" /></span><span class="m-value" data-testid="speed">{{ fmtSpeed(m.rtf) }}</span></div>
              <div class="metric"><span class="m-label">{{ t('metrics.errorRate') }} <HelpLink to="/knowledge/benchmark-evaluation#wer" :label="t('metrics.werHelp')" /></span>
                <template v-if="ev?.available"><span class="m-value" data-testid="wer">{{ fmtPct(ev.normalized.wer, 2) }}</span><span class="m-note">{{ t('metrics.cerShort', { v: fmtPct(ev.normalized.cer, 2) }) }}</span></template>
                <span v-else class="m-value small muted" data-testid="wer-na">{{ t('metrics.noReference') }}</span></div>
              <div class="metric"><span class="m-label">{{ t('metrics.processedBy') }}</span><span class="m-value small">{{ isCloud ? t('provider.cloudShort') : t('provider.localShort', { device: result.metadata.device === 'cuda' ? 'GPU' : 'CPU' }) }}</span></div>
              <div class="metric"><span class="m-label">{{ t('metrics.apiCost') }}</span><span class="m-value small">{{ isCloud ? fmtUsd(m.cost?.usd) : t('metrics.noApiFee') }}</span>
                <span class="m-note">{{ isCloud ? t('metrics.estimate') : t('metrics.noApiFeeNote') }}</span></div>
            </div>
          </div>
          <div class="panel">
            <div class="panel-head">
              <h2>{{ t('file.transcript') }}</h2>
              <span class="spacer" />
              <el-button size="small" @click="copyTranscript"><Copy :size="14" style="margin-right: 4px" aria-hidden="true" />{{ t('common.copy') }}</el-button>
              <el-button size="small" @click="startEdit">{{ t('file.edit') }}</el-button>
              <a :href="apiUrl(`/api/transcriptions/${result.metadata.id}/export?format=txt`)"><el-button size="small"><Download :size="14" style="margin-right: 4px" aria-hidden="true" />TXT</el-button></a>
              <a :href="apiUrl(`/api/transcriptions/${result.metadata.id}/export?format=srt`)"><el-button size="small"><Download :size="14" style="margin-right: 4px" aria-hidden="true" />{{ t('file.subtitles') }}</el-button></a>
              <a :href="apiUrl(`/api/transcriptions/${result.metadata.id}/export?format=json`)"><el-button size="small"><Download :size="14" style="margin-right: 4px" aria-hidden="true" />JSON</el-button></a>
            </div>
            <div v-if="editing" class="edit-box">
              <div class="inline-note">{{ t('file.editNote') }}</div>
              <el-input v-model="edited" type="textarea" :rows="8" :aria-label="t('file.edit')" style="margin-top: 8px" />
              <div class="row" style="margin-top: 8px"><el-button size="small" type="primary" @click="downloadEdited">{{ t('file.downloadEdited') }}</el-button><el-button size="small" @click="editing = false">{{ t('common.close') }}</el-button></div>
            </div>
            <TranscriptView :segments="result.segments.length ? result.segments : [{ start: 0, end: m.audio_duration_s, text: result.text }]" @seek="seek" />
          </div>
          <div class="panel">
            <h3>{{ t('common.nextSteps') }}</h3>
            <div class="actions-bar">
              <el-button @click="router.push({ path: '/summary', query: { transcription: result.metadata.id } })"><FileText :size="15" style="margin-right: 6px" aria-hidden="true" />{{ t('file.next.summary') }}</el-button>
              <el-button @click="router.push({ path: '/diarization', query: diarizeQuery })"><Users :size="15" style="margin-right: 6px" aria-hidden="true" />{{ t('file.next.diarize') }}</el-button>
              <el-button v-if="source?.type === 'recording'" @click="router.push({ path: '/benchmark', query: { recording: source.id } })"><Gauge :size="15" style="margin-right: 6px" aria-hidden="true" />{{ t('file.next.benchmark') }}</el-button>
              <el-button v-else @click="router.push('/benchmark')"><Gauge :size="15" style="margin-right: 6px" aria-hidden="true" />{{ t('file.next.benchmark') }}</el-button>
            </div>
          </div>

          <Collapsible :title="t('common.technicalDetails')" :subtitle="t('file.techSubtitle')" storage-key="file.tech">
            <div class="grid grid-2">
              <div>
                <h3>{{ t('file.tech.performance') }}</h3>
                <dl class="kv">
                  <dt>RTF</dt><dd>{{ fmtNum(m.rtf, 4) }} <span class="muted">({{ t('file.tech.rtfDef') }})</span></dd>
                  <dt>{{ t('file.tech.inference') }}</dt><dd>{{ fmtSeconds(m.processing_s, 3) }}</dd>
                  <dt>{{ t('file.tech.preprocess') }}</dt><dd>{{ fmtSeconds(m.preprocess_s, 3) }}</dd>
                  <dt>{{ t('file.tech.coldStart') }}</dt><dd>{{ m.cold_start ? fmtSeconds(m.cold_start_s) : t('file.tech.warm') }}</dd>
                  <dt>{{ t('file.tech.firstText') }}</dt><dd>{{ fmtSeconds(m.time_to_first_transcript_s, 3) }}</dd>
                  <dt>{{ t('file.tech.finalText') }}</dt><dd>{{ fmtSeconds(m.time_to_final_transcript_s, 3) }}</dd>
                  <dt>{{ t('file.tech.chunks') }}</dt><dd>{{ t('file.tech.chunksValue', { n: m.chunks_total, s: m.chunks_skipped_silence }) }}</dd>
                  <dt>{{ t('file.tech.chunkLatency') }}</dt><dd>{{ t('live.tech.latencyStats', { mean: fmtNum(m.chunk_latency.mean_s), p50: fmtNum(m.chunk_latency.p50_s), p95: fmtNum(m.chunk_latency.p95_s), n: m.chunk_latency.count }) }}</dd>
                  <dt>{{ t('file.tech.config') }}</dt><dd class="mono">{{ result.metadata.device }} · {{ result.metadata.precision || 'fp32' }} · {{ result.metadata.inference_mode }}</dd>
                </dl>
              </div>
              <div>
                <h3>{{ t('file.tech.resources') }}</h3>
                <dl class="kv">
                  <dt>CPU</dt><dd>{{ t('file.tech.avgPeak', { a: fmtPercentValue(m.resources.process_cpu_avg), p: fmtPercentValue(m.resources.process_cpu_peak) }) }} <span class="muted">{{ t('common.cpuCoreNote') }}</span></dd>
                  <dt>RAM</dt><dd>{{ t('file.tech.avgPeak', { a: fmtBytes(m.resources.rss_avg_bytes), p: fmtBytes(m.resources.rss_peak_bytes) }) }}</dd>
                  <dt>GPU</dt><dd>{{ m.resources.gpu_util_avg != null ? t('file.tech.gpuValue', { u: fmtPercentValue(m.resources.gpu_util_avg), v: fmtBytes(m.resources.torch_cuda_peak_allocated_bytes) }) : '—' }}</dd>
                  <dt>{{ t('file.tech.apiCalls') }}</dt><dd>{{ m.api_calls }}</dd>
                  <template v-if="m.usage?.input_tokens"><dt>Tokens</dt><dd>{{ t('file.tech.tokens', { i: m.usage.input_tokens, o: m.usage.output_tokens }) }}</dd></template>
                  <dt>{{ t('metrics.apiCost') }}</dt><dd>{{ fmtUsd(m.cost?.usd) }} <div class="muted">{{ m.cost?.basis }}</div></dd>
                </dl>
                <div v-if="isCloud" class="muted" style="margin-top: 6px">{{ t('file.tech.cloudScope') }}</div>
              </div>
            </div>
            <h3 style="margin-top: 16px">{{ t('file.tech.accuracy') }}</h3>
            <div class="row" style="margin-bottom: 8px"><el-button size="small" :disabled="!reference" :loading="evaluating" @click="evaluate">{{ t('file.tech.evaluate') }}</el-button><span v-if="!reference" class="muted">{{ t('file.tech.evaluateHint') }}</span></div>
            <div v-if="!ev?.available" class="muted">{{ t('metrics.noReference') }}</div>
            <template v-else>
              <el-table :data="[{ mode: t('file.tech.normalized'), ...ev.normalized }, { mode: t('file.tech.strict'), ...ev.strict }]" size="small">
                <el-table-column prop="mode" :label="t('file.tech.mode')" min-width="120" />
                <el-table-column label="WER"><template #default="{ row }">{{ fmtPct(row.wer, 2) }}</template></el-table-column>
                <el-table-column label="CER"><template #default="{ row }">{{ fmtPct(row.cer, 2) }}</template></el-table-column>
                <el-table-column :label="t('metrics.subs')" width="80"><template #default="{ row }">{{ row.substitutions }}</template></el-table-column>
                <el-table-column :label="t('metrics.dels')" width="80"><template #default="{ row }">{{ row.deletions }}</template></el-table-column>
                <el-table-column :label="t('metrics.ins')" width="80"><template #default="{ row }">{{ row.insertions }}</template></el-table-column>
              </el-table>
              <div class="muted" style="margin-top: 6px">{{ ev.method }}<br />{{ t('file.tech.punctuation') }}: {{ ev.punctuation.available ? `F1 ${ev.punctuation.f1}` : ev.punctuation.reason }}</div>
            </template>
          </Collapsible>
        </template>
      </div>
    </div>
  </div>
</template>

<style scoped>
.field { margin-top: 14px; }
.f-label { font-size: 13px; font-weight: 500; color: var(--text-2); margin-bottom: 6px; display: flex; align-items: center; gap: 6px; }
.edit-box { margin-bottom: 12px; }
</style>
