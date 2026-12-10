<script setup lang="ts">
// Progressive disclosure: "Advanced settings" / "Technical details". Closed by default; state can be remembered.
import { ref, watch, useId } from 'vue'
import { ChevronRight } from 'lucide-vue-next'
const props = defineProps<{ title: string; subtitle?: string; storageKey?: string; open?: boolean; flush?: boolean }>()
const id = useId()
const initial = props.storageKey ? localStorage.getItem(`collapse.${props.storageKey}`) : null
const isOpen = ref(initial !== null ? initial === '1' : !!props.open)
watch(isOpen, (v) => props.storageKey && localStorage.setItem(`collapse.${props.storageKey}`, v ? '1' : '0'))
defineExpose({ open: () => (isOpen.value = true) })
</script>

<template>
  <section class="collapsible" :class="{ open: isOpen, flush }">
    <button type="button" class="c-head" :aria-expanded="isOpen" :aria-controls="id" @click="isOpen = !isOpen">
      <ChevronRight :size="16" class="chev" aria-hidden="true" />
      <span class="c-title">{{ title }}</span>
      <span v-if="subtitle" class="c-sub">{{ subtitle }}</span>
    </button>
    <div v-show="isOpen" :id="id" class="c-body"><slot /></div>
  </section>
</template>

<style scoped>
.collapsible { border: 1px solid var(--border); border-radius: 8px; background: var(--panel); margin-bottom: 16px; }
.collapsible.flush { border: 0; border-top: 1px solid var(--border); border-radius: 0; margin: 12px -16px -4px; background: transparent; }
.c-head { width: 100%; display: flex; align-items: center; gap: 8px; padding: 11px 14px; background: none; border: 0; cursor: pointer; text-align: left; font: inherit; color: var(--text); }
.c-head:hover .c-title { color: var(--el-color-primary); }
.chev { transition: transform .15s ease; color: var(--muted); flex-shrink: 0; }
.open .chev { transform: rotate(90deg); }
.c-title { font-weight: 600; font-size: 14px; flex-shrink: 0; }
.c-sub { color: var(--muted); font-size: 12.5px; margin-left: 4px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; flex: 1; }
@media (max-width: 600px) { .c-sub { display: none; } }
.c-body { padding: 4px 16px 16px; }
.flush .c-body { padding: 4px 16px 8px; }
</style>
