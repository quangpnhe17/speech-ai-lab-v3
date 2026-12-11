<script setup lang="ts">
import { computed } from 'vue'
import { AlertTriangle, CheckCircle2, Info, XCircle } from 'lucide-vue-next'

// Post-recording quality report of the captured audio (data from GET /api/v3/audio/{id}/quality).
const props = defineProps<{ quality: any | null; loading?: boolean; error?: string }>()

const W = 900
const H = 96
const m = computed(() => props.quality?.metrics || {})
const cmp = computed(() => props.quality?.level_vs_target || null)
const dur = computed(() => Number(m.value.duration_s || 0))

const bars = computed(() => {
  const env: number[] = props.quality?.envelope || []
  const n = env.length || 1
  const w = W / n
  return env.map((v, i) => {
    const h = Math.max(1, Math.min(H - 4, v * (H - 4)))
    return { x: i * w, w: Math.max(1, w - 0.6), y: (H - h) / 2, h }
  })
})
const regions = computed(() =>
  (props.quality?.speech_regions || []).map(([a, b]: [number, number]) => ({
    x: dur.value ? (a / dur.value) * W : 0,
    w: dur.value ? Math.max(1, ((b - a) / dur.value) * W) : 0,
  })),
)
const fmt = (v: any, unit = '', digits = 1) => (v == null || Number.isNaN(Number(v)) ? '—' : `${Number(v).toFixed(digits)}${unit}`)

const tiles = computed(() => [
  { label: 'Mức giọng nói', value: fmt(m.value.speech_level_dbfs, ' dBFS', 0), hint: 'Chuẩn: −28 đến −6 dBFS' },
  { label: 'Đỉnh', value: fmt(m.value.peak_dbfs, ' dBFS', 1), hint: '≥ −1 dBFS: sắp vỡ tiếng' },
  { label: 'Nhiễu nền', value: fmt(m.value.noise_floor_dbfs, ' dBFS', 0), hint: 'Càng thấp càng tốt' },
  { label: 'SNR ước tính', value: fmt(m.value.snr_estimate_db, ' dB', 0), hint: '≥ 20 dB: tốt' },
  { label: 'Vỡ tiếng', value: fmt((m.value.clipping_ratio || 0) * 100, '%', 2), hint: '> 0,1%: kém' },
  { label: 'Có tiếng nói', value: fmt((m.value.speech_ratio || 0) * 100, '%', 0), hint: 'Tỷ lệ thời lượng' },
])
</script>

<template>
  <div class="aq">
    <div class="aq-head">
      <strong>Chất lượng âm thanh thu được</strong>
      <span v-if="quality" class="v3-badge" :class="quality.verdict === 'good' ? 'v3-badge-green' : quality.verdict === 'fair' ? 'v3-badge-amber' : 'v3-badge-red'">
        <CheckCircle2 v-if="quality.verdict === 'good'" :size="12" />
        <AlertTriangle v-else-if="quality.verdict === 'fair'" :size="12" />
        <XCircle v-else :size="12" />
        {{ quality.verdict_label }}
      </span>
      <span v-if="cmp" class="aq-cmp" :class="`aq-cmp-${cmp.status}`">{{ cmp.text }}</span>
      <span class="aq-meta" v-if="quality">{{ fmt(dur, ' s', 1) }} · {{ m.sample_rate }} Hz</span>
    </div>

    <div v-if="loading" class="aq-empty">Đang phân tích âm thanh…</div>
    <div v-else-if="error" class="aq-empty aq-err">{{ error }}</div>
    <template v-else-if="quality">
      <svg class="aq-wave" :viewBox="`0 0 ${W} ${H}`" preserveAspectRatio="none" role="img" aria-label="Dạng sóng bản ghi">
        <rect v-for="(r, i) in regions" :key="`r${i}`" :x="r.x" y="0" :width="r.w" :height="H" class="aq-speech" />
        <rect v-for="(b, i) in bars" :key="i" :x="b.x" :y="b.y" :width="b.w" :height="b.h" class="aq-bar" />
      </svg>
      <div class="aq-legend">
        <span><i class="aq-lg aq-lg-speech"></i>Vùng có tiếng nói</span>
        <span>Biên độ đỉnh theo thời gian (toàn bộ bản ghi)</span>
      </div>

      <div class="aq-tiles">
        <div v-for="t in tiles" :key="t.label" class="aq-tile">
          <div class="aq-tile-l">{{ t.label }}</div>
          <div class="aq-tile-v">{{ t.value }}</div>
          <div class="aq-tile-h">{{ t.hint }}</div>
        </div>
      </div>

      <ul v-if="quality.issues.length" class="aq-issues">
        <li v-for="i in quality.issues" :key="i.code" :class="`aq-issue-${i.level}`">
          <AlertTriangle v-if="i.level === 'fair'" :size="14" />
          <XCircle v-else :size="14" />
          <div>
            <strong>{{ i.title }}</strong> — {{ i.detail }}
            <div class="aq-sug"><Info :size="12" /> {{ i.suggestion }}</div>
          </div>
        </li>
      </ul>
      <div v-else class="aq-ok"><CheckCircle2 :size="14" /> Không phát hiện vấn đề: âm lượng, nhiễu nền và độ sạch tín hiệu đều trong ngưỡng tốt.</div>
      <div class="aq-note">dBFS: decibel so với mức tối đa thiết bị ghi được (0 dBFS). SNR là ước tính từ phân bố năng lượng khung, không phải phép đo SNR chính xác.</div>
    </template>
  </div>
