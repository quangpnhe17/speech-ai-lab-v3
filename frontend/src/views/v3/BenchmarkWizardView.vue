<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  CheckCircle2, SlidersHorizontal, Settings2, Layers, Copy, RotateCcw,
  ArrowLeft, ArrowRight, Play, Zap, Database, Cpu, RefreshCw, AlertTriangle
} from 'lucide-vue-next'
import { v3Api, type V3Model, type V3Technique } from '../../api/v3'
import { confirmDialog } from '../../composables/useConfirm'
import BackButton from '../../components/v3/BackButton.vue'
import ProviderBadgeIcon from '../../components/v3/ProviderBadgeIcon.vue'

const route = useRoute()
const router = useRouter()

const step = ref<1 | 2 | 3>(1)
const loading = ref(false)
const error = ref('')

// Step 1: Dataset & filters
const datasets = ref<any[]>([])
const selectedDatasetId = ref<string>(String(route.params.id || ''))
const datasetDetail = ref<any | null>(null)
const filters = ref({ content_type: 'all', accent: 'all', environment: 'all', max_samples: 0 })
const mode = ref<'batch' | 'replay'>('batch')

// Step 2: Models & per-model techniques
const models = ref<V3Model[]>([])
const techniques = ref<V3Technique[]>([])
const selectedModelIds = ref<string[]>([])
const activeModelId = ref<string>('')
const step2Tab = ref<'techniques' | 'params' | 'combos'>('techniques')

interface ModelPlanState {
  selectedTechs: string[]
  comboMode: 'raw_only' | 'single_each' | 'all_combinations' | 'custom'
  paramsOverride: Record<string, Record<string, any>>
  preview: any | null
}
const modelPlans = ref<Record<string, ModelPlanState>>({})

// Step 3: Preview & run options
const reviewData = ref<any | null>(null)
const options = ref({
  concurrency: 2,
  resource: 'auto',
  max_retries: 3,
  only_missing: true,
  auto_html_report: true,
})
const starting = ref(false)

const validSampleCount = computed(() => {
  if (!datasetDetail.value) return 0
  let list = (datasetDetail.value.samples || []).filter((s: any) => s.ref_status === 'verified')
  if (filters.value.content_type !== 'all') list = list.filter((s: any) => s.content_type === filters.value.content_type)
  if (filters.value.accent !== 'all') list = list.filter((s: any) => s.accent === filters.value.accent)
  if (filters.value.environment !== 'all') list = list.filter((s: any) => s.environment === filters.value.environment)
  if (filters.value.max_samples > 0) list = list.slice(0, filters.value.max_samples)
  return list.length
})

const activeModel = computed(() => models.value.find((m) => m.id === activeModelId.value) || null)
const activePlan = computed(() => modelPlans.value[activeModelId.value] || null)

const totalSolutions = computed(() =>
  selectedModelIds.value.reduce((acc, mid) => acc + (modelPlans.value[mid]?.preview?.count || 1), 0)
)
const totalRuns = computed(() => validSampleCount.value * totalSolutions.value)

const unavailableModels = ref<any[]>([])

async function loadInitial() {
  loading.value = true
  try {
    const [dRes, mRes, tRes] = await Promise.all([
      v3Api.listDatasets(),
      v3Api.listModels(),
      v3Api.listTechniques(),
    ])
    datasets.value = dRes.items || []
    // Only models that can actually run are offered; the others are counted and linked to their settings.
    const all = mRes.items || []
    models.value = all.filter((m: any) => m.status === 'ready' && m.enabled !== false)
    unavailableModels.value = all.filter((m: any) => !(m.status === 'ready' && m.enabled !== false))
    techniques.value = tRes.items || []

    if (!selectedDatasetId.value && datasets.value.length) {
      selectedDatasetId.value = datasets.value[0].id
    }
    if (selectedDatasetId.value) {
      datasetDetail.value = await v3Api.getDataset(selectedDatasetId.value)
    }

    // Initialize plan state for every model
    for (const m of models.value) {
      modelPlans.value[m.id] = {
        selectedTechs: [],
        comboMode: 'single_each',
        paramsOverride: {},
        preview: { count: 1, solutions: [{ config_code: 'RAW', steps: [] }], incompatible: [], warning: null },
      }
    }
    const ready = models.value.filter((m) => m.status === 'ready')
    if (ready.length) {
      selectedModelIds.value = [ready[0].id]
      activeModelId.value = ready[0].id
      await refreshModelPreview(ready[0].id)
    } else if (models.value.length) {
      activeModelId.value = models.value[0].id
    }
  } catch (e: any) {
    error.value = e?.message || 'Không tải được dữ liệu khởi tạo Benchmark.'
  } finally {
    loading.value = false
  }
}

