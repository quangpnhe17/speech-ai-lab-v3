<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  Database, AudioWaveform, CheckCircle2, Trophy, Search, Plus,
  Eye, Play, LayoutGrid, List, Folder, Clock, Calendar, Layers, X, Copy, Trash2
} from 'lucide-vue-next'
import { v3Api } from '../../api/v3'
import { benchmarkStatusBadge, benchmarkStatusLabel } from '../../utils/status'
import { confirmDialog } from '../../composables/useConfirm'
import AudioPlayButton from '../../components/v3/AudioPlayButton.vue'
import { useAudioPlayer } from '../../composables/useAudioPlayer'

const router = useRouter()
const player = useAudioPlayer()
const activeTab = ref<'datasets' | 'repo'>('datasets')
const viewMode = ref<'grid' | 'list'>('grid')
const search = ref('')
const statusFilter = ref('all')
const contentFilter = ref('all')
const loading = ref(false)
const error = ref('')

const kpis = ref<any>({ total_datasets: 0, unique_audio_count: 0, unique_duration_hours: 0, verified_audio_count: 0, latest_benchmark: null })
const datasets = ref<any[]>([])
const recentBenchmarks = ref<any[]>([])
const evaluatedAudios = ref<any[]>([])
const selectedAudioIds = ref<string[]>([])
const repoSearch = ref('')

// Create Dataset Modal
const showCreateModal = ref(false)
const createForm = ref({ name: '', description: '', purpose: '', source_label: 'Nội bộ Trí Đức', tagsText: '' })
const showAddRepoToDsModal = ref(false)
const addTargetDsId = ref('')

const filteredAudios = computed(() => {
  const q = repoSearch.value.trim().toLowerCase()
  return evaluatedAudios.value.filter((a) => !q || a.filename.toLowerCase().includes(q))
})

async function loadAll() {
  loading.value = true
  error.value = ''
  try {
    const [dRes, aRes] = await Promise.all([
      v3Api.listDatasets({ search: search.value, status: statusFilter.value, content_type: contentFilter.value }),
      v3Api.listAudio({ evaluated_only: true }),
    ])
    kpis.value = dRes.kpis
    datasets.value = dRes.items || []
    recentBenchmarks.value = dRes.recent_benchmarks || []
    evaluatedAudios.value = aRes.items || []
    if (datasets.value.length && !addTargetDsId.value) addTargetDsId.value = datasets.value[0].id
  } catch (e: any) {
    error.value = e?.message || 'Không tải được danh sách bộ dữ liệu.'
  } finally {
    loading.value = false
  }
}

async function submitCreateDataset() {
  if (!createForm.value.name.trim()) return
  try {
    const tags = createForm.value.tagsText.split(',').map((s) => s.trim()).filter(Boolean)
    const created = await v3Api.createDataset({
      name: createForm.value.name.trim(),
      description: createForm.value.description.trim(),
      purpose: createForm.value.purpose.trim(),
      source_label: createForm.value.source_label.trim(),
      tags,
      audio_sample_ids: selectedAudioIds.value,
    })
    showCreateModal.value = false
    createForm.value = { name: '', description: '', purpose: '', source_label: 'Nội bộ Trí Đức', tagsText: '' }
    selectedAudioIds.value = []
    router.push(`/datasets/${created.id}`)
  } catch (e: any) {
    error.value = e?.message || 'Không thể tạo bộ dữ liệu.'
  }
}

async function addSelectedRepoToDataset() {
  if (!addTargetDsId.value || !selectedAudioIds.value.length) return
  try {
    await v3Api.modifyDatasetSamples(addTargetDsId.value, { add_ids: selectedAudioIds.value })
    showAddRepoToDsModal.value = false
    selectedAudioIds.value = []
    await loadAll()
  } catch (e: any) {
    error.value = e?.message || 'Không thể thêm mẫu.'
  }
}

async function cloneDs(d: any) {
  try {
    await v3Api.cloneDataset(d.id)
    await loadAll()
  } catch (e: any) {
    error.value = e?.message || 'Không thể sao chép.'
  }
}

