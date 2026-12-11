<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  BarChart3, Layers, SlidersHorizontal, Grid2x2, Target, RotateCcw,
  Database, Box, Award, Scale, Zap, ShieldCheck, CheckCircle2, Play, Cpu
} from 'lucide-vue-next'
import { v3Api } from '../../api/v3'
import EChart from '../../components/EChart.vue'
import ResourceProfilePanel from '../../components/v3/ResourceProfilePanel.vue'

const router = useRouter()
const datasetVersions = computed<string[]>(() => {
  const vs = (data.value?.filters_meta?.versions || []) as any[]
  const ds = filters.value.dataset_id
  return [...new Set(vs.filter((v) => ds === 'all' || v.dataset_id === ds).map((v) => v.dataset_version))].sort()
})
const activeTab = ref<'overview' | 'models' | 'techniques' | 'combinations' | 'optimizer' | 'resources'>('overview')
const loading = ref(false)
const data = ref<any | null>(null)
const selectedCell = ref<any | null>(null)

const filters = ref({
  dataset_id: 'all',
  dataset_version: 'latest',
  content_type: 'all',
  environment: 'all',
  accent: 'all',
  mode: 'all',
  model_id: 'all',
  config_code: 'all',
  metric: 'wer',
  baseline_model_id: '',
  max_time_60s: 0,
  infra: 'all',
  goal: 'balanced',
})

async function load() {
  loading.value = true
  try {
    data.value = await v3Api.getDashboard({
      ...filters.value,
      max_time_60s: filters.value.max_time_60s > 0 ? filters.value.max_time_60s : undefined,
    })
  } finally {
    loading.value = false
  }
}

function resetFilters() {
  filters.value = {
    dataset_id: 'all', dataset_version: 'latest', content_type: 'all', environment: 'all', accent: 'all',
    mode: 'all', model_id: 'all', config_code: 'all', metric: 'wer',
    baseline_model_id: '', max_time_60s: 0, infra: 'all', goal: 'balanced',
  }
  load()
}

function contentLabel(k: string) {
  return ({ read_speech: 'Đọc văn bản', conversation: 'Hội thoại', lecture: 'Bài giảng', meeting: 'Cuộc họp', unknown: 'Khác' } as Record<string, string>)[k] || k
}

function envLabel(k: string) {
  return ({ quiet: 'Yên tĩnh', office: 'Văn phòng', noisy: 'Nhiều tiếng ồn', unknown: 'Khác' } as Record<string, string>)[k] || k
}

const modelColors: Record<string, string> = {
  'parakeet-ctc-0.6b-vi': '#16794c',
  gemini: '#3b82f6',
  'azure-speech': '#f59e0b',
  'aws-transcribe-batch': '#8b5cf6',
  phowhisper: '#64748b',
}

// Scatter + Pareto chart option (used in Tab 1, 4, 5)
const paretoScatterOption = computed(() => {
  const pts = data.value?.overview?.scatter || []
  const pareto = data.value?.overview?.pareto || []
  const byModel: Record<string, any[]> = {}
  for (const p of pts) {
    if (p.wer == null || p.time_per_60s == null) continue
    byModel[p.model_name] = byModel[p.model_name] || []
    byModel[p.model_name].push({ value: [p.time_per_60s, p.wer], name: p.solution_label, modelId: p.model_id })
  }
  const series: any[] = Object.entries(byModel).map(([mName, items]) => ({
    name: mName,
    type: 'scatter',
    symbolSize: 11,
    itemStyle: { color: modelColors[items[0]?.modelId] || '#16794c' },
    data: items,
  }))
  if (pareto.length >= 2) {
    series.push({
      name: 'Biên Pareto',
      type: 'line',
      smooth: true,
      symbol: 'none',
      lineStyle: { type: 'dashed', color: '#94a3b8', width: 1.5 },
      data: pareto.map((p: any) => [p.time_per_60s, p.wer]),
    })
  }
  return {
    tooltip: {
      trigger: 'item',
      formatter: (p: any) => p.data?.name ? `<strong>${p.data.name}</strong><br/>WER: ${p.value[1]}%<br/>Thời gian/60s: ${p.value[0]}s` : '',
    },
    legend: { right: 6, top: 6, orient: 'vertical', textStyle: { fontSize: 11 } },
    grid: { left: 64, right: 120, top: 20, bottom: 40 },
    xAxis: { type: 'value', name: 'Thời gian xử lý (giây / 60s audio)', nameLocation: 'middle', nameGap: 25, axisLabel: { formatter: '{value}s' } },
    yAxis: { type: 'value', name: 'Tỷ lệ lỗi từ (%)', nameLocation: 'middle', nameRotate: 90, nameGap: 42, axisLabel: { formatter: '{value}%' } },
    series,
  }
})

// Tab 2: Vertical Model Bar Chart
const modelBarOption = computed(() => {
  const rank = data.value?.model_comparison?.ranking || []
  return {
    tooltip: { trigger: 'axis' },
    grid: { left: 48, right: 20, top: 24, bottom: 32 },
    xAxis: { type: 'category', data: rank.map((r: any) => r.model_name) },
    yAxis: { type: 'value', axisLabel: { formatter: `{value}${metricMeta.value.unit}` } },
    series: [{
      type: 'bar',
      barWidth: 44,
      label: { show: true, position: 'top', formatter: `{c}${metricMeta.value.unit}`, fontWeight: 700 },
      data: rank.map((r: any, idx: number) => ({
        value: metricVal(r),
        itemStyle: { color: idx === 0 ? '#16794c' : '#86c8a4', borderRadius: [3, 3, 0, 0] },
      })),
    }],
  }
})

