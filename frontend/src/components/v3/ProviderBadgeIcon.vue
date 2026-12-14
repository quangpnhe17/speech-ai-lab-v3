<script setup lang="ts">
import { computed } from 'vue'
import { Layers, Sparkles, Cloud, Server, AudioWaveform } from 'lucide-vue-next'

const props = defineProps<{ provider?: string; modelId?: string; size?: number }>()

const kind = computed(() => {
  const key = (props.modelId || props.provider || '').toLowerCase()
  if (key.includes('parakeet') || key.includes('nvidia')) return 'parakeet'
  if (key.includes('gipformer') || key.includes('g_group')) return 'gipformer'
  if (key.includes('gemini') || key.includes('google')) return 'gemini'
  if (key.includes('openai')) return 'openai'
  if (key.includes('azure')) return 'azure'
  if (key.includes('aws') || key.includes('transcribe')) return 'aws'
  if (key.includes('pho') || key.includes('whisper')) return 'whisper'
  return 'default'
})

const sz = computed(() => props.size || 18)
</script>

<template>
  <span class="pbi" :class="`pbi-${kind}`">
    <Layers v-if="kind === 'parakeet' || kind === 'gipformer'" :size="sz" />
    <Sparkles v-else-if="kind === 'gemini' || kind === 'openai'" :size="sz" />
    <Cloud v-else-if="kind === 'azure' || kind === 'aws'" :size="sz" />
    <AudioWaveform v-else-if="kind === 'whisper'" :size="sz" />
    <Server v-else :size="sz" />
  </span>
</template>

<style scoped>
.pbi {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 6px;
  flex-shrink: 0;
}
.pbi-parakeet { background: #e8f5ee; color: #16794c; }
.pbi-gipformer { background: #ecfdf5; color: #059669; }
.pbi-gemini { background: #eff6ff; color: #2563eb; }
.pbi-openai { background: #f3f4f6; color: #111827; }
.pbi-azure { background: #e0f2fe; color: #0284c7; }
.pbi-aws { background: #fef3c7; color: #d97706; }
.pbi-whisper { background: #f3e8ff; color: #7c3aed; }
.pbi-default { background: #f1f5f9; color: #475569; }
</style>