</template>

<style scoped>
.aq { border: 1px solid var(--v3-border, #e5e7eb); border-radius: 6px; padding: 12px 14px; background: #fff; }
.aq-head { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 10px; }
.aq-cmp { font-size: 13px; font-weight: 600; }
.aq-cmp-ok { color: #15803d; }
.aq-cmp-low { color: #b45309; }
.aq-cmp-high { color: #dc2626; }
.aq-meta { margin-left: auto; font-size: 12px; color: var(--v3-text-secondary, #64748b); }
.aq-empty { font-size: 13px; color: var(--v3-text-secondary, #64748b); padding: 12px 0; }
.aq-err { color: #b91c1c; }
.aq-wave { width: 100%; height: 96px; display: block; background: #f8fafc; border-radius: 4px; }
.aq-speech { fill: rgba(22, 121, 76, 0.08); }
.aq-bar { fill: #475569; }
.aq-legend { display: flex; gap: 16px; font-size: 11.5px; color: var(--v3-text-secondary, #64748b); margin: 6px 0 10px; }
.aq-lg { display: inline-block; width: 14px; height: 8px; margin-right: 5px; vertical-align: middle; }
.aq-lg-speech { background: rgba(22, 121, 76, 0.15); }
.aq-tiles { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 8px; }
.aq-tile { border: 1px solid var(--v3-border, #e5e7eb); border-radius: 4px; padding: 8px 10px; }
.aq-tile-l { font-size: 11.5px; color: var(--v3-text-secondary, #64748b); }
.aq-tile-v { font-size: 16px; font-weight: 700; font-variant-numeric: tabular-nums; margin: 2px 0; }
.aq-tile-h { font-size: 11px; color: var(--v3-text-muted, #94a3b8); }
.aq-issues { list-style: none; margin: 10px 0 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
.aq-issues li { display: flex; gap: 8px; font-size: 13px; padding: 8px 10px; border-radius: 4px; }
.aq-issue-fair { background: #fffbeb; color: #92400e; }
.aq-issue-poor { background: #fef2f2; color: #991b1b; }
.aq-sug { display: flex; align-items: center; gap: 4px; margin-top: 2px; font-size: 12px; opacity: 0.9; }
.aq-ok { display: flex; align-items: center; gap: 6px; margin-top: 10px; font-size: 13px; color: #15803d; }
.aq-note { margin-top: 8px; font-size: 11px; color: var(--v3-text-muted, #94a3b8); }
@media (max-width: 1100px) { .aq-tiles { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
</style>
