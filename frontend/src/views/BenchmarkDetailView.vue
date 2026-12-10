<script setup lang="ts">
import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Download, RotateCcw, Lightbulb, Info } from 'lucide-vue-next'
import EChart from '@/components/EChart.vue'
import CostAnalysis from '@/components/CostAnalysis.vue'
import TranscriptCompare from '@/components/TranscriptCompare.vue'
import ErrorAnalysis from '@/components/ErrorAnalysis.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import Collapsible from '@/components/common/Collapsible.vue'
import ErrorNotice from '@/components/common/ErrorNotice.vue'
import HelpLink from '@/components/common/HelpLink.vue'
import StatusTag from '@/components/common/StatusTag.vue'
import { api, apiUrl, errMsg } from '@/api/client'
import { useAppStore } from '@/stores/app'
import { shortName } from '@/utils/providers'
import { fmtBytes, fmtDate, fmtNum, fmtPct, fmtUsd, fmtDurationHuman, fmtSpeed, fmtPercentValue } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const store = useAppStore()
const { t, locale } = useI18n()
const data = ref<any>(null)
const compareRuns = ref<any[]>([])
const transcripts = ref<{ references: Record<string, string | null>; targets: Record<string, any[]> }>({ references: {}, targets: {} })
const error = ref<unknown>(null)
const itemIdx = ref(0)
let timer: number | undefined

async function load() {
  try {
    data.value = await api.get(`/api/benchmarks/${route.params.id}`)
    error.value = null
    if (data.value.results) {
      window.clearInterval(timer)
      transcripts.value = await api.get(`/api/benchmarks/${route.params.id}/transcripts`)
    }
  } catch (e) {
    error.value = e
  }
}
async function loadCompare() {
  const ids = String(route.query.compare || '').split(',').filter(Boolean)
  compareRuns.value = (await Promise.all(ids.map((id) => api.get(`/api/benchmarks/${id}`).catch(() => null)))).filter(Boolean)
}
onMounted(() => {
  load()
  loadCompare()
  timer = window.setInterval(load, 2000)
})
onBeforeUnmount(() => window.clearInterval(timer))
watch(() => route.params.id, (id) => { if (id) { load(); loadCompare() } })

const r = computed(() => data.value?.results)
const targets = computed<any[]>(() => {
  const own = (r.value?.targets || []).map((x: any) => ({ ...x, run: String(route.params.id).slice(0, 8) }))
  const other = compareRuns.value.flatMap((c) => (c.results?.targets || []).map((x: any) => ({ ...x, run: c.metadata.id.slice(0, 8) })))
  return [...own, ...other]
})
const isLocal = (x: any) => store.models.find((m) => m.id === x.target.provider)?.type !== 'cloud' && !!x.target.device
// Human label: "NVIDIA Parakeet · GPU · FP16 · fixed 10 s"
function label(x: any): string {
  if (x.label && x.target.label) return compareRuns.value.length ? `${x.label} · #${x.run}` : x.label
  const parts = [shortName(x.target.provider, store.models)]
  if (x.target.device) parts.push(x.target.device === 'cuda' ? 'GPU' : 'CPU')
  if (x.target.precision && x.target.precision !== 'fp32') parts.push(x.target.precision.toUpperCase())
  if (x.label && !x.target.label) return compareRuns.value.length ? `${x.label} · #${x.run}` : x.label
  if (x.target.chunking?.strategy && x.target.chunking.strategy !== 'full') parts.push(t('benchmark.detail.chunkLabel', { s: t(`file.chunkShort.${x.target.chunking.strategy}`), n: x.target.chunking.chunk_seconds }))
  if (x.target.batch_size > 1) parts.push(`batch ${x.target.batch_size}`)
  if (compareRuns.value.length) parts.push(`#${x.run}`)
  return parts.join(' · ')
}
const safeKey = (k: string) => k.replace(/[^A-Za-z0-9\-_.]/g, '_').slice(0, 100)
const transcriptLabels = computed(() => Object.fromEntries((r.value?.targets || []).map((x: any) => [safeKey(x.key), label(x)])))

