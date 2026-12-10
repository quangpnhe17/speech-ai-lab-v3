<script setup lang="ts">
// Pick an audio source: upload a new file, an existing upload, a recording, or a dataset.
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { useI18n } from 'vue-i18n'
import { UploadCloud } from 'lucide-vue-next'
import { api, errMsg } from '@/api/client'
import { fmtBytes, fmtDuration, fmtDurationHuman, fmtDate, fmtNum } from '@/utils/format'

export interface Source { type: 'upload' | 'recording' | 'dataset'; id?: string; name?: string; limit?: number; label?: string; meta?: any }

const props = defineProps<{ allowDataset?: boolean; initial?: Source | null; disabled?: boolean }>()
const emit = defineEmits<{ change: [s: Source | null] }>()
const { t } = useI18n()

const tab = ref<'upload' | 'recording' | 'dataset'>(props.initial?.type || 'upload')
const uploads = ref<any[]>([])
const recordings = ref<any[]>([])
const datasets = ref<any[]>([])
const selected = ref<Source | null>(props.initial || null)
const uploading = ref(false)
const pct = ref(0)
const dragOver = ref(false)
const ACCEPT = '.mp3,.wav,.m4a,.flac,.ogg,.webm,.opus'

async function refresh() {
  const [u, r, d] = await Promise.allSettled([api.get('/api/uploads'), api.get('/api/recordings'), props.allowDataset ? api.get('/api/datasets') : Promise.resolve([])])
  uploads.value = u.status === 'fulfilled' ? u.value : []
  recordings.value = r.status === 'fulfilled' ? r.value.filter((x: any) => x.audio_file) : []
  datasets.value = d.status === 'fulfilled' ? d.value : []
  // a recording passed via the URL: attach its metadata
  if (selected.value?.type === 'recording' && !selected.value.meta) {
    const rec = recordings.value.find((x) => x.id === selected.value!.id)
    if (rec) selected.value = { ...selected.value, label: rec.name, meta: rec }
  }
}
onMounted(refresh)

function choose(s: Source | null) {
  selected.value = s
  emit('change', s)
}

async function uploadFile(f: File) {
  const ext = '.' + (f.name.split('.').pop() || '').toLowerCase()
  if (!ACCEPT.split(',').includes(ext)) {
    ElMessage.error(t('upload.unsupported', { ext }))
    return
  }
  uploading.value = true
  pct.value = 0
  try {
    const meta = await api.upload('/api/uploads', f, (p) => (pct.value = p))
    await refresh()
    choose({ type: 'upload', id: meta.id, label: meta.filename, meta })
    ElMessage.success(t('upload.done'))
  } catch (e) {
    ElMessage.error({ message: errMsg(e), duration: 6000 })
  } finally {
    uploading.value = false
  }
}

function onPick(ev: Event) {
  const f = (ev.target as HTMLInputElement).files?.[0]
  if (f) uploadFile(f)
  ;(ev.target as HTMLInputElement).value = ''
}
function onDrop(ev: DragEvent) {
  dragOver.value = false
  if (props.disabled) return
  const f = ev.dataTransfer?.files?.[0]
  if (f) uploadFile(f)
}
const channels = (n?: number) => (n === 1 ? t('audio.mono') : n === 2 ? t('audio.stereo') : n ? t('audio.channels', { n }) : '')
defineExpose({ refresh, choose })
</script>

