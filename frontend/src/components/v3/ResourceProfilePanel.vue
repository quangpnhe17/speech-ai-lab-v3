<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Scale, Target, Zap, Feather, MemoryStick, Cpu } from 'lucide-vue-next'
import { v3Api } from '../../api/v3'
import EChart from '../EChart.vue'

const data = ref<any | null>(null)
const loading = ref(true)
const w = ref({ w_acc: 0.4, w_ram: 0.3, w_time: 0.3 })
const sortKey = ref<string>('balance_score')
const groupFilter = ref('all')

async function load() {
  loading.value = true
  try { data.value = await v3Api.getResourceProfile(w.value) } finally { loading.value = false }
}
onMounted(load)

const GROUPS: Record<string, string> = {
  segmentation: 'Cách chia audio', merge: 'Cách ghép transcript', text: 'Xử lý dấu câu', preprocessing: 'Tiền xử lý audio',
}
const fmtMb = (v: number | null | undefined) => (v == null ? '—' : v >= 1024 ? `${(v / 1024).toFixed(2)} GB` : `${Math.round(v)} MB`)
const pct = (v: number | null | undefined) => (v == null ? '—' : `${(v * 100).toFixed(2)}%`)

const awardCards = computed(() => {
  const a = data.value?.awards || {}
  return [
    { key: 'balanced', title: 'Cân bằng nhất', hint: 'Điểm tổng hợp: độ chính xác, RAM, tốc độ', icon: Scale, tone: 'green' },
    { key: 'most_accurate', title: 'Mạnh nhất (chính xác nhất)', hint: 'WER thấp nhất', icon: Target, tone: 'green' },
    { key: 'fastest', title: 'Nhanh nhất', hint: 'RTF thấp nhất', icon: Zap, tone: 'blue' },
    { key: 'lightest', title: 'Nhẹ nhất', hint: 'Đỉnh RAM thấp nhất', icon: Feather, tone: 'blue' },
    { key: 'heaviest', title: 'Tốn RAM nhất', hint: 'Đỉnh RAM cao nhất', icon: MemoryStick, tone: 'red' },
    { key: 'most_cpu', title: 'Tốn CPU nhất', hint: 'CPU trung bình cao nhất', icon: Cpu, tone: 'red' },
  ].filter((c) => a[c.key]).map((c) => ({ ...c, v: a[c.key] }))
})

const rows = computed(() => {
  let r: any[] = (data.value?.rows || []).filter((x: any) => groupFilter.value === 'all' || x.group === groupFilter.value)
  const k = sortKey.value
  const asc = ['peak_mb', 'wer', 'rtf', 'cpu_avg_pct', 'infer_extra_mb'].includes(k)
  return [...r].sort((a, b) => {
    const x = a[k] ?? (asc ? Infinity : -Infinity), y = b[k] ?? (asc ? Infinity : -Infinity)
    return asc ? x - y : y - x
  })
})
const maxPeak = computed(() => Math.max(1, ...(data.value?.rows || []).map((r: any) => r.peak_mb || 0)))

const scatter = computed(() => {
  const ok = (data.value?.rows || []).filter((r: any) => r.ok && r.wer != null)
  const models = [...new Set(ok.map((r: any) => r.model))] as string[]
  const colors = ['#16794c', '#3b82f6', '#f59e0b', '#8b5cf6']
  return {
    grid: { left: 52, right: 16, top: 28, bottom: 44 },
    tooltip: { formatter: (p: any) => `${p.data[3]}<br/>${p.data[4]}<br/>RAM đỉnh ${fmtMb(p.data[0])} · WER ${(p.data[1] * 100).toFixed(2)}% · RTF ${p.data[2].toFixed(3)}` },
    legend: { top: 0, textStyle: { fontSize: 11 } },
    xAxis: { name: 'Đỉnh RAM (MB)', nameLocation: 'middle', nameGap: 26, type: 'value', scale: true },
    yAxis: { name: 'WER', type: 'value', scale: true, axisLabel: { formatter: (v: number) => `${(v * 100).toFixed(1)}%` } },
    series: models.map((m, i) => ({
      name: m.replace('Parakeet CTC 0.6B vi ', ''), type: 'scatter', symbolSize: 11, itemStyle: { color: colors[i % 4] },
      data: ok.filter((r: any) => r.model === m).map((r: any) => [r.peak_mb, r.wer, r.rtf, m, r.method]),
    })),
  }
})
</script>

