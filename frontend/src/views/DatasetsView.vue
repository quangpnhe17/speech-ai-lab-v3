<script setup lang="ts">
// Test Datasets: reusable audio samples with metadata and append-only, verifiable reference transcripts.
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Gauge, CheckCircle2, Trash2, Lock } from 'lucide-vue-next'
import PageHeader from '@/components/common/PageHeader.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import AudioSourcePicker, { type Source } from '@/components/AudioSourcePicker.vue'
import { api, apiUrl, errMsg } from '@/api/client'
import { fmtDurationHuman, fmtDate } from '@/utils/format'

defineOptions({ name: 'DatasetsView' })
const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const list = ref<any[]>([])
const current = ref<any>(null)
const selName = ref<string>(String(route.query.name || ''))
const item = ref<any>(null)
const newRef = ref('')
const createOpen = ref(false)
const createForm = ref({ name: '', title: '', category: 'spontaneous', source: '', license: '', consent: '', notes: '' })
const addOpen = ref(false)
const addSource = ref<Source | null>(null)
const addForm = ref({ name: '', accent: 'unknown', speaker_count: 1 as number | null, recording_conditions: '', reference_text: '' })
const busy = ref(false)
const cats = ref<string[]>([])

async function loadList() {
  list.value = await api.get('/api/datasets').catch(() => [])
  if (!selName.value && list.value.length) selName.value = list.value[0].name
}
async function loadCurrent(keepItem = false) {
  if (!keepItem) item.value = null
  current.value = selName.value ? await api.get(`/api/datasets/${selName.value}`).catch(() => null) : null
}
onMounted(async () => {
  cats.value = (await api.get('/api/datasets/categories').catch(() => ({ categories: [] }))).categories
  await loadList()
  await loadCurrent()
})
watch(selName, () => loadCurrent())
function pick(name: string) {
  selName.value = name
  router.replace({ query: { ...route.query, name } }) // only an explicit choice changes the URL
}

const covered = computed(() => new Set(list.value.map((d) => d.category).filter(Boolean)))
const missingCats = computed(() => cats.value.filter((c) => !covered.value.has(c) && c !== 'other'))
async function openItem(row: any) {
  item.value = await api.get(`/api/datasets/${selName.value}/items/${row.id}`)
  newRef.value = item.value.references?.versions?.find((v: any) => v.version === item.value.references.active)?.text || ''
}
async function createDataset() {
  busy.value = true
  try {
    const f = createForm.value
    await api.post('/api/datasets', { ...f, name: f.name.trim().toLowerCase(), title: f.title || f.name })
    createOpen.value = false
    pick(f.name.trim().toLowerCase())
    await loadList()
    await loadCurrent()
  } catch (e) {
    ElMessage.error(errMsg(e))
  } finally {
    busy.value = false
  }
}
async function addItem() {
  if (!addSource.value) return
  busy.value = true
  try {
    const f = addForm.value
    await api.post(`/api/datasets/${selName.value}/items`, {
      upload_id: addSource.value.type === 'upload' ? addSource.value.id : undefined,
      recording_id: addSource.value.type === 'recording' ? addSource.value.id : undefined,
      name: f.name || addSource.value.label || null, accent: f.accent === 'unknown' ? null : f.accent, speaker_count: f.speaker_count,
      recording_conditions: f.recording_conditions || null, reference_text: f.reference_text.trim() || null, reference_status: 'unverified',
    })
    addOpen.value = false
    ElMessage.success(t('datasets.saved'))
    await loadCurrent()
    await loadList()
  } catch (e) {
    ElMessage.error(errMsg(e))
  } finally {
    busy.value = false
  }
}
async function saveVersion() {
  try {
    const id = item.value.id
    await api.post(`/api/datasets/${selName.value}/items/${id}/references`, { text: newRef.value, status: 'unverified', origin: 'human' })
    await loadCurrent(true)
    await openItem({ id })
    ElMessage.success(t('datasets.saved'))
  } catch (e) {
    ElMessage.error(errMsg(e))
  }
}
async function setStatus(v: any, status: string, activate = false) {
  try {
    const id = item.value.id
    await api.post(`/api/datasets/${selName.value}/items/${id}/references/status`, { version: v.version, status, activate })
    await loadCurrent(true)
    await openItem({ id })
  } catch (e) {
    ElMessage.error(errMsg(e))
  }
}
async function deleteItem(row: any) {
  try {
    await ElMessageBox.confirm(t('datasets.deleteConfirm', { name: row.name || row.id }), t('datasets.deleteItem'), { type: 'warning', confirmButtonText: t('common.delete'), cancelButtonText: t('common.cancel') })
  } catch {
    return
  }
  try {
    await api.del(`/api/datasets/${selName.value}/items/${row.id}?confirm=true`)
    item.value = null
    await loadCurrent()
    await loadList()
  } catch (e) {
    ElMessage.error(errMsg(e))
  }
}
const statusType = (s: string) => (s === 'verified' ? 'success' : s === 'draft' ? 'danger' : s === 'none' ? 'info' : 'warning')
</script>

