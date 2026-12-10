<script setup lang="ts">
// Small contextual-help link to a User Guide or Knowledge Center section. Navigation keeps running
// recordings/benchmarks alive (their views are cached), so it is always safe to open.
import { CircleHelp } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
const props = defineProps<{ to: string; label?: string; withText?: boolean }>()
const { t } = useI18n()
</script>

<template>
  <router-link :to="props.to" class="help-link" :class="{ text: withText }" :title="label || t('common.help')" :aria-label="label || t('common.help')">
    <CircleHelp :size="withText ? 15 : 14" aria-hidden="true" />
    <span v-if="withText">{{ label || t('common.viewGuide') }}</span>
  </router-link>
</template>

<style scoped>
.help-link { display: inline-flex; align-items: center; gap: 5px; color: var(--muted); text-decoration: none; vertical-align: middle; border-radius: 4px; }
.help-link:hover { color: var(--el-color-primary); }
.help-link.text { font-size: 13px; padding: 5px 10px; border: 1px solid var(--border); background: var(--panel); color: var(--text-2); }
.help-link.text:hover { border-color: var(--el-color-primary); color: var(--el-color-primary); }
</style>
