<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Mic, Gauge, Search, Eye, Download, RotateCcw } from 'lucide-vue-next'
import { v3Api } from '../../api/v3'
import { benchmarkStatusBadge, benchmarkStatusLabel } from '../../utils/status'

const route = useRoute()
const router = useRouter()
const activeTab = ref<'experiments' | 'benchmarks'>(route.query.tab === 'benchmarks' ? 'benchmarks' : 'experiments')
const search = ref('')
const statusFilter = ref('all')
const experiments = ref<any[]>([])
const benchmarks = ref<any[]>([])
const loading = ref(false)

async function load() {
  loading.value = true
  try {
    const [eRes, bRes] = await Promise.all([
      v3Api.listExperiments({ search: search.value, status: statusFilter.value }),
      v3Api.listBenchmarks({ search: search.value, status: statusFilter.value }),
    ])
    experiments.value = eRes.items || []
    benchmarks.value = bRes.items || []
  } finally {
    loading.value = false
  }
}

async function retryBm(id: string) {
  await v3Api.retryFailedBenchmark(id)
  router.push(`/benchmarks/${id}`)
}

function fmtDate(iso: string) {
  return iso ? new Date(iso).toLocaleString('vi-VN') : '—'
}

onMounted(load)
</script>

<template>
  <div class="v3-page">
    <div class="v3-page-head">
      <div>
        <h1 class="v3-page-title">Lịch sử thử nghiệm</h1>
        <p class="v3-page-sub">Tra cứu toàn bộ phiên thử nghiệm nhận diện và phiên Benchmark đã thực hiện, không ghi đè lịch sử.</p>
      </div>
    </div>

    <div class="v3-tabs">
      <button class="v3-tab" :class="{ active: activeTab === 'experiments' }" @click="activeTab = 'experiments'">
        <Mic :size="15" /> Thử nghiệm nhận diện ({{ experiments.length }})
      </button>
      <button class="v3-tab" :class="{ active: activeTab === 'benchmarks' }" @click="activeTab = 'benchmarks'">
        <Gauge :size="15" /> Benchmark ({{ benchmarks.length }})
      </button>
    </div>

    <div class="v3-filter-bar">
      <div style="position:relative; flex:1; max-width:320px;">
        <Search :size="14" style="position:absolute; left:10px; top:9px; color:var(--v3-text-muted);" />
        <input v-model="search" class="v3-input" placeholder="Tìm theo mã phiên, tên file, bộ dữ liệu..." style="width:100%; padding-left:30px;" @input="load" />
      </div>
      <select v-model="statusFilter" class="v3-select" @change="load">
        <option value="all">Trạng thái: Tất cả</option>
        <option value="completed">Hoàn tất</option>
        <option value="running">Đang chạy</option>
        <option value="partial">Hoàn tất một phần</option>
        <option value="failed">Thất bại</option>
      </select>
    </div>

    <div v-if="activeTab === 'experiments'" class="v3-card">
      <table v-if="experiments.length" class="v3-table">
        <thead>
          <tr>
            <th>Mã phiên</th>
            <th>Thời gian</th>
            <th>Nguồn âm thanh</th>
            <th>Chế độ</th>
            <th>Giải pháp</th>
            <th>Đánh giá</th>
            <th class="v3-num">WER tốt nhất</th>
            <th>Thao tác</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="e in experiments" :key="e.id">
            <td><strong>{{ e.code }}</strong></td>
            <td style="font-size:12px;">{{ fmtDate(e.created_at) }}</td>
            <td>{{ e.filename || '—' }}</td>
            <td><span class="v3-badge v3-badge-gray">{{ e.mode }}</span></td>
            <td>{{ (e.models_summary || []).join(', ') || `${e.run_count} lượt` }}</td>
            <td>
              <span class="v3-badge" :class="e.eval_status === 'evaluated' ? 'v3-badge-green' : 'v3-badge-amber'">
                {{ e.eval_status === 'evaluated' ? 'Đã đánh giá' : 'Chưa đánh giá' }}
              </span>
            </td>
            <td class="v3-num v3-green-val">{{ e.best_wer != null ? `${e.best_wer}%` : '—' }}</td>
            <td>
              <button class="v3-btn v3-btn-sm" @click="router.push(`/experiments?session=${e.id}`)">
                <Eye :size="12" /> Mở lại
              </button>
            </td>
          </tr>
        </tbody>
      </table>
      <div v-else class="v3-empty">
        <h4>Chưa có lịch sử thử nghiệm nhận diện</h4>
        <p>Thực hiện ghi âm hoặc tải file ở mục Thử nghiệm nhận diện để lưu phiên tại đây.</p>
      </div>
    </div>

    <div v-else class="v3-card">
      <table v-if="benchmarks.length" class="v3-table">
        <thead>
          <tr>
            <th>Mã phiên</th>
            <th>Thời gian</th>
            <th>Bộ dữ liệu</th>
            <th>Mô hình / Giải pháp</th>
            <th class="v3-num">Tiến độ</th>
            <th class="v3-num">WER tốt nhất</th>
            <th>Trạng thái</th>
            <th>Thao tác</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="b in benchmarks" :key="b.id">
            <td><strong>{{ b.code }}</strong></td>
            <td style="font-size:12px;">{{ fmtDate(b.created_at) }}</td>
            <td>{{ b.dataset_name }} ({{ b.dataset_version }})</td>
            <td>{{ b.model_count }} mô hình • {{ b.solution_count }} cấu hình</td>
            <td class="v3-num">{{ b.progress_pct }}% ({{ b.reused_items }} tái dùng)</td>
            <td class="v3-num v3-green-val">{{ b.best_wer != null ? `${b.best_wer}%` : '—' }}</td>
            <td><span class="v3-badge" :class="benchmarkStatusBadge(b.status)">{{ benchmarkStatusLabel(b.status) }}</span></td>
            <td style="display:flex; gap:6px;">
              <button class="v3-btn v3-btn-sm" @click="router.push(`/benchmarks/${b.id}`)"><Eye :size="12" /> Xem</button>
              <button v-if="b.failed_items > 0" class="v3-btn v3-btn-sm" @click="retryBm(b.id)"><RotateCcw :size="12" /> Retry lỗi</button>
              <a :href="v3Api.reportHtmlUrl(b.id, true)" class="v3-btn v3-btn-sm" style="text-decoration:none;"><Download :size="12" /> HTML</a>
            </td>
          </tr>
        </tbody>
      </table>
      <div v-else class="v3-empty">
        <h4>Chưa có phiên Benchmark nào</h4>
        <p>Khởi tạo Benchmark từ một Bộ dữ liệu đã xác minh.</p>
      </div>
    </div>
  </div>
</template>