// Tab 2: Environment grouped horizontal bar
const envBarOption = computed(() => {
  const envs = data.value?.model_comparison?.by_environment || []
  const modelNames = Array.from(new Set(envs.flatMap((e: any) => e.models.map((m: any) => m.model_name))))
  return {
    tooltip: { trigger: 'axis' },
    legend: { top: 0, right: 0 },
    grid: { left: 100, right: 36, top: 28, bottom: 24 },
    xAxis: { type: 'value', axisLabel: { formatter: '{value}%' } },
    yAxis: { type: 'category', data: envs.map((e: any) => envLabel(e.environment)) },
    series: modelNames.map((mn: any, i: number) => ({
      name: mn,
      type: 'bar',
      label: { show: true, position: 'right', formatter: '{c}%', fontSize: 11 },
      itemStyle: { color: ['#16794c', '#3b82f6', '#f59e0b', '#8b5cf6'][i % 4] },
      data: envs.map((e: any) => e.models.find((m: any) => m.model_name === mn)?.wer ?? 0),
    })),
  }
})

// Tab 3: Cumulative line chart
const cumulativeOption = computed(() => {
  const list = data.value?.technique_impact?.cumulative_series || []
  return {
    tooltip: { trigger: 'axis' },
    grid: { left: 48, right: 20, top: 24, bottom: 32 },
    xAxis: { type: 'category', data: list.map((s: any) => s.config_code) },
    yAxis: { type: 'value', axisLabel: { formatter: '{value}%' } },
    series: [{
      type: 'line',
      smooth: false,
      symbolSize: 8,
      itemStyle: { color: '#16794c' },
      lineStyle: { color: '#16794c', width: 2 },
      areaStyle: { color: 'rgba(22, 121, 76, 0.08)' },
      label: { show: true, position: 'top', formatter: '{c}%', fontWeight: 700 },
      data: list.map((s: any) => s.wer),
    }],
  }
})

// "Chỉ số" filter: which measured value the comparison chart and matrix display (lower is better for all).
const metricMeta = computed(() => ({
  wer: { label: 'Tỷ lệ lỗi từ', unit: '%' },
  cer: { label: 'Tỷ lệ lỗi ký tự', unit: '%' },
  time: { label: 'Thời gian / 60s', unit: 's' },
} as Record<string, { label: string; unit: string }>)[filters.value.metric] || { label: 'Tỷ lệ lỗi từ', unit: '%' })
function metricVal(x: any): number | null {
  if (!x) return null
  const v = filters.value.metric === 'cer' ? x.cer : filters.value.metric === 'time' ? x.time_per_60s : x.wer
  return v == null ? null : Number(v)
}
// Heat colour relative to the matrix's own range (best = darkest), not fixed thresholds.
const matrixRange = computed(() => {
  const vals: number[] = []
  for (const row of data.value?.combinations?.matrix || []) {
    for (const c of Object.values<any>(row.cells || {})) {
      const v = metricVal(c)
      if (v != null) vals.push(v)
    }
  }
  return vals.length ? { min: Math.min(...vals), max: Math.max(...vals) } : { min: 0, max: 0 }
})
function heatT(v: number | null) {
  if (v == null) return null
  const { min, max } = matrixRange.value
  return max > min ? (max - v) / (max - min) : 1 // 1 = best
}
function heatColor(v: number | null) {
  const t = heatT(v)
  if (t == null) return '#f8fafc'
  if (t >= 0.85) return '#16794c'
  if (t >= 0.6) return '#5fb585'
  if (t >= 0.35) return '#a7dcbc'
  return '#dcf2e4'
}

onMounted(load)
</script>