async function deleteDs(d: any) {
  if (!(await confirmDialog({
    title: `Lưu trữ bộ dữ liệu "${d.name}"?`,
    message: 'Bộ dữ liệu sẽ bị ẩn khỏi danh sách. File âm thanh, văn bản chuẩn và các phiên Benchmark lịch sử vẫn được bảo toàn.',
    confirmText: 'Lưu trữ',
    tone: 'danger',
  }))) return
  try {
    await v3Api.deleteDataset(d.id)
    await loadAll()
  } catch (e: any) {
    error.value = e?.message || 'Không thể xóa bộ dữ liệu.'
  }
}

function formatDuration(sec: number) {
  if (!sec) return '0 phút'
  const hrs = sec / 3600
  if (hrs >= 1) return `${hrs.toFixed(1)} giờ`
  return `${(sec / 60).toFixed(1)} phút`
}

function formatDate(iso: string) {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('vi-VN')
}

function folderColor(idx: number) {
  const palette = ['#16794c', '#2563eb', '#7c3aed', '#d97706', '#0284c7', '#ca8a04']
  return palette[idx % palette.length]
}

onMounted(loadAll)
</script>

<template>
  <div class="v3-page">
    <div class="v3-page-head">
      <div>
        <h1 class="v3-page-title">Bộ dữ liệu</h1>
        <p class="v3-page-sub">Quản lý các bộ dữ liệu âm thanh và văn bản chuẩn để thử nghiệm và chạy Benchmark.</p>
      </div>
      <button class="v3-btn v3-btn-primary" @click="showCreateModal = true">
        <Plus :size="15" /> Tạo bộ dữ liệu
      </button>
    </div>

    <!-- 4 KPI Cards matching mockup 158c048c -->
    <div class="v3-grid-4" style="margin-bottom:14px;">
      <div class="v3-card ds-kpi">
        <div class="ds-kpi-ico" style="background:#e8f5ee; color:#16794c;"><Layers :size="20" /></div>
        <div>
          <div class="ds-kpi-lbl">Tổng bộ dữ liệu</div>
          <div class="ds-kpi-val">{{ kpis.total_datasets }}</div>
          <div class="ds-kpi-sub">Đang quản lý</div>
        </div>
      </div>
      <div class="v3-card ds-kpi">
        <div class="ds-kpi-ico" style="background:#eff6ff; color:#2563eb;"><AudioWaveform :size="20" /></div>
        <div>
          <div class="ds-kpi-lbl">Tổng số audio duy nhất</div>
          <div class="ds-kpi-val">{{ kpis.unique_audio_count.toLocaleString('vi-VN') }}</div>
          <div class="ds-kpi-sub">≈ {{ kpis.unique_duration_hours }} giờ âm thanh</div>
        </div>
      </div>
      <div class="v3-card ds-kpi">
        <div class="ds-kpi-ico" style="background:#f0fdf4; color:#16a34a;"><CheckCircle2 :size="20" /></div>
        <div>
          <div class="ds-kpi-lbl">Đã xác minh</div>
          <div class="ds-kpi-val">{{ kpis.verified_audio_count }} / {{ kpis.unique_audio_count }}</div>
          <div class="ds-kpi-sub">{{ kpis.unique_audio_count ? Math.round((kpis.verified_audio_count / kpis.unique_audio_count) * 100) : 0 }}% văn bản chuẩn</div>
        </div>
      </div>
      <div class="v3-card ds-kpi">
        <div class="ds-kpi-ico" style="background:#fef3c7; color:#d97706;"><Trophy :size="20" /></div>
        <div>
          <div class="ds-kpi-lbl">Benchmark gần nhất</div>
          <div class="ds-kpi-val">{{ kpis.latest_benchmark?.code || 'Chưa có' }}</div>
          <div class="ds-kpi-sub">{{ kpis.latest_benchmark ? `${formatDate(kpis.latest_benchmark.created_at)} • ${kpis.latest_benchmark.model_count} mô hình` : 'Khởi tạo từ bộ dữ liệu' }}</div>
        </div>
      </div>
    </div>

    <!-- Tabs: Danh sách bộ dữ liệu | Kho âm thanh đã đánh giá -->
    <div class="v3-tabs">
      <button class="v3-tab" :class="{ active: activeTab === 'datasets' }" @click="activeTab = 'datasets'">
        <Database :size="15" /> Danh sách bộ dữ liệu ({{ datasets.length }})
      </button>
      <button class="v3-tab" :class="{ active: activeTab === 'repo' }" @click="activeTab = 'repo'">
        <AudioWaveform :size="15" /> Kho âm thanh đã đánh giá ({{ evaluatedAudios.length }})
      </button>
    </div>

    <div v-if="error" class="v3-card" style="margin-bottom:12px; border-color:#fecaca; background:#fef2f2; color:#991b1b;">{{ error }}</div>

    <!-- ==================== TAB 1: DATASETS LIST ==================== -->
    <template v-if="activeTab === 'datasets'">
      <div class="v3-filter-bar" style="justify-content:space-between;">
        <div style="display:flex; gap:10px; flex-wrap:wrap; flex:1;">
          <div style="position:relative; flex:1; min-width:220px; max-width:340px;">
            <Search :size="14" style="position:absolute; left:10px; top:9px; color:var(--v3-text-muted);" />
            <input v-model="search" class="v3-input" placeholder="Tìm theo tên bộ dữ liệu, phiên bản..." style="width:100%; padding-left:30px;" @input="loadAll" />
          </div>
          <select v-model="statusFilter" class="v3-select" @change="loadAll">
            <option value="all">Trạng thái: Tất cả</option>
            <option value="ready">Sẵn sàng</option>
            <option value="partial">Chưa đủ xác minh</option>
            <option value="empty">Trống</option>
          </select>
          <select v-model="contentFilter" class="v3-select" @change="loadAll">
            <option value="all">Loại nội dung: Tất cả</option>
            <option value="read_speech">Đọc văn bản</option>
            <option value="conversation">Hội thoại</option>
            <option value="lecture">Bài giảng</option>
            <option value="meeting">Cuộc họp</option>
          </select>
        </div>
        <div style="display:flex; gap:4px;">
          <button class="v3-btn v3-btn-sm" :class="{ 'v3-btn-primary': viewMode === 'grid' }" @click="viewMode = 'grid'"><LayoutGrid :size="14" /></button>
          <button class="v3-btn v3-btn-sm" :class="{ 'v3-btn-primary': viewMode === 'list' }" @click="viewMode = 'list'"><List :size="14" /></button>
        </div>
      </div>

      <!-- Grid View matching mockup 158c048c -->
      <div v-if="viewMode === 'grid'" class="v3-grid-3" style="margin-bottom:18px;">
        <div v-for="(d, idx) in datasets" :key="d.id" class="v3-card ds-card" :class="{ standard: d.is_standard }">
          <div class="ds-card-top">
            <div class="ds-folder" :style="{ background: folderColor(idx) + '18', color: folderColor(idx) }">
              <Folder :size="18" />
            </div>
            <div style="flex:1; min-width:0;">
              <div style="display:flex; align-items:center; justify-content:space-between; gap:6px;">
                <strong class="ds-name" @click="router.push(`/datasets/${d.id}`)">{{ d.name }}</strong>
                <span class="v3-badge v3-badge-gray">{{ d.current_version }}</span>
              </div>
              <p class="ds-desc">{{ d.description || 'Bộ dữ liệu phục vụ đánh giá và Benchmark STT tiếng Việt.' }}</p>
            </div>
          </div>

          <div style="display:flex; justify-content:flex-end; margin:4px 0 8px;">
            <span class="v3-badge" :class="d.status === 'ready' ? 'v3-badge-green' : d.status === 'empty' ? 'v3-badge-gray' : 'v3-badge-amber'">
              <CheckCircle2 v-if="d.status === 'ready'" :size="11" />
              {{ d.status === 'ready' ? 'Sẵn sàng' : d.status === 'empty' ? 'Chưa có mẫu' : 'Đang cập nhật' }}
            </span>
          </div>

          <div class="ds-stats-row">
            <div><strong>{{ d.audio_count }}</strong><span>audio</span></div>
            <div><strong>{{ d.verified_count }}</strong><span>Đã xác minh</span></div>
            <div><strong>{{ formatDuration(d.total_duration_s) }}</strong><span>Thời lượng</span></div>
            <div><strong>{{ formatDate(d.updated_at) }}</strong><span>Cập nhật</span></div>
          </div>

          <div class="ds-tags-row">
            <div style="display:flex; gap:4px; flex-wrap:wrap;">
              <span v-for="t in d.tags.slice(0, 3)" :key="t" class="v3-badge v3-badge-gray">{{ t }}</span>
            </div>
            <span style="font-size:12px; color:var(--v3-text-muted);">{{ d.benchmark_count }} phiên Benchmark</span>
          </div>

          <div class="ds-actions">
            <button class="v3-btn" style="flex:1;" @click="router.push(`/datasets/${d.id}`)">
              <Eye :size="14" /> Xem chi tiết
            </button>
            <button
              class="v3-btn v3-btn-primary"
              style="flex:1.2;"
              :disabled="d.audio_count === 0"
              @click="router.push(`/datasets/${d.id}/benchmark`)"
            >
              <Play :size="14" /> Chạy Benchmark
            </button>
            <button class="v3-btn v3-btn-sm" title="Sao chép" @click="cloneDs(d)"><Copy :size="13" /></button>
            <button class="v3-btn v3-btn-sm v3-btn-danger" title="Xóa" @click="deleteDs(d)"><Trash2 :size="13" /></button>
          </div>
        </div>
      </div>

      <!-- List View -->
      <div v-else class="v3-card" style="margin-bottom:18px;">
        <table class="v3-table">
          <thead>
            <tr>
              <th>Bộ dữ liệu</th><th>Phiên bản</th><th class="v3-num">Số audio</th><th class="v3-num">Đã xác minh</th>
              <th class="v3-num">Thời lượng</th><th>Trạng thái</th><th>Thao tác</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="d in datasets" :key="d.id">
              <td><strong style="cursor:pointer; color:var(--v3-green);" @click="router.push(`/datasets/${d.id}`)">{{ d.name }}</strong></td>
              <td>{{ d.current_version }}</td>
              <td class="v3-num">{{ d.audio_count }}</td>
              <td class="v3-num">{{ d.verified_count }}</td>
              <td class="v3-num">{{ formatDuration(d.total_duration_s) }}</td>
              <td><span class="v3-badge" :class="d.status === 'ready' ? 'v3-badge-green' : 'v3-badge-gray'">{{ d.status === 'ready' ? 'Sẵn sàng' : d.status }}</span></td>
              <td style="display:flex; gap:6px;">
                <button class="v3-btn v3-btn-sm" @click="router.push(`/datasets/${d.id}`)">Chi tiết</button>
                <button class="v3-btn v3-btn-sm v3-btn-primary" :disabled="d.audio_count === 0" @click="router.push(`/datasets/${d.id}/benchmark`)">Benchmark</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Recent Benchmarks Table (matching bottom of mockup 158c048c) -->
      <div class="v3-card">
        <div class="v3-card-head">
          <h3 class="v3-card-title">Lịch sử Benchmark gần đây</h3>
          <router-link to="/history?tab=benchmarks" style="font-size:13px; color:var(--v3-green); text-decoration:none; font-weight:600;">Xem tất cả →</router-link>
        </div>
        <table v-if="recentBenchmarks.length" class="v3-table">
          <thead>
            <tr>
              <th>Mã phiên</th>
              <th>Bộ dữ liệu</th>
              <th>Mô hình</th>
              <th>Giải pháp</th>
              <th style="width:160px;">Tiến độ</th>
              <th class="v3-num">WER tốt nhất</th>
              <th>Trạng thái</th>
              <th>Cập nhật</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="b in recentBenchmarks" :key="b.id">
              <td><a href="#" style="color:#2563eb; font-weight:600; text-decoration:none;" @click.prevent="router.push(`/benchmarks/${b.id}`)">{{ b.code }}</a></td>
              <td>{{ b.dataset_name }} • {{ b.dataset_version }}</td>
              <td>{{ b.model_count }} mô hình</td>
              <td>{{ b.solution_count }} giải pháp</td>
              <td>
                <div style="display:flex; align-items:center; gap:8px;">
                  <div class="v3-progress-track" style="flex:1;"><div class="v3-progress-fill" :style="{ width: `${b.progress_pct}%` }"></div></div>
                  <span style="font-size:12px;">{{ b.progress_pct }}%</span>
                </div>
              </td>
              <td class="v3-num v3-green-val">{{ b.best_wer != null ? `${b.best_wer}%` : '—' }}</td>
              <td><span class="v3-badge" :class="benchmarkStatusBadge(b.status)">{{ benchmarkStatusLabel(b.status) }}</span></td>
              <td style="font-size:12px; color:var(--v3-text-muted);">{{ formatDate(b.created_at) }}</td>
              <td><button class="v3-btn v3-btn-sm" @click="router.push(`/benchmarks/${b.id}`)"><Eye :size="13" /></button></td>
            </tr>
          </tbody>
        </table>
        <div v-else class="v3-empty" style="padding:20px;">
          <p>Chưa có phiên Benchmark nào. Chọn một bộ dữ liệu ở trên và nhấn <strong>Chạy Benchmark</strong>.</p>
        </div>
      </div>
    </template>

    <!-- ==================== TAB 2: EVALUATED AUDIO REPOSITORY (SCR-03.2) ==================== -->
    <template v-else>
      <div class="v3-card">
        <div class="v3-card-head">
          <div>
            <h3 class="v3-card-title">Kho âm thanh đã đánh giá</h3>
            <p class="v3-card-sub">Chỉ hiển thị mẫu có văn bản chuẩn đã xác minh và đã qua đánh giá. Âm thanh chưa đánh giá nằm ở Lịch sử thử nghiệm.</p>
          </div>
          <div style="display:flex; gap:8px;">
            <input v-model="repoSearch" class="v3-input" placeholder="Tìm tên file..." />
            <button class="v3-btn v3-btn-primary" :disabled="!selectedAudioIds.length" @click="showAddRepoToDsModal = true">
              Thêm {{ selectedAudioIds.length }} mẫu vào bộ dữ liệu
            </button>
          </div>
        </div>
        <table v-if="filteredAudios.length" class="v3-table">
          <thead>
            <tr>
              <th style="width:32px;"></th>
              <th style="width:44px;">Nghe</th>
              <th>Tên file</th>
              <th class="v3-num">Thời lượng</th>
              <th>Loại nội dung</th>
              <th>Vùng giọng</th>
              <th>Môi trường</th>
              <th>Văn bản chuẩn</th>
              <th>Thuộc bộ dữ liệu</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="a in filteredAudios" :key="a.id" :class="{ 'row-playing': player.isCurrent(a.id) }">
              <td><input type="checkbox" :value="a.id" v-model="selectedAudioIds" /></td>
              <td><AudioPlayButton :id="a.id" :url="v3Api.audioStreamUrl(a.id)" :label="a.filename" /></td>
              <td><strong>{{ a.filename }}</strong></td>
              <td class="v3-num">{{ (a.duration_s || 0).toFixed(1) }}s</td>
              <td>{{ a.content_type }}</td>
              <td>{{ a.accent }}</td>
              <td>{{ a.environment }}</td>
              <td><span class="v3-badge v3-badge-green">v{{ a.ref_version }} • Đã xác minh</span></td>
              <td>
                <span v-for="ds in a.datasets" :key="ds.id" class="v3-badge v3-badge-gray" style="margin-right:4px;">{{ ds.name }}</span>
              </td>
            </tr>
          </tbody>
        </table>
        <div v-else class="v3-empty"><p>Chưa có mẫu âm thanh đã đánh giá nào trong kho.</p></div>
      </div>
    </template>

    <!-- Create Dataset Modal (SCR-03.1) -->
    <div v-if="showCreateModal" class="v3-modal-backdrop" @click.self="showCreateModal = false">
      <div class="v3-modal">
        <div class="v3-modal-head">
          <h3>Tạo bộ dữ liệu mới</h3>
          <button class="v3-btn v3-btn-sm" @click="showCreateModal = false"><X :size="14" /></button>
        </div>
        <div class="v3-modal-body" style="display:flex; flex-direction:column; gap:12px;">
          <div>
            <label style="display:block; font-size:12.5px; font-weight:600; margin-bottom:4px;">Tên bộ dữ liệu *</label>
            <input v-model="createForm.name" class="v3-input" style="width:100%;" placeholder="VD: VN-Hội thoại Trí Đức" />
          </div>
          <div>
            <label style="display:block; font-size:12.5px; font-weight:600; margin-bottom:4px;">Mô tả</label>
            <input v-model="createForm.description" class="v3-input" style="width:100%;" placeholder="Mục đích sử dụng và đặc điểm dữ liệu..." />
          </div>
          <div class="v3-grid-2">
            <div>
              <label style="display:block; font-size:12.5px; font-weight:600; margin-bottom:4px;">Nguồn dữ liệu</label>
              <input v-model="createForm.source_label" class="v3-input" style="width:100%;" />
            </div>
            <div>
              <label style="display:block; font-size:12.5px; font-weight:600; margin-bottom:4px;">Nhãn (phân cách bằng dấu phẩy)</label>
              <input v-model="createForm.tagsText" class="v3-input" style="width:100%;" placeholder="Hội thoại, Miền Bắc, benchmark" />
            </div>
          </div>
        </div>
        <div class="v3-modal-foot">
          <button class="v3-btn" @click="showCreateModal = false">Hủy</button>
          <button class="v3-btn v3-btn-primary" @click="submitCreateDataset">Tạo bộ dữ liệu</button>
        </div>
      </div>
    </div>

    <!-- Add Selected Repo Samples to Dataset Modal -->
    <div v-if="showAddRepoToDsModal" class="v3-modal-backdrop" @click.self="showAddRepoToDsModal = false">
      <div class="v3-modal" style="max-width:460px;">
        <div class="v3-modal-head">
          <h3>Thêm mẫu vào bộ dữ liệu</h3>
          <button class="v3-btn v3-btn-sm" @click="showAddRepoToDsModal = false"><X :size="14" /></button>
        </div>
        <div class="v3-modal-body">
          <p style="font-size:13px; margin:0 0 10px;">Chọn bộ dữ liệu đích cho {{ selectedAudioIds.length }} mẫu (không nhân bản file vật lý):</p>
          <select v-model="addTargetDsId" class="v3-select" style="width:100%;">
            <option v-for="d in datasets" :key="d.id" :value="d.id">{{ d.name }} ({{ d.current_version }})</option>
          </select>
        </div>
        <div class="v3-modal-foot">
          <button class="v3-btn" @click="showAddRepoToDsModal = false">Hủy</button>
          <button class="v3-btn v3-btn-primary" @click="addSelectedRepoToDataset">Xác nhận</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ds-kpi { display: flex; align-items: center; gap: 12px; padding: 14px; }
