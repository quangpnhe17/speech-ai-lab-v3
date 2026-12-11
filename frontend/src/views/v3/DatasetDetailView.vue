<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Play, Edit3, Copy, Layers, ListMusic, Gauge, History,
  Headphones, Clock, CheckCircle2, Calendar, Upload, FileSpreadsheet,
  Download, Trash2, BarChart2, Eye, X
} from 'lucide-vue-next'
import { v3Api } from '../../api/v3'
import { benchmarkStatusBadge, benchmarkStatusLabel } from '../../utils/status'
import { confirmDialog } from '../../composables/useConfirm'
import BackButton from '../../components/v3/BackButton.vue'
import AudioPlayButton from '../../components/v3/AudioPlayButton.vue'
import { useAudioPlayer } from '../../composables/useAudioPlayer'
import EChart from '../../components/EChart.vue'

const route = useRoute()
const player = useAudioPlayer()
const router = useRouter()
const datasetId = computed(() => String(route.params.id))

const activeTab = ref<'overview' | 'audio' | 'benchmarks' | 'history'>('overview')
const ds = ref<any | null>(null)
const loading = ref(false)
const error = ref('')
const sampleSearch = ref('')
const selectedSampleDetail = ref<any | null>(null)
const showEditModal = ref(false)
const editForm = ref({ name: '', description: '', purpose: '', source_label: '', tagsText: '' })
const showAddSampleModal = ref(false)
const repoAudios = ref<any[]>([])
const pickSampleIds = ref<string[]>([])

const filteredSamples = computed(() => {
  const q = sampleSearch.value.trim().toLowerCase()
  return (ds.value?.samples || []).filter((s: any) => !q || s.filename.toLowerCase().includes(q) || (s.ref_text || '').toLowerCase().includes(q))
})

const donutOption = computed(() => {
  const dist = ds.value?.content_distribution || []
  const colors = ['#16a34a', '#2563eb', '#eab308', '#8b5cf6', '#94a3b8']
  return {
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    series: [{
      type: 'pie',
      radius: ['58%', '82%'],
      avoidLabelOverlap: false,
      label: { show: false },
      data: dist.map((d: any, i: number) => ({
        name: contentLabel(d.key),
        value: d.count,
        itemStyle: { color: colors[i % colors.length] },
      })),
    }],
  }
})

function contentLabel(k: string) {
  return ({ read_speech: 'Đọc văn bản', conversation: 'Hội thoại', lecture: 'Bài giảng', meeting: 'Cuộc họp', unknown: 'Khác' } as Record<string, string>)[k] || k
}

function accentLabel(k: string) {
  return ({ north: 'Miền Bắc', central: 'Miền Trung', south: 'Miền Nam', unknown: 'Chưa xác định' } as Record<string, string>)[k] || k
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    ds.value = await v3Api.getDataset(datasetId.value)
  } catch (e: any) {
    error.value = e?.message || 'Không tải được chi tiết bộ dữ liệu.'
  } finally {
    loading.value = false
  }
}

function openEdit() {
  if (!ds.value) return
  editForm.value = {
    name: ds.value.name,
    description: ds.value.description,
    purpose: ds.value.purpose,
    source_label: ds.value.source_label,
    tagsText: (ds.value.tags || []).join(', '),
  }
  showEditModal.value = true
}

async function saveEdit() {
  try {
    const tags = editForm.value.tagsText.split(',').map((s) => s.trim()).filter(Boolean)
    await v3Api.updateDataset(ds.value.id, {
      name: editForm.value.name,
      description: editForm.value.description,
      purpose: editForm.value.purpose,
      source_label: editForm.value.source_label,
      tags,
    })
    showEditModal.value = false
    await load()
  } catch (e: any) {
    error.value = e?.message || 'Lỗi cập nhật bộ dữ liệu.'
  }
}

async function openAddSamples() {
  const res = await v3Api.listAudio({ evaluated_only: true })
  const existing = new Set((ds.value?.samples || []).map((s: any) => s.id))
  repoAudios.value = (res.items || []).filter((a: any) => !existing.has(a.id))
  pickSampleIds.value = []
  showAddSampleModal.value = true
}

async function confirmAddSamples() {
  if (!pickSampleIds.value.length) return
  try {
    await v3Api.modifyDatasetSamples(ds.value.id, { add_ids: pickSampleIds.value })
    showAddSampleModal.value = false
    await load()
  } catch (e: any) {
    error.value = e?.message || 'Không thể thêm mẫu.'
  }
}

