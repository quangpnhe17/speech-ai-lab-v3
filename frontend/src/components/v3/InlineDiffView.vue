<script setup lang="ts">
import type { AlignmentToken } from '../../api/v3'

defineProps<{
  alignment?: AlignmentToken[] | null
  fallbackText?: string
}>()
</script>

<template>
  <div class="v3-diff-flow">
    <template v-if="alignment && alignment.length">
      <template v-for="(tok, idx) in alignment" :key="idx">
        <span v-if="tok.op === 'equal'">{{ tok.hyp }}</span>
        <span v-else-if="tok.op === 'replace'" class="v3-diff-sub">
          <span class="v3-diff-cor">{{ tok.ref }}</span>
          <span class="v3-diff-err">{{ tok.hyp }}</span>
        </span>
        <span v-else-if="tok.op === 'delete'" class="v3-diff-del" title="Từ bị thiếu">{{ tok.ref }}</span>
        <span v-else-if="tok.op === 'insert'" class="v3-diff-ins" title="Từ thừa">{{ tok.hyp }}</span>
        {{ ' ' }}
      </template>
    </template>
    <template v-else>
      <span>{{ fallbackText || '' }}</span>
    </template>
  </div>
</template>