watch(selectedDatasetId, async (id) => {
  if (id) datasetDetail.value = await v3Api.getDataset(id)
})

async function refreshModelPreview(mid: string) {
  const plan = modelPlans.value[mid]
  if (!plan) return
  try {
    plan.preview = await v3Api.previewCombinations({
      model_id: mid,
      selected_techniques: plan.selectedTechs,
      combo_mode: plan.selectedTechs.length ? plan.comboMode : 'raw_only',
      params_override: plan.paramsOverride,
      mode: mode.value,
      include_raw: true,
    })
  } catch (e: any) {
    error.value = e?.message || 'Lỗi tính tổ hợp cấu hình.'
  }
}

function toggleModel(mid: string) {
  const idx = selectedModelIds.value.indexOf(mid)
  if (idx >= 0) selectedModelIds.value.splice(idx, 1)
  else {
    selectedModelIds.value.push(mid)
    activeModelId.value = mid
    refreshModelPreview(mid)
  }
}

async function toggleTech(tid: string) {
  const plan = activePlan.value
  if (!plan) return
  const idx = plan.selectedTechs.indexOf(tid)
  if (idx >= 0) plan.selectedTechs.splice(idx, 1)
  else plan.selectedTechs.push(tid)
  await refreshModelPreview(activeModelId.value)
}

async function setComboMode(cm: ModelPlanState['comboMode']) {
  const plan = activePlan.value
  if (!plan) return
  plan.comboMode = cm
  await refreshModelPreview(activeModelId.value)
}

function resetActiveModelPlan() {
  if (!activePlan.value) return
  activePlan.value.selectedTechs = []
  activePlan.value.comboMode = 'single_each'
  activePlan.value.paramsOverride = {}
  refreshModelPreview(activeModelId.value)
}

function buildPayload(confirmCloud = false) {
  return {
    dataset_id: selectedDatasetId.value,
    filters: {
      content_type: filters.value.content_type,
      accent: filters.value.accent,
      environment: filters.value.environment,
      max_samples: filters.value.max_samples || undefined,
    },
    mode: mode.value,
    only_missing: options.value.only_missing,
    options: { ...options.value },
    confirm_cloud: confirmCloud,
    model_plans: selectedModelIds.value.map((mid) => {
      const p = modelPlans.value[mid]
      const sols = p?.preview?.solutions || [{ steps: [] }]
      return {
        model_id: mid,
        solutions: sols.map((s: any) => ({
          technique_ids: (s.steps || []).map((st: any) => st.id),
          params_override: p?.paramsOverride || {},
        })),
      }
    }),
  }
}

async function goToStep3() {
  if (!selectedModelIds.value.length) {
    error.value = 'Vui lòng chọn ít nhất một mô hình.'
    return
  }
  error.value = ''
  loading.value = true
  try {
    reviewData.value = await v3Api.previewBenchmark(buildPayload(false))
    step.value = 3
  } catch (e: any) {
    error.value = e?.message || 'Không thể kiểm tra cấu hình Benchmark.'
  } finally {
    loading.value = false
  }
}

watch(() => options.value.only_missing, async () => {
  if (step.value === 3) {
    reviewData.value = await v3Api.previewBenchmark(buildPayload(false))
  }
})

async function handleStartBenchmark() {
  error.value = ''
  let confirmCloud = false
  if (reviewData.value?.requires_cloud_confirm) {
    const ok = await confirmDialog({
      title: 'Xác nhận chạy mô hình Cloud',
      message: 'Benchmark này gửi âm thanh tới dịch vụ Cloud bên ngoài và có thể phát sinh chi phí API.',
      details: [
        `Mô hình Cloud: ${reviewData.value.cloud_models.join(', ')}`,
        `Chi phí ước tính: ~${reviewData.value.est_cost_usd}`,
        `Số lượt cần chạy mới: ${reviewData.value.missing_items}`,
      ],
      confirmText: 'Đồng ý, bắt đầu',
      tone: 'warning',
    })
    if (!ok) return
    confirmCloud = true
  }
  starting.value = true
  try {
    const created = await v3Api.startBenchmark(buildPayload(confirmCloud))
    router.push(`/benchmarks/${created.id}`)
  } catch (e: any) {
    error.value = e?.message || 'Không thể khởi chạy Benchmark.'
  } finally {
    starting.value = false
  }
}