const items = computed<any[]>(() => r.value?.items || [])
const totalAudio = computed(() => items.value.reduce((a, i) => a + (i.duration_s || 0), 0))
const ok = (x: any) => x.successful > 0 && x.rtf != null
const hasAcc = computed(() => targets.value.some((x) => x.accuracy?.normalized))
const processing = (x: any) => (x.rtf != null ? x.rtf * totalAudio.value : null)

// Data-based observations (never an overall "best model" claim)
const observations = computed(() => {
  const okT = targets.value.filter(ok)
  const out: string[] = []
  if (okT.length >= 2) {
    // all options sharing the best value are named (e.g. CPU and GPU with identical WER)
    const best = (xs: any[], v: (x: any) => number) => {
      const m = Math.min(...xs.map(v))
      return xs.filter((x) => Math.abs(v(x) - m) < 1e-9)
    }
    const names = (xs: any[]) => xs.map(label).join(', ')
    // quality first: the lowest error rate is reported before speed
    const acc = okT.filter((x) => x.accuracy?.normalized)
    if (acc.length >= 2) {
      const low = best(acc, (x) => x.accuracy.normalized.wer)
      out.push(t('benchmark.detail.obsLowestWer', { name: names(low), wer: fmtPct(low[0].accuracy.normalized.wer, 2) }))
    }
    const fastest = best(okT, (x) => x.rtf)
    out.push(t('benchmark.detail.obsFastest', { name: names(fastest), speed: fmtSpeed(fastest[0].rtf) }))
    const costed = okT.filter((x) => !isLocal(x) && x.cost?.usd_per_audio_hour != null)
    if (costed.length >= 2) {
      const cheap = best(costed, (x) => x.cost.usd_per_audio_hour)
      out.push(t('benchmark.detail.obsCheapest', { name: names(cheap), cost: fmtUsd(cheap[0].cost.usd_per_audio_hour) }))
    }
  }
  return out
})
const failedTargets = computed(() => targets.value.filter((x) => x.errors?.length || x.error))

