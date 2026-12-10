<script setup lang="ts">
// File / benchmark pipeline: segmentation -> preprocessing -> merge / text processing. Every option is explicit
// so that two targets can differ in exactly one factor.
import { useI18n } from 'vue-i18n'
import HelpLink from '@/components/common/HelpLink.vue'

const chunking = defineModel<any>('chunking', { required: true })
const preprocessing = defineModel<any>('preprocessing', { required: true })
const postprocessing = defineModel<any>('postprocessing', { required: true })
defineProps<{ disabled?: boolean }>()
const { t } = useI18n()
const strategies = ['full', 'fixed', 'adaptive', 'overlap', 'silence', 'silero_vad', 'hybrid']
</script>

<template>
  <div class="grid3">
    <div>
      <div class="f-label">{{ t('pipeline.segmentation') }} <HelpLink to="/knowledge/segmentation-quality#strategies" /></div>
      <el-select v-model="chunking.strategy" size="small" :disabled="disabled" style="width: 100%" data-testid="seg-strategy">
        <el-option v-for="s in strategies" :key="s" :value="s" :label="t(`pipeline.strategies.${s}`)" />
      </el-select>
      <div class="muted note">{{ t(`pipeline.strategyHelp.${chunking.strategy}`) }}</div>
      <div class="row wrap">
        <label v-if="['fixed', 'adaptive', 'overlap'].includes(chunking.strategy)" class="mini">{{ t('pipeline.chunkSeconds') }}
          <el-input-number v-model="chunking.chunk_seconds" :min="2" :max="60" size="small" :disabled="disabled" controls-position="right" /></label>
        <label v-if="['overlap', 'hybrid'].includes(chunking.strategy)" class="mini">{{ t('pipeline.overlapSeconds') }}
          <el-input-number v-model="chunking.overlap_seconds" :min="0" :max="10" :step="0.5" size="small" :disabled="disabled" controls-position="right" /></label>
        <template v-if="['silence', 'silero_vad', 'hybrid'].includes(chunking.strategy)">
          <label class="mini">{{ t('pipeline.minSegment') }}<el-input-number v-model="chunking.min_segment_s" :min="1" :max="30" size="small" :disabled="disabled" controls-position="right" /></label>
          <label class="mini">{{ t('pipeline.maxSegment') }}<el-input-number v-model="chunking.max_segment_s" :min="5" :max="120" size="small" :disabled="disabled" controls-position="right" /></label>
        </template>
      </div>
    </div>
    <div>
      <div class="f-label">{{ t('pipeline.preprocessing') }}</div>
      <label class="mini">{{ t('pipeline.normalize') }}
        <el-select v-model="preprocessing.normalize" size="small" :disabled="disabled">
          <el-option v-for="n in ['none', 'peak', 'rms']" :key="n" :value="n" :label="t(`pipeline.normalizeOpts.${n}`)" />
        </el-select></label>
      <label v-if="preprocessing.normalize === 'rms'" class="mini">{{ t('pipeline.targetDbfs') }}<el-input-number v-model="preprocessing.target_dbfs" :min="-40" :max="-6" size="small" :disabled="disabled" controls-position="right" /></label>
      <label class="mini">{{ t('pipeline.highpass') }}<el-input-number v-model="preprocessing.highpass_hz" :min="0" :max="300" :step="10" size="small" :disabled="disabled" controls-position="right" /></label>
      <el-checkbox v-model="preprocessing.dc_remove" :disabled="disabled" size="small">{{ t('pipeline.dcRemove') }}</el-checkbox>
      <div class="muted note">{{ t('pipeline.preNote') }}</div>
    </div>
    <div>
      <div class="f-label">{{ t('pipeline.postprocessing') }} <HelpLink to="/knowledge/segmentation-quality#merging" /></div>
      <label class="mini">{{ t('pipeline.merge') }}
        <el-select v-model="postprocessing.merge" size="small" :disabled="disabled">
          <el-option v-for="m in ['concat', 'timestamp', 'overlap_align']" :key="m" :value="m" :label="t(`pipeline.mergeOpts.${m}`)" />
        </el-select></label>
      <el-checkbox v-model="postprocessing.repair_boundaries" :disabled="disabled" size="small">{{ t('pipeline.repair') }}</el-checkbox>
      <div class="muted note">{{ t('pipeline.repairNote') }}</div>
      <el-checkbox v-model="postprocessing.paragraphs" :disabled="disabled" size="small">{{ t('pipeline.paragraphs') }}</el-checkbox>
    </div>
  </div>
</template>

<style scoped>
.grid3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 18px; }
@media (max-width: 900px) { .grid3 { grid-template-columns: 1fr; } }
.f-label { font-size: 13px; font-weight: 500; color: var(--text-2); margin-bottom: 6px; display: flex; align-items: center; gap: 6px; }
.note { margin: 4px 0 6px; font-size: 12.5px; }
.wrap { flex-wrap: wrap; gap: 10px; }
.mini { display: flex; flex-direction: column; gap: 3px; font-size: 12px; color: var(--text-2); margin-bottom: 6px; }
</style>
