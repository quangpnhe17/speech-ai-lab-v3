<script setup lang="ts">
// Copy a finished recording / an upload into a test dataset. A typed reference is stored as "unverified".
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { api, errMsg } from '@/api/client'

const props = defineProps<{ recordingId?: string | null; uploadId?: string | null; defaultName?: string }>()
const open = defineModel<boolean>({ default: false })
const emit = defineEmits<{ saved: [item: any] }>()
const { t } = useI18n()
const datasets = ref<any[]>([])
const target = ref('')
const newName = ref('')
const form = ref({ name: '', accent: 'unknown', speaker_count: 1 as number | null, recording_conditions: '', reference_text: '', consent: '' })
const saving = ref(false)

watch(open, async (o) => {
  if (!o) return
  form.value.name = props.defaultName || ''
  datasets.value = (await api.get('/api/datasets').catch(() => [])).filter((d: any) => d.user_created)
  target.value = datasets.value[0]?.name || '__new'
})

async function save() {
  saving.value = true
  try {
    let name = target.value
    if (name === '__new') {
      name = newName.value.trim().toLowerCase()
      await api.post('/api/datasets', { name, title: name, consent: form.value.consent || null })
    }
    const item = await api.post(`/api/datasets/${name}/items`, {
      recording_id: props.recordingId || undefined, upload_id: props.uploadId || undefined, name: form.value.name || null,
      accent: form.value.accent === 'unknown' ? null : form.value.accent, speaker_count: form.value.speaker_count || null,
      recording_conditions: form.value.recording_conditions || null, consent: form.value.consent || null,
      reference_text: form.value.reference_text.trim() || null, reference_status: 'unverified',
    })
    ElMessage.success(t('datasets.saved'))
    emit('saved', { dataset: name, item })
    open.value = false
  } catch (e) {
    ElMessage.error(errMsg(e))
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <el-dialog v-model="open" :title="t('datasets.saveTitle')" width="560px" append-to-body>
    <div class="muted" style="margin-bottom: 10px">{{ t('datasets.saveNote') }}</div>
    <el-form label-position="top">
      <el-form-item :label="t('datasets.chooseDataset')">
        <el-select v-model="target" style="width: 100%" data-testid="save-ds-select">
          <el-option v-for="d in datasets" :key="d.name" :value="d.name" :label="d.title || d.name" />
          <el-option value="__new" :label="'+ ' + t('datasets.create')" />
        </el-select>
        <el-input v-if="target === '__new'" v-model="newName" :placeholder="t('datasets.namePh')" style="margin-top: 6px" data-testid="save-ds-new" />
      </el-form-item>
      <el-form-item :label="t('datasets.itemName')"><el-input v-model="form.name" /></el-form-item>
      <div class="row" style="gap: 12px">
        <el-form-item :label="t('datasets.accent')">
          <el-select v-model="form.accent" style="width: 150px"><el-option v-for="a in ['unknown', 'north', 'central', 'south', 'mixed']" :key="a" :value="a" :label="t(`datasets.accents.${a}`)" /></el-select>
        </el-form-item>
        <el-form-item :label="t('datasets.speakers')"><el-input-number v-model="form.speaker_count" :min="1" :max="20" /></el-form-item>
      </div>
      <el-form-item :label="t('datasets.conditions')"><el-input v-model="form.recording_conditions" /></el-form-item>
      <el-form-item :label="t('datasets.consent')"><el-input v-model="form.consent" :placeholder="t('datasets.consentPh')" /></el-form-item>
      <el-form-item :label="t('datasets.reference')"><el-input v-model="form.reference_text" type="textarea" :rows="4" /></el-form-item>
    </el-form>
    <div class="muted" style="font-size: 12.5px">{{ t('datasets.privacy') }}</div>
    <template #footer>
      <el-button @click="open = false">{{ t('common.cancel') }}</el-button>
      <el-button type="primary" :loading="saving" :disabled="target === '__new' && !newName.trim()" @click="save" data-testid="save-ds-confirm">{{ t('common.save') }}</el-button>
    </template>
  </el-dialog>
</template>