.ds-kpi-ico { width: 42px; height: 42px; border-radius: 6px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.ds-kpi-lbl { font-size: 12px; color: var(--v3-text-muted); }
.ds-kpi-val { font-size: 20px; font-weight: 700; color: var(--v3-text); line-height: 1.25; }
.ds-kpi-sub { font-size: 11.5px; color: var(--v3-green); font-weight: 500; }
.ds-card { display: flex; flex-direction: column; }
.ds-card.standard { border-color: #86efac; }
.ds-card-top { display: flex; gap: 10px; align-items: flex-start; }
.ds-folder { width: 36px; height: 36px; border-radius: 6px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.ds-name { font-size: 15px; cursor: pointer; color: var(--v3-text); }
.ds-name:hover { color: var(--v3-green); }
.ds-desc { margin: 3px 0 0; font-size: 12.5px; color: var(--v3-text-secondary); display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.ds-stats-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; padding: 10px 0; border-top: 1px solid #f1f5f9; border-bottom: 1px solid #f1f5f9; font-size: 12px; }
.ds-stats-row div { display: flex; flex-direction: column; }
.ds-stats-row strong { font-size: 13px; color: var(--v3-text); }
.ds-stats-row span { font-size: 11px; color: var(--v3-text-muted); }
.ds-tags-row { display: flex; align-items: center; justify-content: space-between; gap: 6px; padding: 10px 0; }
.ds-actions { display: flex; gap: 6px; margin-top: auto; }
</style>
