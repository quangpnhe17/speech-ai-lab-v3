<script setup lang="ts">
// One live processing configuration: chunking -> audio processing -> transcript processing.
// Used for the shared configuration and for an engine's own configuration on the Live screen.
import { useI18n } from 'vue-i18n'
import HelpLink from '@/components/common/HelpLink.vue'
import LivePipelineFields from '@/components/pipeline/LivePipelineFields.vue'
import type { LiveEngineCfg } from '@/utils/liveEngines'

const model = defineModel<LiveEngineCfg>({ required: true })
defineProps<{ disabled?: boolean; local?: boolean; silero?: boolean }>()
const { t } = useI18n()
</script>

<template>
  <div class="lpf">
    <section>
      <h3>{{ t('liveX.chunking') }}</h3>
      <LivePipelineFields v-model="model.live" :disabled="disabled" :local="local" :silero="silero" />
    </section>
    <section>
      <h3>{{ t('liveX.audioProc') }}</h3>
      <label class="mini">{{ t('pipeline.normalize') }}
        <el-select v-model="model.preprocessing.normalize" size="small" :disabled="disabled" data-testid="cfg-normalize">
          <el-option v-for="n in ['none', 'peak', 'rms']" :key="n" :value="n" :label="t(`pipeline.normalizeOpts.${n}`)" />
        </el-select></label>
      <label v-if="model.preprocessing.normalize === 'rms'" class="mini">{{ t('pipeline.targetDbfs') }}
        <el-input-number v-model="model.preprocessing.target_dbfs" :min="-40" :max="-6" size="small" :disabled="disabled" controls-position="right" /></label>
      <div class="pair">
        <label class="mini">{{ t('pipeline.highpass') }}
          <el-input-number v-model="model.preprocessing.highpass_hz" :min="0" :max="300" :step="10" size="small" :disabled="disabled" controls-position="right" /></label>
        <label class="mini">{{ t('pipeline.lowpass') }}
          <el-input-number v-model="model.preprocessing.lowpass_hz" :min="0" :max="7900" :step="100" size="small" :disabled="disabled" controls-position="right" /></label>
      </div>
      <el-checkbox v-model="model.preprocessing.dc_remove" :disabled="disabled" size="small">{{ t('pipeline.dcRemove') }}</el-checkbox>
      <div class="muted note">{{ t('pipeline.preNote') }}</div>
    </section>
    <section>
      <h3>{{ t('liveX.transcriptProc') }} <HelpLink to="/knowledge/segmentation-quality#merging" /></h3>
      <el-checkbox v-model="model.postprocessing.repair_boundaries" :disabled="disabled" size="small" data-testid="cfg-repair">{{ t('pipeline.repair') }}</el-checkbox>
      <div class="muted note">{{ t('pipeline.repairNote') }}</div>
      <el-checkbox v-model="model.postprocessing.paragraphs" :disabled="disabled" size="small">{{ t('pipeline.paragraphs') }}</el-checkbox>
    </section>
  </div>
</template>

<style scoped>
.lpf { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 0 20px; }
.lpf section { padding: 4px 0 8px; min-width: 0; }
.lpf h3 { display: flex; align-items: center; gap: 6px; }
.mini { display: flex; flex-direction: column; gap: 3px; font-size: 12px; color: var(--text-2); margin-bottom: 8px; }
.pair { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.pair :deep(.el-input-number) { width: 100%; }
.note { margin: 2px 0 6px; font-size: 12px; }
.lpf :deep(.el-checkbox), .lpf :deep(.el-radio) { white-space: normal; height: auto; align-items: flex-start; margin-right: 0; padding: 3px 0; }
.lpf :deep(.el-checkbox__label), .lpf :deep(.el-radio__label) { line-height: 1.4; }
.lpf :deep(.el-checkbox__input), .lpf :deep(.el-radio__input) { margin-top: 2px; }
</style>
