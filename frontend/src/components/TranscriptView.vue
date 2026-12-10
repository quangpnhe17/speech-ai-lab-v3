<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { fmtDuration } from '@/utils/format'

defineProps<{ segments: { start: number; end: number; text: string; speaker?: string; silence?: boolean }[]; partial?: { start: number; end: number; text: string } | null; showSpeaker?: boolean; emptyText?: string }>()
const emit = defineEmits<{ seek: [t: number] }>()
const { t } = useI18n()
</script>

<template>
  <div class="transcript" data-testid="transcript" aria-live="polite">
    <div v-if="!segments.some((s) => s.text) && !(partial && partial.text)" class="empty" data-testid="transcript-empty">{{ emptyText || t('transcript.empty') }}</div>
    <template v-for="(s, i) in segments" :key="i">
      <div v-if="s.text" class="seg">
        <button type="button" class="ts" @click="emit('seek', s.start)" :title="t('transcript.playFrom')">{{ fmtDuration(s.start) }}–{{ fmtDuration(s.end) }}</button>
        <span><b v-if="showSpeaker && s.speaker" class="spk">{{ s.speaker }}</b>{{ s.text }}</span>
      </div>
    </template>
    <div v-if="partial && partial.text" class="seg partial" data-testid="partial">
      <span class="ts">{{ fmtDuration(partial.start) }}–…</span>
      <span>{{ partial.text }} <el-tag size="small" type="info" disable-transitions>{{ t('transcript.partial') }}</el-tag></span>
    </div>
  </div>
</template>

<style scoped>
.spk { margin-right: 6px; color: var(--el-color-primary); font-weight: 600; }
</style>
