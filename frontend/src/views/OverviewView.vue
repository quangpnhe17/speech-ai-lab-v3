<script setup lang="ts">
// Overview (V3): purpose, engine readiness, recent benchmarks, datasets, measured quality. No hardware dashboard,
// no fake metrics: every number comes from a stored benchmark run.
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { Mic, Upload, Gauge, Database, CheckCircle2, AlertCircle, Lock } from 'lucide-vue-next'
import PageHeader from '@/components/common/PageHeader.vue'
import StatusTag from '@/components/common/StatusTag.vue'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'
import { setupGuide } from '@/utils/providers'
import { fmtDate, fmtPct, fmtDurationHuman } from '@/utils/format'

defineOptions({ name: 'OverviewView' })
const { t } = useI18n()
const router = useRouter()
const store = useAppStore()
const runs = ref<any[]>([])
const datasets = ref<any[]>([])
const legacy = ref<any>(null)

onMounted(async () => {
  const [r, d, l] = await Promise.allSettled([api.get('/api/benchmarks'), api.get('/api/datasets'), api.get('/api/benchmarks/legacy-status')])
  runs.value = r.status === 'fulfilled' ? r.value : []
  datasets.value = d.status === 'fulfilled' ? d.value : []
  legacy.value = l.status === 'fulfilled' ? l.value : null
})
const engines = computed(() => store.sttProviders)
const recent = computed(() => runs.value.slice(0, 6))
// best measured WER per run (only runs that had a reference): shows real data, not a ranking
const measured = computed(() => runs.value.filter((r) => (r.summary || []).some((s: any) => s.wer != null)).slice(0, 5)
  .map((r) => ({ id: r.id, name: r.name || fmtDate(r.created_at), execution: r.execution || 'file',
    rows: (r.summary || []).filter((s: any) => s.wer != null).sort((a: any, b: any) => a.wer - b.wer).slice(0, 3) })))
</script>

<template>
  <div class="page">
    <PageHeader :title="t('overview.title')" :description="t('overview2.purpose')" help="/guide/getting-started" :help-label="t('nav.guide')" />
    <div class="actions-bar">
      <el-button type="primary" @click="router.push('/live')" data-testid="ov-live"><Mic :size="16" style="margin-right: 6px" aria-hidden="true" />{{ t('overview2.startLive') }}</el-button>
      <el-button @click="router.push('/file')"><Upload :size="16" style="margin-right: 6px" aria-hidden="true" />{{ t('overview2.upload') }}</el-button>
      <el-button @click="router.push('/benchmark')"><Gauge :size="16" style="margin-right: 6px" aria-hidden="true" />{{ t('overview2.startBench') }}</el-button>
      <el-button @click="router.push('/datasets')"><Database :size="16" style="margin-right: 6px" aria-hidden="true" />{{ t('overview2.viewDatasets') }}</el-button>
    </div>

    <div class="grid grid-2" style="margin-top: 14px">
      <div class="panel">
        <h2>{{ t('overview2.engines') }}</h2>
        <div v-for="e in engines" :key="e.id" class="eng" data-testid="ov-engine">
          <component :is="e.configured ? CheckCircle2 : AlertCircle" :size="16" :class="e.configured ? 'ok' : 'warn'" aria-hidden="true" />
          <span class="eng-name">{{ e.name }}</span>
          <span class="muted small">{{ e.type === 'cloud' ? t('provider.cloud') : t('provider.local') }}</span>
          <span class="spacer" />
          <span v-if="e.configured" class="muted small">{{ t('overview2.ready') }}</span>
          <router-link v-else :to="setupGuide(e.id)" class="small">{{ t('overview2.needsSetup') }}</router-link>
        </div>
        <div v-if="legacy" class="eng" style="margin-top: 6px">
          <Lock :size="16" class="warn" aria-hidden="true" />
          <span class="eng-name">{{ t('overview2.legacy') }}</span>
          <span class="spacer" />
          <span class="small warn-text">{{ legacy.status }}</span>
        </div>
      </div>
      <div class="panel">
        <h2>{{ t('overview2.measured') }}</h2>
        <div class="muted small" style="margin-bottom: 8px">{{ t('overview2.measuredNote') }}</div>
        <div v-if="!measured.length" class="muted">{{ t('overview2.noMeasured') }}</div>
        <div v-for="m in measured" :key="m.id" class="meas">
          <router-link :to="`/history/${m.id}`" class="meas-name">{{ m.name }}</router-link>
          <span class="muted small"> · {{ t(`quality.execution.${m.execution}`) }}</span>
          <div v-for="r in m.rows" :key="r.key" class="small meas-row"><span class="meas-label">{{ r.label || r.key }}</span><span class="mono">WER {{ fmtPct(r.wer, 2) }}</span></div>
        </div>
      </div>
    </div>

    <div class="grid grid-2">
      <div class="panel">
        <div class="panel-head"><h2>{{ t('overview2.recentRuns') }}</h2><span class="spacer" /><router-link to="/history" class="small">{{ t('nav.history') }}</router-link></div>
        <div v-if="!recent.length" class="muted">{{ t('history.emptyTitle') }}</div>
        <div v-for="r in recent" :key="r.id" class="run">
          <router-link :to="`/history/${r.id}`">{{ r.name || fmtDate(r.created_at) }}</router-link>
          <span class="muted small">{{ fmtDate(r.created_at) }}</span>
          <span class="spacer" />
          <StatusTag :status="r.status" />
        </div>
      </div>
      <div class="panel">
        <div class="panel-head"><h2>{{ t('overview2.datasets') }}</h2><span class="spacer" /><router-link to="/datasets" class="small">{{ t('nav.datasets') }}</router-link></div>
        <div v-for="d in datasets" :key="d.name" class="run">
          <router-link :to="{ path: '/datasets', query: { name: d.name } }">{{ d.title || d.name }}</router-link>
          <span class="muted small">{{ t('datasets.itemsCount', { n: d.items, dur: fmtDurationHuman(d.total_duration_s) }) }}</span>
          <span class="spacer" />
          <span class="muted small">{{ t('datasets.refCoverage', { n: d.with_reference, total: d.items, v: d.verified_references }) }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.eng, .run { display: flex; align-items: center; gap: 8px; padding: 6px 0; border-bottom: 1px solid var(--border); font-size: 13.5px; }
.eng:last-child, .run:last-child { border-bottom: 0; }
.eng-name { font-weight: 500; }
.ok { color: var(--success); }
.warn { color: #b45309; }
.warn-text { color: #b45309; font-weight: 600; }
.small { font-size: 12.5px; }
.meas { padding: 6px 0; border-bottom: 1px solid var(--border); }
.meas:last-child { border-bottom: 0; }
.meas-name { font-weight: 500; font-size: 13.5px; }
.meas-row { display: flex; justify-content: space-between; gap: 10px; color: var(--text-2); }
.meas-label { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
