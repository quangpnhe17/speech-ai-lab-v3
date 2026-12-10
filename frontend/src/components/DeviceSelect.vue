<script setup lang="ts">
// Inference device + precision (Advanced settings). Only shown for local models.
import { computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useAppStore } from '@/stores/app'
import HelpLink from '@/components/common/HelpLink.vue'

const props = defineProps<{ provider: string; modelValue: { device: string; precision: string }; disabled?: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [v: { device: string; precision: string }] }>()
const store = useAppStore()
const { t } = useI18n()
const model = computed(() => store.models.find((m) => m.id === props.provider))
const isLocal = computed(() => model.value?.type === 'local')
const gpuOk = computed(() => !!model.value?.capabilities?.gpu && store.cudaAvailable)
const precisions = computed<string[]>(() => (props.modelValue.device === 'cuda' ? model.value?.capabilities?.precisions : ['fp32']) || ['fp32'])

function set(k: 'device' | 'precision', v: string) {
  emit('update:modelValue', { ...props.modelValue, [k]: v })
}
watch(precisions, (p) => {
  if (!p.includes(props.modelValue.precision)) set('precision', p[0])
})
watch(gpuOk, (ok) => {
  if (!ok && props.modelValue.device === 'cuda' && store.sysinfo) set('device', 'cpu')
})
</script>

<template>
  <div v-if="isLocal" class="dev" data-testid="device-select">
    <div class="field">
      <div class="f-label">{{ t('provider.device') }} <HelpLink to="/knowledge/hardware-infrastructure#cpu-vs-gpu-inference" :label="t('provider.deviceHelp')" /></div>
      <el-radio-group :model-value="modelValue.device" @update:model-value="set('device', String($event))" :disabled="disabled" :aria-label="t('provider.device')">
        <el-radio-button value="cpu">{{ t('provider.cpu') }}</el-radio-button>
        <el-radio-button value="cuda" :disabled="!gpuOk">{{ t('provider.gpu') }}</el-radio-button>
      </el-radio-group>
      <div class="muted" v-if="!gpuOk">{{ store.cudaAvailable ? t('provider.gpuNotSupported') : t('provider.gpuMissing') }}</div>
    </div>
    <div class="field">
      <div class="f-label">{{ t('provider.precision') }} <HelpLink to="/knowledge/model-internals#precision-formats" :label="t('provider.precisionHelp')" /></div>
      <el-select :model-value="modelValue.precision" @update:model-value="set('precision', $event)" style="width: 120px" :disabled="disabled" :aria-label="t('provider.precision')">
        <el-option v-for="p in precisions" :key="p" :value="p" :label="p.toUpperCase()" />
      </el-select>
      <div class="muted" v-if="modelValue.precision !== 'fp32'">{{ t('provider.precisionNote') }}</div>
    </div>
  </div>
  <div v-else class="muted">{{ t('provider.cloudNoDevice') }}</div>
</template>

<style scoped>
.dev { display: flex; flex-direction: column; gap: 14px; }
.f-label { font-size: 13px; font-weight: 500; color: var(--text-2); margin-bottom: 6px; display: flex; align-items: center; gap: 6px; }
.field .muted { margin-top: 4px; }
</style>
