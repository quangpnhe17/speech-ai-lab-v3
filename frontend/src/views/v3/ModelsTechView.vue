<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  Box, KeyRound, SlidersHorizontal, Search, Plus, Play, CheckCircle2,
  AlertCircle, PauseCircle, Info, Settings2, BarChart3, Trash2, RefreshCw, ExternalLink, X
} from 'lucide-vue-next'
import { v3Api, type V3Connection, type V3Model, type V3Technique } from '../../api/v3'
import { confirmDialog } from '../../composables/useConfirm'
import ProviderBadgeIcon from '../../components/v3/ProviderBadgeIcon.vue'

const route = useRoute()
const activeTab = ref<'models' | 'connections' | 'techniques'>(
  route.query.tab === 'connections' ? 'connections' : 'models'
)
watch(() => route.query.tab, (t) => {
  if (t === 'connections' || t === 'models') activeTab.value = t
})
const showAllModels = ref(false)
const FOCUSED_IDS = new Set(['gemini', 'gemini-3.5-transcribe', 'gemini-transcribe-1', 'gemini-3.8-flash', 'parakeet-ctc-0.6b-vi-onnx', 'gipformer1.5-68m-rnnt', 'openai-placeholder'])

// Quick API Key inputs (Gemini + OpenAI Placeholder)
const quickGeminiKey = ref('')
const quickOpenAiKey = ref('')
const savingQuickKey = ref<string>('')
const loading = ref(false)
const error = ref('')
const notice = ref('')

// Models state
const models = ref<V3Model[]>([])
const selectedModelId = ref<string>('')
const modelSearch = ref('')
const modelStatusFilter = ref('all')
const modelSubTab = ref<'general' | 'params' | 'perf'>('general')
const testingModel = ref(false)
const showModelModal = ref(false)
const editingModel = ref<V3Model | null>(null)
const modelForm = ref({
  adapter_id: 'parakeet-ctc-0.6b-vi',
  provider: 'nvidia_local',
  connection_id: '',
  model_id: '',
  version: 'v1.0',
  display_name: '',
  description: '',
  modes: ['batch'] as string[],
  timeout_s: 120,
  max_concurrency: 1,
})

// Connections state
const connections = ref<V3Connection[]>([])
const providersMeta = ref<Record<string, any>>({})
const showConnModal = ref(false)
const editingConn = ref<V3Connection | null>(null)
const testingConnId = ref('')
const connForm = ref({
  provider: 'google_ai',
  name: '',
  region: '',
  endpoint: '',
  auth_mode: 'api_key',
  api_key: '',
  access_key_id: '',
  secret_access_key: '',
  session_token: '',
  s3_bucket: '',
})

// Techniques state
const techniques = ref<V3Technique[]>([])
const selectedTechId = ref<string>('')

const filteredModels = computed(() => {
  return models.value.filter((m) => {
    if (!showAllModels.value && !FOCUSED_IDS.has(m.id)) return false
    const q = modelSearch.value.trim().toLowerCase()
    if (q && !(m.display_name.toLowerCase().includes(q) || m.model_id.toLowerCase().includes(q))) return false
    if (modelStatusFilter.value !== 'all' && m.status !== modelStatusFilter.value) return false
    return true
  })
})

const selectedModel = computed(() => models.value.find((m) => m.id === selectedModelId.value) || filteredModels.value[0] || null)
const selectedTech = computed(() => techniques.value.find((t) => t.id === selectedTechId.value) || techniques.value[0] || null)

async function loadAll() {
  loading.value = true
  error.value = ''
  try {
    const [mRes, cRes, pRes, tRes] = await Promise.all([
      v3Api.listModels(),
      v3Api.listConnections(),
      v3Api.listConnectionProviders(),
      v3Api.listTechniques(),
    ])
    models.value = mRes.items
    connections.value = cRes.items
    providersMeta.value = pRes.providers
    techniques.value = tRes.items
    if (!selectedModelId.value && models.value.length) selectedModelId.value = models.value[0].id
    if (!selectedTechId.value && techniques.value.length) selectedTechId.value = techniques.value[0].id
  } catch (e: any) {
    error.value = e?.message || 'Không tải được dữ liệu mô hình & kỹ thuật.'
  } finally {
    loading.value = false
  }
}

function statusMeta(st: string) {
  if (st === 'ready' || st === 'connected') return { label: st === 'connected' ? 'Đã kết nối' : 'Sẵn sàng', cls: 'v3-badge-green', dot: '#16a34a' }
  if (st === 'unconfigured' || st === 'configured') return { label: st === 'configured' ? 'Đã cấu hình' : 'Chưa cấu hình', cls: 'v3-badge-amber', dot: '#d97706' }
  if (st === 'paused') return { label: 'Tạm dừng', cls: 'v3-badge-gray', dot: '#94a3b8' }
  return { label: 'Lỗi', cls: 'v3-badge-red', dot: '#dc2626' }
}

function openCreateModel() {
  editingModel.value = null
  modelForm.value = {
    adapter_id: 'gemini',
    provider: 'google_ai',
    connection_id: connections.value[0]?.id || '',
    model_id: 'gemini-2.5-flash',
    version: 'v2.5',
    display_name: '',
    description: '',
    modes: ['streaming', 'batch'],
    timeout_s: 120,
    max_concurrency: 2,
  }
  showModelModal.value = true
}

function openEditModel(m: V3Model) {
  editingModel.value = m
  modelForm.value = {
    adapter_id: m.adapter_id,
    provider: m.provider,
    connection_id: m.connection_id || '',
    model_id: m.model_id,
    version: m.version,
    display_name: m.display_name,
    description: m.description,
    modes: [...m.modes],
    timeout_s: m.timeout_s,
    max_concurrency: m.max_concurrency,
  }
  showModelModal.value = true
}