<template>
  <div v-if="loading" class="v3-card"><div class="v3-empty" style="padding:30px;">Đang tải…</div></div>
  <div v-else-if="!data?.available" class="v3-card">
    <div class="v3-empty" style="padding:40px 20px;">
      <h4>Chưa có dữ liệu đo tài nguyên</h4>
      <p>Chạy <code>backend/scripts/profile_resources.py</code> để đo RAM / CPU / GPU cho từng model và phương pháp.</p>
    </div>
  </div>
  <div v-else data-testid="resource-profile">
    <p class="rp-note">
      Mỗi dòng là một lần chạy trong <b>tiến trình riêng</b> (nạp model mới) nên RAM không bị lẫn với model khác. Audio
      {{ Math.round(data.audio_s) }} s, có văn bản chuẩn để tính WER. Chỉ gồm model chạy cục bộ; Gemini/AWS chạy trên máy chủ của nhà cung cấp nên không có số RAM cục bộ có ý nghĩa.
    </p>

    <div class="rp-awards" data-testid="rp-awards">
      <div v-for="c in awardCards" :key="c.key" class="v3-card rp-award" :class="`tone-${c.tone}`" :data-award="c.key">
        <div class="rp-award-h"><component :is="c.icon" :size="16" /><b>{{ c.title }}</b></div>
        <div class="rp-award-m">{{ c.v.method }}</div>
        <div class="rp-award-s">{{ String(c.v.model).replace('Parakeet CTC 0.6B vi ', '') }}</div>
        <div class="rp-award-k">
          <span>RAM {{ fmtMb(c.v.peak_mb) }}</span><span>WER {{ pct(c.v.wer) }}</span>
          <span>RTF {{ c.v.rtf?.toFixed(3) }}</span><span>CPU {{ Math.round(c.v.cpu_avg_pct || 0) }}%</span>
        </div>
        <div class="rp-award-hint">{{ c.hint }}</div>
      </div>
    </div>

    <div class="v3-grid-2" style="margin:14px 0;">
      <div class="v3-card">
        <h3 class="v3-card-title">Mỗi model chiếm bao nhiêu RAM</h3>
        <table class="v3-table">
          <thead><tr><th>Model</th><th class="v3-num">RAM model (nạp xong)</th><th class="v3-num">Đỉnh RAM</th><th class="v3-num">Nạp</th><th>Phương pháp cân bằng nhất</th></tr></thead>
          <tbody>
            <tr v-for="(m, name) in data.models" :key="name" :data-model-row="name">
              <td><b>{{ String(name).replace('Parakeet CTC 0.6B vi ', '') }}</b></td>
              <td class="v3-num">{{ fmtMb(m.model_mb) }}</td>
              <td class="v3-num">{{ fmtMb(m.peak_mb_min) }} – {{ fmtMb(m.peak_mb_max) }}</td>
              <td class="v3-num">{{ m.load_s }} s</td>
              <td>{{ m.best_method }}</td>
            </tr>
          </tbody>
        </table>
        <p class="rp-foot">Trọng số điểm cân bằng: chính xác {{ data.weights.accuracy }} · RAM {{ data.weights.ram }} · tốc độ {{ data.weights.time }}.
          RAM model = RSS sau khi nạp − RSS trước khi nạp. GPU: chỉ tính VRAM do torch cấp phát.</p>
      </div>
      <div class="v3-card">
        <h3 class="v3-card-title">RAM đỉnh so với độ chính xác (góc dưới-trái là tốt)</h3>
        <EChart :option="scatter" style="height:250px;" />
      </div>
    </div>

    <div class="v3-card">
      <div style="display:flex; gap:10px; align-items:center; margin-bottom:10px;">
        <h3 class="v3-card-title" style="margin:0;">Chi tiết từng model × phương pháp</h3>
        <select v-model="groupFilter" class="v3-select" style="margin-left:auto; width:auto;">
          <option value="all">Tất cả nhóm</option>
          <option v-for="(l, g) in GROUPS" :key="g" :value="g">{{ l }}</option>
        </select>
        <select v-model="sortKey" class="v3-select" style="width:auto;">
          <option value="balance_score">Sắp theo: Cân bằng</option>
          <option value="wer">WER thấp nhất</option>
          <option value="peak_mb">RAM thấp nhất</option>
          <option value="rtf">Nhanh nhất</option>
          <option value="cpu_avg_pct">CPU cao nhất ↓ (thấp trước)</option>
        </select>
      </div>
      <table class="v3-table" data-testid="rp-table">
        <thead><tr>
          <th>Model</th><th>Nhóm</th><th>Phương pháp</th><th>Đỉnh RAM</th><th class="v3-num">+RAM khi chạy</th>
          <th class="v3-num">CPU TB / đỉnh</th><th class="v3-num">VRAM</th><th class="v3-num">RTF</th><th class="v3-num">WER</th><th class="v3-num">Cân bằng</th>
        </tr></thead>
        <tbody>
          <tr v-for="r in rows" :key="r.model + r.method">
            <td>{{ r.model.replace('Parakeet CTC 0.6B vi ', '') }}</td>
            <td>{{ GROUPS[r.group] || r.group }}</td>
            <td><b>{{ r.method }}</b><span v-if="!r.ok" class="v3-badge v3-badge-red" style="margin-left:6px;">lỗi</span></td>
            <td style="min-width:150px;">
              <div class="rp-bar"><div :style="{ width: `${((r.peak_mb || 0) / maxPeak) * 100}%` }"></div></div>
              <span class="rp-bar-l">{{ fmtMb(r.peak_mb) }}</span>
            </td>
            <td class="v3-num">{{ r.infer_extra_mb != null ? `+${Math.round(r.infer_extra_mb)} MB` : '—' }}</td>
            <td class="v3-num">{{ r.cpu_avg_pct != null ? `${Math.round(r.cpu_avg_pct)}%` : '—' }} / {{ r.cpu_peak_pct != null ? `${Math.round(r.cpu_peak_pct)}%` : '—' }}</td>
            <td class="v3-num">{{ r.gpu_reserved_mb != null ? fmtMb(r.gpu_reserved_mb) : '—' }}</td>
            <td class="v3-num">{{ r.rtf != null ? r.rtf.toFixed(3) : '—' }}</td>
            <td class="v3-num">{{ pct(r.wer) }}</td>
            <td class="v3-num"><b>{{ r.balance_score != null ? (r.balance_score * 100).toFixed(0) : '—' }}</b></td>
          </tr>
        </tbody>
      </table>
      <p class="rp-foot">CPU: 100% = 1 nhân luận lý chạy hết công suất (có thể &gt;100% trên máy nhiều nhân). RTF = thời gian xử lý / thời lượng audio.</p>
    </div>
  </div>
</template>

<style scoped>
.rp-note { font-size: 12.5px; color: #475569; margin: 0 0 12px; }
.rp-awards { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 12px; }
.rp-award { padding: 12px 14px; border-left: 3px solid #16794c; }
.rp-award.tone-blue { border-left-color: #3b82f6; }
.rp-award.tone-red { border-left-color: #dc2626; }
.rp-award-h { display: flex; gap: 6px; align-items: center; font-size: 13px; }
.rp-award-m { font-weight: 600; margin-top: 6px; font-size: 14px; }
.rp-award-s { color: #64748b; font-size: 12px; }
.rp-award-k { display: flex; flex-wrap: wrap; gap: 4px 10px; font-size: 12px; margin-top: 6px; }
.rp-award-hint { color: #94a3b8; font-size: 11px; margin-top: 4px; }
.rp-bar { height: 8px; background: #f1f5f9; border-radius: 2px; overflow: hidden; }
.rp-bar > div { height: 100%; background: #16794c; }
.rp-bar-l { font-size: 12px; }
.rp-foot { color: #64748b; font-size: 11.5px; margin: 8px 0 0; }
</style>