<template>
  <div class="page">
    <PageHeader :title="t('datasets.title')" :description="t('datasets.description')" help="/guide/datasets" :help-label="t('datasets.title')">
      <template #actions>
        <el-button type="primary" @click="createOpen = true" data-testid="ds-create"><Plus :size="15" style="margin-right: 6px" aria-hidden="true" />{{ t('datasets.create') }}</el-button>
      </template>
    </PageHeader>
    <div class="ds-layout">
      <div class="panel ds-list">
        <EmptyState v-if="!list.length" :title="t('datasets.empty')" />
        <button v-for="d in list" :key="d.name" type="button" class="ds-item" :class="{ on: d.name === selName }" @click="pick(d.name)" :data-testid="`ds-${d.name}`">
          <div class="ds-title">{{ d.title || d.name }} <span class="muted tag">{{ d.user_created ? t('datasets.userCreated') : t('datasets.builtIn') }}</span></div>
          <div class="muted small">{{ t('datasets.itemsCount', { n: d.items, dur: fmtDurationHuman(d.total_duration_s) }) }}</div>
          <div class="muted small">{{ t('datasets.refCoverage', { n: d.with_reference, total: d.items, v: d.verified_references }) }}</div>
          <div v-if="d.category" class="muted small">{{ t(`datasets.categories.${d.category}`) }}</div>
        </button>
        <div v-if="missingCats.length" class="muted small collect">{{ t('datasets.toCollect') }} {{ missingCats.map((c) => t(`datasets.categories.${c}`)).join(', ') }}</div>
      </div>
      <div>
        <div v-if="current" class="panel">
          <div class="panel-head">
            <h2>{{ current.title || current.name }}</h2>
            <span class="spacer" />
            <el-button size="small" @click="router.push({ path: '/benchmark', query: { dataset: current.name } })"><Gauge :size="14" style="margin-right: 4px" aria-hidden="true" />{{ t('datasets.useInBenchmark') }}</el-button>
            <el-button v-if="current.user_created" size="small" type="primary" @click="addOpen = true" data-testid="ds-add-item"><Plus :size="14" style="margin-right: 4px" aria-hidden="true" />{{ t('datasets.addItem') }}</el-button>
          </div>
          <dl class="kv small">
            <template v-if="current.description"><dt>{{ t('datasets.descriptionField') }}</dt><dd>{{ current.description }}</dd></template>
            <template v-if="current.source"><dt>{{ t('datasets.source') }}</dt><dd>{{ current.source }}</dd></template>
            <template v-if="current.license"><dt>{{ t('datasets.license') }}</dt><dd>{{ current.license }}</dd></template>
            <template v-if="current.consent"><dt>{{ t('datasets.consent') }}</dt><dd>{{ current.consent }}</dd></template>
            <template v-if="current.notes"><dt>{{ t('datasets.notes') }}</dt><dd>{{ current.notes }}</dd></template>
          </dl>
          <EmptyState v-if="!current.items.length" :title="t('datasets.emptyItems')" />
          <el-table v-else :data="current.items" size="small" highlight-current-row @row-click="openItem" data-testid="ds-items" max-height="420">
            <el-table-column :label="t('datasets.itemName')" min-width="200"><template #default="{ row }">{{ row.name || row.id }}</template></el-table-column>
            <el-table-column :label="t('datasets.duration')" width="100"><template #default="{ row }">{{ fmtDurationHuman(row.duration) }}</template></el-table-column>
            <el-table-column :label="t('datasets.reference')" width="140"><template #default="{ row }"><el-tag size="small" :type="statusType(row.reference_status)" disable-transitions>{{ t(`datasets.refStatus.${row.reference_status}`) }}</el-tag></template></el-table-column>
            <el-table-column :label="t('datasets.accent')" width="110"><template #default="{ row }">{{ row.accent ? t(`datasets.accents.${row.accent}`) : '—' }}</template></el-table-column>
            <el-table-column :label="t('datasets.speakers')" width="90"><template #default="{ row }">{{ row.speaker_count ?? '—' }}</template></el-table-column>
            <el-table-column width="50"><template #default="{ row }"><el-button v-if="current.user_created" link @click.stop="deleteItem(row)" :aria-label="t('datasets.deleteItem')"><Trash2 :size="14" /></el-button></template></el-table-column>
          </el-table>
        </div>

        <div v-if="item" class="panel" data-testid="ds-item-detail">
          <div class="panel-head"><h2>{{ item.name || item.id }}</h2></div>
          <audio :src="apiUrl(`/api/datasets/${selName}/items/${item.id}/audio`)" controls style="width: 100%" />
          <dl class="kv small" style="margin-top: 10px">
            <dt>{{ t('datasets.duration') }}</dt><dd>{{ fmtDurationHuman(item.duration) }}</dd>
            <template v-if="item.sample_rate"><dt>{{ t('datasets.format') }}</dt><dd>{{ item.format }} · {{ item.sample_rate }} Hz · {{ item.channels }} ch</dd></template>
            <template v-if="item.audio_sha256"><dt>{{ t('datasets.hash') }}</dt><dd class="mono">{{ item.audio_sha256.slice(0, 24) }}…</dd></template>
            <template v-if="item.recording_conditions"><dt>{{ t('datasets.conditions') }}</dt><dd>{{ item.recording_conditions }}</dd></template>
          </dl>
          <h3>{{ t('datasets.versions') }}</h3>
          <div v-if="!item.references?.versions?.length" class="muted">{{ t('datasets.refStatus.none') }}</div>
          <div v-for="v in [...(item.references?.versions || [])].reverse()" :key="v.version" class="ver" :class="{ active: v.version === item.references.active }">
            <div class="row" style="gap: 8px; flex-wrap: wrap">
              <b>{{ t('datasets.version', { v: v.version }) }}</b>
              <el-tag size="small" :type="statusType(v.status)" disable-transitions>{{ t(`datasets.refStatus.${v.status}`) }}</el-tag>
              <span class="muted small">{{ t(`datasets.refOrigin.${v.origin}`) }} · {{ v.created_at ? fmtDate(v.created_at) : '' }}</span>
              <span v-if="v.version === item.references.active" class="muted small">({{ t('datasets.active') }})</span>
              <span class="spacer" />
              <template v-if="current?.user_created">
                <el-button v-if="v.status !== 'verified' && v.origin !== 'ai_draft'" size="small" link type="primary" @click="setStatus(v, 'verified', true)" data-testid="ds-verify"><CheckCircle2 :size="14" style="margin-right: 3px" />{{ t('datasets.markVerified') }}</el-button>
                <el-button v-else-if="v.status === 'verified'" size="small" link @click="setStatus(v, 'unverified')">{{ t('datasets.markUnverified') }}</el-button>
                <el-button v-if="v.version !== item.references.active && v.status !== 'draft'" size="small" link @click="setStatus(v, v.status, true)">{{ t('datasets.activate') }}</el-button>
              </template>
            </div>
            <div class="ver-text">{{ v.text }}</div>
            <div v-if="v.status === 'draft'" class="muted small">{{ t('datasets.draftNote') }}</div>
          </div>
          <template v-if="current?.user_created">
            <h3 style="margin-top: 12px">{{ t('datasets.newVersion') }}</h3>
            <el-input v-model="newRef" type="textarea" :rows="4" data-testid="ds-ref-input" />
            <div class="muted small" style="margin: 6px 0">{{ t('datasets.newVersionNote') }}</div>
            <el-button size="small" type="primary" :disabled="!newRef.trim()" @click="saveVersion" data-testid="ds-save-version">{{ t('datasets.newVersion') }}</el-button>
          </template>
          <div v-else class="muted small" style="margin-top: 8px"><Lock :size="12" aria-hidden="true" /> {{ t('datasets.builtIn') }}</div>
        </div>
      </div>
    </div>

    <el-dialog v-model="createOpen" :title="t('datasets.create')" width="520px" append-to-body>
      <el-form label-position="top">
        <el-form-item :label="t('datasets.name')"><el-input v-model="createForm.name" :placeholder="t('datasets.namePh')" data-testid="ds-create-name" /></el-form-item>
        <el-form-item :label="t('datasets.titleField')"><el-input v-model="createForm.title" /></el-form-item>
        <el-form-item :label="t('datasets.category')">
          <el-select v-model="createForm.category" style="width: 100%"><el-option v-for="c in cats" :key="c" :value="c" :label="t(`datasets.categories.${c}`)" /></el-select>
        </el-form-item>
        <el-form-item :label="t('datasets.source')"><el-input v-model="createForm.source" /></el-form-item>
        <el-form-item :label="t('datasets.consent')"><el-input v-model="createForm.consent" :placeholder="t('datasets.consentPh')" /></el-form-item>
        <el-form-item :label="t('datasets.license')"><el-input v-model="createForm.license" /></el-form-item>
        <el-form-item :label="t('datasets.notes')"><el-input v-model="createForm.notes" type="textarea" :rows="2" /></el-form-item>
      </el-form>
      <div class="muted small">{{ t('datasets.privacy') }}</div>
      <template #footer>
        <el-button @click="createOpen = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :disabled="!/^[a-z0-9][a-z0-9_-]{0,63}$/.test(createForm.name.trim().toLowerCase())" :loading="busy" @click="createDataset" data-testid="ds-create-confirm">{{ t('datasets.create') }}</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="addOpen" :title="t('datasets.addItem')" width="640px" append-to-body>
      <AudioSourcePicker @change="addSource = $event" />
      <el-form label-position="top" style="margin-top: 12px">
        <el-form-item :label="t('datasets.itemName')"><el-input v-model="addForm.name" /></el-form-item>
        <div class="row" style="gap: 12px">
          <el-form-item :label="t('datasets.accent')">
            <el-select v-model="addForm.accent" style="width: 150px"><el-option v-for="a in ['unknown', 'north', 'central', 'south', 'mixed']" :key="a" :value="a" :label="t(`datasets.accents.${a}`)" /></el-select>
          </el-form-item>
          <el-form-item :label="t('datasets.speakers')"><el-input-number v-model="addForm.speaker_count" :min="1" :max="20" /></el-form-item>
        </div>
        <el-form-item :label="t('datasets.conditions')"><el-input v-model="addForm.recording_conditions" /></el-form-item>
        <el-form-item :label="t('datasets.reference')"><el-input v-model="addForm.reference_text" type="textarea" :rows="3" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="addOpen = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :disabled="!addSource || addSource.type === 'dataset'" :loading="busy" @click="addItem" data-testid="ds-add-confirm">{{ t('datasets.addItem') }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.ds-layout { display: grid; grid-template-columns: 300px minmax(0, 1fr); gap: 16px; align-items: start; }
@media (max-width: 900px) { .ds-layout { grid-template-columns: minmax(0, 1fr); } }
.ds-list { padding: 8px; }
.ds-item { display: block; width: 100%; text-align: left; line-height: 1.5; border: 1px solid transparent; background: transparent; border-radius: 6px; padding: 8px 10px; cursor: pointer; color: var(--text); }
.ds-item:hover { background: var(--hover); }
.ds-item.on { background: var(--active-bg); border-color: var(--border); }
.ds-title { font-weight: 500; font-size: 13.5px; }
.tag { font-weight: 400; font-size: 11px; margin-left: 4px; }
.small { font-size: 12.5px; }
.collect { padding: 8px 10px; border-top: 1px solid var(--border); margin-top: 6px; }
.ver { border: 1px solid var(--border); border-radius: 6px; padding: 8px 10px; margin-bottom: 8px; }
.ver.active { border-color: var(--el-color-primary-light-5, #93c5fd); }
.ver-text { margin-top: 4px; white-space: pre-wrap; font-size: 13.5px; line-height: 1.6; }
</style>
