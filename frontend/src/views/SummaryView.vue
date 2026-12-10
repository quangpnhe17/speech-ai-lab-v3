<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Copy, Download, Cloud } from 'lucide-vue-next'
import PageHeader from '@/components/common/PageHeader.vue'
import Collapsible from '@/components/common/Collapsible.vue'
import ErrorNotice from '@/components/common/ErrorNotice.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import { api } from '@/api/client'
import { useJob } from '@/composables/useJob'
import { useAppStore } from '@/stores/app'
import { fmtNum, fmtUsd, fmtDate, fmtSeconds, download, copyText } from '@/utils/format'

const route = useRoute()
const store = useAppStore()
const { t } = useI18n()
const srcType = ref<'transcription' | 'recording' | 'diarization' | 'text'>(route.query.recording ? 'recording' : route.query.diarization ? 'diarization' : route.query.transcription ? 'transcription' : 'text')
const srcId = ref<string>(String(route.query.recording || route.query.diarization || route.query.transcription || ''))
const text = ref('')
const transcript = ref('')
const provider = ref<'gemini' | 'bedrock'>('gemini')
const model = ref('')
const extra = ref('')
const result = ref<any>(null)
const history = ref<any[]>([])
const transcriptions = ref<any[]>([])
const recordings = ref<any[]>([])
const diarizations = ref<any[]>([])
const runError = ref<unknown>(null)
const { job, follow } = useJob()

async function loadLists() {
  ;[history.value, transcriptions.value, recordings.value, diarizations.value] = await Promise.all([api.get('/api/summaries').catch(() => []),
    api.get('/api/transcriptions').catch(() => []), api.get('/api/recordings').catch(() => []), api.get('/api/diarizations').catch(() => [])])
}
onMounted(async () => {
  await loadLists()
  await loadTranscript()
})
async function loadTranscript() {
  transcript.value = ''
  try {
    if (srcType.value === 'transcription' && srcId.value) transcript.value = (await api.get(`/api/transcriptions/${srcId.value}/result`)).text
    if (srcType.value === 'recording' && srcId.value) transcript.value = await api.get(`/api/recordings/${srcId.value}/transcript?timestamps=false`)
    if (srcType.value === 'diarization' && srcId.value) transcript.value = (await api.get(`/api/diarizations/${srcId.value}`)).utterances.map((u: any) => `${u.speaker}: ${u.text}`).join('\n')
  } catch {
    transcript.value = ''
  }
}
const summarizer = computed(() => store.models.find((m) => m.id === `summary-${provider.value}`))
const running = computed(() => !!job.value && ['queued', 'running'].includes(job.value.status))
const hasInput = computed(() => (srcType.value === 'text' ? !!text.value.trim() : !!srcId.value))

async function run() {
  runError.value = null
  try {
    await ElMessageBox.confirm(t('summary.cloudConfirm'), t('common.cloudConfirmTitle'), { type: 'warning', confirmButtonText: t('common.continue'), cancelButtonText: t('common.cancel') })
  } catch {
    return
  }
  const body: any = { provider: provider.value, model: model.value || null, extra_instructions: extra.value || null, confirm_cloud: true }
  if (srcType.value === 'text') body.text = text.value
  else body[`${srcType.value}_id`] = srcId.value
  try {
    const done = await follow(await api.post('/api/summaries', body))
    if (done.status === 'completed') {
      result.value = await api.get(`/api/summaries/${done.result_ref.summary_id}`)
      loadLists()
    } else if (done.error) runError.value = done.error
  } catch (e) {
    runError.value = e
  }
}
async function open(id: string) {
  try {
    result.value = await api.get(`/api/summaries/${id}`)
  } catch (e) {
    runError.value = e
  }
}
const S = computed(() => result.value?.summary)
const sections = ['key_points', 'differing_opinions', 'agreements', 'next_actions', 'open_issues'] as const
function toMarkdown(): string {
  const s = S.value
  return [`# ${s.topic}`, '', s.overview, '', ...sections.flatMap((k) => [`## ${t(`summary.sections.${k}`)}`, ...(s[k].length ? s[k].map((x: string) => `- ${x}`) : [`- ${t('summary.none')}`]), '']),
    `## ${t('summary.sections.conclusion')}`, s.conclusion || t('summary.none')].join('\n')
}
function exportMd() {
  download(`summary_${result.value.id}.md`, toMarkdown())
}
async function copySummary() {
  if (await copyText(toMarkdown())) ElMessage.success(t('common.copied'))
}
</script>

