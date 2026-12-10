<script setup lang="ts">
import { ref, onMounted, watch, defineAsyncComponent } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Save, Info } from 'lucide-vue-next'
import PageHeader from '@/components/common/PageHeader.vue'
import Collapsible from '@/components/common/Collapsible.vue'
import ErrorNotice from '@/components/common/ErrorNotice.vue'
import { api, errMsg } from '@/api/client'
import { useAppStore, type RuntimeSettings } from '@/stores/app'
import { setLocale, type UiLocale } from '@/i18n'
import { fmtBytes } from '@/utils/format'

// Model Management lives here (V3 navigation: 9 items). /models redirects to ?tab=models.
const ModelsView = defineAsyncComponent(() => import('./ModelsView.vue'))
const route = useRoute()
const router = useRouter()
const stab = ref(route.query.tab === 'models' ? 'models' : 'general')
watch(stab, (v) => router.replace({ query: { ...route.query, tab: v } }))
watch(() => route.query.tab, (v) => { if (v === 'models' || v === 'general') stab.value = v })

const store = useAppStore()
const { t, locale } = useI18n()
const form = ref<RuntimeSettings | null>(null)
const server = ref<any>(null)
const storage = ref<any>(null)
const apiBase = ref(localStorage.getItem('apiBaseUrl') || '')
const cleanupDays = ref(30)
const loadError = ref<unknown>(null)
const saving = ref(false)

onMounted(async () => {
  try {
    form.value = await api.get('/api/settings')
    server.value = await api.get('/api/settings/server')
    storage.value = await api.get('/api/system/storage')
  } catch (e) {
    loadError.value = e
  }
})
async function save() {
  saving.value = true
  try {
    form.value = await api.put('/api/settings', form.value)
    store.settings = form.value
    if (apiBase.value) localStorage.setItem('apiBaseUrl', apiBase.value)
    else localStorage.removeItem('apiBaseUrl')
    ElMessage.success(t('common.saved'))
  } catch (e) {
    ElMessage.error(errMsg(e))
  } finally {
    saving.value = false
  }
}
async function cleanup() {
  try {
    await ElMessageBox.confirm(t('settings.cleanupConfirm', { n: cleanupDays.value }), t('settings.cleanupTitle'), { type: 'warning', confirmButtonText: t('common.delete'), cancelButtonText: t('common.cancel') })
    const r = await api.post(`/api/system/storage/cleanup?days=${cleanupDays.value}`)
    ElMessage.success(t('settings.cleanupDone', { n: Object.values(r.deleted).flat().length }))
    storage.value = await api.get('/api/system/storage')
  } catch (e) {
    if (e !== 'cancel' && e !== 'close') ElMessage.error(errMsg(e))
  }
}
const kindLabel = (k: string) => t(`settings.storageKinds.${k}`) === `settings.storageKinds.${k}` ? k : t(`settings.storageKinds.${k}`)
</script>