async function saveModel() {
  error.value = ''
  try {
    if (editingModel.value) {
      await v3Api.updateModel(editingModel.value.id, {
        display_name: modelForm.value.display_name,
        model_id: modelForm.value.model_id,
        version: modelForm.value.version,
        description: modelForm.value.description,
        connection_id: modelForm.value.connection_id || null,
        modes: modelForm.value.modes,
        timeout_s: modelForm.value.timeout_s,
        max_concurrency: modelForm.value.max_concurrency,
      })
      notice.value = 'Đã cập nhật cấu hình mô hình.'
    } else {
      const created = await v3Api.createModel({
        ...modelForm.value,
        connection_id: modelForm.value.connection_id || null,
      })
      selectedModelId.value = created.id
      notice.value = 'Đã thêm mô hình mới.'
    }
    showModelModal.value = false
    await loadAll()
  } catch (e: any) {
    error.value = e?.message || 'Lỗi lưu mô hình.'
  }
}

async function toggleModelEnabled(m: V3Model) {
  try {
    await v3Api.updateModel(m.id, { enabled: !m.enabled })
    await loadAll()
  } catch (e: any) {
    error.value = e?.message || 'Không thể đổi trạng thái mô hình.'
  }
}

async function runModelTest(m: V3Model) {
  if (m.runtime_type === 'cloud') {
    const ok = await confirmDialog({
      title: `Kiểm tra mô hình Cloud "${m.display_name}"?`,
      message: 'Hệ thống sẽ gửi một đoạn âm thanh mẫu ngắn tới dịch vụ Cloud để nhận diện thử. Có thể phát sinh chi phí API nhỏ.',
      confirmText: 'Kiểm tra',
      tone: 'warning',
    })
    if (!ok) return
  }
  testingModel.value = true
  error.value = ''
  notice.value = ''
  try {
    const res = await v3Api.testModel(m.id, m.runtime_type === 'cloud')
    if (res.ok) {
      notice.value = `Kiểm tra thành công (${res.latency_ms} ms): "${res.transcript || '(âm thanh rỗng)'}"`
    } else {
      error.value = `Kiểm tra thất bại: ${res.error}`
    }
    await loadAll()
  } catch (e: any) {
    error.value = e?.message || 'Lỗi khi kiểm tra mô hình.'
  } finally {
    testingModel.value = false
  }
}

function openCreateConn() {
  editingConn.value = null
  connForm.value = {
    provider: 'google_ai', name: '', region: '', endpoint: '', auth_mode: 'api_key',
    api_key: '', access_key_id: '', secret_access_key: '', session_token: '', s3_bucket: '',
  }
  showConnModal.value = true
}

function openEditConn(c: V3Connection) {
  editingConn.value = c
  connForm.value = {
    provider: c.provider, name: c.name, region: c.region, endpoint: c.endpoint,
    auth_mode: c.auth_mode, api_key: '', access_key_id: '', secret_access_key: '', session_token: '', s3_bucket: '',
  }
  showConnModal.value = true
}

async function saveConnection() {
  error.value = ''
  try {
    if (editingConn.value) {
      await v3Api.updateConnection(editingConn.value.id, connForm.value)
      notice.value = 'Đã cập nhật kết nối & API Key (được mã hóa an toàn phía Backend).'
    } else {
      await v3Api.createConnection(connForm.value)
      notice.value = 'Đã tạo kết nối mới và mã hóa credentials.'
    }
    showConnModal.value = false
    await loadAll()
  } catch (e: any) {
    error.value = e?.message || 'Không thể lưu kết nối.'
  }
}

async function runTestConn(c: V3Connection) {
  testingConnId.value = c.id
  error.value = ''
  notice.value = ''
  try {
    const res = await v3Api.testConnection(c.id)
    if (res.ok) notice.value = res.message
    else error.value = res.message
    await loadAll()
  } catch (e: any) {
    error.value = e?.message || 'Lỗi kiểm tra kết nối.'
  } finally {
    testingConnId.value = ''
  }
}

async function removeConn(c: V3Connection) {
  if (!(await confirmDialog({
    title: `Xóa kết nối "${c.name}"?`,
    message: 'API Key đã mã hóa của kết nối này sẽ bị xóa. Các mô hình đang dùng kết nối sẽ chuyển về trạng thái chưa cấu hình.',
    confirmText: 'Xóa kết nối',
    tone: 'danger',
  }))) return
  try {
    await v3Api.deleteConnection(c.id)
    notice.value = 'Đã xóa kết nối.'
    await loadAll()
  } catch (e: any) {
    error.value = e?.message || 'Không thể xóa kết nối.'
  }
}

async function toggleTech(t: V3Technique) {
  try {
    await v3Api.toggleTechnique(t.id, !t.enabled)
    await loadAll()
  } catch (e: any) {
    error.value = e?.message || 'Lỗi đổi trạng thái kỹ thuật.'
  }
}

