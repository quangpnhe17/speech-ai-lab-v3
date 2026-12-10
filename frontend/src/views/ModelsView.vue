<script setup lang="ts">
defineProps<{ embedded?: boolean }>()
import { ref, onMounted, reactive, computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { RefreshCw, HardDrive, Cloud } from 'lucide-vue-next'
import PageHeader from '@/components/common/PageHeader.vue'
import StatusTag from '@/components/common/StatusTag.vue'
import { api, errMsg } from '@/api/client'
import { useAppStore, type ModelEntry } from '@/stores/app'
import { useJob } from '@/composables/useJob'
import { userStatus, setupGuide, knowledgeArticle } from '@/utils/providers'
import { fmtBytes, fmtSeconds, fmtDurationHuman } from '@/utils/format'

const store = useAppStore()
const { t } = useI18n()
const busy = reactive<Record<string, string>>({})
const health = reactive<Record<string, any>>({})
const devices = reactive<Record<string, string>>({})
const loading = ref(false)
const { follow } = useJob()

async function refresh() {
  loading.value = true
  try {
    await store.refreshModels()
  } catch (e) {
    ElMessage.error(errMsg(e))
  } finally {
    loading.value = false
  }
}
onMounted(refresh)

async function act(id: string, action: 'download' | 'load' | 'unload' | 'reload' | 'health-check') {
  busy[id] = action
  try {
    if (action === 'download') {
      const done = await follow(await api.post(`/api/models/${id}/download`))
      if (done.status === 'failed') throw done.error
      ElMessage.success(t('models.downloaded', { s: fmtDurationHuman(done.result_ref?.download_s) }))
    } else if (action === 'health-check') {
      health[id] = await api.post(`/api/models/${id}/health-check`)
      ElMessage({ type: health[id]?.ok === false ? 'warning' : 'success', message: health[id]?.ok === false ? t('models.checkFailed') : t('models.checkOk') })
    } else {
      const r = await api.post(`/api/models/${id}/${action}`, action === 'unload' ? undefined : { device: devices[id] || 'cpu' })
      const s = r?.result?.load_s
      ElMessage.success(t(`models.done.${action}`, { s: s != null ? fmtSeconds(s, 1) : '' }))
    }
    await store.refreshModels()
  } catch (e) {
    ElMessage.error({ message: errMsg(e), duration: 6000 })
  } finally {
    delete busy[id]
  }
}
const local = computed(() => store.models.filter((m) => m.type === 'local'))
const cloud = computed(() => store.models.filter((m) => m.type === 'cloud'))
const manageable = (m: ModelEntry) => m.kind !== 'diarization' || m.id === 'sortformer'
const kindLabel = (k?: string) => t(`overview.kind.${k || 'stt'}`)
</script>

<template>
  <div :class="{ page: !embedded }">
    <PageHeader v-if="!embedded" :title="t('models.title')" :description="t('models.description')" help="/guide/models-settings" :help-label="t('models.helpLabel')">
      <template #actions><el-button @click="refresh" :loading="loading"><RefreshCw :size="14" style="margin-right: 6px" aria-hidden="true" />{{ t('common.refresh') }}</el-button></template>
    </PageHeader>
    <div v-else class="row" style="margin-bottom: 10px"><span class="muted">{{ t('models.description') }}</span><span class="spacer" />
      <el-button size="small" @click="refresh" :loading="loading"><RefreshCw :size="14" style="margin-right: 6px" aria-hidden="true" />{{ t('common.refresh') }}</el-button></div>

    <div class="grid grid-2 explain">
      <div class="inline-note"><HardDrive :size="16" aria-hidden="true" /><div><b>{{ t('models.localTitle') }}</b><div>{{ t('models.localText') }}</div></div></div>
      <div class="inline-note"><Cloud :size="16" aria-hidden="true" /><div><b>{{ t('models.cloudTitle') }}</b><div>{{ t('models.cloudText') }}</div></div></div>
    </div>

    <div class="panel">
      <div class="panel-head"><h2>{{ t('models.localList') }}</h2><span class="spacer" /><span class="muted">{{ t('models.gpuPolicy') }}</span></div>
      <el-table :data="local" size="small" row-key="id" data-testid="models-table">
        <el-table-column type="expand">
          <template #default="{ row }">
            <div class="expand">
              <dl class="kv">
                <dt>{{ t('models.f.model') }}</dt><dd>{{ row.model_name }} <span class="muted">{{ row.model_version }}</span></dd>
                <dt>{{ t('models.f.license') }}</dt><dd>{{ row.license }} <a v-if="row.docs_url" :href="row.docs_url" target="_blank" rel="noopener noreferrer">{{ t('models.f.docs') }}</a></dd>
                <dt>{{ t('models.f.status') }}</dt><dd>{{ row.configured_reason || row.status?.reason }}</dd>
                <dt v-if="row.status?.checkpoint_path">{{ t('models.f.checkpoint') }}</dt><dd v-if="row.status?.checkpoint_path" class="mono">{{ row.status.checkpoint_path }}</dd>
                <dt v-if="row.status?.param_memory_bytes">{{ t('models.f.paramMemory') }}</dt><dd v-if="row.status?.param_memory_bytes">{{ fmtBytes(row.status.param_memory_bytes) }}<span v-if="row.status.cuda_memory_allocated_bytes" class="muted"> · CUDA {{ fmtBytes(row.status.cuda_memory_allocated_bytes) }}</span></dd>
                <dt v-if="row.status?.metrics?.load_s">{{ t('models.f.loadTime') }}</dt><dd v-if="row.status?.metrics?.load_s">{{ fmtSeconds(row.status.metrics.load_s, 1) }}</dd>
                <dt v-if="row.capabilities">{{ t('models.f.capabilities') }}</dt><dd v-if="row.capabilities" class="mono">{{ Object.entries(row.capabilities).filter(([k]) => k !== 'notes').map(([k, v]) => `${k}=${v}`).join(' · ') }}</dd>
                <dt v-if="row.capabilities?.notes">{{ t('models.f.notes') }}</dt><dd v-if="row.capabilities?.notes">{{ row.capabilities.notes }}</dd>
                <dt v-if="row.status?.error">{{ t('models.f.error') }}</dt><dd v-if="row.status?.error" style="color: var(--danger)">{{ row.status.error }}</dd>
                <dt v-if="health[row.id]">{{ t('models.f.check') }}</dt><dd v-if="health[row.id]" class="mono">{{ JSON.stringify(health[row.id]) }}</dd>
              </dl>
              <div class="row" style="margin-top: 8px"><router-link :to="knowledgeArticle(row.id)">{{ t('provider.learnMore') }}</router-link><router-link :to="setupGuide(row.id)">{{ t('provider.setupGuide') }}</router-link></div>
            </div>
          </template>
        </el-table-column>
        <el-table-column :label="t('models.col.model')" min-width="230"><template #default="{ row }"><b>{{ row.name }}</b><div class="muted mono" style="font-size: 11px">{{ row.id }}</div></template></el-table-column>
        <el-table-column :label="t('models.col.purpose')" width="150"><template #default="{ row }">{{ kindLabel(row.kind) }}</template></el-table-column>
        <el-table-column :label="t('models.col.size')" width="120"><template #default="{ row }">{{ row.status?.downloaded ? fmtBytes(row.status.file_size_bytes) : row.status?.downloaded === false ? t('models.notDownloaded') : t('models.onFirstLoad') }}</template></el-table-column>
        <el-table-column :label="t('common.status')" min-width="170"><template #default="{ row }">
          <StatusTag :status="userStatus(row)" kind="model" data-testid="model-state" />
          <div class="muted" v-if="row.status?.loaded">{{ t('models.onDevice', { d: row.status.device === 'cuda' ? 'GPU' : 'CPU' }) }}</div>
          <div class="muted" v-else-if="!row.configured" :title="t('common.technicalReason')">{{ row.configured_reason }}</div></template></el-table-column>
        <el-table-column :label="t('common.actions')" min-width="380">
          <template #default="{ row }">
            <div class="row" v-if="manageable(row)">
              <el-select v-model="devices[row.id]" placeholder="CPU" size="small" style="width: 80px" :aria-label="t('provider.device')"><el-option value="cpu" label="CPU" /><el-option value="cuda" label="GPU" :disabled="!store.cudaAvailable" /></el-select>
              <el-button size="small" :loading="busy[row.id] === 'download'" :disabled="!row.configured || !!busy[row.id]" @click="act(row.id, 'download')">{{ t('models.a.download') }}</el-button>
              <el-button size="small" type="primary" :loading="busy[row.id] === 'load'" :disabled="!row.configured || !!busy[row.id]" @click="act(row.id, 'load')" data-testid="btn-load">{{ t('models.a.load') }}</el-button>
              <el-button size="small" :loading="busy[row.id] === 'reload'" :disabled="!row.status?.loaded || !!busy[row.id]" @click="act(row.id, 'reload')">{{ t('models.a.reload') }}</el-button>
              <el-button size="small" :loading="busy[row.id] === 'unload'" :disabled="!row.status?.loaded || !!busy[row.id]" @click="act(row.id, 'unload')" data-testid="btn-unload">{{ t('models.a.unload') }}</el-button>
              <el-button size="small" link @click="act(row.id, 'health-check')">{{ t('models.a.check') }}</el-button>
            </div>
            <span v-else class="muted">{{ t('models.optionalNote') }}</span>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <div class="panel">
      <div class="panel-head"><h2>{{ t('models.cloudList') }}</h2><span class="spacer" /><span class="muted">{{ t('models.checkNoCost') }}</span></div>
      <el-table :data="cloud" size="small" row-key="id" data-testid="cloud-table">
        <el-table-column :label="t('models.col.service')" min-width="230"><template #default="{ row }"><b>{{ row.name }}</b><div class="muted mono" style="font-size: 11px">{{ row.id }}</div></template></el-table-column>
        <el-table-column :label="t('models.col.purpose')" width="170"><template #default="{ row }">{{ kindLabel(row.kind) }}</template></el-table-column>
        <el-table-column :label="t('common.status')" min-width="240"><template #default="{ row }">
          <StatusTag :status="userStatus(row)" kind="model" />
          <div class="muted" v-if="!row.configured">{{ t('common.technicalReason') }}: {{ row.configured_reason }}</div></template></el-table-column>
        <el-table-column :label="t('common.actions')" min-width="260"><template #default="{ row }">
          <div class="row">
            <el-button size="small" :loading="busy[row.id] === 'health-check'" :disabled="!row.configured" @click="act(row.id, 'health-check')">{{ t('models.a.testConnection') }}</el-button>
            <router-link :to="setupGuide(row.id)">{{ t('provider.setupGuide') }}</router-link>
          </div>
          <div v-if="health[row.id]" class="mono muted">{{ JSON.stringify(health[row.id]) }}</div>
        </template></el-table-column>
      </el-table>
    </div>
  </div>
</template>

<style scoped>
.explain { margin-bottom: 16px; }
.expand { padding: 8px 24px; }
</style>
