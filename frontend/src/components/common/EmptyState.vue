<script setup lang="ts">
defineProps<{ title: string; text?: string }>()
</script>

<template>
  <div class="empty" role="status">
    <div class="empty-title">{{ title }}</div>
    <div v-if="text">{{ text }}</div>
    <div v-if="$slots.default" class="row" style="justify-content: center; margin-top: 10px"><slot /></div>
  </div>
</template>