function fmtEstTime(sec: number) {
  if (!sec || sec < 60) return `~ ${Math.round(sec || 0)} giây`
  const m = Math.floor(sec / 60)
  if (m < 60) return `~ ${m} phút`
  return `~ ${Math.floor(m / 60)} giờ ${m % 60} phút`
}

onMounted(loadInitial)
</script>

<template>
  <div class="v3-page">
    <BackButton :to="selectedDatasetId ? `/datasets/${selectedDatasetId}` : '/datasets'" label="Quay lại bộ dữ liệu" />
    <div class="v3-page-head">
      <div>
        <h1 class="v3-page-title">Tạo phiên Benchmark</h1>
        <p class="v3-page-sub">Chạy hàng loạt trên bộ dữ liệu đã xác minh để đánh giá, so sánh và tìm giải pháp tối ưu.</p>
      </div>
    </div>

    <!-- 3-Step Indicator (matching mockups 60689564 & 0e6ff189) -->
    <div class="bw-stepper">
      <div class="bw-step" :class="{ done: step > 1, active: step === 1 }" @click="step = 1">
        <CheckCircle2 v-if="step > 1" :size="18" color="#16794c" />
        <span v-else class="bw-num">1</span>
        <span>Chọn bộ dữ liệu</span>
      </div>
      <div class="bw-line" :class="{ filled: step > 1 }"></div>
      <div class="bw-step" :class="{ done: step > 2, active: step === 2 }" @click="validSampleCount > 0 && (step = 2)">
        <CheckCircle2 v-if="step > 2" :size="18" color="#16794c" />
        <span v-else class="bw-num">2</span>
        <span>Mô hình & kỹ thuật</span>
      </div>
      <div class="bw-line" :class="{ filled: step > 2 }"></div>
      <div class="bw-step" :class="{ active: step === 3 }">
        <span class="bw-num">3</span>
        <span>Kiểm tra & chạy</span>
      </div>
    </div>

    <div v-if="error" class="v3-card" style="margin-bottom:12px; border-color:#fecaca; background:#fef2f2; color:#991b1b;">{{ error }}</div>

    <!-- ==================== STEP 1: CHỌN BỘ DỮ LIỆU (SCR-05.1) ==================== -->
    <div v-if="step === 1" class="v3-card">
      <div class="v3-grid-2">
        <div style="display:flex; flex-direction:column; gap:12px;">
          <div>
            <label class="bw-lbl">Bộ dữ liệu nguồn</label>
            <select v-model="selectedDatasetId" class="v3-select" style="width:100%;">
              <option v-for="d in datasets" :key="d.id" :value="d.id">{{ d.name }} ({{ d.current_version }} • {{ d.audio_count }} audio)</option>
            </select>
          </div>
          <div class="v3-grid-3">
            <div>
              <label class="bw-lbl">Loại nội dung</label>
              <select v-model="filters.content_type" class="v3-select" style="width:100%;">
                <option value="all">Tất cả</option>
                <option value="read_speech">Đọc văn bản</option>
                <option value="conversation">Hội thoại</option>
                <option value="lecture">Bài giảng</option>
                <option value="meeting">Cuộc họp</option>
              </select>
            </div>
            <div>
              <label class="bw-lbl">Vùng giọng</label>
              <select v-model="filters.accent" class="v3-select" style="width:100%;">
                <option value="all">Tất cả</option>
                <option value="north">Miền Bắc</option>
                <option value="central">Miền Trung</option>
                <option value="south">Miền Nam</option>
              </select>
            </div>
            <div>
              <label class="bw-lbl">Môi trường</label>
              <select v-model="filters.environment" class="v3-select" style="width:100%;">
                <option value="all">Tất cả</option>
                <option value="quiet">Yên tĩnh</option>
                <option value="office">Văn phòng</option>
                <option value="noisy">Nhiều tiếng ồn</option>
              </select>
            </div>
          </div>
          <div class="v3-grid-2">
            <div>
              <label class="bw-lbl">Hình thức xử lý</label>
              <select v-model="mode" class="v3-select" style="width:100%;">
                <option value="batch">Xử lý file (Batch)</option>
                <option value="replay">Phát lại thời gian thực (Replay Streaming)</option>
              </select>
            </div>
            <div>
              <label class="bw-lbl">Giới hạn số mẫu (0 = chạy toàn bộ)</label>
              <input v-model.number="filters.max_samples" type="number" min="0" class="v3-input" style="width:100%;" />
            </div>
          </div>
        </div>

        <div class="v3-card" style="background:var(--v3-surface-subtle);">
          <h3 class="v3-card-title" style="margin-bottom:10px;">Tóm tắt tập mẫu hợp lệ</h3>
          <div v-if="datasetDetail" style="display:flex; flex-direction:column; gap:8px; font-size:13.5px;">
            <div style="display:flex; justify-content:space-between;"><span>Bộ dữ liệu:</span><strong>{{ datasetDetail.name }} ({{ datasetDetail.current_version }})</strong></div>
            <div style="display:flex; justify-content:space-between;"><span>Số mẫu hợp lệ (đã xác minh):</span><strong class="v3-green-val">{{ validSampleCount }} mẫu</strong></div>
            <div style="display:flex; justify-content:space-between;"><span>Tổng mẫu trong bộ:</span><strong>{{ datasetDetail.audio_count }} mẫu</strong></div>
            <div style="display:flex; justify-content:space-between;"><span>Tổng thời lượng bộ:</span><strong>{{ (datasetDetail.total_duration_s / 60).toFixed(1) }} phút</strong></div>
          </div>
          <div v-if="validSampleCount === 0" style="margin-top:10px; color:var(--v3-red); font-size:13px;">
            Bộ dữ liệu chưa có mẫu hợp lệ (cần văn bản chuẩn đã xác minh) để chạy Benchmark.
          </div>
        </div>
      </div>

      <div style="display:flex; justify-content:flex-end; margin-top:16px;">
        <button class="v3-btn v3-btn-primary" :disabled="validSampleCount === 0" @click="step = 2">
          Tiếp tục <ArrowRight :size="14" />
        </button>
      </div>
    </div>

    <!-- ==================== STEP 2: MÔ HÌNH & KỸ THUẬT (SCR-05.2 — mockup 60689564) ==================== -->
    <template v-else-if="step === 2">
      <div class="bw-s2-layout">
        <!-- Left: Model list -->
        <div class="v3-card">
          <div class="v3-card-head">
            <h3 class="v3-card-title">Danh sách mô hình</h3>
            <span class="v3-badge v3-badge-gray">Đã chọn: {{ selectedModelIds.length }} / {{ models.length }}</span>
          </div>
          <div class="bw-model-list">
            <div
              v-for="m in models"
              :key="m.id"
              class="bw-model-card"
              :class="{ selected: selectedModelIds.includes(m.id), focused: activeModelId === m.id }"
              @click="activeModelId = m.id"
            >
              <input
                type="checkbox"
                :checked="selectedModelIds.includes(m.id)"
                @click.stop
                @change="toggleModel(m.id)"
              />
              <ProviderBadgeIcon :model-id="m.id" :provider="m.provider" />
              <div style="flex:1; min-width:0;">
                <div style="font-weight:700; font-size:13.5px;">{{ m.display_name }}</div>
                <div style="font-size:11.5px; color:var(--v3-text-muted);">{{ m.description }}</div>
                <div style="margin-top:4px; display:flex; justify-content:flex-end;">
                  <span v-if="selectedModelIds.includes(m.id)" class="v3-badge v3-badge-green">
                    {{ modelPlans[m.id]?.preview?.count || 1 }} cấu hình
                  </span>
                </div>
              </div>
            </div>
          </div>
          <div v-if="unavailableModels.length" class="bw-unavail">
            {{ unavailableModels.length }} mô hình chưa khả dụng ({{ unavailableModels.map((m) => m.display_name).join(', ') }}).
            <router-link to="/models">Cấu hình →</router-link>
          </div>
        </div>

        <!-- Right: Per-model config -->
        <div v-if="activeModel && activePlan" class="v3-card">
          <div class="v3-card-head">
            <div style="display:flex; align-items:center; gap:8px;">
              <ProviderBadgeIcon :model-id="activeModel.id" :provider="activeModel.provider" />
              <h3 class="v3-card-title">Cấu hình: {{ activeModel.display_name }}</h3>
            </div>
            <div style="display:flex; gap:6px;">
              <button class="v3-btn v3-btn-sm" @click="resetActiveModelPlan"><RotateCcw :size="13" /> Đặt lại</button>
            </div>
          </div>

          <div class="v3-tabs">
            <button class="v3-tab" :class="{ active: step2Tab === 'techniques' }" @click="step2Tab = 'techniques'">
              <SlidersHorizontal :size="14" /> Kỹ thuật xử lý
            </button>
            <button class="v3-tab" :class="{ active: step2Tab === 'params' }" @click="step2Tab = 'params'">
              <Settings2 :size="14" /> Tham số
            </button>
            <button class="v3-tab" :class="{ active: step2Tab === 'combos' }" @click="step2Tab = 'combos'">
              <Layers :size="14" /> Tổ hợp cấu hình ({{ activePlan.preview?.count || 1 }})
            </button>
          </div>

          <!-- Sub-tab 1: Techniques & Combination Mode -->
          <div v-if="step2Tab === 'techniques'" class="v3-grid-2">
            <div>
              <div style="font-weight:600; font-size:13px; margin-bottom:8px;">Chọn kỹ thuật áp dụng cho {{ activeModel.display_name }}</div>
              <div class="bw-tech-row">
                <input type="checkbox" checked disabled />
                <div><strong>RAW — Mốc so sánh</strong><div class="bw-tech-sub">Không áp dụng xử lý bổ sung (luôn bao gồm)</div></div>
              </div>
              <label
                v-for="t in techniques"
                :key="t.id"
                class="bw-tech-row"
                :class="{ disabled: !t.enabled || !t.compatible_models.includes(activeModel.id) }"
              >
                <input
                  type="checkbox"
                  :checked="activePlan.selectedTechs.includes(t.id)"
                  :disabled="!t.enabled || !t.compatible_models.includes(activeModel.id)"
                  @change="toggleTech(t.id)"
                />
                <div>
                  <strong>{{ t.short_code }}. {{ t.name }}</strong>
                  <div class="bw-tech-sub">{{ t.description }}</div>
                </div>
              </label>
            </div>

            <div>
              <div style="font-weight:600; font-size:13px; margin-bottom:8px;">Cách tạo tổ hợp cấu hình</div>
              <div style="display:flex; flex-direction:column; gap:8px; margin-bottom:14px;">
                <label class="bw-radio-card" :class="{ checked: activePlan.comboMode === 'single_each' }">
                  <input type="radio" name="cmode" :checked="activePlan.comboMode === 'single_each'" @change="setComboMode('single_each')" />
                  <div>
                    <strong>Từng kỹ thuật riêng lẻ</strong>
                    <div class="bw-tech-sub">RAW + từng kỹ thuật độc lập ({{ 1 + activePlan.selectedTechs.length }} cấu hình)</div>
                  </div>
                </label>
                <label class="bw-radio-card" :class="{ checked: activePlan.comboMode === 'all_combinations' }">
                  <input type="radio" name="cmode" :checked="activePlan.comboMode === 'all_combinations'" @change="setComboMode('all_combinations')" />
                  <div>
                    <strong>Tất cả tổ hợp</strong>
                    <div class="bw-tech-sub">RAW + toàn bộ tổ hợp khả thi (tối đa {{ Math.pow(2, activePlan.selectedTechs.length) }} cấu hình)</div>
                  </div>
                </label>
                <label class="bw-radio-card" :class="{ checked: activePlan.comboMode === 'raw_only' }">
                  <input type="radio" name="cmode" :checked="activePlan.comboMode === 'raw_only'" @change="setComboMode('raw_only')" />
                  <div>
                    <strong>Chỉ RAW</strong>
                    <div class="bw-tech-sub">Chỉ chạy cấu hình gốc không qua kỹ thuật bổ sung (1 cấu hình)</div>
                  </div>
                </label>
              </div>

              <div style="font-weight:600; font-size:13px; margin-bottom:6px;">Các cấu hình sẽ chạy ({{ activePlan.preview?.count || 1 }})</div>
              <div style="display:flex; flex-wrap:wrap; gap:6px;">
                <span
                  v-for="s in (activePlan.preview?.solutions || [])"
                  :key="s.config_code"
                  class="v3-badge"
                  :class="s.config_code === 'RAW' ? 'v3-badge-gray' : 'v3-badge-green'"
                >
                  {{ s.config_code }}
                </span>
              </div>
              <div v-if="activePlan.preview?.warning" style="margin-top:10px; color:var(--v3-amber); font-size:12.5px;">
                <AlertTriangle :size="13" /> {{ activePlan.preview.warning }}
              </div>
            </div>
          </div>

          <!-- Sub-tab 2: Params -->
          <div v-else-if="step2Tab === 'params'">
            <div v-if="activePlan.selectedTechs.length" style="display:flex; flex-direction:column; gap:12px;">
              <div v-for="tid in activePlan.selectedTechs" :key="tid" class="v3-card" style="padding:12px;">
                <strong>{{ techniques.find(t => t.id === tid)?.name }}</strong>
                <div class="v3-grid-3" style="margin-top:8px;">
                  <div v-for="p in (techniques.find(t => t.id === tid)?.parameters_schema || [])" :key="p.key">
                    <label class="bw-lbl">{{ p.label }}</label>
                    <input
                      v-if="p.type === 'number'"
                      type="number"
                      :step="p.step"
                      :min="p.min"
                      :max="p.max"
                      class="v3-input"
                      style="width:100%;"
                      :value="activePlan.paramsOverride[tid]?.[p.key] ?? p.default"
                      @change="(e: any) => { activePlan!.paramsOverride[tid] = { ...(activePlan!.paramsOverride[tid] || {}), [p.key]: Number(e.target.value) }; refreshModelPreview(activeModelId) }"
                    />
                  </div>
                </div>
              </div>
            </div>
            <div v-else class="v3-empty"><p>Chưa chọn kỹ thuật bổ sung nào (đang dùng cấu hình RAW).</p></div>
          </div>

          <!-- Sub-tab 3: Combinations list -->
          <div v-else>
            <table class="v3-table">
              <thead><tr><th>Mã cấu hình</th><th>Thứ tự kỹ thuật</th><th>Pipeline Hash</th></tr></thead>
              <tbody>
                <tr v-for="s in (activePlan.preview?.solutions || [])" :key="s.solution_key">
                  <td><strong>{{ s.config_code }}</strong></td>
                  <td>{{ s.steps.length ? s.steps.map((x: any) => x.name).join(' → ') : 'RAW (Không xử lý bổ sung)' }}</td>
                  <td><code>{{ s.pipeline_hash }}</code></td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- Bottom Summary Bar (matching mockup 60689564) -->
      <div class="v3-card bw-bottom-bar" style="margin-top:14px;">
        <div class="bw-summary-stats">
          <div><strong>{{ selectedModelIds.length }} mô hình</strong><span>{{ selectedModelIds.map(id => models.find(m => m.id === id)?.display_name).join(', ') }}</span></div>
          <div><strong>{{ totalSolutions }} cấu hình</strong><span>Tổng cấu hình các mô hình</span></div>
          <div><strong>{{ validSampleCount }} audio</strong><span>{{ datasetDetail?.name }}</span></div>
          <div><strong class="v3-green-val">{{ totalRuns.toLocaleString('vi-VN') }} lượt xử lý</strong><span>({{ validSampleCount }} × {{ totalSolutions }})</span></div>
        </div>
        <div style="display:flex; gap:8px;">
          <button class="v3-btn" @click="step = 1"><ArrowLeft :size="14" /> Quay lại</button>
          <button class="v3-btn v3-btn-primary" :disabled="!selectedModelIds.length || loading" @click="goToStep3">
            Tiếp tục <ArrowRight :size="14" />
          </button>
        </div>
      </div>
    </template>

    <!-- ==================== STEP 3: KIỂM TRA & CHẠY (SCR-05.3 — mockup 0e6ff189) ==================== -->
    <template v-else-if="step === 3 && reviewData">
      <div class="v3-grid-2" style="margin-bottom:14px;">
        <!-- Tóm tắt cấu hình -->
        <div class="v3-card">
          <h3 class="v3-card-title" style="margin-bottom:10px;">Tóm tắt cấu hình</h3>
          <table class="v3-table">
            <tbody>
              <tr><td>Bộ dữ liệu</td><td><strong>{{ reviewData.dataset.name }} • {{ reviewData.dataset.version }}</strong></td></tr>
              <tr><td>Số audio hợp lệ</td><td><strong>{{ reviewData.dataset.valid_samples.toLocaleString('vi-VN') }}</strong></td></tr>
              <tr><td>Mô hình</td><td><strong>{{ reviewData.total_models }} mô hình</strong></td></tr>
              <tr><td>Tổng cấu hình</td><td><strong>{{ reviewData.total_solutions }}</strong></td></tr>
              <tr><td>Hình thức xử lý</td><td><strong>{{ reviewData.mode === 'replay' ? 'Replay Streaming' : 'Batch (Xử lý file)' }}</strong></td></tr>
              <tr><td>Ước tính thời gian</td><td><strong>{{ fmtEstTime(reviewData.est_seconds) }}</strong></td></tr>
            </tbody>
          </table>
        </div>

        <!-- Ma trận giải pháp -->
        <div class="v3-card" style="overflow-x:auto;">
          <h3 class="v3-card-title" style="margin-bottom:10px;">Ma trận giải pháp ({{ reviewData.total_solutions }})</h3>
          <table class="v3-table">
            <thead>
              <tr>
                <th>Mô hình</th>
                <th v-for="c in reviewData.config_columns" :key="c" style="text-align:center;">{{ c }}</th>
                <th class="v3-num">Tổng</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in reviewData.matrix" :key="row.model_id">
                <td style="display:flex; align-items:center; gap:6px;">
                  <ProviderBadgeIcon :model-id="row.model_id" :size="14" />
                  <strong>{{ row.display_name }}</strong>
                </td>
                <td v-for="c in reviewData.config_columns" :key="c" style="text-align:center;">
                  <CheckCircle2 v-if="row.config_codes.includes(c)" :size="16" color="#16794c" />
                  <span v-else style="color:#cbd5e1;">—</span>
                </td>
                <td class="v3-num"><strong>{{ row.solution_count }}</strong></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Kiểm tra kết quả đã có -->
      <div class="v3-card" style="margin-bottom:14px;">
        <div class="v3-grid-2" style="align-items:center;">
          <div>
            <div style="display:flex; align-items:center; gap:8px; font-weight:700; margin-bottom:4px;">
              <CheckCircle2 :size="18" color="#16794c" /> Kiểm tra kết quả đã có
            </div>
            <p style="margin:0 0 10px; font-size:13px; color:var(--v3-text-secondary);">
              Hệ thống đã tìm thấy <strong>{{ reviewData.reused_items.toLocaleString('vi-VN') }}</strong> kết quả tương thích và sẽ tái sử dụng.
            </p>
            <div class="v3-progress-track" style="height:10px; margin-bottom:8px;">
              <div class="v3-progress-fill" :style="{ width: `${reviewData.reuse_pct}%` }"></div>
            </div>
            <div style="display:flex; gap:18px; font-size:12.5px;">
              <span><strong class="v3-green-val">Tái sử dụng: {{ reviewData.reused_items }} ({{ reviewData.reuse_pct }}%)</strong></span>
              <span style="color:var(--v3-text-secondary);">Cần xử lý mới: <strong>{{ reviewData.missing_items }}</strong></span>
            </div>
          </div>

          <table class="v3-table">
            <thead><tr><th>Giải pháp</th><th class="v3-num">Đã có / Tổng lượt</th><th class="v3-num">Cần chạy</th></tr></thead>
            <tbody>
              <tr v-for="pm in reviewData.per_model_reuse" :key="pm.model_id">
                <td><strong>{{ pm.display_name }}</strong></td>
                <td class="v3-num v3-green-val">{{ pm.reused_runs }} / {{ pm.total_runs }}</td>
                <td class="v3-num">{{ pm.missing_runs }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Tùy chọn chạy + Dự kiến xử lý -->
      <div class="bw-s3-bottom">
        <div class="v3-card">
          <h3 class="v3-card-title" style="margin-bottom:12px;">Tùy chọn chạy</h3>
          <div class="v3-grid-2">
            <div style="display:flex; flex-direction:column; gap:10px;">
              <div style="display:flex; align-items:center; justify-content:space-between; gap:10px;">
                <span style="font-size:13px;">Số tiến trình song song</span>
                <select v-model.number="options.concurrency" class="v3-select" style="width:110px;">
                  <option :value="1">1</option><option :value="2">2</option><option :value="4">4</option>
                </select>
              </div>
              <div style="display:flex; align-items:center; justify-content:space-between; gap:10px;">
                <span style="font-size:13px;">Tài nguyên</span>
                <select v-model="options.resource" class="v3-select" style="width:140px;">
                  <option value="auto">GPU (nếu có)</option>
                  <option value="cpu">Chỉ CPU</option>
                </select>
              </div>
              <label style="display:flex; align-items:center; gap:8px; font-size:13px; cursor:pointer;">
                <input type="checkbox" :checked="options.max_retries > 0" @change="(e: any) => options.max_retries = e.target.checked ? 3 : 0" />
                Tự động chạy lại khi lỗi (tối đa 3 lần)
              </label>
            </div>
            <div style="display:flex; flex-direction:column; gap:10px;">
              <label style="display:flex; align-items:center; gap:8px; font-size:13px; cursor:pointer;">
                <input type="checkbox" v-model="options.only_missing" />
                Chỉ chạy các kết quả còn thiếu (tái sử dụng hợp lệ)
              </label>
              <label style="display:flex; align-items:center; gap:8px; font-size:13px; cursor:pointer;">
                <input type="checkbox" v-model="options.auto_html_report" />
                Tự động xuất báo cáo HTML sau khi hoàn tất
              </label>
              <div style="font-size:12px; color:var(--v3-text-muted);">
                Kết quả Benchmark luôn được lưu tự động vào hệ thống để đảm bảo khả năng truy xuất.
              </div>
            </div>
          </div>
        </div>

        <div class="v3-card" style="display:flex; flex-direction:column; justify-content:space-between; background:#f8fafc;">
          <div>
            <div style="display:flex; align-items:center; gap:6px; font-weight:700; margin-bottom:4px;">
              <Zap :size="16" color="#d97706" /> Dự kiến xử lý
            </div>
            <div style="font-size:22px; font-weight:700; color:var(--v3-text);">{{ reviewData.missing_items.toLocaleString('vi-VN') }} lượt mới</div>
            <div style="font-size:13px; color:var(--v3-text-secondary);">
              {{ fmtEstTime(reviewData.est_seconds) }}
              <span v-if="reviewData.est_cost_usd > 0"> • Ước tính Cloud: ~${{ reviewData.est_cost_usd }}</span>
            </div>
          </div>
          <div style="display:flex; gap:8px; margin-top:14px;">
            <button class="v3-btn" @click="step = 2"><ArrowLeft :size="14" /> Quay lại</button>
            <button class="v3-btn v3-btn-primary" style="flex:1;" :disabled="starting" @click="handleStartBenchmark">
              <Play :size="14" /> {{ starting ? 'Đang khởi chạy...' : 'Bắt đầu Benchmark' }}
            </button>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.bw-stepper { display: flex; align-items: center; justify-content: center; gap: 12px; margin-bottom: 18px; }
.bw-step { display: flex; align-items: center; gap: 8px; font-size: 13.5px; font-weight: 600; color: var(--v3-text-muted); cursor: pointer; padding-bottom: 6px; border-bottom: 2px solid transparent; }
.bw-step.done { color: var(--v3-text); }
.bw-step.active { color: var(--v3-green); border-bottom-color: var(--v3-green); }
.bw-num { width: 22px; height: 22px; border-radius: 50%; background: #e2e8f0; color: #475569; font-size: 12px; display: inline-flex; align-items: center; justify-content: center; }
.bw-step.active .bw-num { background: var(--v3-green); color: #fff; }
.bw-line { width: 80px; height: 2px; background: #e2e8f0; }
.bw-line.filled { background: #86efac; }
.bw-lbl { display: block; font-size: 12.5px; font-weight: 600; color: var(--v3-text-secondary); margin-bottom: 4px; }
.bw-s2-layout { display: grid; grid-template-columns: 340px 1fr; gap: 16px; align-items: start; }
.bw-model-list { display: flex; flex-direction: column; gap: 8px; height: 420px; overflow-y: auto; padding-right: 4px; }
.bw-unavail { margin-top: 10px; font-size: 12px; color: var(--v3-text-secondary); }
.bw-unavail a { color: var(--v3-green); font-weight: 600; }
.bw-model-card { display: flex; align-items: flex-start; gap: 10px; padding: 10px 12px; border: 1px solid var(--v3-border); border-radius: 4px; cursor: pointer; }
.bw-model-card.selected { background: #f3faf6; border-color: var(--v3-green-border); }
.bw-model-card.focused { outline: 2px solid var(--v3-green); }
.bw-tech-row { display: flex; align-items: flex-start; gap: 8px; padding: 8px 0; border-bottom: 1px solid #f1f5f9; font-size: 13px; cursor: pointer; }
.bw-tech-row.disabled { opacity: 0.45; cursor: not-allowed; }
.bw-tech-sub { font-size: 11.5px; color: var(--v3-text-muted); }
.bw-radio-card { display: flex; align-items: flex-start; gap: 8px; padding: 10px 12px; border: 1px solid var(--v3-border); border-radius: 4px; cursor: pointer; font-size: 13px; }
.bw-radio-card.checked { background: #f3faf6; border-color: var(--v3-green-border); }
.bw-bottom-bar { display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
.bw-summary-stats { display: flex; gap: 28px; flex-wrap: wrap; }
.bw-summary-stats div { display: flex; flex-direction: column; }
.bw-summary-stats strong { font-size: 15px; }
.bw-summary-stats span { font-size: 12px; color: var(--v3-text-muted); }
.bw-s3-bottom { display: grid; grid-template-columns: 1.5fr 1fr; gap: 14px; }
@media (max-width: 1000px) { .bw-s2-layout, .bw-s3-bottom { grid-template-columns: 1fr; } }
</style>