<template>
  <div class="v3-page">
    <div class="v3-page-head">
      <div>
        <h1 class="v3-page-title">Tổng quan nghiên cứu</h1>
        <p class="v3-page-sub">Tổng hợp kết quả nghiên cứu, so sánh và đề xuất giải pháp nhận diện giọng nói tiếng Việt cho Trí Đức.</p>
      </div>
    </div>

    <!-- 5 Research Tabs matching 5 Dashboard mockups -->
    <div class="v3-tabs">
      <button class="v3-tab" :class="{ active: activeTab === 'overview' }" @click="activeTab = 'overview'">
        <BarChart3 :size="15" /> Tổng hợp
      </button>
      <button class="v3-tab" :class="{ active: activeTab === 'models' }" @click="activeTab = 'models'">
        <Layers :size="15" /> So sánh Model
      </button>
      <button class="v3-tab" :class="{ active: activeTab === 'techniques' }" @click="activeTab = 'techniques'">
        <SlidersHorizontal :size="15" /> Hiệu quả kỹ thuật
      </button>
      <button class="v3-tab" :class="{ active: activeTab === 'combinations' }" @click="activeTab = 'combinations'">
        <Grid2x2 :size="15" /> Cấu hình kết hợp
      </button>
      <button class="v3-tab" :class="{ active: activeTab === 'optimizer' }" @click="activeTab = 'optimizer'">
        <Target :size="15" /> Tìm giải pháp tối ưu
      </button>
      <button class="v3-tab" data-testid="tab-resources" :class="{ active: activeTab === 'resources' }" @click="activeTab = 'resources'">
        <Cpu :size="15" /> Tài nguyên (RAM/CPU)
      </button>
    </div>

    <!-- Unified Filter Bar -->
    <div v-if="activeTab !== 'resources'" class="v3-filter-bar">
      <div class="v3-filter-item">
        <label>Bộ dữ liệu</label>
        <select v-model="filters.dataset_id" class="v3-select" @change="load">
          <option value="all">Tất cả bộ dữ liệu</option>
          <option v-for="d in (data?.filters_meta?.datasets || [])" :key="d.id" :value="d.id">{{ d.name }} ({{ d.current_version }})</option>
        </select>
      </div>
      <div v-if="activeTab === 'techniques' || activeTab === 'combinations'" class="v3-filter-item">
        <label>Model</label>
        <select v-model="filters.model_id" class="v3-select" @change="load">
          <option value="all">Tất cả</option>
          <option v-for="m in (data?.filters_meta?.models || [])" :key="m.id" :value="m.id">{{ m.display_name }}</option>
        </select>
      </div>
      <div v-if="activeTab === 'optimizer'" class="v3-filter-item">
        <label>Mục tiêu</label>
        <select v-model="filters.goal" class="v3-select" @change="load">
          <option value="balanced">Triển khai thực tế (cân bằng)</option>
          <option value="quality">Chất lượng cao nhất</option>
          <option value="speed">Tốc độ cao nhất</option>
        </select>
      </div>
      <div v-if="activeTab !== 'optimizer'" class="v3-filter-item">
        <label>Loại dữ liệu</label>
        <select v-model="filters.content_type" class="v3-select" @change="load">
          <option value="all">Tất cả</option>
          <option value="read_speech">Đọc văn bản</option>
          <option value="conversation">Hội thoại</option>
          <option value="lecture">Bài giảng</option>
          <option value="meeting">Cuộc họp</option>
        </select>
      </div>
      <div v-if="activeTab === 'overview' || activeTab === 'models' || activeTab === 'techniques'" class="v3-filter-item">
        <label>Môi trường</label>
        <select v-model="filters.environment" class="v3-select" @change="load">
          <option value="all">Tất cả</option>
          <option value="quiet">Yên tĩnh</option>
          <option value="office">Văn phòng</option>
          <option value="noisy">Nhiều tiếng ồn</option>
        </select>
      </div>
      <div v-if="activeTab === 'overview' || activeTab === 'models'" class="v3-filter-item">
        <label>Giọng nói</label>
        <select v-model="filters.accent" class="v3-select" @change="load">
          <option value="all">Tất cả</option>
          <option value="north">Miền Bắc</option>
          <option value="central">Miền Trung</option>
          <option value="south">Miền Nam</option>
        </select>
      </div>
      <div v-if="activeTab === 'overview'" class="v3-filter-item">
        <label>Hình thức</label>
        <select v-model="filters.mode" class="v3-select" @change="load">
          <option value="all">Tất cả</option>
          <option value="batch">Xử lý file (Batch)</option>
          <option value="replay">Phát lại thời gian thực (Streaming mô phỏng)</option>
        </select>
      </div>
      <div v-if="activeTab === 'overview'" class="v3-filter-item">
        <label>Phiên bản</label>
        <select v-model="filters.dataset_version" class="v3-select" @change="load">
          <option value="latest">Mới nhất</option>
          <option value="all">Tất cả phiên bản</option>
          <option v-for="v in datasetVersions" :key="v" :value="v">{{ v }}</option>
        </select>
      </div>
      <div v-if="activeTab === 'models'" class="v3-filter-item">
        <label>Cấu hình</label>
        <select v-model="filters.config_code" class="v3-select" @change="load">
          <option value="all">Tất cả cấu hình</option>
          <option value="RAW">RAW — Không xử lý</option>
          <option v-for="c in (data?.combinations?.config_columns || []).filter((x: string) => x !== 'RAW')" :key="c" :value="c">{{ c }}</option>
        </select>
      </div>
      <div v-if="activeTab === 'models' || activeTab === 'combinations'" class="v3-filter-item">
        <label>Chỉ số</label>
        <select v-model="filters.metric" class="v3-select">
          <option value="wer">Tỷ lệ lỗi từ</option>
          <option value="cer">Tỷ lệ lỗi ký tự</option>
          <option value="time">Thời gian / 60s</option>
        </select>
      </div>
      <div v-if="activeTab === 'optimizer'" class="v3-filter-item">
        <label>Hạ tầng</label>
        <select v-model="filters.infra" class="v3-select" @change="load">
          <option value="all">Tất cả</option>
          <option value="local">Nội bộ (Local)</option>
          <option value="cloud">Đám mây (Cloud)</option>
        </select>
      </div>
      <div v-if="activeTab === 'optimizer'" class="v3-filter-item">
        <label>Giới hạn thời gian / 60s</label>
        <select v-model.number="filters.max_time_60s" class="v3-select" @change="load">
          <option :value="0">Không giới hạn</option>
          <option :value="15">≤ 15s / 60s</option>
          <option :value="20">≤ 20s / 60s</option>
          <option :value="30">≤ 30s / 60s</option>
        </select>
      </div>
      <button class="v3-btn v3-btn-sm" style="margin-left:auto;" @click="resetFilters">
        <RotateCcw :size="13" /> Đặt lại
      </button>
    </div>

    <!-- Empty state when no valid benchmark data exists (MD §5: never hardcode fake numbers) -->
    <ResourceProfilePanel v-if="activeTab === 'resources'" />

    <div v-else-if="data && !data.has_data" class="v3-card">
      <div class="v3-empty" style="padding:48px 20px;">
        <Database :size="34" style="opacity:0.4;" />
        <h4>Chưa đủ dữ liệu Benchmark hợp lệ trong phạm vi bộ lọc</h4>
        <p style="max-width:520px; margin:6px auto 16px;">
          Dashboard nghiên cứu chỉ tổng hợp từ các phiên Benchmark hoàn tất có văn bản chuẩn đã xác minh (không hiển thị số liệu giả lập). Hãy chọn một bộ dữ liệu và khởi chạy Benchmark thực tế.
        </p>
        <button class="v3-btn v3-btn-primary" @click="router.push('/datasets')">
          <Play :size="14" /> Đi tới Bộ dữ liệu để chạy Benchmark
        </button>
      </div>
    </div>

    <template v-else-if="data && data.has_data">
      <!-- ==================== TAB 1: TỔNG HỢP (SCR-01.1) ==================== -->
      <template v-if="activeTab === 'overview'">
        <!-- 5 KPI Cards matching mockup -->
        <div class="v3-grid-5" style="margin-bottom:14px;">
          <div class="v3-card db-kpi"><Database :size="20" color="#16794c" /><div><div class="db-kpi-v">{{ data.kpis.unique_samples }}</div><div class="db-kpi-l">Bản ghi</div></div></div>
          <div class="v3-card db-kpi"><Layers :size="20" color="#16794c" /><div><div class="db-kpi-v">{{ data.kpis.model_count }}</div><div class="db-kpi-l">Model</div></div></div>
          <div class="v3-card db-kpi"><SlidersHorizontal :size="20" color="#16794c" /><div><div class="db-kpi-v">{{ data.kpis.technique_count }}</div><div class="db-kpi-l">Kỹ thuật xử lý</div></div></div>
          <div class="v3-card db-kpi"><Box :size="20" color="#475569" /><div><div class="db-kpi-v">{{ data.kpis.solution_count }}</div><div class="db-kpi-l">Cấu hình</div></div></div>
          <div class="v3-card db-kpi">
            <svg width="38" height="38" viewBox="0 0 36 36">
              <circle cx="18" cy="18" r="15" fill="none" stroke="#e2e8f0" stroke-width="3.5" />
              <circle cx="18" cy="18" r="15" fill="none" stroke="#16794c" stroke-width="3.5"
                :stroke-dasharray="`${data.kpis.coverage_pct * 0.942}, 100`" stroke-linecap="round" transform="rotate(-90 18 18)" />
            </svg>
            <div><div class="db-kpi-v">{{ data.kpis.coverage_pct }}%</div><div class="db-kpi-l">Độ phủ đánh giá</div></div>
          </div>
        </div>

        <div class="v3-grid-2" style="margin-bottom:14px;">
          <!-- Giải pháp nổi bật -->
          <div class="v3-card">
            <h3 class="v3-card-title" style="margin-bottom:12px;">Giải pháp nổi bật</h3>
            <div style="display:flex; flex-direction:column; gap:10px;">
              <div v-if="data.overview.best_quality" class="db-hl-row db-hl-green">
                <div class="db-hl-left"><Award :size="18" color="#16794c" /><div><div class="db-hl-tag">Chất lượng tốt nhất</div><strong>{{ data.overview.best_quality.solution_label }}</strong></div></div>
                <div class="db-hl-metrics">
                  <div><span>Tỷ lệ lỗi từ</span><strong class="v3-green-val">{{ data.overview.best_quality.wer }}%</strong></div>
                  <div><span>Thời gian / 60s</span><strong>{{ data.overview.best_quality.time_per_60s ?? '—' }}s</strong></div>
                  <div><span>Cải thiện so RAW</span><strong class="v3-green-val">{{ data.overview.best_quality.improvement_vs_raw_pct != null ? `↓ ${data.overview.best_quality.improvement_vs_raw_pct}%` : '—' }}</strong></div>
                </div>
              </div>
              <div v-if="data.overview.balanced" class="db-hl-row db-hl-blue">
                <div class="db-hl-left"><Scale :size="18" color="#2563eb" /><div><div class="db-hl-tag" style="color:#2563eb;">Cân bằng chất lượng và tốc độ</div><strong>{{ data.overview.balanced.solution_label }}</strong></div></div>
                <div class="db-hl-metrics">
                  <div><span>Tỷ lệ lỗi từ</span><strong class="v3-green-val">{{ data.overview.balanced.wer }}%</strong></div>
                  <div><span>Thời gian / 60s</span><strong>{{ data.overview.balanced.time_per_60s ?? '—' }}s</strong></div>
                  <div><span>Cải thiện so RAW</span><strong class="v3-green-val">{{ data.overview.balanced.improvement_vs_raw_pct != null ? `↓ ${data.overview.balanced.improvement_vs_raw_pct}%` : '—' }}</strong></div>
                </div>
              </div>
              <div v-if="data.overview.fastest" class="db-hl-row db-hl-purple">
                <div class="db-hl-left"><Zap :size="18" color="#7c3aed" /><div><div class="db-hl-tag" style="color:#7c3aed;">Tốc độ tốt nhất</div><strong>{{ data.overview.fastest.solution_label }}</strong></div></div>
                <div class="db-hl-metrics">
                  <div><span>Tỷ lệ lỗi từ</span><strong>{{ data.overview.fastest.wer }}%</strong></div>
                  <div><span>Thời gian / 60s</span><strong>{{ data.overview.fastest.time_per_60s ?? '—' }}s</strong></div>
                  <div><span>Cải thiện so RAW</span><strong>{{ data.overview.fastest.improvement_vs_raw_pct != null ? `↓ ${data.overview.fastest.improvement_vs_raw_pct}%` : '—' }}</strong></div>
                </div>
              </div>
            </div>
          </div>

          <!-- Trade-off Scatter -->
          <div class="v3-card">
            <h3 class="v3-card-title" style="margin-bottom:6px;">Đánh đổi chất lượng và thời gian</h3>
            <EChart :option="paretoScatterOption" style="height:245px;" />
          </div>
        </div>

        <div class="v3-grid-2">
          <div class="v3-card">
            <h3 class="v3-card-title" style="margin-bottom:12px;">So sánh giải pháp (tỷ lệ lỗi từ)</h3>
            <div style="display:flex; flex-direction:column; gap:10px;">
              <div v-for="(s, idx) in data.overview.top_solutions" :key="s.solution_label" style="display:flex; align-items:center; gap:10px; font-size:13px;">
                <span style="width:170px; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{{ s.solution_label }}</span>
                <div style="flex:1; height:14px; background:#f1f5f9; border-radius:3px; overflow:hidden;">
                  <div :style="{ width: `${Math.min(100, (s.wer / Math.max(...data.overview.top_solutions.map((x: any) => x.wer || 1))) * 100)}%`, height: '100%', background: idx === 0 ? '#16794c' : '#68b98e' }"></div>
                </div>
                <strong style="width:46px; text-align:right;">{{ s.wer }}%</strong>
              </div>
            </div>
          </div>

          <div class="v3-card">
            <h3 class="v3-card-title" style="margin-bottom:10px;">Kết quả theo loại dữ liệu</h3>
            <table class="v3-table">
              <thead><tr><th>Loại dữ liệu</th><th>Giải pháp tốt nhất</th><th class="v3-num">Tỷ lệ lỗi từ</th><th class="v3-num">Thời gian / 60s</th></tr></thead>
              <tbody>
                <tr v-for="row in data.overview.by_content_type" :key="row.content_type">
                  <td><strong>{{ contentLabel(row.content_type) }}</strong></td>
                  <td>{{ row.solution_label }}</td>
                  <td class="v3-num v3-green-val">{{ row.wer }}%</td>
                  <td class="v3-num">{{ row.time_per_60s != null ? `${row.time_per_60s}s` : '—' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </template>

      <!-- ==================== TAB 2: SO SÁNH MODEL (SCR-01.2) ==================== -->
      <template v-else-if="activeTab === 'models'">
        <div class="v3-grid-2" style="margin-bottom:14px;">
          <div class="v3-card">
            <h3 class="v3-card-title">So sánh Model (RAW)</h3>
            <p class="v3-card-sub" style="margin-bottom:8px;">Kết quả trên {{ data.kpis.unique_samples }} bản ghi trong phạm vi lọc</p>
            <EChart :option="modelBarOption" style="height:240px;" />
          </div>
          <div class="v3-card">
            <h3 class="v3-card-title" style="margin-bottom:10px;">Bảng xếp hạng Model</h3>
            <table class="v3-table">
              <thead><tr><th>#</th><th>Model</th><th class="v3-num">Tỷ lệ lỗi từ ↓</th><th class="v3-num">Thời gian / 60s ↓</th><th class="v3-num">Cải thiện so Baseline</th></tr></thead>
              <tbody>
                <tr v-for="r in data.model_comparison.ranking" :key="r.model_id" :style="r.rank === 1 ? 'background:#f0faf4;' : ''">
                  <td><span class="v3-badge" :class="r.rank === 1 ? 'v3-badge-green' : 'v3-badge-gray'">{{ r.rank }}</span></td>
                  <td><strong>{{ r.model_name }}</strong></td>
                  <td class="v3-num v3-green-val">{{ r.wer }}%</td>
                  <td class="v3-num">{{ r.time_per_60s != null ? `${r.time_per_60s}s` : '—' }}</td>
                  <td class="v3-num v3-green-val">{{ r.improvement_vs_baseline_pct != null ? `${r.improvement_vs_baseline_pct >= 0 ? '↓' : '↑'} ${Math.abs(r.improvement_vs_baseline_pct)}%` : 'Baseline' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <div class="v3-grid-2" style="margin-bottom:14px;">
          <div class="v3-card">
            <h3 class="v3-card-title" style="margin-bottom:10px;">Chất lượng theo loại dữ liệu</h3>
            <table class="v3-table">
              <thead><tr><th>Loại dữ liệu</th><th>Tốt nhất</th><th class="v3-num">Tỷ lệ lỗi từ</th><th class="v3-num">Thời gian / 60s</th></tr></thead>
              <tbody>
                <tr v-for="c in data.model_comparison.by_content_type" :key="c.content_type">
                  <td><strong>{{ contentLabel(c.content_type) }}</strong></td>
                  <td>{{ c.model_name }}</td>
                  <td class="v3-num v3-green-val">{{ c.wer }}%</td>
                  <td class="v3-num">{{ c.time_per_60s ?? '—' }}s</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div class="v3-card">
            <h3 class="v3-card-title" style="margin-bottom:6px;">Chất lượng theo môi trường</h3>
            <EChart :option="envBarOption" style="height:220px;" />
          </div>
        </div>

        <div v-if="data.model_comparison.ranking.length" class="v3-conclusion">
          <div class="v3-conclusion-title"><Target :size="17" color="#16794c" /> Nhận xét từ dữ liệu thực đo</div>
          <ul>
            <li><strong>{{ data.model_comparison.ranking[0].model_name }}</strong> đạt WER thấp nhất ({{ data.model_comparison.ranking[0].wer }}%) trong phạm vi {{ data.kpis.unique_samples }} mẫu hiện tại.</li>
            <li v-if="data.overview.fastest"><strong>{{ data.overview.fastest.model_name }}</strong> có tốc độ xử lý nhanh nhất ({{ data.overview.fastest.time_per_60s }}s / 60s audio).</li>
          </ul>
        </div>
      </template>

      <!-- ==================== TAB 3: HIỆU QUẢ KỸ THUẬT (SCR-01.3) ==================== -->
      <template v-else-if="activeTab === 'techniques'">
        <div class="v3-grid-2" style="margin-bottom:14px;">
          <div class="v3-card">
            <h3 class="v3-card-title" style="margin-bottom:12px;">Mức cải thiện của từng kỹ thuật (so với RAW)</h3>
            <div v-if="data.technique_impact.techniques.length" style="display:flex; flex-direction:column; gap:10px;">
              <div v-for="t in data.technique_impact.techniques" :key="t.technique_id" style="display:flex; align-items:center; gap:10px; font-size:13px;">
                <span class="v3-badge v3-badge-green">{{ t.short_code }}</span>
                <span style="width:140px; font-weight:600;">{{ t.name }}</span>
                <div style="flex:1; height:14px; background:#f1f5f9; border-radius:3px; overflow:hidden;">
                  <div :style="{ width: `${Math.min(100, Math.max(4, Math.abs(t.avg_improvement_pct) * 2))}%`, height: '100%', background: t.avg_improvement_pct >= 0 ? '#16794c' : '#dc2626' }"></div>
                </div>
                <strong :style="{ color: t.avg_improvement_pct >= 0 ? '#16794c' : '#dc2626' }">
                  {{ t.avg_improvement_pct >= 0 ? '↓' : '↑' }} {{ Math.abs(t.avg_improvement_pct) }}%
                </strong>
              </div>
            </div>
            <div v-else class="v3-empty"><p>Chưa có dữ liệu chạy so sánh RAW với từng kỹ thuật đơn lẻ.</p></div>
          </div>

          <div class="v3-card" style="overflow-x:auto;">
            <h3 class="v3-card-title" style="margin-bottom:10px;">So sánh theo Model</h3>
            <table v-if="data.technique_impact.techniques.length" class="v3-table">
              <thead>
                <tr><th>Kỹ thuật</th><th v-for="m in data.technique_impact.models" :key="m" class="v3-num">{{ m }}</th></tr>
              </thead>
              <tbody>
                <tr v-for="t in data.technique_impact.techniques" :key="t.technique_id">
                  <td><span class="v3-badge v3-badge-green" style="margin-right:6px;">{{ t.short_code }}</span>{{ t.name }}</td>
                  <td v-for="m in data.technique_impact.models" :key="m" class="v3-num v3-green-val">
                    {{ t.per_model[m] != null ? `${t.per_model[m] >= 0 ? '↓' : '↑'} ${Math.abs(t.per_model[m])}%` : '—' }}
                  </td>
                </tr>
              </tbody>
            </table>
            <div v-else class="v3-empty"><p>Chưa có dữ liệu ma trận kỹ thuật × model.</p></div>
          </div>
        </div>

        <div class="v3-grid-2">
          <div class="v3-card">
            <h3 class="v3-card-title" style="margin-bottom:6px;">Hiệu quả cộng gộp khi kết hợp kỹ thuật</h3>
            <EChart :option="cumulativeOption" style="height:230px;" />
          </div>
          <div class="v3-card">
            <h3 class="v3-card-title" style="margin-bottom:6px;">Đánh đổi chất lượng – thời gian</h3>
            <EChart :option="paretoScatterOption" style="height:230px;" />
          </div>
        </div>
      </template>

      <!-- ==================== TAB 4: CẤU HÌNH KẾT HỢP (SCR-01.4) ==================== -->
      <template v-else-if="activeTab === 'combinations'">
        <div class="v3-grid-2" style="margin-bottom:14px;">
          <div class="v3-card" style="overflow-x:auto;">
            <h3 class="v3-card-title">Ma trận Model × Cấu hình (Tỷ lệ lỗi từ %)</h3>
            <p class="v3-card-sub" style="margin-bottom:10px;">Chọn ô để xem chi tiết pipeline và nguồn Benchmark.</p>
            <table class="v3-table">
              <thead>
                <tr>
                  <th>Model</th>
                  <th v-for="c in data.combinations.config_columns" :key="c" style="text-align:center;">{{ c }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in data.combinations.matrix" :key="row.model_id">
                  <td><strong>{{ row.model_name }}</strong></td>
                  <td
                    v-for="c in data.combinations.config_columns"
                    :key="c"
                    style="text-align:center; cursor:pointer; font-weight:700;"
                    :style="{
                      background: heatColor(metricVal(row.cells[c])),
                      color: (heatT(metricVal(row.cells[c])) ?? 0) >= 0.6 ? '#fff' : '#0f172a',
                    }"
                    @click="selectedCell = row.cells[c] || null"
                  >
                    {{ metricVal(row.cells[c]) != null ? metricVal(row.cells[c]) : '—' }}
                  </td>
                </tr>
              </tbody>
            </table>
            <div v-if="selectedCell" style="margin-top:10px; padding:10px; background:#f8fafc; border:1px solid var(--v3-border); border-radius:4px; font-size:12.5px;">
              <strong>{{ selectedCell.solution_label }}</strong> • WER: <strong>{{ selectedCell.wer }}%</strong> • CER: {{ selectedCell.cer }}% • Thời gian/60s: {{ selectedCell.time_per_60s }}s • Nguồn: {{ (selectedCell.benchmark_codes || []).join(', ') }}
            </div>
          </div>

          <div class="v3-card">
            <h3 class="v3-card-title" style="margin-bottom:6px;">Đánh đổi chất lượng và thời gian</h3>
            <EChart :option="paretoScatterOption" style="height:260px;" />
          </div>
        </div>

        <div class="v3-grid-3">
          <div class="v3-card">
            <h3 class="v3-card-title" style="margin-bottom:10px;">Top giải pháp theo mục tiêu</h3>
            <table class="v3-table">
              <tbody>
                <tr v-if="data.combinations.top_by_goal.best_quality"><td>Chất lượng tốt nhất</td><td><strong>{{ data.combinations.top_by_goal.best_quality.solution_label }}</strong></td><td class="v3-num v3-green-val">{{ data.combinations.top_by_goal.best_quality.wer }}%</td></tr>
                <tr v-if="data.combinations.top_by_goal.balanced"><td>Cân bằng</td><td><strong>{{ data.combinations.top_by_goal.balanced.solution_label }}</strong></td><td class="v3-num v3-green-val">{{ data.combinations.top_by_goal.balanced.wer }}%</td></tr>
                <tr v-if="data.combinations.top_by_goal.fastest"><td>Tốc độ cao nhất</td><td><strong>{{ data.combinations.top_by_goal.fastest.solution_label }}</strong></td><td class="v3-num">{{ data.combinations.top_by_goal.fastest.wer }}%</td></tr>
                <tr v-if="data.combinations.top_by_goal.local_best"><td>Triển khai nội bộ</td><td><strong>{{ data.combinations.top_by_goal.local_best.solution_label }}</strong></td><td class="v3-num v3-green-val">{{ data.combinations.top_by_goal.local_best.wer }}%</td></tr>
              </tbody>
            </table>
          </div>

          <div class="v3-card">
            <h3 class="v3-card-title" style="margin-bottom:10px;">Mức cải thiện so với RAW</h3>
            <div v-if="data.combinations.improvements_vs_raw.length" style="display:flex; flex-direction:column; gap:8px; font-size:13px;">
              <div v-for="s in data.combinations.improvements_vs_raw" :key="s.solution_label" style="display:flex; justify-content:space-between;">
                <span>{{ s.config_code }} ({{ s.model_name }})</span>
                <strong class="v3-green-val">↓ {{ s.improvement_vs_raw_pct }}%</strong>
              </div>
            </div>
            <div v-else class="v3-empty" style="padding:16px;"><p>Chưa có cấu hình tổ hợp so với RAW.</p></div>
          </div>

          <div class="v3-conclusion">
            <div class="v3-conclusion-title"><Target :size="16" color="#16794c" /> Tóm tắt tổ hợp</div>
            <ul>
              <li v-if="data.combinations.top_by_goal.best_quality">Giải pháp chất lượng cao nhất: <strong>{{ data.combinations.top_by_goal.best_quality.solution_label }}</strong> ({{ data.combinations.top_by_goal.best_quality.wer }}%).</li>
              <li v-if="data.combinations.top_by_goal.local_best">Giải pháp nội bộ tốt nhất: <strong>{{ data.combinations.top_by_goal.local_best.solution_label }}</strong> ({{ data.combinations.top_by_goal.local_best.wer }}%).</li>
            </ul>
          </div>
        </div>
      </template>

      <!-- ==================== TAB 5: TÌM GIẢI PHÁP TỐI ƯU (SCR-01.5) ==================== -->
      <template v-else>
        <div class="v3-grid-2" style="margin-bottom:14px;">
          <div class="v3-card">
            <h3 class="v3-card-title" style="margin-bottom:10px;">Đề xuất Solution</h3>
            <div v-if="data.optimizer.recommended" class="db-rec-box">
              <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:12px;">
                <div>
                  <span class="v3-badge v3-badge-green" style="margin-bottom:6px;">Khuyến nghị theo điều kiện lọc</span>
                  <h2 style="margin:0 0 4px; font-size:20px;">{{ data.optimizer.recommended.solution_label }}</h2>
                  <p style="margin:0; font-size:12.5px; color:var(--v3-text-secondary);">
                    Đạt WER thấp nhất trong tập các giải pháp thỏa mãn ràng buộc hạ tầng và độ trễ hiện tại.
                  </p>
                </div>
                <div style="display:flex; gap:16px; text-align:right;">
                  <div><div style="font-size:11px; color:var(--v3-text-muted);">Tỷ lệ lỗi từ</div><strong style="font-size:20px; color:#16794c;">{{ data.optimizer.recommended.wer }}%</strong></div>
                  <div><div style="font-size:11px; color:var(--v3-text-muted);">Thời gian / 60s</div><strong style="font-size:20px;">{{ data.optimizer.recommended.time_per_60s ?? '—' }}s</strong></div>
                </div>
              </div>
            </div>
            <div v-else class="v3-empty"><p>Không có giải pháp nào thỏa mãn toàn bộ ràng buộc đã chọn.</p></div>

            <div style="margin-top:12px; font-size:12.5px; font-weight:600; color:var(--v3-text-secondary); margin-bottom:8px;">Tùy theo mục tiêu sử dụng</div>
            <div class="v3-grid-4">
              <div class="db-goal-card" :class="{ active: filters.goal === 'quality' }" @click="filters.goal = 'quality'; load()">
                <Award :size="16" color="#16794c" />
                <div class="db-goal-t">Chất lượng cao nhất</div>
                <strong>{{ data.optimizer.goal_presets.best_quality?.solution_label || '—' }}</strong>
                <span>{{ data.optimizer.goal_presets.best_quality ? `${data.optimizer.goal_presets.best_quality.wer}%` : '' }}</span>
              </div>
              <div class="db-goal-card" :class="{ active: filters.goal === 'speed' }" @click="filters.goal = 'speed'; load()">
                <Zap :size="16" color="#d97706" />
                <div class="db-goal-t">Tốc độ tốt nhất</div>
                <strong>{{ data.optimizer.goal_presets.fastest?.solution_label || '—' }}</strong>
                <span>{{ data.optimizer.goal_presets.fastest ? `${data.optimizer.goal_presets.fastest.time_per_60s}s` : '' }}</span>
              </div>
              <div class="db-goal-card" :class="{ active: filters.goal === 'balanced' }" @click="filters.goal = 'balanced'; load()">
                <Scale :size="16" color="#16794c" />
                <div class="db-goal-t">Cân bằng</div>
                <strong>{{ data.optimizer.goal_presets.balanced?.solution_label || '—' }}</strong>
                <span>{{ data.optimizer.goal_presets.balanced ? `${data.optimizer.goal_presets.balanced.wer}%` : '' }}</span>
              </div>
              <div class="db-goal-card" @click="filters.infra = 'local'; load()">
                <ShieldCheck :size="16" color="#2563eb" />
                <div class="db-goal-t">Bảo mật nội bộ</div>
                <strong>{{ data.optimizer.goal_presets.local_best?.solution_label || '—' }}</strong>
                <span>{{ data.optimizer.goal_presets.local_best ? `${data.optimizer.goal_presets.local_best.wer}%` : '' }}</span>
              </div>
            </div>
          </div>

          <div class="v3-card">
            <h3 class="v3-card-title" style="margin-bottom:6px;">Trade-off: Chất lượng – Thời gian</h3>
            <EChart :option="paretoScatterOption" style="height:260px;" />
          </div>
        </div>

        <div class="v3-grid-2">
          <div class="v3-card">
            <h3 class="v3-card-title" style="margin-bottom:10px;">So sánh các phương án triển khai</h3>
            <table class="v3-table">
              <thead><tr><th>#</th><th>Giải pháp</th><th class="v3-num">WER ↓</th><th class="v3-num">Thời gian / 60s ↓</th><th class="v3-num">Hạ tầng</th><th class="v3-num">Chi phí</th></tr></thead>
              <tbody>
                <tr v-for="(c, idx) in data.optimizer.candidates" :key="c.solution_label">
                  <td><span class="v3-badge" :class="idx === 0 ? 'v3-badge-green' : 'v3-badge-gray'">{{ Number(idx) + 1 }}</span></td>
                  <td><strong>{{ c.solution_label }}</strong></td>
                  <td class="v3-num v3-green-val">{{ c.wer }}%</td>
                  <td class="v3-num">{{ c.time_per_60s ?? '—' }}s</td>
                  <td class="v3-num">{{ c.runtime_type === 'local' ? 'Local' : 'Cloud' }}</td>
                  <td class="v3-num">${{ (c.est_cost_usd || 0).toFixed(4) }}</td>
                </tr>
              </tbody>
            </table>
          </div>

          <div class="v3-conclusion">
            <div class="v3-conclusion-title"><CheckCircle2 :size="17" color="#16794c" /> Kết luận & Khuyến nghị</div>
            <ul v-if="data.optimizer.recommended">
              <li>Phương án đề xuất: <strong>{{ data.optimizer.recommended.solution_label }}</strong> (WER {{ data.optimizer.recommended.wer }}%, {{ data.optimizer.recommended.time_per_60s ?? '—' }}s / 60s audio).</li>
              <li>Nguồn số liệu: {{ (data.optimizer.recommended.benchmark_codes || []).join(', ') }} trên {{ data.optimizer.recommended.sample_count }} mẫu đã xác minh.</li>
              <li>Cần tiếp tục kiểm thử trên dữ liệu thực tế đa môi trường trước khi chốt triển khai production.</li>
            </ul>
          </div>
        </div>
      </template>
    </template>
  </div>
</template>

<style scoped>
.db-kpi { display: flex; align-items: center; gap: 12px; padding: 14px; }
.db-kpi-v { font-size: 22px; font-weight: 700; color: var(--v3-text); line-height: 1.15; }
.db-kpi-l { font-size: 12px; color: var(--v3-text-muted); }
.db-hl-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 10px 12px; border-radius: 4px; border: 1px solid var(--v3-border); }
.db-hl-green { background: #f3faf6; border-color: var(--v3-green-border); }
.db-hl-blue { background: #eff6ff; border-color: #bfdbfe; }
.db-hl-purple { background: #f5f3ff; border-color: #ddd6fe; }
.db-hl-left { display: flex; align-items: center; gap: 10px; }
.db-hl-tag { font-size: 11.5px; font-weight: 600; color: var(--v3-green); }
.db-hl-metrics { display: flex; gap: 18px; text-align: right; font-size: 13px; }
.db-hl-metrics div { display: flex; flex-direction: column; }
.db-hl-metrics span { font-size: 11px; color: var(--v3-text-muted); }
.db-rec-box { padding: 14px; background: #f3faf6; border: 1px solid var(--v3-green-border); border-radius: 4px; }
.db-goal-card { padding: 10px; border: 1px solid var(--v3-border); border-radius: 4px; display: flex; flex-direction: column; gap: 3px; cursor: pointer; font-size: 12px; }
.db-goal-card.active { background: #f3faf6; border-color: var(--v3-green); }
.db-goal-t { color: var(--v3-text-muted); font-size: 11px; }
</style>
