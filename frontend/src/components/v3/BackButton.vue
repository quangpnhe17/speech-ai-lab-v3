<script setup lang="ts">
import { ArrowLeft } from 'lucide-vue-next'
import { useRouter } from 'vue-router'

/**
 * "← Quay lại …" link shown above a sub-screen title. Goes back to the screen the user actually came from
 * (in-app history); when the page was opened directly (deep link / reload) it goes to the logical parent.
 */
const props = defineProps<{ to: string; label: string }>()
const router = useRouter()

function goBack() {
  const back = (window.history.state as { back?: string | null } | null)?.back
  if (back) router.back()
  else router.push(props.to)
}
</script>

<template>
  <button class="v3-back" type="button" @click="goBack">
    <ArrowLeft :size="14" />
    <span>{{ label }}</span>
  </button>
</template>

<style scoped>
.v3-back {
  display: inline-flex; align-items: center; gap: 6px; margin: 0 0 10px; padding: 4px 8px 4px 4px;
  border: 0; background: transparent; color: var(--v3-text-secondary, #64748b); font-size: 13px; font-weight: 500;
  cursor: pointer; border-radius: 4px;
}
.v3-back:hover { color: var(--v3-green, #16794c); background: var(--v3-green-soft, #e8f5ee); }
</style>