<template>
  <div>
    <el-radio-group v-model="tab" size="small" style="margin-bottom: 10px" :aria-label="t('upload.sourceType')" :disabled="disabled">
      <el-radio-button value="upload">{{ t('upload.tabUpload') }}</el-radio-button>
      <el-radio-button value="recording">{{ t('upload.tabRecordings') }}</el-radio-button>
      <el-radio-button v-if="allowDataset" value="dataset">{{ t('upload.tabDataset') }}</el-radio-button>
    </el-radio-group>

    <div v-if="tab === 'upload'">
      <label class="drop" :class="{ over: dragOver, disabled }" @dragover.prevent="dragOver = true" @dragleave="dragOver = false" @drop.prevent="onDrop" data-testid="dropzone">
        <input type="file" :accept="ACCEPT" class="visually-hidden" @change="onPick" data-testid="file-input" :disabled="disabled" :aria-label="t('upload.browse')" />
        <UploadCloud :size="22" aria-hidden="true" />
        <div>{{ t('upload.dropText') }} <u>{{ t('upload.browse') }}</u></div>
        <div class="muted">{{ t('upload.formats') }}</div>
        <el-progress v-if="uploading" :percentage="pct" style="width: 100%" />
      </label>
      <el-select v-if="uploads.length" :placeholder="t('upload.previous')" style="width: 100%; margin-top: 8px" :model-value="selected?.type === 'upload' ? selected.id : undefined" :disabled="disabled"
        @update:model-value="(id: string) => { const u = uploads.find((x) => x.id === id); choose({ type: 'upload', id, label: u.filename, meta: u }) }">
        <el-option v-for="u in uploads" :key="u.id" :value="u.id" :label="`${u.filename} (${fmtDuration(u.audio?.duration_s)})`" />
      </el-select>
    </div>
    <div v-else-if="tab === 'recording'">
      <div v-if="!recordings.length" class="empty">{{ t('upload.noRecordings') }} <router-link to="/live">{{ t('upload.goRecord') }}</router-link></div>
      <el-select v-else :placeholder="t('upload.chooseRecording')" style="width: 100%" :model-value="selected?.type === 'recording' ? selected.id : undefined" :disabled="disabled"
        @update:model-value="(id: string) => { const r = recordings.find((x) => x.id === id); choose({ type: 'recording', id, label: r.name, meta: r }) }">
        <el-option v-for="r in recordings" :key="r.id" :value="r.id" :label="`${r.name} · ${fmtDate(r.created_at)} (${fmtDuration(r.duration_s)})`" />
      </el-select>
    </div>
    <div v-else>
      <div v-if="!datasets.length" class="empty">{{ t('upload.noDatasets') }}</div>
      <el-select v-else :placeholder="t('upload.chooseDataset')" style="width: 100%" :model-value="selected?.type === 'dataset' ? selected.name : undefined" :disabled="disabled"
        @update:model-value="(name: string) => { const d = datasets.find((x) => x.name === name); choose({ type: 'dataset', name, label: name, meta: d }) }">
        <el-option v-for="d in datasets" :key="d.name" :value="d.name" :label="t('upload.datasetOption', { name: d.name, n: d.items, dur: fmtDurationHuman(d.total_duration_s) })" />
      </el-select>
      <div v-if="selected?.type === 'dataset'" class="muted" style="margin-top: 6px">
        {{ selected.meta?.source }} · {{ selected.meta?.license }} · {{ t('upload.datasetRefs', { n: selected.meta?.with_reference, total: selected.meta?.items }) }}
        <span v-if="selected.meta?.in_parakeet_training === false"> · {{ t('upload.notInTraining') }}</span>
      </div>
    </div>

    <dl v-if="selected?.type === 'upload' && selected.meta" class="kv meta" data-testid="audio-meta">
      <dt>{{ t('audio.file') }}</dt><dd>{{ selected.meta.filename }}</dd>
      <dt>{{ t('audio.duration') }}</dt><dd>{{ fmtDurationHuman(selected.meta.audio?.duration_s) }}</dd>
      <dt>{{ t('audio.size') }}</dt><dd>{{ fmtBytes(selected.meta.size_bytes) }}</dd>
      <dt>{{ t('audio.format') }}</dt>
      <dd>{{ (selected.meta.audio?.codec || '').toUpperCase() }} · {{ fmtNum(selected.meta.audio?.sample_rate, 0) }} Hz · {{ channels(selected.meta.audio?.channels) }}
        <div class="muted">{{ t('audio.convertNote') }}</div></dd>
    </dl>
    <dl v-else-if="selected?.type === 'recording' && selected.meta" class="kv meta">
      <dt>{{ t('audio.recording') }}</dt><dd>{{ selected.meta.name }}</dd>
      <dt>{{ t('audio.duration') }}</dt><dd>{{ fmtDurationHuman(selected.meta.duration_s) }}</dd>
      <dt>{{ t('audio.recordedAt') }}</dt><dd>{{ fmtDate(selected.meta.created_at) }}</dd>
    </dl>
  </div>
</template>

<style scoped>
.drop { display: flex; flex-direction: column; align-items: center; gap: 4px; padding: 20px; border: 1px dashed var(--border-strong); border-radius: 8px; cursor: pointer; font-size: 13px; color: var(--text-2); background: #fafbfc; text-align: center; }
.drop:hover, .drop:focus-within { border-color: var(--el-color-primary); }
.drop.over { border-color: var(--el-color-primary); background: var(--active-bg); }
.drop.disabled { opacity: .6; cursor: not-allowed; }
.meta { margin-top: 12px; }
</style>
