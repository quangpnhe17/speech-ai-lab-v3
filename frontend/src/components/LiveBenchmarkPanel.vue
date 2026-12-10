<script setup lang="ts">
// Live Benchmark: ONE microphone stream (shared capture in useRecorder), N independent targets, results side by side.
import { computed, ref, watch, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Mic, Square, Maximize2, Minimize2, Copy, Save, Database, Info } from 'lucide-vue-next'
import NaturalTranscript from '@/components/NaturalTranscript.vue'
import SaveToDatasetDialog from '@/components/SaveToDatasetDialog.vue'
import ErrorNotice from '@/components/common/ErrorNotice.vue'
import { useRecorder, type TargetConfig } from '@/composables/useRecorder'
import { useAppStore } from '@/stores/app'
import { useSessionStore } from '@/stores/session'
import { api, apiUrl, errMsg } from '@/api/client'
import { fmtDuration, copyText } from '@/utils/format'
import { plainText } from '@/utils/transcript'

const props = defineProps<{ targets: TargetConfig[]; name?: string }>()
const emit = defineEmits<{ running: [v: boolean] }>()
const { t } = useI18n()
const router = useRouter()
const store = useAppStore()
const session = useSessionStore()
const rec = useRecorder()
const deviceId = ref('')
const startError = ref<unknown>(null)
const expanded = ref<string | null>(null)
const reference = ref('')
const saving = ref(false)
const saveOpen = ref(false)

onMounted(() => rec.listDevices())
const running = computed(() => ['connecting', 'loading', 'recording', 'paused', 'stopping'].includes(rec.recState.value))
watch(running, (v) => emit('running', v))
watch([() => rec.recState.value, () => rec.durationS.value], ([s, d]) => {
  session.live = ['connecting', 'loading', 'recording', 'paused', 'stopping'].includes(s) ? { state: s, durationS: d } : null
})
const providerOf = (id: string) => store.models.find((m) => m.id === id)
const cols = computed(() => rec.targetOrder.value.map((id) => rec.targets.value[id]).filter(Boolean))
const visibleCols = computed(() => (expanded.value ? cols.value.filter((c) => c.id === expanded.value) : cols.value))

async function start() {
  startError.value = null
  if (!props.targets.length) return ElMessage.warning(t('lb.noTargets'))
  const cloud = props.targets.filter((x) => providerOf(x.provider)?.type === 'cloud')
  let confirmCloud = false
  if (cloud.length) {
    try {
      await ElMessageBox.confirm(t('lb.cloudList', { list: cloud.map((x) => providerOf(x.provider)?.vendor || x.provider).join(', ') }),
        t('common.cloudConfirmTitle'), { type: 'warning', confirmButtonText: t('common.continue'), cancelButtonText: t('common.cancel') })
      confirmCloud = true
    } catch {
      return
    }
  }
  try {
    await rec.start({ deviceId: deviceId.value || undefined, targets: props.targets, confirmCloud, name: props.name || 'Live benchmark' })
  } catch (e) {
    rec.recState.value = 'idle'
    startError.value = e
  }
}
async function stop() {
  await rec.stop()
}
const behind = (c: any) => (c.stats?.backlog_s ?? 0) > 8
async function saveRun() {
  saving.value = true
  try {
    const r = await api.post('/api/benchmarks/from-live', { recording_id: rec.recordingId.value, name: props.name || null, reference_text: reference.value.trim() || null })
    ElMessage.success(t('lb.savedRun'))
    router.push(`/history/${r.benchmark_id}`)
  } catch (e) {
    ElMessage.error(errMsg(e))
  } finally {
    saving.value = false
  }
}
async function copyCol(c: any) {
  if (await copyText(plainText(c.finals))) ElMessage.success(t('common.copied'))
}
const audioSrc = computed(() => (rec.recState.value === 'stopped' && rec.recordingId.value ? apiUrl(`/api/recordings/${rec.recordingId.value}/audio`) : ''))
</script>

