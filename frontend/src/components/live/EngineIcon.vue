<script setup lang="ts">
// Generic engine icon in the engine's accent colour (no vendor logos).
import { computed } from 'vue'
import { AudioWaveform, Sparkles, Cloud } from 'lucide-vue-next'
import { engineDef } from '@/utils/liveEngines'

const props = withDefaults(defineProps<{ id: string; size?: number }>(), { size: 24 })
const icons = { waveform: AudioWaveform, sparkles: Sparkles, cloud: Cloud }
const def = computed(() => engineDef(props.id))
</script>

<template>
  <span class="ei" :style="{ color: def.color, background: def.tint, width: `${size}px`, height: `${size}px` }" aria-hidden="true">
    <component :is="icons[def.icon]" :size="Math.round(size * 0.6)" />
  </span>
</template>

<style scoped>
.ei { display: inline-flex; align-items: center; justify-content: center; border-radius: 50%; flex-shrink: 0; }
</style>