async function removeSample(sampleId: string) {
  const s = (ds.value?.samples || []).find((x: any) => x.id === sampleId)
  if (!(await confirmDialog({
    title: 'Loại mẫu khỏi bộ dữ liệu?',
    message: `"${s?.filename || sampleId}" sẽ không còn trong phiên bản mới của bộ dữ liệu. File âm thanh gốc và các phiên bản cũ vẫn được giữ nguyên.`,
    confirmText: 'Loại mẫu',
    tone: 'danger',
  }))) return
  await v3Api.modifyDatasetSamples(ds.value.id, { remove_ids: [sampleId] })
  await load()
}

async function openSampleDetail(sampleId: string) {
  selectedSampleDetail.value = await v3Api.getAudioDetail(sampleId)
}

async function handleClone() {
  const cloned = await v3Api.cloneDataset(ds.value.id)
  router.push(`/datasets/${cloned.id}`)
}

async function handleDelete() {
  if (!(await confirmDialog({
    title: `Lưu trữ bộ dữ liệu "${ds.value.name}"?`,
    message: 'Bộ dữ liệu sẽ bị ẩn khỏi danh sách. File âm thanh, văn bản chuẩn và các phiên Benchmark lịch sử vẫn được bảo toàn.',
    confirmText: 'Lưu trữ',
    tone: 'danger',
  }))) return
  await v3Api.deleteDataset(ds.value.id)
  router.push('/datasets')
}

function formatDuration(sec: number) {
  if (!sec) return '0 phút'
  return sec >= 3600 ? `${(sec / 3600).toFixed(1)} giờ` : `${(sec / 60).toFixed(1)} phút`
}

function formatDate(iso: string) {
  return iso ? new Date(iso).toLocaleDateString('vi-VN') : '—'
}

onMounted(load)
</script>

