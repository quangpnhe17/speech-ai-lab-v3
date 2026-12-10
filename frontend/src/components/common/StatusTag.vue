<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { statusType } from '@/utils/status'
// kind: job | recording | model ; status: raw backend value (kept in data-status for tests/automation)
const props = defineProps<{ status: string | null | undefined; kind?: 'job' | 'recording' | 'model' }>()
const { t, te } = useI18n()
const label = computed(() => {
  const s = props.status || 'unknown'
  const k = `status.${props.kind || 'job'}.${s}`
  return te(k) ? t(k) : s
})
</script>

<template>
  <el-tag size="small" :type="statusType(status)" :data-status="status" disable-transitions>{{ label }}</el-tag>
</template>
