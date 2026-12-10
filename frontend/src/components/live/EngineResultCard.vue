<script setup lang="ts">
// One engine's live result on the Live screen: status, live transcript, per-engine actions.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { Copy, Download, Maximize2, Minimize2 } from 'lucide-vue-next'
import NaturalTranscript from '@/components/NaturalTranscript.vue'
import EngineIcon from '@/components/live/EngineIcon.vue'
import type { Segment } from '@/composables/useRecorder'
import { engineDef } from '@/utils/liveEngines'
import { fmtDuration } from '@/utils/format'

const props = defineProps<{
  id: string; label: string; status: string; reason?: string | null
  finals: Segment[]; partial: Segment | null; stats: any; errors: { code: string; message: string }[]
  view: { times: boolean; chunks: boolean }; expanded: boolean; canExpand: boolean; config: string; configTag: string
  recordedS: number; sessionActive: boolean
}>()
const emit = defineEmits<{ copy: []; download: []; expand: []; seek: [t: number] }>()
const { t } = useI18n()

const def = computed(() => engineDef(props.id))
const statusText = computed(() => (props.status === 'idle' ? t('liveX.ready') : props.status === 'unconfigured' ? t('liveX.notConfigured') : t(`lb.status.${props.status}`)))
const live = computed(() => props.status === 'running' || props.status === 'loading' || props.status === 'finishing')
const processing = computed(() => (props.stats?.queue_size ?? 0) > 0 || !!props.stats?.worker_busy)
const hasText = computed(() => props.finals.some((f) => f.text))
const lastError = computed(() => props.errors[props.errors.length - 1])
const behind = computed(() => (props.stats?.backlog_s ?? 0) > 8)
const empty = computed(() => (props.status === 'running' ? t('liveX.waiting') : props.sessionActive ? '—' : t('liveX.idleCard')))
</script>

<template>
  <article class="card" :class="[`st-${status}`]" :style="{ '--accent': def.color, '--tint': def.tint }" :data-testid="`engine-card-${id}`" :aria-label="label">
    <header class="head">
      <EngineIcon :id="id" :size="26" />
      <div class="title">{{ label }}</div>
      <el-tooltip :content="config" placement="top"><span class="cfg-tag" tabindex="0">{{ configTag }}</span></el-tooltip>
      <span class="spacer" />
      <div class="tools">
        <el-tooltip :content="t('common.copy')" placement="top"><el-button text size="small" :disabled="!hasText" @click="emit('copy')" :aria-label="t('common.copy')" :data-testid="`engine-copy-${id}`"><Copy :size="15" /></el-button></el-tooltip>
        <el-tooltip :content="t('liveX.download')" placement="top"><el-button text size="small" :disabled="!hasText" @click="emit('download')" :aria-label="t('liveX.download')" :data-testid="`engine-download-${id}`"><Download :size="15" /></el-button></el-tooltip>
        <el-tooltip v-if="canExpand" :content="expanded ? t('lb.collapse') : t('lb.expand')" placement="top">
          <el-button text size="small" @click="emit('expand')" :aria-label="expanded ? t('lb.collapse') : t('lb.expand')" :data-testid="`engine-expand-${id}`">
            <component :is="expanded ? Minimize2 : Maximize2" :size="15" /></el-button></el-tooltip>
      </div>
    </header>
    <div class="status-line">
      <span class="dot" aria-hidden="true" />
      <span :data-testid="`engine-status-${id}`" :data-status="status">{{ statusText }}<template v-if="live">…</template></span>
      <span v-if="live && processing" class="bars" aria-hidden="true"><i v-for="n in 7" :key="n" :style="{ animationDelay: `${n * 0.09}s` }" /></span>
      <span class="spacer" />
      <span v-if="sessionActive && !['failed', 'ineligible'].includes(status)" class="muted prog">{{ fmtDuration(stats?.processed_audio_s || 0) }} / {{ fmtDuration(recordedS) }}</span>
    </div>
    <div v-if="(status === 'ineligible' || status === 'failed') && reason" class="problem">{{ t('lb.ineligibleHint', { reason }) }}</div>
    <div v-if="behind" class="warn">{{ t('lb.behind') }}</div>
    <div class="body">
      <NaturalTranscript :finals="finals" :partial="partial" :view="view" :processing="processing" :empty-text="empty" @seek="emit('seek', $event)" />
    </div>
    <div v-if="lastError && status !== 'ineligible'" class="err" :data-testid="`engine-error-${id}`">{{ t('liveX.engineError', { code: lastError.code, message: lastError.message }) }}</div>
  </article>
</template>

<style scoped>
.card { border: 1px solid color-mix(in srgb, var(--accent) 35%, var(--border)); border-radius: 6px; background: var(--panel); display: flex; flex-direction: column; min-width: 0; }
.head { display: flex; align-items: center; gap: 8px; padding: 10px 10px 2px 12px; }
.title { font-weight: 600; font-size: 14px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
.cfg-tag { font-size: 11px; color: var(--muted); border: 1px solid var(--border); border-radius: 3px; padding: 0 5px; line-height: 17px; white-space: nowrap; cursor: help; }
.tools { display: flex; }
.tools :deep(.el-button) { padding: 4px 6px; margin: 0; }
.status-line { display: flex; align-items: center; gap: 6px; padding: 2px 12px 0 46px; font-size: 12.5px; color: var(--accent); min-height: 20px; }
.st-idle .status-line, .st-completed .status-line { color: var(--text-2); }
.st-failed .status-line, .st-ineligible .status-line, .st-unconfigured .status-line { color: var(--danger); }
.dot { width: 7px; height: 7px; border-radius: 50%; background: currentColor; opacity: .85; }
.bars { display: inline-flex; align-items: center; gap: 2px; height: 12px; }
.bars i { display: block; width: 2px; height: 100%; background: currentColor; border-radius: 1px; animation: eq 0.9s ease-in-out infinite; transform-origin: center; }
@keyframes eq { 0%, 100% { transform: scaleY(.3); } 50% { transform: scaleY(1); } }
@media (prefers-reduced-motion: reduce) { .bars i { animation: none; transform: scaleY(.6); } }
.prog { font-variant-numeric: tabular-nums; font-size: 12px; }
.problem { margin: 6px 12px 0; font-size: 12.5px; color: var(--danger); }
.warn { margin: 6px 12px 0; font-size: 12.5px; color: var(--warning); }
.body { padding: 8px 12px 12px; flex: 1; min-height: 0; }
.body :deep(.nt-body) { min-height: 170px; max-height: 420px; overflow: auto; border: 1px solid var(--border); border-radius: 4px; padding: 10px 12px; font-size: 15px; }
.body :deep(.chunks) { max-height: 200px; }
.body :deep(.chunk) { display: grid; grid-template-columns: max-content max-content minmax(0, 1fr); gap: 8px; align-items: baseline; }
.body :deep(.cut) { min-width: 0; }
.err { border-top: 1px solid var(--border); padding: 6px 12px; font-size: 12px; color: var(--danger); word-break: break-word; }
</style>