async function saveQuickKey(provider: 'google_ai' | 'openai') {
  const key = (provider === 'google_ai' ? quickGeminiKey.value : quickOpenAiKey.value).trim()
  if (!key) {
    error.value = `Vui lòng nhập API Key cho ${provider === 'google_ai' ? 'Gemini' : 'OpenAI'}.`
    return
  }
  savingQuickKey.value = provider
  error.value = ''
  notice.value = ''
  try {
    const existing = connections.value.find((c) => c.provider === provider)
    let connId = existing?.id
    if (existing) {
      await v3Api.updateConnection(existing.id, { api_key: key, enabled: true })
    } else {
      const created = await v3Api.createConnection({
        provider,
        name: provider === 'google_ai' ? 'Google Gemini API Key' : 'OpenAI API Key (Placeholder)',
        auth_mode: 'api_key',
        api_key: key,
        enabled: true,
      })
      connId = created.id
    }
    if (provider === 'google_ai') {
      quickGeminiKey.value = ''
      if (connId) {
        const res = await v3Api.testConnection(connId)
        notice.value = res.ok ? `Đã lưu & kết nối Gemini thành công!` : `Đã lưu Gemini API Key (${res.message})`
      }
    } else {
      quickOpenAiKey.value = ''
      notice.value = 'Đã lưu OpenAI API Key (Placeholder).'
    }
    await loadAll()
  } catch (e: any) {
    error.value = e?.message || 'Không lưu được API Key.'
  } finally {
    savingQuickKey.value = ''
  }
}

onMounted(loadAll)
</script>

