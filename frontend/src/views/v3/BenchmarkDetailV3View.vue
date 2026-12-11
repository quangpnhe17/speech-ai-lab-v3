<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import {
  Pause, Play, Square, RotateCcw, Download, ExternalLink, RefreshCw,
  BarChart2, ListMusic, FileText, AlertTriangle, CheckCircle2
} from 'lucide-vue-next'
import { v3Api } from '../../api/v3'
import { benchmarkStatusBadge, benchmarkStatusLabel } from '../../utils/status'
import { confirmDialog } from '../../composables/useConfirm'
import BackButton from '../../components/v3/BackButton.vue'
import InlineDiffView from '../../components/v3/InlineDiffView.vue'

const route = useRoute()
const runId = computed(() => String(route.params.id))
const bm = ref<any | null>(null)
const activeTab = ref<'summary' | 'items' | 'logs'>('summary')
const itemStatusFilter = ref('all')
const itemSearch = ref('')
const error = ref('')
let pollHandle: number | null = null

function itemStatusLabel(st: string): string {
  return ({ pending: 'Chờ', running: 'Đang chạy', success: 'Thành công', reused: 'Tái sử dụng', failed: 'Lỗi',
    cancelled: 'Đã hủy' } as Record<string, string>)[st] || st
}
// Ranked solutions first (fair ranking on the common sample set), then the non-comparable ones.
const rankedSolutions = computed(() => {
  const list = [...(bm.value?.summary?.solutions || [])]
  return list.sort((a: any, b: any) => (a.rank ?? 1e9) - (b.rank ?? 1e9))
})
const isRunning = computed(() => ['queued', 'running', 'aggregating'].includes(bm.value?.status || ''))
const isPaused = computed(() => bm.value?.status === 'paused')

const filteredItems = computed(() => {
  const q = itemSearch.value.trim().toLowerCase()
  return (bm.value?.items || []).filter((it: any) => {
    if (itemStatusFilter.value !== 'all' && it.status !== itemStatusFilter.value) return false
    if (q && !(String(it.filename || '').toLowerCase().includes(q) || String(it.solution_label || '').toLowerCase().includes(q))) return false
    return true
  })
})

async function load() {
  try {
    bm.value = await v3Api.getBenchmark(runId.value)
    if (['queued', 'running', 'aggregating'].includes(bm.value.status)) {
      if (!pollHandle) pollHandle = window.setInterval(load, 2000)
    } else if (pollHandle) {
      clearInterval(pollHandle)
      pollHandle = null
    }
  } catch (e: any) {
    error.value = e?.message || 'Không tải được thông tin phiên Benchmark.'
  }
}

async function doAction(action: 'pause' | 'resume' | 'cancel' | 'retry') {
  error.value = ''
  try {
    if (action === 'cancel' && !(await confirmDialog({
      title: `Hủy phiên Benchmark ${bm.value?.code || ''}?`,
      message: 'Các lượt chưa chạy sẽ bị hủy. Kết quả đã hoàn tất vẫn được lưu và có thể tái sử dụng ở phiên sau.',
      confirmText: 'Hủy phiên',
      cancelText: 'Tiếp tục chạy',
      tone: 'danger',
    }))) return
    if (action === 'pause') bm.value = await v3Api.pauseBenchmark(runId.value)
    else if (action === 'resume') bm.value = await v3Api.resumeBenchmark(runId.value)
    else if (action === 'cancel') bm.value = await v3Api.cancelBenchmark(runId.value)
    else if (action === 'retry') bm.value = await v3Api.retryFailedBenchmark(runId.value)
    await load()
  } catch (e: any) {
    error.value = e?.message || 'Thao tác thất bại.'
  }
}

async function regenReport() {
  await v3Api.regenerateReport(runId.value)
  await load()
}

onMounted(load)
onUnmounted(() => {
  if (pollHandle) clearInterval(pollHandle)
})
</script>

