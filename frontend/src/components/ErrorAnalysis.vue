<script setup lang="ts">
// Aligned error analysis of one configuration: highlighted transcript + lists of wrong / missing / extra content.
// Flags (long insertion runs, repeats) are candidates for manual review, never verdicts.
import { ref, watch, computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import { fmtDuration } from '@/utils/format'

const props = defineProps<{ benchmarkId: string; targets: { key: string; label: string }[]; items: { id: string; name: string }[] }>()
const { t } = useI18n()
const key = ref(props.targets[0]?.key || '')
const item = ref(props.items[0]?.id || '')
const data = ref<any>(null)
const loading = ref(false)
const view = ref<'diff' | 'raw' | 'formatted'>('diff')

async function load() {
  if (!key.value) return
  loading.value = true
  try {
    data.value = await api.get(`/api/benchmarks/${props.benchmarkId}/analysis?key=${encodeURIComponent(key.value)}${item.value ? `&item=${encodeURIComponent(item.value)}` : ''}`)
  } catch {
    data.value = null
  } finally {
    loading.value = false
  }
}
watch([key, item], load, { immediate: true })
watch(() => props.targets, (ts) => { if (!ts.find((x) => x.key === key.value)) key.value = ts[0]?.key || '' })
const a = computed(() => data.value?.analysis)
</script>

<template>
  <div data-testid="error-analysis">
    <div class="row" style="gap: 10px; flex-wrap: wrap">
      <el-select v-model="key" size="small" style="width: 340px" :aria-label="t('analysis.choose')">
        <el-option v-for="x in targets" :key="x.key" :value="x.key" :label="x.label" />
      </el-select>
      <el-select v-if="items.length > 1" v-model="item" size="small" style="width: 240px">
        <el-option v-for="it in items" :key="it.id" :value="it.id" :label="it.name" />
      </el-select>
      <el-radio-group v-model="view" size="small">
        <el-radio-button value="diff">{{ t('analysis.title') }}</el-radio-button>
        <el-radio-button value="raw">{{ t('quality.raw') }}</el-radio-button>
        <el-radio-button value="formatted">{{ t('quality.formatted') }}</el-radio-button>
      </el-radio-group>
    </div>
    <div v-loading="loading" style="margin-top: 10px">
      <template v-if="data">
        <div v-if="view === 'raw'" class="transcript">{{ data.raw_text || data.hypothesis }}</div>
        <div v-else-if="view === 'formatted'" class="transcript pre">{{ data.formatted_text || data.hypothesis }}</div>
        <template v-else>
          <div v-if="!a?.available" class="muted">{{ t('analysis.noRef') }}</div>
          <template v-else>
            <div class="legend muted">{{ t('compare.legendIntro') }} <span class="diff-sub">{{ t('compare.wrong') }}</span> <span class="diff-del">{{ t('compare.missing') }}</span> <span class="diff-ins">{{ t('compare.added') }}</span></div>
            <div class="transcript diffbox" data-testid="analysis-diff">
              <template v-for="(op, i) in a.ops" :key="i">
                <span v-if="op.type === 'equal'">{{ op.hyp + ' ' }}</span>
                <span v-else-if="op.type === 'substitute'" class="diff-sub" :title="t('compare.wrongWord', { ref: op.ref })">{{ op.hyp + ' ' }}</span>
                <span v-else-if="op.type === 'delete'" class="diff-del" :title="t('compare.missingWord')">{{ op.ref + ' ' }}</span>
                <span v-else class="diff-ins" :title="t('compare.addedWord')">{{ op.hyp + ' ' }}</span>
              </template>
            </div>
            <div class="grid grid-2 lists">
              <div>
                <h3>{{ t('analysis.deletions') }} ({{ a.counts.deleted_words }})</h3>
                <div class="muted">{{ t('analysis.edges', { first: a.deletions_at_edges.first_10pct, last: a.deletions_at_edges.last_10pct }) }}</div>
                <ul><li v-for="(d, i) in a.deletions.slice(0, 15)" :key="i"><span class="diff-del">{{ d.ref }}</span></li><li v-if="!a.deletions.length" class="muted">{{ t('analysis.none') }}</li></ul>
              </div>
              <div>
                <h3>{{ t('analysis.substitutions') }} ({{ a.counts.substituted_words }})</h3>
                <ul><li v-for="(s, i) in a.substitutions.slice(0, 15)" :key="i"><span class="muted">{{ s.ref }}</span> → <span class="diff-sub">{{ s.hyp }}</span></li><li v-if="!a.substitutions.length" class="muted">{{ t('analysis.none') }}</li></ul>
              </div>
              <div>
                <h3>{{ t('analysis.insertions') }} ({{ a.counts.inserted_words }})</h3>
                <ul><li v-for="(s, i) in a.insertions.slice(0, 15)" :key="i"><span class="diff-ins">{{ s.hyp }}</span></li><li v-if="!a.insertions.length" class="muted">{{ t('analysis.none') }}</li></ul>
                <h3 v-if="a.insertion_runs_for_review.length">{{ t('analysis.insertionRuns') }}</h3>
                <ul><li v-for="(s, i) in a.insertion_runs_for_review" :key="i"><span class="diff-ins">{{ s.hyp }}</span></li></ul>
              </div>
              <div>
                <h3>{{ t('analysis.repeats') }}</h3>
                <ul><li v-for="(r, i) in a.repeated_ngrams" :key="i">“{{ r.text }} {{ r.text }}”</li><li v-if="!a.repeated_ngrams.length" class="muted">{{ t('analysis.none') }}</li></ul>
              </div>
            </div>
            <div class="muted" style="font-size: 12.5px">{{ t('analysis.reviewNote') }}</div>
          </template>
        </template>
        <details v-if="data.raw_chunks?.length" style="margin-top: 10px">
          <summary class="muted">{{ t('analysis.chunks') }} ({{ data.raw_chunks.length }})</summary>
          <div class="chunks">
            <div v-for="c in data.raw_chunks" :key="c.index" class="chunk">
              <span class="mono">{{ fmtDuration(c.start) }}–{{ fmtDuration(c.end) }}</span>
              <span class="muted cut">{{ c.cut_reason ? t(`natural.cut.${c.cut_reason}`) : '' }}</span>
              <span>{{ c.text }}</span>
            </div>
          </div>
        </details>
      </template>
    </div>
  </div>
</template>

<style scoped>
.legend span { padding: 0 4px; border-radius: 3px; margin-left: 4px; }
.diffbox { max-height: 360px; overflow: auto; line-height: 1.8; }
.pre { white-space: pre-wrap; }
.lists { margin-top: 12px; }
.lists ul { padding-left: 18px; margin: 4px 0 10px; font-size: 13px; }
.chunks { max-height: 260px; overflow: auto; font-size: 13px; margin-top: 6px; }
.chunk { display: flex; gap: 8px; padding: 2px 0; }
.cut { min-width: 110px; font-size: 12px; }
</style>
