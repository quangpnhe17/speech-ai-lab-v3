<script setup lang="ts">
// Side-by-side transcripts of several technologies on the same audio; with a reference, words are marked
// as wrong (substituted), missing (deleted) or added (inserted). Display uses the normalized view.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { wordDiff } from '@/utils/diff'

const props = defineProps<{ itemId?: string; targets: Record<string, any[]>; reference: string | null; labels?: Record<string, string> }>()
const { t } = useI18n()
const rows = computed(() => Object.entries(props.targets).map(([k, items]) => ({ k, text: (items.find((i) => i.item === props.itemId)?.text ?? null) as string | null })))
const diffs = computed(() => rows.value.map((r) => (r.text !== null && props.reference ? wordDiff(props.reference, r.text) : null)))
const counts = (ops: { cls: string }[]) => ({
  sub: ops.filter((o) => o.cls === 'diff-sub').length,
  del: ops.filter((o) => o.cls === 'diff-del').length,
  ins: ops.filter((o) => o.cls === 'diff-ins').length,
})
const title = (op: { cls: string; title: string }) =>
  op.cls === 'diff-sub' ? t('compare.wrongWord', { ref: op.title }) : op.cls === 'diff-ins' ? t('compare.addedWord') : op.cls === 'diff-del' ? t('compare.missingWord') : ''
</script>

<template>
  <div data-testid="transcript-compare">
    <div v-if="reference" class="legend muted">
      {{ t('compare.legendIntro') }}
      <span class="diff-sub">{{ t('compare.wrong') }}</span>
      <span class="diff-del">{{ t('compare.missing') }}</span>
      <span class="diff-ins">{{ t('compare.added') }}</span>
    </div>
    <div class="grid grid-2" style="margin-top: 10px">
      <div class="panel cmp">
        <h3>{{ t('compare.reference') }}</h3>
        <div class="transcript">{{ reference || t('compare.noReference') }}</div>
      </div>
      <div v-for="(r, i) in rows" :key="r.k" class="panel cmp">
        <h3>{{ labels?.[r.k] || r.k.replace(/_/g, ' ') }}</h3>
        <div class="transcript">
          <template v-if="r.text === null">{{ t('compare.noRun') }}</template>
          <template v-else-if="diffs[i]"><span v-for="(op, j) in diffs[i]!" :key="j" :class="op.cls" :title="title(op)">{{ op.text + ' ' }}</span></template>
          <template v-else>{{ r.text }}</template>
        </div>
        <div v-if="diffs[i]" class="muted" style="margin-top: 6px">
          {{ t('compare.counts', counts(diffs[i]!)) }}
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.cmp { margin: 0; }
.legend span { padding: 0 4px; border-radius: 3px; margin-left: 4px; }
</style>
