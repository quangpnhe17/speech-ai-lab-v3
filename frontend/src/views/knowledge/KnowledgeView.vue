<script setup lang="ts">
import 'katex/dist/katex.min.css'
import DocsShell from '@/components/docs/DocsShell.vue'
defineProps<{ tools?: boolean }>()
</script>

<template>
  <DocsShell module="knowledge" :tools="tools" />
</template>