function bar(title: string, values: (number | null)[], fmt: (v: number) => string, color = '#2563eb') {
  return {
    title: { text: title, textStyle: { fontSize: 13, fontWeight: 500 } },
    grid: { left: 16, right: 72, top: 36, bottom: 10, containLabel: true },
    tooltip: { trigger: 'axis', valueFormatter: (v: number) => (v == null ? '—' : fmt(v)) },
    xAxis: { type: 'value', axisLabel: { formatter: (v: number) => fmt(v) } },
    yAxis: { type: 'category', data: targets.value.map(label), axisLabel: { width: 190, overflow: 'truncate' } },
    series: [{ type: 'bar', data: values, itemStyle: { color }, barMaxWidth: 22, label: { show: true, position: 'right', formatter: (p: any) => (p.value == null ? '—' : fmt(p.value)) } }],
  }
}
const chartH = computed(() => `${Math.max(140, 60 + targets.value.length * 34)}px`)
const accOpt = computed(() => (void locale.value, {
  title: { text: t('benchmark.detail.chartError'), textStyle: { fontSize: 13, fontWeight: 500 } },
  legend: { top: 0, right: 0 },
  grid: { left: 16, right: 40, top: 36, bottom: 10, containLabel: true },
  tooltip: { trigger: 'axis', valueFormatter: (v: number) => (v == null ? '—' : fmtPct(v, 2)) },
  xAxis: { type: 'value', axisLabel: { formatter: (v: number) => fmtPct(v, 0) } },
  yAxis: { type: 'category', data: targets.value.map(label), axisLabel: { width: 190, overflow: 'truncate' } },
  series: [
    { name: t('metrics.werShort'), type: 'bar', barMaxWidth: 18, data: targets.value.map((x) => x.accuracy?.normalized?.wer ?? null), itemStyle: { color: '#2563eb' } },
    { name: t('metrics.cerShortLabel'), type: 'bar', barMaxWidth: 18, data: targets.value.map((x) => x.accuracy?.normalized?.cer ?? null), itemStyle: { color: '#94a3b8' } },
  ],
}))
const speedOpt = computed(() => (void locale.value, bar(t('benchmark.detail.chartSpeed'), targets.value.map((x) => (x.rtf ? 1 / x.rtf : null)), (v) => `${fmtNum(v, 1)}×`)))
const latOpt = computed(() => (void locale.value, bar(t('benchmark.detail.chartLatency'), targets.value.map((x) => x.latency?.mean_s ?? null), (v) => `${fmtNum(v, 2)} s`, '#475569')))
const cpuOpt = computed(() => (void locale.value, bar(t('benchmark.detail.chartCpu'), targets.value.map((x) => x.resources?.process_cpu_avg ?? null), (v) => fmtPercentValue(v), '#475569')))
const measuredRtf = computed(() => Object.fromEntries(targets.value.filter((x) => x.rtf && x.target.provider.startsWith('parakeet')).map((x) => [label(x), x.rtf])))
const sourceName = computed(() => {
  const m = data.value?.metadata
  const cfg = data.value?.configuration?.source || m?.source
  if (cfg?.type === 'dataset') return t('benchmark.detail.dataset', { name: cfg.name })
  return items.value[0]?.name || cfg?.type || ''
})
const execution = computed(() => r.value?.execution || data.value?.metadata?.execution || 'file')
const isDatasetRun = computed(() => (data.value?.configuration?.source || {}).type === 'dataset')
const refText = ref('')
const refBusy = ref(false)
async function applyReference() {
  refBusy.value = true
  try {
    await api.post(`/api/benchmarks/${data.value.metadata.id}/reference`, { reference_text: refText.value })
    ElMessage.success(t('quality.referenceApplied'))
    await load()
  } catch (e) {
    ElMessage.error(errMsg(e))
  } finally {
    refBusy.value = false
  }
}
const analysisTargets = computed(() => (r.value?.targets || []).filter((x: any) => x.successful > 0).map((x: any) => ({ key: x.key, label: label(x) })))
const pf = (v: number | null | undefined) => (v == null ? '—' : fmtNum(v, 2))
const hasLive = computed(() => (r.value?.targets || []).some((x: any) => x.live_metrics))
async function rerun() {
  let confirmCloud = false
  if ((r.value?.targets || []).some((x: any) => !isLocal(x) && !x.target.device && store.models.find((m) => m.id === x.target.provider)?.type === 'cloud')) {
    try {
      await ElMessageBox.confirm(t('history.rerunCloudConfirm'), t('common.cloudConfirmTitle'), { type: 'warning', confirmButtonText: t('common.continue'), cancelButtonText: t('common.cancel') })
      confirmCloud = true
    } catch {
      return
    }
  }
  try {
    const res = await api.post(`/api/benchmarks/${data.value.metadata.id}/rerun`, { confirm_cloud: confirmCloud })
    ElMessage.success(t('history.rerunStarted'))
    router.push(`/history/${res.benchmark_id}`)
  } catch (e) {
    ElMessage.error(errMsg(e))
  }
}
</script>