<template>
  <div class="page">
    <PageHeader :title="t('summary.title')" :description="t('summary.description')" help="/guide/ai-tools#summarization" :help-label="t('summary.helpLabel')" />
    <div class="side">
      <div>
        <div class="panel">
          <div class="step-title"><span class="step-num">1</span>{{ t('summary.step1') }}</div>
          <el-radio-group v-model="srcType" size="small" @change="srcId = ''; loadTranscript()" :aria-label="t('summary.step1')">
            <el-radio-button value="transcription">{{ t('summary.src.transcription') }}</el-radio-button><el-radio-button value="recording">{{ t('summary.src.recording') }}</el-radio-button>
            <el-radio-button value="diarization">{{ t('summary.src.diarization') }}</el-radio-button><el-radio-button value="text">{{ t('summary.src.text') }}</el-radio-button>
          </el-radio-group>
          <div style="margin-top: 10px">
            <el-select v-if="srcType === 'transcription'" v-model="srcId" @change="loadTranscript" :placeholder="t('summary.choose.transcription')" style="width: 100%" filterable>
              <el-option v-for="x in transcriptions" :key="x.id" :value="x.id" :label="`${x.source?.name || x.provider} · ${fmtDate(x.created_at)}`" />
            </el-select>
            <el-select v-else-if="srcType === 'recording'" v-model="srcId" @change="loadTranscript" :placeholder="t('summary.choose.recording')" style="width: 100%" filterable>
              <el-option v-for="r in recordings.filter((x) => x.audio_file)" :key="r.id" :value="r.id" :label="`${r.name} · ${fmtDate(r.created_at)}`" />
            </el-select>
            <el-select v-else-if="srcType === 'diarization'" v-model="srcId" @change="loadTranscript" :placeholder="t('summary.choose.diarization')" style="width: 100%" filterable>
              <el-option v-for="d in diarizations" :key="d.id" :value="d.id" :label="`${d.source?.name || d.id.slice(0, 8)} · ${fmtDate(d.created_at)}`" />
            </el-select>
            <el-input v-else v-model="text" type="textarea" :rows="6" :placeholder="t('summary.pastePh')" :aria-label="t('summary.src.text')" />
          </div>
        </div>
        <div class="panel">
          <div class="step-title"><span class="step-num">2</span>{{ t('summary.step2') }}</div>
          <el-radio-group v-model="provider" :aria-label="t('summary.step2')"><el-radio-button value="gemini">Google Gemini</el-radio-button><el-radio-button value="bedrock">Amazon Bedrock</el-radio-button></el-radio-group>
          <div class="inline-note" style="margin-top: 10px"><Cloud :size="15" aria-hidden="true" /><span>{{ t('summary.cloudOnly') }}</span></div>
          <div v-if="summarizer && !summarizer.configured" class="inline-note warn" style="margin-top: 8px">
            <span>{{ t('provider.notConfiguredLong') }} <router-link :to="provider === 'gemini' ? '/guide/setup-gemini' : '/guide/setup-aws'">{{ t('provider.setupGuide') }}</router-link></span>
          </div>
          <Collapsible :title="t('common.advancedSettings')" flush storage-key="summary.adv">
            <el-form label-position="top">
              <el-form-item :label="t('summary.model')"><el-input v-model="model" :placeholder="provider === 'gemini' ? 'gemini-3.5-flash-lite' : 'apac.amazon.nova-lite-v1:0'" /></el-form-item>
              <el-form-item :label="t('summary.extra')"><el-input v-model="extra" type="textarea" :rows="2" :placeholder="t('summary.extraPh')" /></el-form-item>
            </el-form>
          </Collapsible>
          <el-button type="primary" style="margin-top: 12px" :disabled="!summarizer?.configured || running || !hasInput" :loading="running" @click="run">{{ result ? t('summary.regenerate') : t('summary.generate') }}</el-button>
          <ErrorNotice v-if="runError" :error="runError" />
        </div>
        <div class="panel"><h2>{{ t('summary.history') }}</h2><div v-if="!history.length" class="muted">{{ t('summary.noHistory') }}</div>
          <ul class="prev"><li v-for="h in history" :key="h.id"><button type="button" class="link-btn" @click="open(h.id)">{{ fmtDate(h.created_at) }}</button><span class="muted">{{ h.provider }} · {{ h.model }}</span></li></ul>
        </div>
      </div>
      <div class="grid grid-2" style="align-items: start">
        <div class="panel"><h2>{{ t('summary.original') }}</h2><div class="transcript" style="white-space: pre-wrap">{{ srcType === 'text' ? text || t('summary.selectInput') : transcript || t('summary.selectInput') }}</div></div>
        <div class="panel">
          <div class="panel-head"><h2>{{ t('summary.result') }}</h2><span class="spacer" />
            <template v-if="S"><el-button size="small" @click="copySummary"><Copy :size="14" style="margin-right: 4px" aria-hidden="true" />{{ t('common.copy') }}</el-button>
            <el-button size="small" @click="exportMd"><Download :size="14" style="margin-right: 4px" aria-hidden="true" />Markdown</el-button></template></div>
          <EmptyState v-if="!S" :title="t('summary.emptyTitle')" :text="t('summary.emptyText')" />
          <template v-else>
            <h3>{{ t('summary.sections.topic') }}</h3><div class="s-text">{{ S.topic }}</div>
            <h3>{{ t('summary.sections.overview') }}</h3><div class="s-text">{{ S.overview }}</div>
            <template v-for="k in sections" :key="k">
              <h3>{{ t(`summary.sections.${k}`) }}</h3>
              <ul v-if="S[k].length" class="s-list"><li v-for="(x, i) in S[k]" :key="i">{{ x }}</li></ul>
              <div v-else class="muted s-text">{{ t('summary.notInTranscript') }}</div>
            </template>
            <h3>{{ t('summary.sections.conclusion') }}</h3><div class="s-text">{{ S.conclusion || t('summary.notInTranscript') }}</div>
            <Collapsible :title="t('common.technicalDetails')" flush storage-key="summary.tech">
              <dl class="kv">
                <dt>{{ t('summary.tech.provider') }}</dt><dd>{{ result.provider }} / {{ result.model }}</dd>
                <dt>{{ t('summary.tech.mode') }}</dt><dd>{{ result.mode }}</dd>
                <dt>{{ t('summary.tech.latency') }}</dt><dd>{{ fmtSeconds(result.latency_s) }}</dd>
                <dt>Tokens</dt><dd>{{ t('summary.tech.tokens', { i: fmtNum(result.usage?.input_tokens, 0), o: fmtNum(result.usage?.output_tokens, 0), c: result.usage?.api_calls }) }}</dd>
                <dt>{{ t('metrics.apiCost') }}</dt><dd>{{ fmtUsd(result.cost?.usd) }} <span class="muted">{{ result.cost?.basis }}</span></dd>
              </dl>
              <template v-if="result.prompt"><h3 style="margin-top: 10px">Prompt</h3><pre class="mono prompt">{{ result.prompt }}</pre></template>
            </Collapsible>
          </template>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
h3 { margin-top: 14px; }
.s-text { font-size: 14px; line-height: 1.65; }
.s-list { margin: 0; padding-left: 20px; font-size: 14px; line-height: 1.65; }
.prev { list-style: none; padding: 0; margin: 0; }
.prev li { display: flex; gap: 8px; padding: 5px 0; flex-wrap: wrap; border-bottom: 1px solid #f0f2f5; font-size: 13px; }
.prompt { white-space: pre-wrap; max-height: 240px; overflow: auto; background: #f8fafc; padding: 8px; border-radius: 6px; border: 1px solid var(--border); }
</style>
