<script setup lang="ts">
import HelpLink from './HelpLink.vue'
defineProps<{ title: string; description?: string; help?: string; helpLabel?: string }>()
</script>

<template>
  <div class="page-head">
    <div class="ph-text">
      <h1>{{ title }}</h1>
      <p v-if="description">{{ description }}</p>
    </div>
    <div class="row ph-actions">
      <slot name="actions" />
      <HelpLink v-if="help" :to="help" :label="helpLabel" with-text />
    </div>
  </div>
</template>

<style scoped>
.ph-text { min-width: 0; flex: 1 1 420px; }
.ph-actions { flex-shrink: 1; min-width: 0; }
</style>