<template>
  <div class="page">
    <ErrorNotice v-if="error" :error="error" />
    <template v-if="data">
      <PageHeader :title="data.metadata.name || t('benchmark.detail.untitled', { date: fmtDate(data.metadata.created_at) })"
        :description="`${t(`quality.execution.${execution}`)} · ` + t('benchmark.detail.subtitle', { date: fmtDate(data.metadata.created_at), source: sourceName, dur: fmtDurationHuman(totalAudio), n: (r?.targets || []).length })"
        help="/guide/benchmark#reading-results" :help-label="t('benchmark.detail.helpLabel')">
        <template #actions>
          <el-dropdown trigger="click" :disabled="!r">
            <el-button :disabled="!r"><Download :size="15" style="margin-right: 6px" aria-hidden="true" />{{ t('history.export') }}</el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <a v-for="f in ['md', 'csv', 'json', 'txt']" :key="f" :href="apiUrl(`/api/benchmarks/${data.metadata.id}/report?format=${f}`)" class="dd-link"><el-dropdown-item>{{ t(`history.formats.${f}`) }}</el-dropdown-item></a>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
          <el-button @click="rerun" :disabled="!r"><RotateCcw :size="15" style="margin-right: 6px" aria-hidden="true" />{{ t('history.rerun') }}</el-button>
        </template>
      </PageHeader>

      <div v-if="!r" class="panel">
        <div class="panel-head"><h2>{{ t('benchmark.progress') }}</h2><span class="spacer" /><StatusTag :status="data.job?.status || data.metadata.status" /></div>
        <el-progress v-if="data.job?.progress?.total" :percentage="Math.round((data.job.progress.done / data.job.progress.total) * 100)" />
        <div class="muted mono">{{ data.job?.progress?.message }}</div>
        <ErrorNotice v-if="data.job?.error" :error="data.job.error" />
      </div>
      <template v-else>
        <div v-if="r.contention_warning" class="inline-note warn" style="margin-bottom: 12px"><Info :size="15" aria-hidden="true" />{{ t('benchmark.detail.contention') }}</div>

        <div class="panel">
          <div class="panel-head"><h2>{{ t('benchmark.detail.overview') }}</h2><span class="spacer" /><HelpLink to="/knowledge/benchmark-evaluation#example" :label="t('benchmark.detail.howToRead')" with-text /></div>
          <el-table :data="targets" size="small" data-testid="comparison-table" :row-key="(x: any) => x.key + x.run">
            <el-table-column :label="t('benchmark.col.technology')" min-width="230"><template #default="{ row }"><b>{{ label(row) }}</b><div class="mono muted" style="font-size: 11px">{{ row.key.split('|')[0] }}/{{ row.target.device || 'cloud' }}</div></template></el-table-column>
            <el-table-column min-width="150">
              <template #header>{{ t('metrics.errorRate') }} <HelpLink to="/knowledge/benchmark-evaluation#wer" :label="t('metrics.werHelp')" /></template>
              <template #default="{ row }"><span v-if="row.accuracy?.normalized">{{ fmtPct(row.accuracy.normalized.wer, 2) }}</span><span v-else class="muted">{{ t('benchmark.detail.noRefShort') }}</span></template>
            </el-table-column>
            <el-table-column label="CER" min-width="80"><template #default="{ row }">{{ row.accuracy?.normalized ? fmtPct(row.accuracy.normalized.cer, 2) : '—' }}</template></el-table-column>
            <el-table-column :label="t('quality.sdi')" min-width="120"><template #default="{ row }">{{ row.accuracy?.normalized ? `${row.accuracy.normalized.substitutions} / ${row.accuracy.normalized.deletions} / ${row.accuracy.normalized.insertions}` : '—' }}</template></el-table-column>
            <el-table-column min-width="110">
              <template #header>{{ t('quality.completeness') }}</template>
              <template #default="{ row }">{{ row.accuracy?.normalized?.completeness != null ? fmtPct(row.accuracy.normalized.completeness, 1) : '—' }}</template>
            </el-table-column>
            <el-table-column min-width="120">
              <template #header>{{ t('quality.sentenceF1') }} <HelpLink to="/knowledge/segmentation-quality#punctuation-metrics" /></template>
              <template #default="{ row }"><span v-if="row.accuracy?.punctuation_aligned?.available">{{ pf(row.accuracy.punctuation_aligned.sentence?.f1) }}</span><span v-else class="muted" :title="t('quality.noPunctRef')">—</span></template>
            </el-table-column>
            <el-table-column :label="t('quality.commaF1')" min-width="100"><template #default="{ row }">{{ row.accuracy?.punctuation_aligned?.available ? pf(row.accuracy.punctuation_aligned.comma?.f1) : '—' }}</template></el-table-column>
            <el-table-column :label="t('quality.repeats')" min-width="90"><template #default="{ row }">{{ row.accuracy?.repeated_ngrams ?? '—' }}</template></el-table-column>
            <el-table-column v-if="!hasLive" :label="t('metrics.processingTime')" min-width="130"><template #default="{ row }">{{ fmtDurationHuman(processing(row)) }}</template></el-table-column>
            <template v-if="hasLive">
              <el-table-column :label="t('quality.finalLag')" min-width="120"><template #default="{ row }">{{ row.live_metrics?.finalization_lag_mean_s != null ? fmtNum(row.live_metrics.finalization_lag_mean_s, 2) + ' s' : '—' }}</template></el-table-column>
              <el-table-column :label="t('quality.stability')" min-width="120"><template #default="{ row }">{{ row.live_metrics?.partial_stability_mean != null ? fmtPct(row.live_metrics.partial_stability_mean, 0) : '—' }}</template></el-table-column>
            </template>

            <el-table-column :label="t('common.status')" min-width="130"><template #default="{ row }"><StatusTag :status="row.status" /><div class="muted">{{ t('benchmark.detail.runsOk', { ok: row.successful, n: row.runs }) }}</div></template></el-table-column>
          </el-table>
          <div class="obs" data-testid="observations">
            <div class="obs-title"><Lightbulb :size="15" aria-hidden="true" />{{ t('benchmark.detail.observations') }}</div>
            <ul>
              <li v-for="o in observations" :key="o">{{ o }}</li>
              <li v-if="targets.length < 2">{{ t('benchmark.detail.obsSingle') }}</li>
              <li v-if="!hasAcc">{{ t('metrics.noReference') }}</li>
              <li>{{ t('benchmark.detail.obsDisclaimer', { n: items.length }) }}</li>
            </ul>
          </div>
          <div v-for="x in failedTargets" :key="x.key + x.run" style="margin-top: 8px">
            <div class="muted"><b>{{ label(x) }}</b></div>
            <ErrorNotice :error="x.error || x.errors[0]" />
          </div>
        </div>

        <div class="grid grid-2">
          <div class="panel" v-if="hasAcc"><EChart :option="accOpt" :height="chartH" /></div>
          <div class="panel"><EChart :option="speedOpt" :height="chartH" /><div class="muted">{{ t('benchmark.detail.chartSpeedNote') }}</div></div>
        </div>

        <div v-if="!isDatasetRun" class="panel" data-testid="posthoc-reference">
          <div class="panel-head"><h2>{{ hasAcc ? t('benchmark.step2') : t('quality.addReference') }}</h2></div>
          <el-input v-model="refText" type="textarea" :rows="3" :placeholder="transcripts.references[items[0]?.id] || t('benchmark.referencePh')" data-testid="posthoc-reference-input" />
          <div class="row" style="margin-top: 8px; gap: 10px">
            <el-button type="primary" size="small" :disabled="!refText.trim()" :loading="refBusy" @click="applyReference" data-testid="posthoc-apply">{{ t('quality.applyReference') }}</el-button>
            <span class="muted">{{ t('quality.addReferenceNote') }}</span>
          </div>
        </div>

        <div class="panel">
          <div class="panel-head"><h2>{{ t('analysis.title') }}</h2><span class="spacer" /><HelpLink to="/knowledge/segmentation-quality#error-analysis" /></div>
          <ErrorAnalysis v-if="analysisTargets.length" :benchmark-id="data.metadata.id" :targets="analysisTargets" :items="items.map((i: any) => ({ id: i.id, name: i.name }))" />
        </div>

        <div class="panel">
          <div class="panel-head">
            <h2>{{ t('benchmark.detail.transcripts') }}</h2><span class="spacer" />
            <el-select v-if="items.length > 1" v-model="itemIdx" size="small" style="width: 280px" :aria-label="t('benchmark.detail.chooseItem')">
              <el-option v-for="(it, i) in items" :key="it.id" :value="i" :label="`${it.name} (${fmtDurationHuman(it.duration_s)})`" />
            </el-select>
          </div>
          <TranscriptCompare :item-id="items[itemIdx]?.id" :targets="transcripts.targets" :labels="transcriptLabels" :reference="transcripts.references[items[itemIdx]?.id] ?? null" />
        </div>

        <Collapsible :title="t('common.technicalDetails')" :subtitle="t('benchmark.detail.techSubtitle')" storage-key="bench.tech">
          <el-table :data="targets" size="small" data-testid="technical-table">
            <el-table-column :label="t('benchmark.col.technology')" min-width="210"><template #default="{ row }">{{ label(row) }}</template></el-table-column>
            <el-table-column :label="t('benchmark.tech.werNorm')" width="100"><template #default="{ row }">{{ row.accuracy?.normalized ? fmtPct(row.accuracy.normalized.wer, 2) : '—' }}</template></el-table-column>
            <el-table-column :label="t('benchmark.tech.cerNorm')" width="100"><template #default="{ row }">{{ row.accuracy?.normalized ? fmtPct(row.accuracy.normalized.cer, 2) : '—' }}</template></el-table-column>
            <el-table-column :label="t('benchmark.tech.werStrict')" width="100"><template #default="{ row }">{{ row.accuracy?.strict ? fmtPct(row.accuracy.strict.wer, 2) : '—' }}</template></el-table-column>
            <el-table-column label="S / D / I" width="110"><template #default="{ row }">{{ row.accuracy?.normalized ? `${row.accuracy.normalized.substitutions}/${row.accuracy.normalized.deletions}/${row.accuracy.normalized.insertions}` : '—' }}</template></el-table-column>
            <el-table-column label="RTF" width="80"><template #default="{ row }">{{ fmtNum(row.rtf, 4) }}</template></el-table-column>
            <el-table-column :label="t('benchmark.tech.latency')" min-width="200"><template #default="{ row }">{{ fmtNum(row.latency?.mean_s) }} / {{ fmtNum(row.latency?.p50_s) }} / {{ fmtNum(row.latency?.p95_s) }} ({{ row.latency?.count ?? 0 }})</template></el-table-column>
            <el-table-column :label="t('benchmark.tech.throughput')" width="120"><template #default="{ row }">{{ fmtNum(row.throughput_audio_s_per_s, 2) }}</template></el-table-column>
            <el-table-column :label="t('benchmark.tech.coldLoad')" width="110"><template #default="{ row }">{{ row.cold_start?.happened ? fmtNum(row.cold_start.load_s, 2) + ' s' : isLocal(row) ? t('benchmark.tech.warm') : '—' }}</template></el-table-column>
            <el-table-column :label="t('benchmark.tech.cpu')" width="130"><template #default="{ row }">{{ fmtPercentValue(row.resources?.process_cpu_avg) }} / {{ fmtPercentValue(row.resources?.process_cpu_peak) }}</template></el-table-column>
            <el-table-column :label="t('benchmark.tech.ram')" width="100"><template #default="{ row }">{{ fmtBytes(row.resources?.rss_peak_bytes) }}</template></el-table-column>
            <el-table-column label="GPU / VRAM" width="140"><template #default="{ row }">{{ row.resources?.gpu_util_avg != null ? fmtPercentValue(row.resources.gpu_util_avg) : '—' }} / {{ fmtBytes(row.resources?.torch_cuda_peak_allocated_bytes || null) }}</template></el-table-column>
            <el-table-column :label="t('benchmark.tech.apiCalls')" width="90"><template #default="{ row }">{{ row.api_calls ?? 0 }}</template></el-table-column>
            <el-table-column :label="t('metrics.speed')" min-width="150"><template #default="{ row }">{{ fmtSpeed(row.rtf) }}</template></el-table-column>
            <el-table-column :label="t('metrics.apiCost')" min-width="150"><template #default="{ row }">{{ isLocal(row) ? t('metrics.noApiFee') : t('benchmark.detail.perHour', { v: fmtUsd(row.cost?.usd_per_audio_hour) }) }}</template></el-table-column>
            <el-table-column :label="t('quality.firstText')" min-width="120"><template #default="{ row }">{{ row.live_metrics?.time_to_first_text_s?.mean_s != null ? fmtNum(row.live_metrics.time_to_first_text_s.mean_s, 2) + ' s' : '—' }}</template></el-table-column>
            <el-table-column :label="t('quality.afterStop')" min-width="120"><template #default="{ row }">{{ row.live_metrics?.time_to_final_after_stop_s?.mean_s != null ? fmtNum(row.live_metrics.time_to_final_after_stop_s.mean_s, 2) + ' s' : '—' }}</template></el-table-column>
          </el-table>
          <ul class="muted notes">
            <li>{{ t('benchmark.tech.noteRtf') }}</li>
            <li>{{ t('benchmark.tech.noteCpu', { n: data.system_info?.logical_cores ?? '—' }) }}</li>
            <li>{{ t('benchmark.tech.noteCloud') }}</li>
            <li>{{ t('benchmark.tech.notePercentile') }}</li>
            <li v-if="targets[0]?.accuracy?.method">{{ targets[0].accuracy.method }}. {{ targets[0].accuracy.aggregation }}</li>
          </ul>
          <div class="grid grid-2" style="margin-top: 12px">
            <div class="panel" style="margin: 0"><EChart :option="latOpt" :height="chartH" /></div>
            <div class="panel" style="margin: 0"><EChart :option="cpuOpt" :height="chartH" /></div>
          </div>
          <div class="grid grid-2" style="margin-top: 16px">
            <div>
              <h3>{{ t('benchmark.tech.machine') }}</h3>
              <dl class="kv" v-if="data.system_info">
                <dt>OS</dt><dd>{{ data.system_info.os }}</dd>
                <dt>CPU</dt><dd>{{ data.system_info.cpu_model }} ({{ data.system_info.physical_cores }}C/{{ data.system_info.logical_cores }}T)</dd>
                <dt>RAM</dt><dd>{{ fmtBytes(data.system_info.ram_total_bytes) }}</dd>
                <dt>GPU</dt><dd>{{ data.system_info.gpus?.map((g: any) => `${g.name} (${fmtBytes(g.memory_total_bytes)})`).join(', ') || t('benchmark.tech.noGpu') }}</dd>
                <dt>CUDA</dt><dd>{{ data.system_info.cuda?.available ? `torch CUDA ${data.system_info.cuda.torch_cuda_version}` : t('benchmark.tech.noCuda') }}</dd>
                <dt>{{ t('benchmark.tech.versions') }}</dt><dd class="mono">{{ Object.entries(data.system_info.versions || {}).filter(([, v]) => v).map(([k, v]) => `${k} ${v}`).join(' · ') }}</dd>
                <dt>{{ t('benchmark.tech.runId') }}</dt><dd class="mono">{{ data.metadata.id }}</dd>
                <dt>{{ t('benchmark.tech.runConfig') }}</dt><dd>{{ t('history.configValue', { mode: t(`benchmark.modes.${data.metadata.mode}`), r: data.metadata.repeats, w: data.metadata.warmup_runs }) }}</dd>
              </dl>
            </div>
            <div>
              <h3>{{ t('benchmark.tech.configuration') }}</h3>
              <pre class="mono cfg">{{ JSON.stringify(data.configuration, null, 2) }}</pre>
            </div>
          </div>
        </Collapsible>
        <Collapsible :title="t('benchmark.detail.costTitle')" :subtitle="t('benchmark.detail.costSubtitle')" storage-key="bench.cost">
          <CostAnalysis :measured-rtf="measuredRtf" />
        </Collapsible>
      </template>
    </template>
  </div>
</template>

<style scoped>
.obs { margin-top: 14px; padding: 12px 14px; background: var(--info-bg); border: 1px solid var(--border); border-radius: 6px; font-size: 13px; }
.obs-title { display: flex; align-items: center; gap: 6px; font-weight: 600; margin-bottom: 4px; }
.obs ul { margin: 0; padding-left: 20px; }
.obs li { margin: 3px 0; }
.notes { padding-left: 18px; margin: 10px 0 0; }
.cfg { max-height: 280px; overflow: auto; margin: 0; background: #f8fafc; border: 1px solid var(--border); padding: 8px; border-radius: 6px; }
.dd-link { text-decoration: none; color: inherit; }
</style>
