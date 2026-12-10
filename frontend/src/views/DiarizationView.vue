<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElMessageBox } from 'element-plus'
import { Download, FileText, Info } from 'lucide-vue-next'
import AudioSourcePicker, { type Source } from '@/components/AudioSourcePicker.vue'
import EChart from '@/components/EChart.vue'
import TranscriptView from '@/components/TranscriptView.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import Collapsible from '@/components/common/Collapsible.vue'
import ErrorNotice from '@/components/common/ErrorNotice.vue'
import StatusTag from '@/components/common/StatusTag.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import { api, apiUrl } from '@/api/client'
import { useJob, progressPct } from '@/composables/useJob'
import { useAppStore } from '@/stores/app'
import { setupGuide } from '@/utils/providers'
import { fmtDate, fmtDurationHuman, fmtPct, fmtSeconds } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const store = useAppStore()
const { t } = useI18n()
const initial: Source | null = route.query.recording ? { type: 'recording', id: String(route.query.recording) } : route.query.upload ? { type: 'upload', id: String(route.query.upload) } : null
const source = ref<Source | null>(initial)
const engine = ref<'sortformer' | 'pyannote' | 'aws-transcribe'>('sortformer')
const device = ref<'cpu' | 'cuda'>('cpu')
const asrProvider = ref('parakeet-ctc-0.6b-vi')
const transcriptionId = ref<string | null>(route.query.transcription ? String(route.query.transcription) : null)
const maxSpeakers = ref<number | null>(null)
const showSpeaker = ref(true)
const result = ref<any>(null)
const history = ref<any[]>([])
const runError = ref<unknown>(null)
const { job, follow, cancel } = useJob()

onMounted(async () => {
  history.value = await api.get('/api/diarizations').catch(() => [])
})
const running = computed(() => !!job.value && ['queued', 'running'].includes(job.value.status))
const engineId = computed(() => (engine.value === 'aws-transcribe' ? 'aws-transcribe-batch' : engine.value))
const engineInfo = computed(() => store.models.find((m) => m.id === engineId.value))

async function run() {
  if (!source.value) return
  runError.value = null
  let confirm = false
  if (engine.value === 'aws-transcribe' || store.models.find((m) => m.id === asrProvider.value)?.type === 'cloud') {
    try {
      await ElMessageBox.confirm(t('diarization.cloudConfirm'), t('common.cloudConfirmTitle'), { type: 'warning', confirmButtonText: t('common.continue'), cancelButtonText: t('common.cancel') })
      confirm = true
    } catch {
      return
    }
  }
  try {
    const j = await api.post('/api/diarizations', {
      source: { type: source.value.type, id: source.value.id, name: source.value.name }, engine: engine.value, device: device.value,
      transcription_id: transcriptionId.value, asr_provider: asrProvider.value, max_speakers: maxSpeakers.value, confirm_cloud: confirm,
    })
    const done = await follow(j)
    if (done.status === 'completed') open(done.result_ref.diarization_id)
    else if (done.error) runError.value = done.error
  } catch (e) {
    runError.value = e
  }
}
async function open(id: string) {
  try {
    result.value = await api.get(`/api/diarizations/${id}`)
    history.value = await api.get('/api/diarizations').catch(() => history.value)
  } catch (e) {
    runError.value = e
  }
}

const timeline = computed(() => {
  if (!result.value) return null
  const spk: string[] = result.value.speakers
  const colors = ['#2563eb', '#d97706', '#059669', '#dc2626', '#7c3aed', '#475569']
  return {
    tooltip: { formatter: (p: any) => `${p.value[3]}: ${p.value[1].toFixed(1)}–${p.value[2].toFixed(1)} s` },
    grid: { left: 90, right: 20, top: 10, bottom: 30 },
    xAxis: { type: 'value', name: 's', min: 0 },
    yAxis: { type: 'category', data: spk },
    series: [{
      type: 'custom',
      renderItem: (_: any, a: any) => {
        const y = a.value(0)
        const s = a.coord([a.value(1), y])
        const e = a.coord([a.value(2), y])
        const h = a.size([0, 1])[1] * 0.6
        return { type: 'rect', shape: { x: s[0], y: s[1] - h / 2, width: Math.max(1, e[0] - s[0]), height: h }, style: a.style() }
      },
      encode: { x: [1, 2], y: 0 },
      data: result.value.turns.map((x: any) => ({ value: [spk.indexOf(x.speaker), x.start, x.end, x.speaker], itemStyle: { color: colors[spk.indexOf(x.speaker) % colors.length] } })),
    }],
  }
})
const audioSrc = computed(() => {
  const s = result.value?.source
  if (!s) return ''
  return s.type === 'upload' ? apiUrl(`/api/uploads/${s.id}/audio`) : s.type === 'recording' ? apiUrl(`/api/recordings/${s.id}/audio`) : ''
})
// talk time per speaker (from the acoustic turns)
const talkTime = computed(() => {
  if (!result.value) return []
  const tot: Record<string, number> = {}
  for (const x of result.value.turns) tot[x.speaker] = (tot[x.speaker] || 0) + (x.end - x.start)
  const all = Object.values(tot).reduce((a, b) => a + b, 0) || 1
  return Object.entries(tot).map(([s, v]) => ({ s, v, p: v / all })).sort((a, b) => b.v - a.v)
})
const engineLabel = (e?: string) => (e ? t(`diarization.engines.${e === 'aws-transcribe-batch' ? 'aws-transcribe' : e}`) : '')
</script>

