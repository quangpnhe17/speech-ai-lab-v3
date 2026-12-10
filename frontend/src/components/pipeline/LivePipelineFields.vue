<script setup lang="ts">
// Live / replay segmentation settings (shared by Live Transcription and the benchmark target editor).
import { useI18n } from 'vue-i18n'
import HelpLink from '@/components/common/HelpLink.vue'

export interface LiveCfg { strategy: string; chunk_seconds: number; min_pause_s: number; min_segment_s: number; max_segment_s: number; detector: string; partials: boolean }
const model = defineModel<LiveCfg>({ required: true })
defineProps<{ disabled?: boolean; local?: boolean; silero?: boolean }>()
const { t } = useI18n()
</script>

<template>
  <div class="pf">
    <div class="f-label">{{ t('pipeline.liveStrategy') }} <HelpLink to="/knowledge/segmentation-quality#endpointing" /></div>
    <el-radio-group v-model="model.strategy" :disabled="disabled" class="col" data-testid="live-strategy">
      <el-radio v-for="s in ['endpoint', 'adaptive', 'fixed']" :key="s" :value="s">{{ t(`pipeline.live.${s}`) }}</el-radio>
    </el-radio-group>
    <div class="muted note">{{ t(`pipeline.liveHelp.${model.strategy}`, { p: model.min_pause_s, m: model.max_segment_s, n: model.chunk_seconds }) }}</div>
    <div class="row wrap">
      <template v-if="model.strategy === 'endpoint'">
        <label class="mini">{{ t('pipeline.minPause') }}<el-input-number v-model="model.min_pause_s" :min="0.2" :max="3" :step="0.1" size="small" :disabled="disabled" controls-position="right" /></label>
        <label class="mini">{{ t('pipeline.maxSegment') }}<el-input-number v-model="model.max_segment_s" :min="5" :max="60" size="small" :disabled="disabled" controls-position="right" /></label>
        <label class="mini">{{ t('pipeline.detector') }}
          <el-select v-model="model.detector" size="small" :disabled="disabled" style="width: 140px">
            <el-option value="energy" :label="t('pipeline.detectorOpts.energy')" />
            <el-option value="silero" :label="t('pipeline.detectorOpts.silero')" :disabled="silero === false" />
          </el-select>
        </label>
      </template>
      <label v-else class="mini">{{ t('pipeline.chunkSeconds') }}<el-input-number v-model="model.chunk_seconds" :min="2" :max="30" size="small" :disabled="disabled" controls-position="right" /></label>
    </div>
    <el-switch v-model="model.partials" :disabled="disabled || local === false" :active-text="t('pipeline.partials')" style="margin-top: 8px" />
    <div class="muted note">{{ t('pipeline.partialsNote') }}</div>
  </div>
</template>

<style scoped>
.f-label { font-size: 13px; font-weight: 500; color: var(--text-2); margin-bottom: 6px; display: flex; align-items: center; gap: 6px; }
.col { display: flex; flex-direction: column; align-items: flex-start; gap: 2px; }
.note { margin: 4px 0 8px; font-size: 12.5px; }
.wrap { flex-wrap: wrap; gap: 10px; }
.mini { display: flex; flex-direction: column; gap: 3px; font-size: 12px; color: var(--text-2); }
</style>