<template>
  <div class="v3-page" v-if="bm">
    <BackButton :to="`/datasets/${bm.dataset_id}`" :label="`Quay lại bộ dữ liệu ${bm.dataset_name || ''}`" />
    <div class="v3-page-head">
      <div>
        <div style="display:flex; align-items:center; gap:10px;">
          <h1 class="v3-page-title" style="margin:0;">Benchmark {{ bm.code }}</h1>
          <span class="v3-badge" :class="benchmarkStatusBadge(bm.status)">
            {{ benchmarkStatusLabel(bm.status) }}
          </span>
        </div>
        <p class="v3-page-sub">
          Bộ dữ liệu: <strong>{{ bm.dataset_name }} ({{ bm.dataset_version }})</strong> • Hình thức: {{ bm.mode === 'replay' ? 'Phát lại thời gian thực (streaming mô phỏng)' : 'Xử lý file (Batch)' }} • Khởi tạo: {{ new Date(bm.created_at).toLocaleString('vi-VN') }}
        </p>
      </div>

      <div style="display:flex; gap:8px; flex-wrap:wrap;">
        <button v-if="isRunning" class="v3-btn" @click="doAction('pause')"><Pause :size="14" /> Tạm dừng</button>
        <button v-if="isPaused" class="v3-btn v3-btn-primary" @click="doAction('resume')"><Play :size="14" /> Tiếp tục</button>
        <button v-if="isRunning || isPaused" class="v3-btn v3-btn-danger" @click="doAction('cancel')"><Square :size="14" /> Hủy</button>
        <button v-if="bm.failed_items > 0 && !isRunning" class="v3-btn" @click="doAction('retry')"><RotateCcw :size="14" /> Retry {{ bm.failed_items }} lượt lỗi</button>
        <a :href="v3Api.reportHtmlUrl(bm.id, false)" target="_blank" class="v3-btn" style="text-decoration:none;"><ExternalLink :size="14" /> Xem HTML Report</a>
        <a :href="v3Api.reportHtmlUrl(bm.id, true)" class="v3-btn v3-btn-primary" style="text-decoration:none;"><Download :size="14" /> Tải HTML Report</a>
      </div>
    </div>

    <div v-if="error" class="v3-card" style="margin-bottom:12px; border-color:#fecaca; background:#fef2f2; color:#991b1b;">{{ error }}</div>

    <!-- Progress & Non-overlapping Counters (SCR-05.4) -->
    <div class="v3-card" style="margin-bottom:14px;">
      <div style="display:flex; justify-content:space-between; margin-bottom:6px; font-size:13px;">
        <strong>Tiến độ thực thi nền (tiếp tục chạy kể cả khi đóng trình duyệt)</strong>
        <strong>{{ bm.progress_pct }}%</strong>
      </div>
      <div class="v3-progress-track" style="height:10px; margin-bottom:12px;">
        <div class="v3-progress-fill" :style="{ width: `${bm.progress_pct}%` }"></div>
      </div>
      <div class="v3-grid-5">
        <div class="bd-stat"><span>Tổng lượt</span><strong>{{ bm.total_items }}</strong></div>
        <div class="bd-stat"><span>Tái sử dụng</span><strong style="color:#2563eb;">{{ bm.reused_items }}</strong></div>
        <div class="bd-stat"><span>Thành công mới</span><strong class="v3-green-val">{{ bm.success_items }}</strong></div>
        <div class="bd-stat"><span>Đang chạy / Chờ</span><strong>{{ bm.running_items }} / {{ bm.pending_items }}</strong></div>
        <div class="bd-stat"><span>Lỗi cuối cùng</span><strong style="color:#dc2626;">{{ bm.failed_items }}</strong></div>
      </div>
    </div>

    <!-- Result Tabs (SCR-05.5) -->
    <div class="v3-tabs">
      <button class="v3-tab" :class="{ active: activeTab === 'summary' }" @click="activeTab = 'summary'">
        <BarChart2 :size="14" /> Tổng hợp & Xếp hạng
      </button>
      <button class="v3-tab" :class="{ active: activeTab === 'items' }" @click="activeTab = 'items'">
        <ListMusic :size="14" /> Chi tiết từng audio ({{ bm.items.length }})
      </button>
      <button class="v3-tab" :class="{ active: activeTab === 'logs' }" @click="activeTab = 'logs'">
        <FileText :size="14" /> Môi trường & Xuất dữ liệu
      </button>
    </div>

    <!-- Tab 1: Summary Ranking -->
    <div v-if="activeTab === 'summary'" class="v3-card">
      <div v-if="bm.status === 'partial'" class="v3-card" style="margin-bottom:12px; background:#fffbeb; border-color:#fde68a; color:#92400e; font-size:13px;">
        <AlertTriangle :size="14" /> Phiên Benchmark hoàn tất một phần (Độ phủ: {{ bm.summary?.coverage_pct ?? 0 }}%). Chỉ xếp hạng chính thức trên tập mẫu tương đương.
      </div>
      <table v-if="bm.summary?.solutions?.length" class="v3-table bm-rank-table">
        <colgroup>
          <col style="width:48px;" /><col /><col style="width:120px;" /><col style="width:120px;" />
          <col style="width:120px;" /><col style="width:96px;" /><col style="width:120px;" /><col style="width:124px;" />
        </colgroup>
        <thead>
          <tr>
            <th class="v3-center">#</th>
            <th>Giải pháp</th>
            <th class="v3-num">WER tổng hợp</th>
            <th class="v3-num">CER tổng hợp</th>
            <th class="v3-num">Thời gian / 60s</th>
            <th class="v3-num">RTF TB</th>
            <th class="v3-num">Độ phủ</th>
            <th class="v3-num">Chi phí ước tính</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="s in rankedSolutions" :key="s.solution_key">
            <td class="v3-center" :title="s.rank ? '' : 'Không đủ mẫu tương đương để xếp hạng'">{{ s.rank ?? '—' }}</td>
            <td><strong>{{ s.solution_label }}</strong></td>
            <td class="v3-num v3-green-val">{{ s.wer != null ? `${s.wer}%` : '—' }}</td>
            <td class="v3-num">{{ s.cer != null ? `${s.cer}%` : '—' }}</td>
            <td class="v3-num">{{ s.time_per_60s != null ? `${s.time_per_60s}s` : '—' }}</td>
            <td class="v3-num">{{ s.avg_rtf != null ? `${s.avg_rtf}×` : '—' }}</td>
            <td class="v3-num">{{ s.valid }}/{{ s.total }} ({{ s.coverage_pct }}%)</td>
            <td class="v3-num">${{ (s.est_cost_usd || 0).toFixed(4) }}</td>
          </tr>
        </tbody>
      </table>
      <div v-else class="v3-empty"><p>Đang tổng hợp kết quả Benchmark...</p></div>
    </div>

    <!-- Tab 2: Detailed Items with Alignment -->
    <div v-else-if="activeTab === 'items'" class="v3-card">
      <div class="v3-filter-bar" style="margin-bottom:12px;">
        <input v-model="itemSearch" class="v3-input" placeholder="Tìm tên file hoặc giải pháp..." style="width:260px;" />
        <select v-model="itemStatusFilter" class="v3-select">
          <option value="all">Tất cả trạng thái</option>
          <option value="success">Thành công mới</option>
          <option value="reused">Tái sử dụng</option>
          <option value="failed">Lỗi</option>
          <option value="pending">Đang chờ</option>
        </select>
      </div>
      <table class="v3-table">
        <thead>
          <tr><th>Audio</th><th>Giải pháp</th><th>Trạng thái</th><th class="v3-num">WER</th><th class="v3-num">RTF</th><th>Đối chiếu văn bản chuẩn</th></tr>
        </thead>
        <tbody>
          <tr v-for="it in filteredItems" :key="it.id">
            <td><strong>{{ it.filename }}</strong></td>
            <td>{{ it.solution_label }}</td>
            <td><span class="v3-badge" :class="it.status === 'success' || it.status === 'reused' ? 'v3-badge-green' : it.status === 'failed' ? 'v3-badge-red' : 'v3-badge-gray'">{{ itemStatusLabel(it.status) }}</span></td>
            <td class="v3-num v3-green-val">{{ it.wer != null ? `${it.wer}%` : '—' }}</td>
            <td class="v3-num">{{ it.rtf != null ? `${it.rtf}×` : '—' }}</td>
            <td style="max-width:460px;">
              <InlineDiffView v-if="it.alignment?.length" :alignment="it.alignment" :fallback-text="it.processed_text || it.raw_text" />
              <span v-else-if="it.error_message" style="color:var(--v3-red); font-size:12.5px;">{{ it.error_message }}</span>
              <span v-else style="color:var(--v3-text-muted);">—</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Tab 3: Environment & Exports -->
    <div v-else class="v3-card">
      <div style="display:flex; gap:10px; margin-bottom:14px; flex-wrap:wrap;">
        <button class="v3-btn" @click="regenReport"><RefreshCw :size="14" /> Tạo lại HTML Report từ snapshot</button>
        <a :href="v3Api.benchmarkExportCsvUrl(bm.id)" class="v3-btn" style="text-decoration:none;"><Download :size="14" /> Xuất CSV</a>
        <a :href="v3Api.benchmarkExportJsonUrl(bm.id)" class="v3-btn" style="text-decoration:none;"><Download :size="14" /> Xuất JSON</a>
      </div>
      <h4 style="margin:0 0 8px;">Thông tin môi trường thực thi</h4>
      <pre style="background:#f8fafc; padding:12px; border:1px solid var(--v3-border); border-radius:4px; font-size:12.5px;">{{ JSON.stringify(bm.env, null, 2) }}</pre>
    </div>
  </div>
</template>

<style scoped>
.bd-stat { display: flex; flex-direction: column; padding: 8px 12px; background: var(--v3-surface-subtle); border: 1px solid var(--v3-border); border-radius: 4px; }
.bd-stat span { font-size: 12px; color: var(--v3-text-muted); }
.bd-stat strong { font-size: 18px; }
</style>