<template>
  <div class="v3-page">
    <div class="v3-page-head">
      <div>
        <h1 class="v3-page-title">Mô hình &amp; API Key</h1>
        <p class="v3-page-sub">Quản lý 3 mô hình chính (Gemini, Parakeet ONNX, Gipformer RNN-T) và cấu hình API Key (Gemini / OpenAI Placeholder).</p>
      </div>
      <div style="display:flex; gap:8px;">
        <button v-if="activeTab === 'models'" class="v3-btn v3-btn-primary" @click="openCreateModel">
          <Plus :size="15" /> Thêm mô hình
        </button>
        <button v-if="activeTab === 'connections'" class="v3-btn v3-btn-primary" @click="openCreateConn">
          <Plus :size="15" /> Thêm kết nối
        </button>
      </div>
    </div>

    <!-- 2 Focused Tabs: Models & API Keys -->
    <div class="v3-tabs">
      <button class="v3-tab" :class="{ active: activeTab === 'models' }" @click="activeTab = 'models'">
        <Box :size="15" /> Mô hình nhận diện
      </button>
      <button class="v3-tab" :class="{ active: activeTab === 'connections' }" @click="activeTab = 'connections'">
        <KeyRound :size="15" /> Kết nối &amp; API Key
      </button>
    </div>

    <div v-if="error" class="v3-card" style="margin-bottom:12px; border-color:#fecaca; background:#fef2f2; color:#991b1b; display:flex; align-items:center; justify-content:space-between;">
      <span>{{ error }}</span>
      <button class="v3-btn v3-btn-sm" @click="error = ''">Đóng</button>
    </div>
    <div v-if="notice" class="v3-card" style="margin-bottom:12px; border-color:#bbf7d0; background:#f0fdf4; color:#166534; display:flex; align-items:center; justify-content:space-between;">
      <span>{{ notice }}</span>
      <button class="v3-btn v3-btn-sm" @click="notice = ''">Đóng</button>
    </div>

    <!-- ==================== TAB 1: MÔ HÌNH NHẬN DIỆN (SCR-07.1) ==================== -->
    <div v-if="activeTab === 'models'" class="mt-layout">
      <!-- Left column -->
      <div class="mt-left">
        <div class="v3-card">
          <div class="mt-list-head">
            <h3 class="v3-card-title">Danh sách mô hình</h3>
            <div style="display:flex; gap:6px; flex:1; justify-content:flex-end;">
              <div class="mt-search">
                <Search :size="14" class="mt-search-ico" />
                <input v-model="modelSearch" class="v3-input" placeholder="Tìm kiếm mô hình..." style="padding-left:28px; width:165px;" />
              </div>
              <select v-model="modelStatusFilter" class="v3-select">
                <option value="all">Tất cả trạng thái</option>
                <option value="ready">Sẵn sàng</option>
                <option value="unconfigured">Chưa cấu hình</option>
                <option value="paused">Tạm dừng</option>
              </select>
            </div>
          </div>

          <div class="mt-model-list">
            <div
              v-for="m in filteredModels"
              :key="m.id"
              class="mt-model-row"
              :class="{ selected: selectedModel?.id === m.id }"
              @click="selectedModelId = m.id"
            >
              <ProviderBadgeIcon :model-id="m.id" :provider="m.provider" />
              <div class="mt-model-info">
                <div class="mt-model-name">{{ m.display_name }}</div>
                <div class="mt-model-sub">{{ m.runtime_type === 'local' ? 'Local' : 'Cloud' }} • {{ m.provider_label }}</div>
              </div>
              <div class="mt-model-status">
                <span class="mt-dot" :style="{ background: statusMeta(m.status).dot }"></span>
                <span>{{ statusMeta(m.status).label }}</span>
              </div>
              <div class="mt-model-ver">{{ m.version }}</div>
              <button class="v3-btn v3-btn-sm" title="Chỉnh sửa" @click.stop="openEditModel(m)">
                <Settings2 :size="13" />
              </button>
            </div>
          </div>
          <div class="mt-foot-count" style="display:flex; justify-content:space-between; align-items:center;">
            <span>Hiển thị {{ filteredModels.length }} / {{ models.length }}</span>
            <label style="display:flex; align-items:center; gap:5px; cursor:pointer; font-size:12px;">
              <input type="checkbox" v-model="showAllModels" /> Hiện thêm mô hình khác
            </label>
          </div>
        </div>

        <!-- Kết nối liên quan -->
        <div class="v3-card" style="margin-top:14px;">
          <div class="v3-card-head" style="margin-bottom:10px;">
            <h3 class="v3-card-title" style="display:flex; align-items:center; gap:6px;">
              <KeyRound :size="15" /> Kết nối liên quan
            </h3>
          </div>
          <div v-if="selectedModel?.connection" class="mt-conn-box">
            <ProviderBadgeIcon :provider="selectedModel.connection.provider" />
            <div style="flex:1;">
              <div style="font-weight:600;">{{ selectedModel.connection.name }}</div>
              <div style="font-size:12px; color:var(--v3-text-muted);">{{ selectedModel.connection.masked_key || selectedModel.connection.region || 'Credential Chain' }}</div>
            </div>
            <span class="v3-badge" :class="statusMeta(selectedModel.connection.status).cls">
              {{ statusMeta(selectedModel.connection.status).label }}
            </span>
            <button class="v3-btn v3-btn-sm" @click="activeTab = 'connections'">
              Quản lý kết nối <ExternalLink :size="12" />
            </button>
          </div>
          <div v-else class="mt-conn-box">
            <div style="flex:1; font-size:13px; color:var(--v3-text-secondary);">
              {{ selectedModel?.runtime_type === 'local' ? 'Mô hình chạy nội bộ trên CPU/GPU, không yêu cầu API Key bên ngoài.' : 'Chưa gắn kết nối API Key cho mô hình Cloud này.' }}
            </div>
            <button v-if="selectedModel?.runtime_type === 'cloud'" class="v3-btn v3-btn-sm v3-btn-primary" @click="activeTab = 'connections'">
              Cấu hình API Key
            </button>
          </div>
        </div>
      </div>

      <!-- Right column: Selected Model Detail -->
      <div v-if="selectedModel" class="mt-right">
        <div class="v3-card">
          <div class="mt-detail-head">
            <div style="display:flex; align-items:center; gap:12px;">
              <ProviderBadgeIcon :model-id="selectedModel.id" :provider="selectedModel.provider" :size="22" />
              <div>
                <div style="display:flex; align-items:center; gap:8px;">
                  <h2 style="margin:0; font-size:18px; font-weight:700;">{{ selectedModel.display_name }}</h2>
                  <span class="v3-badge" :class="statusMeta(selectedModel.status).cls">{{ statusMeta(selectedModel.status).label }}</span>
                </div>
                <div style="font-size:12.5px; color:var(--v3-text-secondary); margin-top:2px;">{{ selectedModel.description }}</div>
              </div>
            </div>
            <div style="display:flex; gap:8px;">
              <button class="v3-btn" :disabled="testingModel" @click="runModelTest(selectedModel)">
                <Play :size="14" /> {{ testingModel ? 'Đang kiểm tra...' : 'Kiểm tra mô hình' }}
              </button>
              <button class="v3-btn" @click="toggleModelEnabled(selectedModel)">
                {{ selectedModel.enabled ? 'Tạm dừng' : 'Kích hoạt' }}
              </button>
            </div>
          </div>

          <!-- Detail Sub-tabs -->
          <div class="v3-tabs" style="margin-top:12px;">
            <button class="v3-tab" :class="{ active: modelSubTab === 'general' }" @click="modelSubTab = 'general'">
              <Info :size="14" /> Thông tin chung
            </button>
            <button class="v3-tab" :class="{ active: modelSubTab === 'params' }" @click="modelSubTab = 'params'">
              <Settings2 :size="14" /> Tham số & cấu hình
            </button>
            <button class="v3-tab" :class="{ active: modelSubTab === 'perf' }" @click="modelSubTab = 'perf'">
              <BarChart3 :size="14" /> Hiệu năng
            </button>
          </div>

          <!-- Sub-tab: General -->
          <div v-if="modelSubTab === 'general'" class="mt-detail-grid">
            <div class="mt-kv-list">
              <div class="mt-kv"><span>Nhà cung cấp</span><strong>{{ selectedModel.provider_label }}</strong></div>
              <div class="mt-kv"><span>Model ID</span><code>{{ selectedModel.model_id }}</code></div>
              <div class="mt-kv"><span>Phiên bản</span><strong>{{ selectedModel.version }}</strong></div>
              <div class="mt-kv">
                <span>Chế độ hỗ trợ</span>
                <div style="display:flex; gap:6px;">
                  <span v-for="md in selectedModel.modes" :key="md" class="v3-badge v3-badge-green">{{ md === 'streaming' ? 'Streaming' : 'Batch' }}</span>
                </div>
              </div>
              <div class="mt-kv"><span>Ngôn ngữ</span><strong>{{ selectedModel.languages.join(', ') }}</strong></div>
              <div class="mt-kv"><span>Thời gian chờ tối đa</span><strong>{{ selectedModel.timeout_s }} giây</strong></div>
              <div class="mt-kv"><span>Số lượt đồng thời</span><strong>{{ selectedModel.max_concurrency }} phiên</strong></div>
            </div>

            <div class="mt-status-box" :class="selectedModel.status === 'ready' ? 'ok' : 'warn'">
              <div style="display:flex; align-items:center; gap:6px; font-weight:700; margin-bottom:6px;">
                <CheckCircle2 v-if="selectedModel.status === 'ready'" :size="16" color="#16794c" />
                <AlertCircle v-else :size="16" color="#d97706" />
                Trạng thái hoạt động
              </div>
              <p style="margin:0 0 10px; font-size:13px;">{{ selectedModel.status_reason }}</p>
              <div style="font-size:12px; color:var(--v3-text-secondary);">
                <strong>Khả năng streaming:</strong>
                {{ selectedModel.streaming_kind === 'native_streaming' ? 'Streaming thực (Native)' : selectedModel.streaming_kind === 'buffered_streaming' ? 'Streaming mô phỏng chia đoạn' : 'Batch' }}
              </div>
              <div v-if="selectedModel.last_test" style="margin-top:10px; padding-top:10px; border-top:1px solid var(--v3-border); font-size:12px;">
                <strong>Lần kiểm tra cuối:</strong> {{ selectedModel.last_test.ok ? 'Thành công' : 'Thất bại' }} ({{ selectedModel.last_test.latency_ms }} ms)
              </div>
            </div>
          </div>

          <!-- Sub-tab: Params -->
          <div v-else-if="modelSubTab === 'params'">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
              <span style="font-size:13px; color:var(--v3-text-secondary);">Cấu hình adapter và tham số suy luận mặc định cho các lượt chạy mới.</span>
              <button class="v3-btn v3-btn-sm" @click="openEditModel(selectedModel)">Chỉnh sửa</button>
            </div>
            <table class="v3-table">
              <tbody>
                <tr><td>Adapter ID</td><td><code>{{ selectedModel.adapter_id }}</code></td></tr>
                <tr><td>Loại hạ tầng</td><td>{{ selectedModel.runtime_type === 'local' ? 'Nội bộ (Local CPU/GPU)' : 'Đám mây (Cloud API)' }}</td></tr>
                <tr><td>Timeout (giây)</td><td>{{ selectedModel.timeout_s }}</td></tr>
                <tr><td>Số tiến trình tối đa</td><td>{{ selectedModel.max_concurrency }}</td></tr>
              </tbody>
            </table>
          </div>

          <!-- Sub-tab: Performance (real measured data only) -->
          <div v-else>
            <div v-if="selectedModel.performance.has_data" class="v3-grid-4">
              <div class="v3-card" style="padding:12px;">
                <div style="font-size:12px; color:var(--v3-text-muted);">WER tổng hợp</div>
                <div style="font-size:20px; font-weight:700; color:var(--v3-green);">{{ selectedModel.performance.wer !== null ? `${selectedModel.performance.wer}%` : '—' }}</div>
              </div>
              <div class="v3-card" style="padding:12px;">
                <div style="font-size:12px; color:var(--v3-text-muted);">CER tổng hợp</div>
                <div style="font-size:20px; font-weight:700;">{{ selectedModel.performance.cer !== null ? `${selectedModel.performance.cer}%` : '—' }}</div>
              </div>
              <div class="v3-card" style="padding:12px;">
                <div style="font-size:12px; color:var(--v3-text-muted);">RTF trung bình</div>
                <div style="font-size:20px; font-weight:700;">{{ selectedModel.performance.avg_rtf !== null ? `${selectedModel.performance.avg_rtf}×` : '—' }}</div>
              </div>
              <div class="v3-card" style="padding:12px;">
                <div style="font-size:12px; color:var(--v3-text-muted);">Số lượt đã đo</div>
                <div style="font-size:20px; font-weight:700;">{{ selectedModel.performance.total_runs }}</div>
              </div>
            </div>
            <div v-else class="v3-empty">
              <h4>Chưa có dữ liệu hiệu năng thực đo</h4>
              <p>Chạy thử nghiệm hoặc Benchmark với {{ selectedModel.display_name }} để hệ thống ghi nhận WER, CER và RTF thực tế.</p>
            </div>
          </div>
        </div>

        <!-- Kỹ thuật xử lý khả dụng -->
        <div class="v3-card" style="margin-top:14px;">
          <div class="v3-card-head" style="margin-bottom:10px;">
            <h3 class="v3-card-title" style="display:flex; align-items:center; gap:6px;">
              <SlidersHorizontal :size="15" /> Kỹ thuật xử lý khả dụng
            </h3>
          </div>
          <div class="mt-tech-chips">
            <div v-for="t in selectedModel.compatible_techniques" :key="t.id" class="mt-tech-chip">
              <CheckCircle2 :size="15" color="#16794c" />
              <span>{{ t.name }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- ==================== TAB 2: KẾT NỐI & API KEY (SCR-07.2) ==================== -->
    <div v-else-if="activeTab === 'connections'" style="display:flex; flex-direction:column; gap:14px;">
      <!-- Quick API Key Cards: Gemini + OpenAI Placeholder -->
      <div class="v3-grid-2">
        <div class="v3-card">
          <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:8px;">
            <div style="display:flex; align-items:center; gap:8px;">
              <ProviderBadgeIcon provider="google_ai" />
              <div>
                <div style="font-weight:700;">Google Gemini API Key</div>
                <div style="font-size:12px; color:var(--v3-text-muted);">Dùng để gọi nhận diện qua Gemini Cloud API</div>
              </div>
            </div>
            <span class="v3-badge" :class="connections.some(c => c.provider === 'google_ai' && c.has_credentials) ? 'v3-badge-green' : 'v3-badge-amber'">
              {{ connections.find(c => c.provider === 'google_ai')?.masked_key || 'Chưa cấu hình' }}
            </span>
          </div>
          <div style="display:flex; gap:8px;">
            <input v-model="quickGeminiKey" type="password" class="v3-input" style="flex:1;" placeholder="AIza... (Nhập Gemini API Key)" />
            <button class="v3-btn v3-btn-primary" :disabled="savingQuickKey === 'google_ai'" @click="saveQuickKey('google_ai')">
              {{ savingQuickKey === 'google_ai' ? 'Đang lưu...' : 'Lưu & Kiểm tra' }}
            </button>
          </div>
        </div>

        <div class="v3-card">
          <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:8px;">
            <div style="display:flex; align-items:center; gap:8px;">
              <ProviderBadgeIcon provider="openai" />
              <div>
                <div style="font-weight:700;">OpenAI API Key <span class="v3-badge v3-badge-gray" style="margin-left:4px;">Placeholder</span></div>
                <div style="font-size:12px; color:var(--v3-text-muted);">Lưu sẵn khóa OpenAI (Whisper / GPT-4o Transcribe) cho giai đoạn tiếp theo</div>
              </div>
            </div>
            <span class="v3-badge" :class="connections.some(c => c.provider === 'openai' && c.has_credentials) ? 'v3-badge-green' : 'v3-badge-gray'">
              {{ connections.find(c => c.provider === 'openai')?.masked_key || 'Placeholder' }}
            </span>
          </div>
          <div style="display:flex; gap:8px;">
            <input v-model="quickOpenAiKey" type="password" class="v3-input" style="flex:1;" placeholder="sk-... (Placeholder cho OpenAI API Key)" />
            <button class="v3-btn" :disabled="savingQuickKey === 'openai'" @click="saveQuickKey('openai')">
              {{ savingQuickKey === 'openai' ? 'Đang lưu...' : 'Lưu Key' }}
            </button>
          </div>
        </div>
      </div>

      <div class="v3-card">
        <div class="v3-card-head">
          <div>
            <h3 class="v3-card-title">Danh sách kết nối &amp; API Key</h3>
            <p class="v3-card-sub">API Key được mã hóa bằng Fernet phía Backend, không hiển thị toàn văn và áp dụng ngay lập tức không cần restart.</p>
          </div>
        </div>

      <table v-if="connections.length" class="v3-table">
        <thead>
          <tr>
            <th>Provider</th>
            <th>Tên kết nối</th>
            <th>API Key / Xác thực</th>
            <th>Region / Endpoint</th>
            <th>Trạng thái</th>
            <th class="v3-num">Mô hình dùng</th>
            <th>Thao tác</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="c in connections" :key="c.id">
            <td><strong>{{ c.provider_label }}</strong></td>
            <td>{{ c.name }}</td>
            <td><code>{{ c.masked_key || c.auth_mode }}</code></td>
            <td>{{ c.region || c.endpoint || '—' }}</td>
            <td>
              <span class="v3-badge" :class="statusMeta(c.status).cls">{{ statusMeta(c.status).label }}</span>
              <div v-if="c.last_error" style="font-size:11px; color:var(--v3-red); margin-top:2px;">{{ c.last_error }}</div>
            </td>
            <td class="v3-num">{{ c.model_count }}</td>
            <td>
              <div style="display:flex; gap:6px;">
                <button class="v3-btn v3-btn-sm" :disabled="testingConnId === c.id" @click="runTestConn(c)">
                  <RefreshCw :size="12" /> {{ testingConnId === c.id ? '...' : 'Kiểm tra' }}
                </button>
                <button class="v3-btn v3-btn-sm" @click="openEditConn(c)">Sửa / Đổi key</button>
                <button class="v3-btn v3-btn-sm v3-btn-danger" @click="removeConn(c)"><Trash2 :size="12" /></button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
      <div v-else class="v3-empty">
        <h4>Chưa có kết nối Cloud nào được lưu</h4>
        <p>Nhập API Key phía trên hoặc bấm "Thêm kết nối" để cấu hình.</p>
        <button class="v3-btn v3-btn-primary" @click="openCreateConn"><Plus :size="14" /> Thêm kết nối đầu tiên</button>
      </div>
      </div>
    </div>

    <!-- ==================== TAB 3: KỸ THUẬT XỬ LÝ (SCR-07.3) ==================== -->
    <div v-else class="mt-layout">
      <div class="mt-left">
        <div class="v3-card">
          <h3 class="v3-card-title" style="margin-bottom:10px;">Danh mục kỹ thuật xử lý</h3>
          <div class="mt-model-list">
            <div
              v-for="t in techniques"
              :key="t.id"
              class="mt-model-row"
              :class="{ selected: selectedTech?.id === t.id }"
              @click="selectedTechId = t.id"
            >
              <span class="v3-badge v3-badge-green" style="width:26px; justify-content:center;">{{ t.short_code }}</span>
              <div class="mt-model-info">
                <div class="mt-model-name">{{ t.name }}</div>
                <div class="mt-model-sub">{{ t.group_label }} • v{{ t.version }}</div>
              </div>
              <span class="v3-badge" :class="t.enabled ? 'v3-badge-green' : 'v3-badge-gray'">
                {{ t.enabled ? 'Khả dụng' : 'Đang tắt' }}
              </span>
            </div>
          </div>
        </div>
      </div>

      <div v-if="selectedTech" class="mt-right">
        <div class="v3-card">
          <div class="mt-detail-head">
            <div>
              <div style="display:flex; align-items:center; gap:8px;">
                <span class="v3-badge v3-badge-green">{{ selectedTech.short_code }}</span>
                <h2 style="margin:0; font-size:18px;">{{ selectedTech.name }}</h2>
                <span class="v3-badge v3-badge-gray">v{{ selectedTech.version }}</span>
              </div>
              <p style="margin:4px 0 0; font-size:13px; color:var(--v3-text-secondary);">{{ selectedTech.description }}</p>
            </div>
            <button class="v3-btn" :class="selectedTech.enabled ? '' : 'v3-btn-primary'" @click="toggleTech(selectedTech)">
              {{ selectedTech.enabled ? 'Tắt kỹ thuật' : 'Bật khả dụng' }}
            </button>
          </div>

          <div style="margin-top:16px;" class="v3-grid-2">
            <div>
              <h4 style="margin:0 0 8px; font-size:13.5px;">Thông số kỹ thuật</h4>
              <table class="v3-table">
                <thead><tr><th>Tham số</th><th>Mặc định</th><th>Phạm vi</th></tr></thead>
                <tbody>
                  <tr v-for="p in selectedTech.parameters_schema" :key="p.key">
                    <td><strong>{{ p.label }}</strong><div style="font-size:11px; color:var(--v3-text-muted);">{{ p.key }}</div></td>
                    <td><code>{{ p.default }}</code></td>
                    <td>{{ p.min !== undefined ? `${p.min} – ${p.max}` : (p.options ? p.options.join(', ') : p.type) }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <div>
              <h4 style="margin:0 0 8px; font-size:13.5px;">Tương thích & Giai đoạn Pipeline</h4>
              <div class="mt-kv-list">
                <div class="mt-kv"><span>Mã định danh ổn định</span><code>{{ selectedTech.id }}</code></div>
                <div class="mt-kv"><span>Giai đoạn</span><strong>{{ selectedTech.stage }}</strong></div>
                <div class="mt-kv"><span>Chế độ hỗ trợ</span><strong>{{ selectedTech.compatible_modes.join(', ') }}</strong></div>
                <div class="mt-kv"><span>Triển khai thực tế</span><span class="v3-badge v3-badge-green">Đã tích hợp Pipeline</span></div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- ==================== MODAL: ADD/EDIT CONNECTION ==================== -->
    <div v-if="showConnModal" class="v3-modal-backdrop" @click.self="showConnModal = false">
      <div class="v3-modal">
        <div class="v3-modal-head">
          <h3>{{ editingConn ? 'Cập nhật kết nối' : 'Thêm kết nối & API Key' }}</h3>
          <button class="v3-btn v3-btn-sm" @click="showConnModal = false"><X :size="14" /></button>
        </div>
        <div class="v3-modal-body" style="display:flex; flex-direction:column; gap:12px;">
          <div class="v3-grid-2">
            <div>
              <label class="mt-lbl">Nhà cung cấp (Provider)</label>
              <select v-model="connForm.provider" class="v3-select" style="width:100%;" :disabled="!!editingConn">
                <option v-for="(spec, k) in providersMeta" :key="k" :value="k">{{ spec.label }}</option>
              </select>
            </div>
            <div>
              <label class="mt-lbl">Tên kết nối</label>
              <input v-model="connForm.name" class="v3-input" style="width:100%;" placeholder="VD: Tài khoản nghiên cứu Trí Đức" />
            </div>
          </div>

          <div v-if="connForm.provider === 'google_ai' || connForm.provider === 'openai' || connForm.provider === 'azure'">
            <label class="mt-lbl">API Key {{ editingConn ? '(để trống nếu giữ nguyên)' : '' }}</label>
            <input v-model="connForm.api_key" type="password" class="v3-input" style="width:100%;" placeholder="Nhập API Key..." autocomplete="new-password" />
          </div>

          <div v-if="connForm.provider === 'azure' || connForm.provider === 'aws'" class="v3-grid-2">
            <div>
              <label class="mt-lbl">Region</label>
              <input v-model="connForm.region" class="v3-input" style="width:100%;" :placeholder="connForm.provider === 'azure' ? 'southeastasia' : 'ap-southeast-1'" />
            </div>
            <div>
              <label class="mt-lbl">Custom Endpoint (tùy chọn)</label>
              <input v-model="connForm.endpoint" class="v3-input" style="width:100%;" placeholder="https://..." />
            </div>
          </div>

          <div v-if="connForm.provider === 'aws'" style="display:flex; flex-direction:column; gap:10px;">
            <div>
              <label class="mt-lbl">Phương thức xác thực AWS</label>
              <select v-model="connForm.auth_mode" class="v3-select" style="width:100%;">
                <option value="iam_chain">IAM Role / AWS Credential Chain (Khuyến nghị)</option>
                <option value="access_key">Access Key ID + Secret Access Key</option>
              </select>
            </div>
            <div v-if="connForm.auth_mode === 'access_key'" class="v3-grid-2">
              <div>
                <label class="mt-lbl">AWS Access Key ID</label>
                <input v-model="connForm.access_key_id" class="v3-input" style="width:100%;" />
              </div>
              <div>
                <label class="mt-lbl">AWS Secret Access Key</label>
                <input v-model="connForm.secret_access_key" type="password" class="v3-input" style="width:100%;" />
              </div>
            </div>
          </div>

          <div v-if="connForm.provider === 'local_custom'">
            <label class="mt-lbl">Endpoint cục bộ / tùy chỉnh</label>
            <input v-model="connForm.endpoint" class="v3-input" style="width:100%;" placeholder="http://127.0.0.1:8080/v1" />
          </div>
        </div>
        <div class="v3-modal-foot">
          <button class="v3-btn" @click="showConnModal = false">Hủy</button>
          <button class="v3-btn v3-btn-primary" @click="saveConnection">Lưu kết nối</button>
        </div>
      </div>
    </div>

    <!-- ==================== MODAL: ADD/EDIT MODEL ==================== -->
    <div v-if="showModelModal" class="v3-modal-backdrop" @click.self="showModelModal = false">
      <div class="v3-modal">
        <div class="v3-modal-head">
          <h3>{{ editingModel ? 'Cập nhật mô hình' : 'Thêm mô hình nhận diện' }}</h3>
          <button class="v3-btn v3-btn-sm" @click="showModelModal = false"><X :size="14" /></button>
        </div>
        <div class="v3-modal-body" style="display:flex; flex-direction:column; gap:12px;">
          <div class="v3-grid-2">
            <div>
              <label class="mt-lbl">Adapter</label>
              <select v-model="modelForm.adapter_id" class="v3-select" style="width:100%;" :disabled="!!editingModel">
                <option value="parakeet-ctc-0.6b-vi">Parakeet Vietnamese (Local)</option>
                <option value="gemini">Google Gemini (Cloud)</option>
                <option value="azure-speech">Microsoft Azure Speech (Cloud)</option>
                <option value="aws-transcribe-batch">AWS Transcribe Batch (Cloud)</option>
                <option value="aws-transcribe-streaming">AWS Transcribe Streaming (Cloud)</option>
                <option value="phowhisper">PhoWhisper (Local)</option>
              </select>
            </div>
            <div>
              <label class="mt-lbl">Tên hiển thị</label>
              <input v-model="modelForm.display_name" class="v3-input" style="width:100%;" placeholder="VD: Gemini 2.5 Flash" />
            </div>
          </div>
          <div class="v3-grid-2">
            <div>
              <label class="mt-lbl">Model ID</label>
              <input v-model="modelForm.model_id" class="v3-input" style="width:100%;" />
            </div>
            <div>
              <label class="mt-lbl">Phiên bản</label>
              <input v-model="modelForm.version" class="v3-input" style="width:100%;" />
            </div>
          </div>
          <div class="v3-grid-2">
            <div>
              <label class="mt-lbl">Kết nối liên kết (Cloud)</label>
              <select v-model="modelForm.connection_id" class="v3-select" style="width:100%;">
                <option value="">Không gắn (dùng Local hoặc .env)</option>
                <option v-for="c in connections" :key="c.id" :value="c.id">{{ c.name }} ({{ c.provider_label }})</option>
              </select>
            </div>
            <div>
              <label class="mt-lbl">Timeout (giây) / Concurrency</label>
              <div style="display:flex; gap:8px;">
                <input v-model.number="modelForm.timeout_s" type="number" class="v3-input" style="width:50%;" />
                <input v-model.number="modelForm.max_concurrency" type="number" class="v3-input" style="width:50%;" />
              </div>
            </div>
          </div>
          <div>
            <label class="mt-lbl">Mô tả</label>
            <input v-model="modelForm.description" class="v3-input" style="width:100%;" />
          </div>
        </div>
        <div class="v3-modal-foot">
          <button class="v3-btn" @click="showModelModal = false">Hủy</button>
          <button class="v3-btn v3-btn-primary" @click="saveModel">Lưu mô hình</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.mt-layout { display: grid; grid-template-columns: 410px 1fr; gap: 16px; align-items: start; }
.mt-list-head { display: flex; align-items: center; gap: 8px; margin-bottom: 12px; flex-wrap: wrap; }
.mt-search { position: relative; }
.mt-search-ico { position: absolute; left: 9px; top: 9px; color: var(--v3-text-muted); }
.mt-model-list { display: flex; flex-direction: column; gap: 6px; }
.mt-model-row {
  display: flex; align-items: center; gap: 10px; padding: 10px 12px;
  border: 1px solid var(--v3-border); border-radius: 4px; cursor: pointer;
  transition: background 0.12s ease, border-color 0.12s ease;
}
.mt-model-row:hover { background: #f8fafc; }
.mt-model-row.selected { background: #f0faf4; border-color: #86efac; border-left: 3px solid var(--v3-green); }
.mt-model-info { flex: 1; min-width: 0; }
.mt-model-name { font-weight: 600; font-size: 13.5px; color: var(--v3-text); }
.mt-model-sub { font-size: 11.5px; color: var(--v3-text-muted); }
.mt-model-status { display: flex; align-items: center; gap: 5px; font-size: 12px; font-weight: 500; white-space: nowrap; }
.mt-dot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; }
.mt-model-ver { font-size: 12px; color: var(--v3-text-muted); width: 32px; text-align: right; }
.mt-foot-count { margin-top: 10px; font-size: 12px; color: var(--v3-text-muted); }
.mt-conn-box { display: flex; align-items: center; gap: 10px; padding: 10px; background: var(--v3-surface-subtle); border: 1px solid var(--v3-border); border-radius: 4px; }
.mt-detail-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.mt-detail-grid { display: grid; grid-template-columns: 1.25fr 1fr; gap: 18px; }
.mt-kv-list { display: flex; flex-direction: column; }
.mt-kv { display: flex; align-items: center; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid #f1f5f9; font-size: 13px; gap: 12px; }
.mt-kv span:first-child { color: var(--v3-text-secondary); }
.mt-status-box { padding: 14px; border-radius: 4px; border: 1px solid var(--v3-border); }
.mt-status-box.ok { background: #f3faf6; border-color: var(--v3-green-border); }
.mt-status-box.warn { background: #fffbeb; border-color: #fde68a; }
.mt-tech-chips { display: flex; flex-wrap: wrap; gap: 8px; }
.mt-tech-chip { display: inline-flex; align-items: center; gap: 6px; padding: 7px 12px; background: #f3faf6; border: 1px solid #d1fae5; border-radius: 4px; font-size: 13px; font-weight: 500; }
.mt-lbl { display: block; font-size: 12.5px; font-weight: 600; color: var(--v3-text-secondary); margin-bottom: 4px; }
@media (max-width: 1050px) { .mt-layout { grid-template-columns: 1fr; } .mt-detail-grid { grid-template-columns: 1fr; } }
</style>