<template>
  <div class="page">
    <PageHeader :title="t('diarization.title')" :description="t('diarization.description')" help="/guide/ai-tools#diarization" :help-label="t('diarization.helpLabel')" />
    <div class="side">
      <div>
        <div class="panel">
          <div class="step-title"><span class="step-num">1</span>{{ t('diarization.step1') }}</div>
          <AudioSourcePicker allow-dataset :initial="source" @change="source = $event" :disabled="running" />
        </div>
        <div class="panel">
          <div class="step-title"><span class="step-num">2</span>{{ t('diarization.step2') }}</div>
          <el-select v-model="engine" style="width: 100%" :aria-label="t('diarization.engine')" :disabled="running">
            <el-option value="sortformer" :label="t('diarization.engines.sortformer')" />
            <el-option value="pyannote" :label="t('diarization.engines.pyannote')" />
            <el-option value="aws-transcribe" :label="t('diarization.engines.aws-transcribe')" />
          </el-select>
          <div class="muted" style="margin-top: 6px" v-if="engineInfo">
            <template v-if="engineInfo.configured">{{ engineInfo.type === 'cloud' ? t('provider.cloudInfo') : t('provider.localInfo') }}</template>
            <template v-else>{{ engineInfo.type === 'cloud' ? t('provider.notConfiguredLong') : t('provider.unavailableLong') }} <router-link :to="setupGuide(engineInfo.id)">{{ t('provider.setupGuide') }}</router-link></template>
          </div>
          <Collapsible :title="t('common.advancedSettings')" flush storage-key="diar.adv">
            <el-form label-position="top">
              <el-form-item v-if="engine !== 'aws-transcribe'" :label="t('provider.device')"><el-radio-group v-model="device"><el-radio-button value="cpu">{{ t('provider.cpu') }}</el-radio-button><el-radio-button value="cuda" :disabled="!store.cudaAvailable">{{ t('provider.gpu') }}</el-radio-button></el-radio-group></el-form-item>
              <el-form-item v-if="engine !== 'aws-transcribe'" :label="t('diarization.asr')">
                <el-select v-model="asrProvider" :disabled="!!transcriptionId" style="width: 100%"><el-option v-for="p in store.sttProviders.filter((x) => x.configured)" :key="p.id" :value="p.id" :label="p.name" /></el-select>
                <div v-if="transcriptionId" class="muted">{{ t('diarization.usingTranscription', { id: transcriptionId.slice(0, 8) }) }} <el-button link size="small" @click="transcriptionId = null">{{ t('common.clear') }}</el-button></div>
              </el-form-item>
              <el-form-item :label="t('diarization.maxSpeakers')"><el-input-number v-model="maxSpeakers" :min="2" :max="30" /></el-form-item>
            </el-form>
          </Collapsible>
          <div class="row" style="margin-top: 14px">
            <el-button type="primary" :disabled="!source || running || !engineInfo?.configured" :loading="running" @click="run">{{ t('diarization.run') }}</el-button>
            <el-button v-if="running" @click="cancel">{{ t('common.cancel') }}</el-button>
          </div>
          <div v-if="job && running" style="margin-top: 10px"><StatusTag :status="job.status" /> <span class="muted mono">{{ job.progress.message }}</span>
            <el-progress v-if="progressPct(job) !== null" :percentage="progressPct(job)!" /></div>
          <ErrorNotice v-if="runError" :error="runError" />
        </div>
        <div class="panel">
          <h2>{{ t('diarization.previous') }}</h2>
          <div v-if="!history.length" class="muted">{{ t('diarization.noPrevious') }}</div>
          <ul class="prev">
            <li v-for="h in history" :key="h.id"><button type="button" class="link-btn" @click="open(h.id)">{{ h.source?.name || fmtDate(h.created_at) || h.id.slice(0, 8) }}</button>
              <span class="muted">{{ engineLabel(h.engine) }} · {{ t('diarization.nSpeakers', { n: h.speakers?.length ?? 0 }) }}</span></li>
          </ul>
        </div>
      </div>
      <div>
        <EmptyState v-if="!result" class="panel" :title="t('diarization.emptyTitle')" :text="t('diarization.emptyText')" />
        <template v-else>
          <div class="inline-note" style="margin-bottom: 12px"><Info :size="15" aria-hidden="true" />{{ t('diarization.estimateNote') }}</div>
          <div class="panel">
            <div class="panel-head"><h2>{{ t('diarization.timeline') }}</h2><span class="spacer" />
              <span class="muted">{{ t('diarization.summaryLine', { n: result.speakers.length, turns: result.turns.length }) }}</span></div>
            <EChart v-if="timeline" :option="timeline" :height="`${80 + result.speakers.length * 40}px`" />
            <audio v-if="audioSrc" :src="audioSrc" controls style="width: 100%; margin-top: 8px" :aria-label="t('file.player')" />
            <div class="talk">
              <div v-for="s in talkTime" :key="s.s" class="talk-row"><span class="talk-spk">{{ s.s }}</span><span class="talk-bar"><span :style="{ width: (s.p * 100).toFixed(1) + '%' }" /></span><span class="muted">{{ fmtDurationHuman(s.v) }} ({{ fmtPct(s.p, 0) }})</span></div>
            </div>
          </div>
          <div class="panel">
            <div class="panel-head"><h2>{{ t('diarization.byTurn') }}</h2><span class="spacer" />
              <el-switch v-model="showSpeaker" :active-text="t('diarization.showLabels')" />
              <a :href="apiUrl(`/api/diarizations/${result.id}/export?show_speaker=${showSpeaker}`)"><el-button size="small"><Download :size="14" style="margin-right: 4px" aria-hidden="true" />TXT</el-button></a>
              <el-button size="small" @click="router.push({ path: '/summary', query: { diarization: result.id } })"><FileText :size="14" style="margin-right: 4px" aria-hidden="true" />{{ t('file.next.summary') }}</el-button>
            </div>
            <TranscriptView :segments="result.utterances" :show-speaker="showSpeaker" />
          </div>
          <Collapsible :title="t('common.technicalDetails')" storage-key="diar.tech">
            <dl class="kv">
              <dt>{{ t('diarization.engine') }}</dt><dd>{{ engineLabel(result.diarization?.engine || result.engine) }}</dd>
              <dt>{{ t('diarization.processing') }}</dt><dd>{{ fmtSeconds(result.diarization?.processing_s) }}</dd>
              <dt>{{ t('diarization.alignment') }}</dt><dd>{{ t('diarization.alignmentValue', { g: result.alignment_granularity }) }}</dd>
              <template v-if="result.evaluation">
                <dt>DER</dt><dd>{{ result.evaluation.der != null ? fmtPct(result.evaluation.der, 1) : '—' }} <span class="muted">({{ t('diarization.derDetail', { ref: result.evaluation.reference, miss: result.evaluation.missed_s, fa: result.evaluation.false_alarm_s, conf: result.evaluation.confusion_s, collar: result.evaluation.collar_s }) }})</span></dd>
              </template>
              <dt>ID</dt><dd class="mono">{{ result.id }}</dd>
            </dl>
          </Collapsible>
        </template>
      </div>
    </div>
  </div>
</template>

<style scoped>
.prev { list-style: none; padding: 0; margin: 0; }
.prev li { display: flex; gap: 8px; padding: 5px 0; flex-wrap: wrap; border-bottom: 1px solid #f0f2f5; font-size: 13px; }
.talk { margin-top: 12px; display: flex; flex-direction: column; gap: 6px; }
.talk-row { display: grid; grid-template-columns: 110px 1fr 140px; gap: 10px; align-items: center; font-size: 13px; }
.talk-spk { font-weight: 500; }
.talk-bar { height: 8px; background: #eef2f7; border-radius: 4px; overflow: hidden; }
.talk-bar span { display: block; height: 100%; background: var(--el-color-primary); }
</style>
