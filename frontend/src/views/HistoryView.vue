<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import { GitCompare, Search } from 'lucide-vue-next'
import PageHeader from '@/components/common/PageHeader.vue'
import StatusTag from '@/components/common/StatusTag.vue'
import ErrorNotice from '@/components/common/ErrorNotice.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import { api, apiUrl, errMsg } from '@/api/client'
import { useAppStore } from '@/stores/app'
import { shortName } from '@/utils/providers'
import { fmtDate, fmtDurationHuman } from '@/utils/format'

const router = useRouter()
const store = useAppStore()
const { t } = useI18n()
const rows = ref<any[]>([])
const loading = ref(true)
const error = ref<unknown>(null)
const selection = ref<any[]>([])
const q = ref('')

async function load() {
  loading.value = true
  try {
    rows.value = await api.get('/api/benchmarks')
    error.value = null
  } catch (e) {
    error.value = e
  } finally {
    loading.value = false
  }
}
onMounted(load)

async function remove(r: any) {
  try {
    await ElMessageBox.confirm(t('history.deleteConfirm', { name: audioName(r) }), t('history.deleteTitle'), { type: 'warning', confirmButtonText: t('common.delete'), cancelButtonText: t('common.cancel') })
    await api.del(`/api/benchmarks/${r.id}`)
    ElMessage.success(t('history.deleted'))
    load()
  } catch (e) {
    if (e !== 'cancel' && e !== 'close') ElMessage.error(errMsg(e))
  }
}
async function rerun(r: any) {
  // re-running sends audio to cloud services again: ask every time (the saved run carried the old confirmation)
  const cloud = (r.targets || []).some((k: string) => store.models.find((m) => m.id === k.split(/[/|]/)[0])?.type === 'cloud')
  if (cloud) {
    try {
      await ElMessageBox.confirm(t('history.rerunCloudConfirm'), t('common.cloudConfirmTitle'), { type: 'warning', confirmButtonText: t('common.continue'), cancelButtonText: t('common.cancel') })
    } catch {
      return
    }
  }
  try {
    const res = await api.post(`/api/benchmarks/${r.id}/rerun`)
    ElMessage.success(t('history.rerunStarted'))
    router.push(`/history/${res.benchmark_id}`)
  } catch (e) {
    ElMessage.error(errMsg(e))
  }
}
const totalDur = (r: any) => (r.items || []).reduce((a: number, i: any) => a + (i.duration_s || 0), 0)
const audioName = (r: any) => r.name || (r.source?.type === 'dataset' ? t('benchmark.detail.dataset', { name: r.source.name }) : r.items?.[0]?.name || r.source?.type)
const techs = (r: any) => [...new Set((r.targets || []).map((k: string) => {
  const [id, dev] = k.split(/[/|]/)
  return `${shortName(id, store.models)}${dev && dev !== 'None' && dev !== 'null' ? ' ' + (dev === 'cuda' ? 'GPU' : dev.toUpperCase()) : ''}`
}))].join(', ')
const filtered = computed(() => {
  const s = q.value.trim().toLowerCase()
  return s ? rows.value.filter((r) => `${audioName(r)} ${techs(r)} ${r.id}`.toLowerCase().includes(s)) : rows.value
})
function compare() {
  router.push({ path: `/history/${selection.value[0].id}`, query: { compare: selection.value.slice(1).map((s) => s.id).join(',') } })
}
</script>

<template>
  <div class="page">
    <PageHeader :title="t('history.title')" :description="t('history.description')" help="/guide/benchmark-history" :help-label="t('history.helpLabel')">
      <template #actions>
        <el-button :disabled="selection.length < 2" @click="compare"><GitCompare :size="15" style="margin-right: 6px" aria-hidden="true" />{{ t('history.compare', { n: selection.length }) }}</el-button>
      </template>
    </PageHeader>
    <div class="panel">
      <ErrorNotice v-if="error" :error="error" />
      <div class="row" style="margin-bottom: 10px">
        <el-input v-model="q" :placeholder="t('history.searchPh')" clearable style="max-width: 340px" :aria-label="t('common.search')"><template #prefix><Search :size="14" /></template></el-input>
        <span class="muted">{{ t('history.selectHint') }}</span>
      </div>
      <el-table :data="filtered" v-loading="loading" size="small" @selection-change="selection = $event" data-testid="history-table" @row-dblclick="(r: any) => router.push(`/history/${r.id}`)">
        <template #empty><EmptyState :title="t('history.emptyTitle')" :text="t('history.emptyText')"><el-button type="primary" @click="router.push('/benchmark')">{{ t('history.goBenchmark') }}</el-button></EmptyState></template>
        <el-table-column type="selection" width="40" />
        <el-table-column :label="t('history.col.audio')" min-width="200"><template #default="{ row }"><b>{{ audioName(row) }}</b><div class="muted mono" style="font-size: 11px">{{ row.id.slice(0, 8) }}</div></template></el-table-column>
        <el-table-column :label="t('history.col.time')" width="170"><template #default="{ row }">{{ fmtDate(row.created_at) }}</template></el-table-column>
        <el-table-column :label="t('history.col.duration')" width="120"><template #default="{ row }">{{ fmtDurationHuman(totalDur(row)) }}</template></el-table-column>
        <el-table-column :label="t('history.col.technologies')" min-width="220"><template #default="{ row }">{{ techs(row) }}</template></el-table-column>
        <el-table-column :label="t('common.status')" width="130"><template #default="{ row }"><StatusTag :status="row.status" /></template></el-table-column>
        <el-table-column :label="t('common.actions')" min-width="300">
          <template #default="{ row }">
            <el-button link type="primary" @click="router.push(`/history/${row.id}`)">{{ t('history.view') }}</el-button>
            <el-button link @click="rerun(row)">{{ t('history.rerun') }}</el-button>
            <el-dropdown trigger="click">
              <el-button link style="margin-left: 12px">{{ t('history.export') }}</el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <a v-for="f in ['md', 'csv', 'json', 'txt']" :key="f" :href="apiUrl(`/api/benchmarks/${row.id}/report?format=${f}`)" class="dd-link"><el-dropdown-item>{{ t(`history.formats.${f}`) }}</el-dropdown-item></a>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
            <el-button link type="danger" @click="remove(row)" style="margin-left: 12px">{{ t('common.delete') }}</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="muted" style="margin-top: 8px">{{ t('history.storageNote') }}</div>
    </div>
  </div>
</template>

<style scoped>
.dd-link { text-decoration: none; color: inherit; }
</style>