<template>
  <div data-testid="live-benchmark">
    <div class="row controls">
      <el-select v-model="deviceId" :placeholder="t('live.defaultMic')" style="width: 260px" :disabled="running" data-testid="lb-mic" :aria-label="t('live.microphone')">
        <el-option value="" :label="t('live.defaultMic')" />
        <el-option v-for="d in rec.devices.value" :key="d.deviceId" :value="d.deviceId" :label="d.label || d.deviceId.slice(0, 12)" />
      </el-select>
      <el-button v-if="!running" type="primary" @click="start" :disabled="!store.health || !targets.length" data-testid="lb-start">
        <Mic :size="16" style="margin-right: 6px" aria-hidden="true" />{{ t('lb.start') }}</el-button>
      <el-button v-else type="danger" @click="stop" :loading="rec.recState.value === 'stopping'" :disabled="!['recording', 'paused'].includes(rec.recState.value)" data-testid="lb-stop">
        <Square :size="15" style="margin-right: 6px" aria-hidden="true" />{{ t('lb.stop') }}</el-button>
      <span class="rec" v-if="running"><span class="rec-dot" aria-hidden="true" />{{ t(`live.state.${rec.recState.value}`) }} · <b data-testid="lb-duration">{{ fmtDuration(rec.durationS.value) }}</b></span>
      <span class="spacer" />
    </div>
    <div class="muted note"><Info :size="14" aria-hidden="true" /> {{ t('lb.resourceNote') }}</div>
    <ErrorNotice v-if="startError" :error="startError" />
    <ErrorNotice v-else-if="rec.lastError.value" :error="rec.lastError.value" />

    <div v-if="cols.length" class="cols" :class="{ single: !!expanded }">
      <div v-for="c in visibleCols" :key="c.id" class="col panel" :data-testid="`lb-col-${c.id}`">
        <div class="col-head">
          <b class="col-title">{{ c.label }}</b>
          <span class="tag" :class="c.status" :data-testid="`lb-status-${c.id}`">{{ t(`lb.status.${c.status}`) }}</span>
          <span class="spacer" />
          <el-button link size="small" @click="copyCol(c)" :aria-label="t('common.copy')"><Copy :size="14" /></el-button>
          <el-button link size="small" @click="expanded = expanded ? null : c.id" :aria-label="expanded ? t('lb.collapse') : t('lb.expand')">
            <component :is="expanded ? Minimize2 : Maximize2" :size="14" /></el-button>
        </div>
        <div class="muted sub">
          <span v-if="c.status === 'ineligible' || c.status === 'failed'" class="warn-text">{{ t('lb.ineligibleHint', { reason: c.reason }) }}</span>
          <template v-else>{{ t('lb.processed', { s: fmtDuration(c.stats?.processed_audio_s || 0), total: fmtDuration(rec.durationS.value) }) }}</template>
          <span v-if="behind(c)" class="warn-text"> · {{ t('lb.behind') }}</span>
        </div>
        <NaturalTranscript :finals="c.finals" :partial="c.partial" compact :empty-text="c.status === 'running' ? t('lb.waiting') : '—'"
          :processing="(c.stats?.queue_size ?? 0) > 0 || !!c.stats?.worker_busy" />
        <div v-if="c.errors.length" class="muted err">{{ c.errors[c.errors.length - 1].code }}: {{ c.errors[c.errors.length - 1].message }}</div>
      </div>
    </div>

    <div v-if="rec.recState.value === 'stopped'" class="panel" data-testid="lb-after-stop">
      <div class="panel-head"><h2>{{ t('lb.afterStop') }}</h2></div>
      <audio :src="audioSrc" controls style="width: 100%" />
      <h3 style="margin-top: 12px">{{ t('lb.referenceTitle') }}</h3>
      <el-input v-model="reference" type="textarea" :rows="4" data-testid="lb-reference" />
      <div class="muted note">{{ t('lb.referenceNote') }}</div>
      <div class="actions-bar">
        <el-button type="primary" :loading="saving" @click="saveRun" data-testid="lb-save-run"><Save :size="15" style="margin-right: 6px" aria-hidden="true" />{{ t('lb.saveRun') }}</el-button>
        <el-button @click="saveOpen = true"><Database :size="15" style="margin-right: 6px" aria-hidden="true" />{{ t('lb.saveDataset') }}</el-button>
      </div>
      <SaveToDatasetDialog v-model="saveOpen" :recording-id="rec.recordingId.value" :default-name="name" />
    </div>
  </div>
</template>

<style scoped>
.controls { gap: 10px; flex-wrap: wrap; align-items: center; }
.note { font-size: 12.5px; margin: 8px 0; display: flex; gap: 6px; align-items: flex-start; }
.rec { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; }
.rec-dot { width: 9px; height: 9px; border-radius: 50%; background: var(--danger); }
.cols { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 12px; margin-top: 8px; }
.cols.single { grid-template-columns: 1fr; }
.col { margin: 0; display: flex; flex-direction: column; min-width: 0; }
.col-head { display: flex; align-items: center; gap: 8px; }
.col-title { font-size: 14px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.sub { font-size: 12px; margin: 2px 0 8px; }
.tag { font-size: 11.5px; padding: 1px 7px; border-radius: 4px; background: var(--hover); color: var(--text-2); white-space: nowrap; }
.tag.running { background: #dbeafe; color: #1e40af; }
.tag.completed { background: #dcfce7; color: #166534; }
.tag.failed, .tag.ineligible { background: #fee2e2; color: #991b1b; }
.warn-text { color: #b45309; }
.err { font-size: 12px; margin-top: 6px; color: var(--danger); }
</style>