<template>
  <div class="v3-page" v-if="ds">
    <BackButton to="/datasets" label="Quay lại danh sách bộ dữ liệu" />
    <!-- Header matching mockup 849fc69a -->
    <div class="v3-page-head">
      <div style="display:flex; align-items:center; gap:12px;">
        <div class="dd-icon"><Layers :size="22" /></div>
        <div>
          <div style="display:flex; align-items:center; gap:8px;">
            <h1 class="v3-page-title" style="margin:0;">{{ ds.name }}</h1>
            <span class="v3-badge v3-badge-green">{{ ds.current_version }}</span>
            <span v-if="ds.is_standard" class="v3-badge v3-badge-green">Chuẩn</span>
          </div>
          <p class="v3-page-sub">{{ ds.description || 'Bộ dữ liệu tổng hợp dùng cho Benchmark, đã xác minh văn bản.' }}</p>
        </div>
      </div>
      <div style="display:flex; gap:8px;">
        <button class="v3-btn v3-btn-primary" :disabled="ds.audio_count === 0" @click="router.push(`/datasets/${ds.id}/benchmark`)">
          <Play :size="14" /> Chạy Benchmark
        </button>
        <button class="v3-btn" @click="openEdit"><Edit3 :size="14" /> Cập nhật</button>
        <button class="v3-btn" @click="handleClone"><Copy :size="14" /> Sao chép</button>
      </div>
    </div>

    <!-- 4 Tabs (SCR-04.1 / 04.2 / 04.4 / 04.5) -->
    <div class="v3-tabs">
      <button class="v3-tab" :class="{ active: activeTab === 'overview' }" @click="activeTab = 'overview'">
        <Layers :size="14" /> Tổng quan
      </button>
      <button class="v3-tab" :class="{ active: activeTab === 'audio' }" @click="activeTab = 'audio'">
        <ListMusic :size="14" /> Danh sách âm thanh ({{ ds.audio_count }})
      </button>
      <button class="v3-tab" :class="{ active: activeTab === 'benchmarks' }" @click="activeTab = 'benchmarks'">
        <Gauge :size="14" /> Phiên Benchmark ({{ ds.benchmarks.length }})
      </button>
      <button class="v3-tab" :class="{ active: activeTab === 'history' }" @click="activeTab = 'history'">
        <History :size="14" /> Lịch sử thay đổi
      </button>
    </div>

    <div v-if="error" class="v3-card" style="margin-bottom:12px; border-color:#fecaca; background:#fef2f2; color:#991b1b;">{{ error }}</div>

    <!-- ==================== TAB 1: OVERVIEW (SCR-04.1) ==================== -->
    <div v-if="activeTab === 'overview'" class="dd-layout">
      <div class="dd-main">
        <!-- 4 KPI Cards -->
        <div class="v3-grid-4" style="margin-bottom:14px;">
          <div class="v3-card dd-kpi">
            <Headphones :size="20" color="#16794c" />
            <div><div class="dd-kpi-v">{{ ds.audio_count }}</div><div class="dd-kpi-l">Audio</div></div>
          </div>
          <div class="v3-card dd-kpi">
            <Clock :size="20" color="#475569" />
            <div><div class="dd-kpi-v">{{ formatDuration(ds.total_duration_s) }}</div><div class="dd-kpi-l">Thời lượng</div></div>
          </div>
          <div class="v3-card dd-kpi">
            <CheckCircle2 :size="20" color="#16a34a" />
            <div><div class="dd-kpi-v">{{ ds.verified_pct }}%</div><div class="dd-kpi-l">Đã xác minh</div></div>
          </div>
          <div class="v3-card dd-kpi">
            <Calendar :size="20" color="#475569" />
            <div><div class="dd-kpi-v">{{ formatDate(ds.updated_at) }}</div><div class="dd-kpi-l">Cập nhật</div></div>
          </div>
        </div>

        <!-- Distributions -->
        <div class="v3-grid-2" style="margin-bottom:14px;">
          <div class="v3-card">
            <h3 class="v3-card-title" style="margin-bottom:10px;">Phân bố theo loại nội dung</h3>
            <div style="display:grid; grid-template-columns: 150px 1fr; gap:12px; align-items:center;">
              <div style="height:150px; position:relative;">
                <EChart v-if="ds.content_distribution.length" :option="donutOption" style="height:150px;" />
              </div>
              <div style="display:flex; flex-direction:column; gap:6px; font-size:13px;">
                <div v-for="c in ds.content_distribution" :key="c.key" style="display:flex; justify-content:space-between;">
                  <span>{{ contentLabel(c.key) }}</span>
                  <strong>{{ ds.audio_count ? Math.round((c.count / ds.audio_count) * 100) : 0 }}% ({{ c.count }})</strong>
                </div>
              </div>
            </div>
          </div>

          <div class="v3-card">
            <h3 class="v3-card-title" style="margin-bottom:12px;">Phân bố theo vùng giọng nói</h3>
            <div style="display:flex; flex-direction:column; gap:12px;">
              <div v-for="a in ds.accent_distribution" :key="a.key" style="display:flex; align-items:center; gap:10px; font-size:13px;">
                <span style="width:92px;">{{ accentLabel(a.key) }}</span>
                <div class="v3-progress-track" style="flex:1;">
                  <div class="v3-progress-fill" :style="{ width: `${ds.audio_count ? (a.count / ds.audio_count) * 100 : 0}%` }"></div>
                </div>
                <strong style="width:86px; text-align:right;">{{ ds.audio_count ? Math.round((a.count / ds.audio_count) * 100) : 0 }}% ({{ a.count }})</strong>
              </div>
            </div>
          </div>
        </div>

        <!-- Details + Notes -->
        <div class="v3-grid-2">
          <div class="v3-card">
            <h3 class="v3-card-title" style="margin-bottom:10px;">Thông tin chi tiết</h3>
            <table class="v3-table">
              <tbody>
                <tr><td>Ngôn ngữ</td><td><strong>Tiếng Việt</strong></td></tr>
                <tr><td>Định dạng</td><td><strong>{{ ds.formats.join(', ') || 'WAV' }} ({{ ds.sample_rates.map((r: number) => `${r/1000} kHz`).join(', ') || '16 kHz' }})</strong></td></tr>
                <tr><td>Văn bản chuẩn</td><td><strong>Đã xác minh ({{ ds.verified_pct }}%)</strong></td></tr>
                <tr><td>Nguồn dữ liệu</td><td><strong>{{ ds.source_label || 'Nội bộ Trí Đức' }}</strong></td></tr>
              </tbody>
            </table>
          </div>

          <div class="v3-card">
            <div class="v3-card-head">
              <h3 class="v3-card-title">Ghi chú</h3>
              <button class="v3-btn v3-btn-sm" @click="openEdit"><Edit3 :size="12" /> Sửa</button>
            </div>
            <p style="font-size:13px; color:var(--v3-text-secondary); margin:0 0 12px;">{{ ds.purpose || ds.description || 'Bộ dữ liệu chuẩn phục vụ đánh giá độ chính xác và tốc độ nhận diện tiếng Việt.' }}</p>
            <div style="display:flex; gap:6px; flex-wrap:wrap;">
              <span v-for="t in ds.tags" :key="t" class="v3-badge v3-badge-gray">#{{ t }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- Right Sidebar Column (matching mockup 849fc69a) -->
      <div class="dd-side">
        <div class="v3-card" style="margin-bottom:14px;">
          <h3 class="v3-card-title" style="margin-bottom:10px;">Phiên Benchmark gần nhất</h3>
          <template v-if="ds.benchmarks.length">
            <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:6px;">
              <strong>{{ ds.benchmarks[0].code }}</strong>
              <span class="v3-badge" :class="benchmarkStatusBadge(ds.benchmarks[0].status)">{{ benchmarkStatusLabel(ds.benchmarks[0].status) }}</span>
            </div>
            <div style="font-size:12.5px; color:var(--v3-text-secondary); margin-bottom:10px;">
              {{ formatDate(ds.benchmarks[0].created_at) }} • {{ ds.benchmarks[0].model_count }} mô hình • {{ ds.benchmarks[0].solution_count }} cấu hình
              <div v-if="ds.benchmarks[0].best_wer != null" style="margin-top:4px;">
                WER tốt nhất: <strong class="v3-green-val">{{ ds.benchmarks[0].best_wer }}%</strong> ({{ ds.benchmarks[0].best_solution }})
              </div>
            </div>
            <div style="display:flex; gap:8px;">
              <button class="v3-btn v3-btn-sm" style="flex:1;" @click="router.push(`/benchmarks/${ds.benchmarks[0].id}`)"><BarChart2 :size="13" /> Xem kết quả</button>
              <a :href="v3Api.reportHtmlUrl(ds.benchmarks[0].id, true)" class="v3-btn v3-btn-sm" style="flex:1; text-decoration:none;"><Download :size="13" /> Tải báo cáo</a>
            </div>
          </template>
          <div v-else style="font-size:13px; color:var(--v3-text-muted);">Chưa có phiên Benchmark nào trên bộ dữ liệu này.</div>
        </div>

        <div class="v3-card">
          <h3 class="v3-card-title" style="margin-bottom:10px;">Thao tác nhanh</h3>
          <div style="display:flex; flex-direction:column; gap:8px;">
            <button class="v3-btn" style="justify-content:flex-start;" @click="openAddSamples"><Upload :size="14" /> Thêm âm thanh vào bộ dữ liệu</button>
            <a :href="v3Api.datasetExportCsvUrl(ds.id)" class="v3-btn" style="justify-content:flex-start; text-decoration:none;"><FileSpreadsheet :size="14" /> Xuất danh sách audio (CSV)</a>
            <a :href="v3Api.datasetExportZipUrl(ds.id)" class="v3-btn" style="justify-content:flex-start; text-decoration:none;"><Download :size="14" /> Tải xuống bộ dữ liệu (ZIP)</a>
            <button class="v3-btn v3-btn-danger" style="justify-content:flex-start;" @click="handleDelete"><Trash2 :size="14" /> Xóa bộ dữ liệu</button>
          </div>
        </div>
      </div>
    </div>

    <!-- ==================== TAB 2: AUDIO LIST (SCR-04.2) ==================== -->
    <div v-else-if="activeTab === 'audio'" class="v3-card">
      <div class="v3-card-head">
        <input v-model="sampleSearch" class="v3-input" placeholder="Tìm theo tên file hoặc văn bản chuẩn..." style="width:300px;" />
        <button class="v3-btn v3-btn-primary v3-btn-sm" @click="openAddSamples"><Upload :size="13" /> Thêm mẫu đã đánh giá</button>
      </div>
      <table class="v3-table">
        <thead>
          <tr><th style="width:44px;">Nghe</th><th>Tên file</th><th class="v3-num">Thời lượng</th><th>Loại</th><th>Vùng giọng</th><th>Văn bản chuẩn</th><th>Thao tác</th></tr>
        </thead>
        <tbody>
          <tr v-for="s in filteredSamples" :key="s.id" :class="{ 'row-playing': player.isCurrent(s.id) }">
            <td><AudioPlayButton :id="s.id" :url="v3Api.audioStreamUrl(s.id)" :label="s.filename" /></td>
            <td><strong>{{ s.filename }}</strong></td>
            <td class="v3-num">{{ (s.duration_s || 0).toFixed(1) }}s</td>
            <td>{{ contentLabel(s.content_type) }}</td>
            <td>{{ accentLabel(s.accent) }}</td>
            <td style="max-width:360px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">{{ s.ref_text || '—' }}</td>
            <td style="display:flex; gap:6px;">
              <button class="v3-btn v3-btn-sm" @click="openSampleDetail(s.id)"><Eye :size="12" /> Chi tiết</button>
              <button class="v3-btn v3-btn-sm v3-btn-danger" @click="removeSample(s.id)">Loại</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- ==================== TAB 3: BENCHMARK RUNS (SCR-04.4) ==================== -->
    <div v-else-if="activeTab === 'benchmarks'" class="v3-card">
      <table v-if="ds.benchmarks.length" class="v3-table">
        <thead>
          <tr><th>Mã phiên</th><th>Phiên bản DS</th><th>Mô hình / Cấu hình</th><th class="v3-num">Tiến độ</th><th class="v3-num">WER tốt nhất</th><th>Trạng thái</th><th>Thao tác</th></tr>
        </thead>
        <tbody>
          <tr v-for="b in ds.benchmarks" :key="b.id">
            <td><strong>{{ b.code }}</strong></td>
            <td>{{ b.dataset_version }}</td>
            <td>{{ b.model_count }} mô hình • {{ b.solution_count }} cấu hình</td>
            <td class="v3-num">{{ b.progress_pct }}%</td>
            <td class="v3-num v3-green-val">{{ b.best_wer != null ? `${b.best_wer}%` : '—' }}</td>
            <td><span class="v3-badge" :class="benchmarkStatusBadge(b.status)">{{ benchmarkStatusLabel(b.status) }}</span></td>
            <td style="display:flex; gap:6px;">
              <button class="v3-btn v3-btn-sm" @click="router.push(`/benchmarks/${b.id}`)">Xem</button>
              <a :href="v3Api.reportHtmlUrl(b.id, true)" class="v3-btn v3-btn-sm" style="text-decoration:none;">HTML Report</a>
            </td>
          </tr>
        </tbody>
      </table>
      <div v-else class="v3-empty"><p>Chưa có phiên Benchmark nào.</p></div>
    </div>

    <!-- ==================== TAB 4: VERSION HISTORY (SCR-04.5) ==================== -->
    <div v-else class="v3-card">
      <table class="v3-table">
        <thead><tr><th>Phiên bản</th><th>Thời gian</th><th>Thay đổi</th><th>Ghi chú</th></tr></thead>
        <tbody>
          <tr v-for="v in ds.versions" :key="v.id">
            <td><span class="v3-badge v3-badge-green">{{ v.version }}</span></td>
            <td>{{ new Date(v.created_at).toLocaleString('vi-VN') }}</td>
            <td>+{{ v.changes?.added || 0 }} / -{{ v.changes?.removed || 0 }} mẫu</td>
            <td>{{ v.notes }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Sample Detail Modal (SCR-04.3) -->
    <div v-if="selectedSampleDetail" class="v3-modal-backdrop" @click.self="selectedSampleDetail = null">
      <div class="v3-modal v3-modal-lg">
        <div class="v3-modal-head">
          <h3>Chi tiết âm thanh: {{ selectedSampleDetail.filename }}</h3>
          <button class="v3-btn v3-btn-sm" @click="selectedSampleDetail = null"><X :size="14" /></button>
        </div>
        <div class="v3-modal-body" style="display:flex; flex-direction:column; gap:12px;">
          <audio controls :src="v3Api.audioStreamUrl(selectedSampleDetail.id)" style="width:100%;" @play="player.close()"></audio>
          <div class="v3-card" style="background:var(--v3-surface-subtle);">
            <strong>Văn bản chuẩn (v{{ selectedSampleDetail.active_reference?.version || '—' }}):</strong>
            <p style="margin:6px 0 0;">{{ selectedSampleDetail.active_reference?.text || 'Chưa có' }}</p>
          </div>
          <div v-if="selectedSampleDetail.runs.length">
            <strong>Lịch sử nhận diện ({{ selectedSampleDetail.runs.length }} lượt):</strong>
            <table class="v3-table" style="margin-top:6px;">
              <thead><tr><th>Giải pháp</th><th class="v3-num">WER</th><th class="v3-num">RTF</th><th>Kết quả</th></tr></thead>
              <tbody>
                <tr v-for="r in selectedSampleDetail.runs" :key="r.id">
                  <td>{{ r.solution_label }}</td>
                  <td class="v3-num v3-green-val">{{ r.evaluation?.wer != null ? `${r.evaluation.wer}%` : '—' }}</td>
                  <td class="v3-num">{{ r.rtf != null ? `${r.rtf}×` : '—' }}</td>
                  <td>{{ r.processed_text || r.raw_text }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>

    <!-- Edit Dataset Modal -->
    <div v-if="showEditModal" class="v3-modal-backdrop" @click.self="showEditModal = false">
      <div class="v3-modal">
        <div class="v3-modal-head"><h3>Cập nhật bộ dữ liệu</h3><button class="v3-btn v3-btn-sm" @click="showEditModal = false"><X :size="14" /></button></div>
        <div class="v3-modal-body" style="display:flex; flex-direction:column; gap:10px;">
          <input v-model="editForm.name" class="v3-input" placeholder="Tên bộ dữ liệu" />
          <input v-model="editForm.description" class="v3-input" placeholder="Mô tả" />
          <input v-model="editForm.purpose" class="v3-input" placeholder="Ghi chú / Mục đích" />
          <input v-model="editForm.tagsText" class="v3-input" placeholder="Nhãn (phân cách bởi dấu phẩy)" />
        </div>
        <div class="v3-modal-foot">
          <button class="v3-btn" @click="showEditModal = false">Hủy</button>
          <button class="v3-btn v3-btn-primary" @click="saveEdit">Lưu</button>
        </div>
      </div>
    </div>

    <!-- Add Evaluated Samples Modal -->
    <div v-if="showAddSampleModal" class="v3-modal-backdrop" @click.self="showAddSampleModal = false">
      <div class="v3-modal v3-modal-lg">
        <div class="v3-modal-head"><h3>Thêm mẫu đã đánh giá vào {{ ds.name }}</h3><button class="v3-btn v3-btn-sm" @click="showAddSampleModal = false"><X :size="14" /></button></div>
        <div class="v3-modal-body">
          <table v-if="repoAudios.length" class="v3-table">
            <thead><tr><th></th><th>Tên file</th><th class="v3-num">Thời lượng</th><th>Văn bản chuẩn</th></tr></thead>
            <tbody>
              <tr v-for="a in repoAudios" :key="a.id">
                <td><input type="checkbox" :value="a.id" v-model="pickSampleIds" /></td>
                <td>{{ a.filename }}</td>
                <td class="v3-num">{{ (a.duration_s || 0).toFixed(1) }}s</td>
                <td>{{ a.ref_text }}</td>
              </tr>
            </tbody>
          </table>
          <div v-else class="v3-empty"><p>Không còn mẫu đã đánh giá mới nào ngoài bộ dữ liệu này.</p></div>
        </div>
        <div class="v3-modal-foot">
          <button class="v3-btn" @click="showAddSampleModal = false">Hủy</button>
          <button class="v3-btn v3-btn-primary" :disabled="!pickSampleIds.length" @click="confirmAddSamples">Thêm ({{ pickSampleIds.length }})</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.dd-icon { width: 42px; height: 42px; border-radius: 6px; background: var(--v3-green-soft); color: var(--v3-green); display: flex; align-items: center; justify-content: center; }
.dd-layout { display: grid; grid-template-columns: 1fr 300px; gap: 16px; align-items: start; }
.dd-kpi { display: flex; align-items: center; gap: 12px; padding: 14px; }
.dd-kpi-v { font-size: 20px; font-weight: 700; color: var(--v3-text); line-height: 1.2; }
.dd-kpi-l { font-size: 12px; color: var(--v3-text-muted); }
@media (max-width: 1050px) { .dd-layout { grid-template-columns: 1fr; } }
</style>
