<script setup lang="ts">
// Live / final transcript as running text with natural paragraphs (no line break per inference chunk).
// Interim (partial) text is shown in a lighter style and may still change; final text never changes here.
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { fmtDuration } from '@/utils/format'
import { paragraphsFromFinals, type FinalLike } from '@/utils/transcript'

const props = defineProps<{ finals: (FinalLike & { cut_reason?: string; index?: number })[]; partial?: { start: number; end: number; text: string } | null;
  emptyText?: string; processing?: boolean; compact?: boolean
  /** Controlled view options (Live screen: one toolbar for every engine). Without it the component has its own toolbar. */
  view?: { times: boolean; chunks: boolean } }>()
const emit = defineEmits<{ seek: [t: number] }>()
const { t } = useI18n()
const ownTimes = ref(false)
const ownChunks = ref(false)
const showTimes = computed(() => (props.view ? props.view.times : ownTimes.value))
const showChunks = computed(() => (props.view ? props.view.chunks : ownChunks.value))
const paras = computed(() => paragraphsFromFinals(props.finals))
const hasText = computed(() => paras.value.length > 0 || !!props.partial?.text)
const chunks = computed(() => [...props.finals].sort((a, b) => a.start - b.start).filter((f) => !f.silence))
</script>

<template>
  <div class="nt" data-testid="natural-transcript">
    <div v-if="!compact && !view" class="nt-tools">
      <el-checkbox v-model="ownTimes" size="small">{{ t('natural.showTimes') }}</el-checkbox>
      <el-checkbox v-model="ownChunks" size="small">{{ t('natural.showChunks') }}</el-checkbox>
    </div>
    <div class="nt-body transcript" aria-live="polite" data-testid="transcript">
      <div v-if="!hasText" class="empty" data-testid="transcript-empty">{{ emptyText || t('transcript.empty') }}</div>
      <p v-for="(p, i) in paras" :key="i" class="para">
        <button v-if="showTimes" type="button" class="ts" @click="emit('seek', p.start)" :title="t('transcript.playFrom')">{{ fmtDuration(p.start) }}</button>
        <template v-for="(x, j) in p.parts" :key="j">
          <span v-if="x.failed" class="failed">{{ t('natural.failedChunk', { from: fmtDuration(x.failed.from), to: fmtDuration(x.failed.to) }) + ' ' }}</span>
          <span v-else>{{ x.text + ' ' }}</span>
        </template>
        <span v-if="i === paras.length - 1 && partial?.text" class="partial-inline" data-testid="partial">{{ partial.text }}</span>
      </p>
      <p v-if="!paras.length && partial?.text" class="para"><span class="partial-inline" data-testid="partial">{{ partial.text }}</span></p>
      <div v-if="processing" class="muted proc">{{ t('natural.processing') }}</div>
    </div>
    <div v-if="showChunks && chunks.length" class="chunks">
      <div class="muted chunk-title">{{ t('natural.chunkView') }}</div>
      <div v-for="c in chunks" :key="c.start" class="chunk">
        <button type="button" class="ts" @click="emit('seek', c.start)">{{ fmtDuration(c.start) }}–{{ fmtDuration(c.end) }}</button>
        <span class="muted cut">{{ c.cut_reason ? t(`natural.cut.${c.cut_reason}`) : '' }}</span>
        <span>{{ c.failed ? '—' : c.text }}</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.nt-tools { display: flex; gap: 14px; margin-bottom: 6px; }
.nt-body { min-height: 120px; }
.para { margin: 0 0 12px; line-height: 1.75; }
.partial-inline { color: var(--muted); font-style: italic; }
.failed { color: var(--danger); font-size: 13px; }
.proc { font-size: 12.5px; }
.ts { border: 0; background: transparent; color: var(--el-color-primary); font-size: 12px; font-variant-numeric: tabular-nums; cursor: pointer; padding: 0 6px 0 0; }
.chunks { margin-top: 10px; border-top: 1px solid var(--border); padding-top: 8px; font-size: 13px; max-height: 260px; overflow: auto; }
.chunk { display: flex; gap: 8px; padding: 2px 0; }
.cut { min-width: 110px; font-size: 12px; }
.chunk-title { margin-bottom: 4px; }
</style>