<template>
  <div class="page">
    <PageHeader :title="t('settings.title')" :description="t('settings.description')" help="/guide/models-settings#settings" :help-label="t('settings.helpLabel')">
      <template #actions><el-button type="primary" @click="save" :disabled="!form" :loading="saving" data-testid="btn-save-settings"><Save :size="15" style="margin-right: 6px" aria-hidden="true" />{{ t('common.save') }}</el-button></template>
    </PageHeader>
    <el-tabs v-model="stab">
      <el-tab-pane :label="t('settings2.tabGeneral')" name="general">
    <ErrorNotice v-if="loadError" :error="loadError" />

    <div class="grid grid-2">
      <div>
        <section class="panel" aria-labelledby="s-lang">
          <h2 id="s-lang">{{ t('settings.groups.language') }}</h2>
          <el-form label-position="top">
            <el-form-item :label="t('settings.uiLanguage')">
              <el-radio-group :model-value="locale" @update:model-value="(v: any) => setLocale(v as UiLocale)" data-testid="settings-lang">
                <el-radio-button value="vi">Tiếng Việt</el-radio-button>
                <el-radio-button value="en">English</el-radio-button>
              </el-radio-group>
            </el-form-item>
          </el-form>
          <div class="inline-note"><Info :size="15" aria-hidden="true" /><span>{{ t('settings.languageNote') }}</span></div>
        </section>

        <template v-if="form">
          <section class="panel" aria-labelledby="s-ai">
            <h2 id="s-ai">{{ t('settings.groups.ai') }}</h2>
            <el-form label-position="top">
              <el-form-item :label="t('settings.defaultProvider')"><el-select v-model="form.default_provider" style="width: 100%"><el-option v-for="p in store.sttProviders" :key="p.id" :value="p.id" :label="p.name" :disabled="!p.configured" /></el-select></el-form-item>
              <el-form-item :label="t('settings.defaultDevice')"><el-radio-group v-model="form.default_device"><el-radio-button value="cpu">{{ t('provider.cpu') }}</el-radio-button><el-radio-button value="cuda" :disabled="!store.cudaAvailable">{{ t('provider.gpu') }}</el-radio-button></el-radio-group></el-form-item>
            </el-form>
          </section>
          <section class="panel" aria-labelledby="s-rec">
            <h2 id="s-rec">{{ t('settings.groups.recording') }}</h2>
            <el-form label-position="top">
              <el-form-item :label="t('settings.liveChunk')"><el-input-number v-model="form.live_chunk_seconds" :min="2" :max="60" /><div class="muted">{{ t('live.chunkNote') }}</div></el-form-item>
              <el-form-item :label="t('live.partials')"><el-switch v-model="form.live_partials" /></el-form-item>
              <el-form-item :label="t('settings.sampleRate')"><el-input :model-value="t('settings.sampleRateValue', { hz: form.sample_rate })" disabled /></el-form-item>
            </el-form>
          </section>
          <section class="panel" aria-labelledby="s-bench">
            <h2 id="s-bench">{{ t('settings.groups.benchmark') }}</h2>
            <el-form label-position="top" class="row-form">
              <el-form-item :label="t('settings.repeats')"><el-input-number v-model="form.benchmark_repeats" :min="1" :max="50" /></el-form-item>
              <el-form-item :label="t('settings.warmups')"><el-input-number v-model="form.benchmark_warmup_runs" :min="0" :max="10" /></el-form-item>
            </el-form>
          </section>
        </template>
      </div>
      <div>
        <template v-if="form">
          <section class="panel" aria-labelledby="s-cost">
            <h2 id="s-cost">{{ t('settings.groups.cost') }}</h2>
            <el-form label-position="top">
              <el-form-item :label="t('cost.hoursPerMonth')"><el-input-number v-model="form.cost_audio_hours_per_month" :min="0" /></el-form-item>
              <el-form-item :label="t('cost.serverCost')"><el-input-number v-model="form.cost_server_per_month" :min="0" /></el-form-item>
              <el-form-item :label="t('cost.opsCost')"><el-input-number v-model="form.cost_ops_per_month" :min="0" /></el-form-item>
              <el-form-item :label="t('cost.region')"><el-select v-model="form.aws_region"><el-option value="ap-southeast-1" label="ap-southeast-1 (Singapore)" /><el-option value="us-east-1" label="us-east-1 (N. Virginia)" /></el-select></el-form-item>
            </el-form>
          </section>
        </template>
        <section class="panel" aria-labelledby="s-storage">
          <h2 id="s-storage">{{ t('settings.groups.storage') }}</h2>
          <dl class="kv" v-if="storage">
            <template v-for="(v, k) in storage.by_kind_bytes" :key="k"><dt>{{ kindLabel(String(k)) }}</dt><dd>{{ fmtBytes(v as number) }}</dd></template>
            <dt>{{ t('settings.totalLimit') }}</dt><dd>{{ fmtBytes(storage.total_bytes) }} / {{ fmtBytes(storage.limit_bytes) }}</dd>
            <dt>{{ t('settings.freeDisk') }}</dt><dd>{{ fmtBytes(storage.free_disk_bytes) }}</dd>
          </dl>
          <div class="muted" style="margin-top: 8px">{{ t('settings.noAutoDelete') }}</div>
          <div class="row" style="margin-top: 10px"><span>{{ t('settings.cleanupOlder') }}</span><el-input-number v-model="cleanupDays" :min="1" size="small" :aria-label="t('settings.cleanupOlder')" /><span>{{ t('settings.days') }}</span><el-button size="small" type="danger" plain @click="cleanup">{{ t('settings.cleanup') }}</el-button></div>
        </section>
        <Collapsible :title="t('settings.groups.advanced')" :subtitle="t('settings.advancedSubtitle')" storage-key="settings.adv">
          <el-form label-position="top" v-if="form">
            <el-form-item :label="t('settings.apiBase')"><el-input v-model="apiBase" placeholder="http://127.0.0.1:8000" /><div class="muted">{{ t('settings.apiBaseNote') }}</div></el-form-item>
            <el-form-item :label="t('settings.maxConcurrency')"><el-input-number v-model="form.max_concurrency" :min="1" :max="32" /></el-form-item>
          </el-form>
          <h3 style="margin-top: 8px">{{ t('settings.serverConfig') }}</h3>
          <div class="muted" style="margin-bottom: 6px">{{ t('settings.serverConfigNote') }}</div>
          <dl class="kv" v-if="server">
            <template v-for="(v, k) in server" :key="k"><dt class="mono">{{ k }}</dt><dd class="mono">{{ v ?? '—' }}</dd></template>
          </dl>
        </Collapsible>
      </div>
    </div>
      </el-tab-pane>
      <el-tab-pane :label="t('settings2.tabModels')" name="models" lazy><ModelsView embedded /></el-tab-pane>
    </el-tabs>
  </div>
</template>

<style scoped>
.row-form { display: flex; gap: 16px; flex-wrap: wrap; }
</style>
