<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  Mic, Upload, FileAudio, Layers, Settings2, Play, Square, Plus,
  Copy, Maximize2, Minimize2, CheckCircle2, BarChart2, AlertTriangle,
  AudioLines, FileCheck2, ChevronDown, ChevronRight, Edit3, RotateCcw,
  Download, Clock, X, Database, Loader2, Users
} from 'lucide-vue-next'
import { v3Api, type V3Model, type V3Technique } from '../../api/v3'
import { confirmDialog } from '../../composables/useConfirm'
import BackButton from '../../components/v3/BackButton.vue'
import { useRecorder } from '../../composables/useRecorder'
import ProviderBadgeIcon from '../../components/v3/ProviderBadgeIcon.vue'
import InlineDiffView from '../../components/v3/InlineDiffView.vue'
import LiveRecorderBar from '../../components/v3/LiveRecorderBar.vue'
import AudioQualityPanel from '../../components/v3/AudioQualityPanel.vue'

const route = useRoute()

// Source tabs
const sourceTab = ref<'live' | 'upload' | 'existing'>('live')
const bottomTab = ref<'compare' | 'errors' | 'audio' | 'reference'>('compare')
const showRefDrawer = ref(false)
const showTechDetails = ref(false)

// Catalog
const models = ref<V3Model[]>([])
const techniques = ref<V3Technique[]>([])
const datasets = ref<any[]>([])
const existingAudios = ref<any[]>([])

// Selected models & per-model technique configurations
const selectedModelIds = ref<string[]>([])
const modelTechMap = ref<Record<string, string[]>>({})
const showModelModal = ref(false)
const showConfigModal = ref(false)
const activeConfigModelId = ref<string>('')
const showAddDatasetModal = ref(false)
const targetDatasetId = ref<string>('')

// Audio / Session state
const currentAudioSample = ref<any | null>(null)
const currentSession = ref<any | null>(null)
const running = ref(false)
const errorMsg = ref('')
const infoMsg = ref('')
const showTimestamps = ref(true)
const showChunks = ref(false)

// Speaker separation ("tách giọng từng người"): done after the runs, on the whole session.
const splittingSpeakers = ref(false)
const speakerView = ref(true)
const SPEAKER_PALETTE = [
  { bg: '#e8f5ee', fg: '#166534' }, { bg: '#eff6ff', fg: '#1d4ed8' }, { bg: '#fef3c7', fg: '#92400e' },
  { bg: '#f3e8ff', fg: '#6b21a8' }, { bg: '#fee2e2', fg: '#991b1b' },
]
const hasSpeakerResults = computed(() => (currentSession.value?.runs || []).some((r: any) => r.speakers?.utterances?.length))
const canSplitSpeakers = computed(() =>
  !!currentSession.value?.id && (currentSession.value?.runs || []).some((r: any) => r.status === 'success') && !running.value,
)
function speakerColor(run: any, speaker: string) {
  const i = Math.max(0, (run.speakers?.speakers || []).indexOf(speaker))
  return SPEAKER_PALETTE[i % SPEAKER_PALETTE.length]
}
function fmtClock(s: number | null | undefined) {
  if (s == null) return ''
  const sec = Math.max(0, Math.round(s))
  return `${String(Math.floor(sec / 60)).padStart(2, '0')}:${String(sec % 60).padStart(2, '0')}`
}

async function splitSpeakers() {
  if (!currentSession.value?.id) return
  errorMsg.value = ''
  const geminiRuns = (currentSession.value.runs || []).filter(
    (r: any) => r.status === 'success' && models.value.find((m) => m.id === r.model_config_id)?.adapter_id === 'gemini',
  )
  let confirmCloud = false
  if (geminiRuns.length) {
    confirmCloud = await confirmDialog({
      title: 'Cho Gemini tự tách người nói?',
      message: 'Gemini tách lượt nói chính xác hơn theo ngữ cảnh nhưng phải gửi âm thanh tới Google và có thể phát sinh chi phí. ' +
        'Chọn "Quay lại" để chỉ tách người nói cục bộ trên máy này (miễn phí, không gửi dữ liệu đi) cho mọi mô hình.',
      details: geminiRuns.map((r: any) => r.solution_label),
      confirmText: 'Đồng ý, dùng Gemini',
      cancelText: 'Quay lại, chỉ tách cục bộ',
      tone: 'warning',
    })
  }
  splittingSpeakers.value = true
  infoMsg.value = 'Đang tách giọng từng người (lần đầu có thể mất vài chục giây để nạp mô hình)...'
  try {
    const res = await v3Api.splitSpeakers(currentSession.value.id, { confirm_cloud: confirmCloud })
    currentSession.value = res.session
    const failed = (res.report || []).filter((x: any) => !x.ok)
    infoMsg.value = failed.length
      ? `Đã tách người nói, ${failed.length} mô hình lỗi: ${failed.map((x: any) => `${x.label} (${x.error})`).join('; ')}`
      : 'Đã tách giọng từng người cho tất cả giải pháp.'
    speakerView.value = true
  } catch (e: any) {
    errorMsg.value = e?.message || 'Không tách được người nói.'
    infoMsg.value = ''
  } finally {
    splittingSpeakers.value = false
  }
}
const fullscreenCardId = ref<string | null>(null)
const transcriptAreaRef = ref<HTMLElement | null>(null)

// Reference editing
const refDraft = ref('')
const savingRef = ref(false)

// Live recorder
const recorder = useRecorder()
const micDevices = ref<MediaDeviceInfo[]>([])
const selectedMicId = ref('')
const liveElapsedSec = ref(0)
let liveTimer: number | null = null
const isRecording = computed(() => recorder.recState.value === 'recording' || recorder.recState.value === 'paused')

// ---- quality of the captured / selected audio (post-recording analysis)
const audioQuality = ref<any | null>(null)
const audioQualityLoading = ref(false)
const audioQualityError = ref('')
watch(() => currentAudioSample.value?.id, async (id) => {
  audioQuality.value = null
  audioQualityError.value = ''
  if (!id) return
  audioQualityLoading.value = true
  try {
    const q = await v3Api.getAudioQuality(id)
    if (currentAudioSample.value?.id === id) audioQuality.value = q
  } catch (e: any) {
    audioQualityError.value = e?.message || 'Không phân tích được âm thanh.'
  } finally {
    audioQualityLoading.value = false
  }
}, { immediate: true })

// Focus on the 3 main models + OpenAI placeholder
// The extra Gemini models exist to be compared against each other (same API, different model).
const FOCUSED_MODEL_IDS = new Set([
  'gemini',
  'gemini-3.5-transcribe',
  'gemini-transcribe-1',
  'gemini-3.8-flash',
  'parakeet-ctc-0.6b-vi-onnx',
  'gipformer1.5-68m-rnnt',
])
const PLACEHOLDER_MODEL_IDS = new Set(['openai-placeholder'])

// Only focused models that can actually run are offered for selection.
const availableModels = computed(() =>
  models.value.filter((m) => FOCUSED_MODEL_IDS.has(m.id) && m.status === 'ready' && m.enabled !== false)
)
const unavailableModels = computed(() =>
  models.value.filter((m) => (FOCUSED_MODEL_IDS.has(m.id) || PLACEHOLDER_MODEL_IDS.has(m.id)) && !(m.status === 'ready' && m.enabled !== false))
)
const totalSolutionsCount = computed(() => selectedModelIds.value.length)

const activeSolutionsSpec = computed(() =>
  selectedModelIds.value.map((mid) => {
    const m = models.value.find((x) => x.id === mid)
    const techs = modelTechMap.value[mid] || []
    const codes = techs
      .map((tid) => techniques.value.find((t) => t.id === tid)?.short_code)
      .filter(Boolean)
    return {
      model_id: mid,
      display_name: m?.display_name || mid,
      runtime_type: m?.runtime_type || 'local',
      config_label: codes.length ? codes.join('+') : 'RAW',
      technique_ids: techs,
    }
  })
)

// Techniques the live recorder genuinely applies while recording (B: level normalisation before the
// engine, E: transcript post-processing). A/C/D only exist in the file pipeline, so solutions using them
// run as Batch on the recorded audio after recording — they are never presented as live results.
const LIVE_TECHS = new Set(['audio_normalize', 'transcript_postprocess'])
const liveSplit = computed(() => {
  const live: any[] = []
  const batchAfter: any[] = []
  for (const s of activeSolutionsSpec.value) {
    // native-streaming engines (e.g. Gemini Live) receive raw audio directly: no live technique applies
    const native = models.value.find((m) => m.id === s.model_id)?.streaming_kind === 'native_streaming'
    if (s.technique_ids.every((t: string) => !native && LIVE_TECHS.has(t)) || (native && !s.technique_ids.length)) live.push(s)
    else batchAfter.push(s)
  }
  return { live, batchAfter }
})
const liveTargetMap = ref<Record<string, any>>({})
const liveActive = computed(() =>
  sourceTab.value === 'live' && ['connecting', 'loading', 'recording', 'paused', 'stopping'].includes(recorder.recState.value)
)
// One cell per selected solution, shown as soon as the models are chosen; live text / status flows into
// the cell of the matching recorder target.
const plannedCards = computed(() =>
  activeSolutionsSpec.value.map((s) => {
    const liveOk = liveSplit.value.live.includes(s)
    const tid = Object.keys(liveTargetMap.value).find((k) => {
      const m = liveTargetMap.value[k]
      return m.model_id === s.model_id && m.config_label === s.config_label
    })
    const t = liveActive.value && tid ? recorder.targets.value[tid] : null
    let status = 'idle'
    if (liveActive.value) status = !liveOk ? 'batch_after' : (!t || t.status === 'pending' ? 'loading' : t.status)
    else if (running.value) status = 'batch_running'
    const finals = (t?.finals || []).filter((f: any) => !f.silence && !f.failed)
    return {
      id: `${s.model_id}::${s.config_label}`,
      label: `${s.display_name} · ${s.config_label}`,
      modelId: s.model_id,
      status,
      reason: t?.reason || (t?.errors?.[0]?.message ?? ''),
      modeLabel: sourceTab.value === 'live' && liveOk ? (t?.mode === 'native_streaming' ? 'Streaming thực' : 'Streaming mô phỏng') : 'Batch',
      finals,
      partial: t?.partial?.text || '',
    }
  })
)
const showPlannedCards = computed(() => plannedCards.value.length > 0 && (liveActive.value || !currentSession.value?.runs?.length))
function streamingKindLabel(kind: string | null | undefined): string {
  if (kind === 'native_streaming') return 'Streaming thực'
  if (kind === 'chunked_streaming' || kind === 'buffered_streaming') return 'Streaming mô phỏng'
  return 'Batch'
}
function targetStatusLabel(st: string): string {
  return ({ idle: 'Chờ bắt đầu', pending: 'Đang chờ', loading: 'Đang tải mô hình', running: 'Đang nhận diện',
    finishing: 'Đang hoàn tất', completed: 'Hoàn tất', failed: 'Lỗi', ineligible: 'Không hỗ trợ',
    batch_after: 'Chạy Batch sau khi ghi', batch_running: 'Đang nhận diện' } as Record<string, string>)[st] || st
}
function cardIdleText(st: string): string {
  if (st === 'loading') return 'Đang tải mô hình… (lần đầu có thể mất 30–60 giây)'
  if (st === 'batch_running') return 'Đang nhận diện…'
  if (st === 'batch_after') return 'Kỹ thuật của giải pháp này không áp dụng khi ghi trực tiếp; sẽ chạy Batch trên bản ghi ngay sau khi dừng.'
  if (st === 'running') return 'Đang nghe… hãy bắt đầu nói.'
  if (st === 'finishing') return 'Đang hoàn tất đoạn cuối…'
  if (sourceTab.value === 'live') return 'Nhấn "Bắt đầu ghi" để nhận diện trực tiếp.'
  return currentAudioSample.value ? 'Nhấn "Bắt đầu nhận diện" để chạy.' : 'Chọn nguồn âm thanh để bắt đầu.'
}
function scrollLive(el: Element | null) {
  if (el) (el as HTMLElement).scrollTop = (el as HTMLElement).scrollHeight
}

const gridClass = computed(() => {
  const n = (currentSession.value?.runs?.length || activeSolutionsSpec.value.length || 1)
  if (n === 1) return 'exp-grid-1'
  if (n === 2) return 'exp-grid-2'
  if (n === 3) return 'exp-grid-3'
  return 'exp-grid-2'
})

const formattedTimer = computed(() => {
  const sec = sourceTab.value === 'live' && isRecording.value
    ? liveElapsedSec.value
    : Math.round(currentAudioSample.value?.duration_s || liveElapsedSec.value || 0)
  const mm = String(Math.floor(sec / 60)).padStart(2, '0')
  const ss = String(sec % 60).padStart(2, '0')
  return `${mm}:${ss}`
})

// ---- persisted selection (localStorage): which models are selected and each model's technique set
const SELECTION_KEY = 'speechlab.v3.experiments.selection'
let selectionRestored = false
function restoreSelection() {
  try {
    const raw = localStorage.getItem(SELECTION_KEY)
    if (!raw) return
    const saved = JSON.parse(raw) as { models?: string[]; techs?: Record<string, string[]> }
    const byId = new Map(models.value.filter((m) => FOCUSED_MODEL_IDS.has(m.id) && m.status === 'ready').map((m) => [m.id, m]))
    const ids = (saved.models || []).filter((id) => byId.has(id))
    const techMap: Record<string, string[]> = {}
    for (const id of ids) {
      const allowed = new Set(byId.get(id)?.compatible_technique_ids || [])
      techMap[id] = (saved.techs?.[id] || []).filter((t) => allowed.has(t))
    }
    if (ids.length) {
      selectedModelIds.value = ids
      modelTechMap.value = { ...modelTechMap.value, ...techMap }
    }
  } catch {
    localStorage.removeItem(SELECTION_KEY) // corrupted entry: ignore and reset
  }
}
watch([selectedModelIds, modelTechMap], () => {
  if (!selectionRestored) return // don't overwrite the saved choice with the pre-load empty state
  const techs: Record<string, string[]> = {}
  for (const id of selectedModelIds.value) techs[id] = modelTechMap.value[id] || []
  localStorage.setItem(SELECTION_KEY, JSON.stringify({ models: selectedModelIds.value, techs }))
}, { deep: true })

async function loadInitial() {
  try {
    const [mRes, tRes, dRes, aRes] = await Promise.all([
      v3Api.listModels(),
      v3Api.listTechniques(),
      v3Api.listDatasets(),
      v3Api.listAudio(),
    ])
    models.value = mRes.items
    techniques.value = tRes.items
    datasets.value = dRes.items || []
    existingAudios.value = aRes.items || []

    // Restore the saved model + configuration selection (survives reloads); fall back to all ready focused models
    restoreSelection()
    if (!selectedModelIds.value.length) {
      const ready = models.value.filter((m) => FOCUSED_MODEL_IDS.has(m.id) && m.status === 'ready')
      if (ready.length) selectedModelIds.value = ready.map((m) => m.id)
    }
    selectionRestored = true
    if (datasets.value.length && !targetDatasetId.value) {
      targetDatasetId.value = datasets.value[0].id
    }

    // Load session if navigated from History
    const sid = route.query.session as string | undefined
    if (sid) {
      await loadSessionById(sid)
    }
    if (route.query.tab === 'upload') sourceTab.value = 'upload'
    if (route.query.tab === 'existing') sourceTab.value = 'existing'
  } catch (e: any) {
    errorMsg.value = e?.message || 'Không thể tải danh sách mô hình.'
  }

  // Enumerate microphones best-effort
  try {
    if (navigator.mediaDevices?.enumerateDevices) {
      const devs = await navigator.mediaDevices.enumerateDevices()
      micDevices.value = devs.filter((d) => d.kind === 'audioinput')
      if (micDevices.value.length && !selectedMicId.value) {
        selectedMicId.value = micDevices.value[0].deviceId
      }
    }
  } catch {
    // ignore permission denial before recording
  }
}

async function loadSessionById(sid: string) {
  try {
    const sess = await v3Api.getExperiment(sid)
    currentSession.value = sess
    currentAudioSample.value = sess.audio_sample
    // Sync the toolbar with the loaded session so "Thử nghiệm thêm" reruns exactly these solutions.
    const ids: string[] = []
    const techMap: Record<string, string[]> = {}
    for (const r of sess.runs || []) {
      if (!ids.includes(r.model_config_id)) ids.push(r.model_config_id)
      const steps = (r.pipeline?.steps || r.steps || []) as any[]
      techMap[r.model_config_id] = steps.map((st: any) => st.id).filter(Boolean)
    }
    if (ids.length) {
      selectedModelIds.value = ids
      modelTechMap.value = { ...modelTechMap.value, ...techMap }
    }
    refDraft.value = sess.active_reference?.text || sess.runs?.[0]?.processed_text || ''
    if (sess.mode === 'upload') sourceTab.value = 'upload'
    else if (sess.mode === 'existing') sourceTab.value = 'existing'
    else sourceTab.value = 'live'
  } catch (e: any) {
    errorMsg.value = e?.message || 'Không tải được phiên thử nghiệm.'
  }
}

function confirmCloudUse(action: string) {
  const cloud = activeSolutionsSpec.value.filter((s) => s.runtime_type === 'cloud')
  return confirmDialog({
    title: 'Xác nhận dùng mô hình Cloud',
    message: `Phiên ${action} này gửi âm thanh tới dịch vụ Cloud bên ngoài và có thể phát sinh chi phí API.`,
    details: cloud.map((s) => `${s.display_name} · ${s.config_label}`),
    confirmText: 'Đồng ý, tiếp tục',
    tone: 'warning',
  })
}

async function handleLiveToggle() {
  errorMsg.value = ''
  if (isRecording.value) {
    await stopLiveRecording()
    return
  }
  if (!selectedModelIds.value.length) {
    errorMsg.value = 'Vui lòng chọn ít nhất một mô hình trước khi bắt đầu ghi âm.'
    showModelModal.value = true
    return
  }
  const hasCloud = activeSolutionsSpec.value.some((s) => s.runtime_type === 'cloud')
  if (hasCloud && !(await confirmCloudUse('ghi âm trực tiếp'))) {
    return
  }
  try {
    liveElapsedSec.value = 0
    const { live } = liveSplit.value
    if (!live.length) {
      errorMsg.value = 'Cần ít nhất một giải pháp có thể chạy trực tiếp (RAW, B. Chuẩn hóa âm lượng, E. Hậu xử lý văn bản). Các kỹ thuật A/C/D chỉ chạy Batch sau khi ghi âm.'
      return
    }
    const map: Record<string, any> = {}
    const targets = live.map((s, i) => {
      const id = `t${i}-${s.model_id}`.slice(0, 60)
      map[id] = s
      const mdl: any = models.value.find((m) => m.id === s.model_id)
      const hasB = s.technique_ids.includes('audio_normalize')
      const hasE = s.technique_ids.includes('transcript_postprocess')
      return {
        id,
        provider: models.value.find((m) => m.id === s.model_id)?.adapter_id || s.model_id,
        label: `${s.display_name} · ${s.config_label}`,
        preprocessing: hasB ? { dc_remove: true, highpass_hz: 80, normalize: 'rms', target_dbfs: -20 } : {},
        postprocessing: hasE ? { repair_boundaries: true, paragraphs: true } : { repair_boundaries: false, paragraphs: false },
        // model-defined live behaviour (e.g. TriDuc Phase 1: hard 10 s cuts) and the exact model id
        ...(mdl?.params?.live ? { live: mdl.params.live } : {}),
        model: mdl?.model_id,
      }
    })
    liveTargetMap.value = map
    currentSession.value = null
    await recorder.start({
      deviceId: selectedMicId.value || undefined,
      targets,
      confirmCloud: hasCloud,
    } as any)
    liveTimer = window.setInterval(() => {
      liveElapsedSec.value += 1
    }, 1000)
  } catch (e: any) {
    errorMsg.value = e?.message || 'Không thể khởi động microphone. Kiểm tra quyền trình duyệt.'
  }
}

async function stopLiveRecording() {
  if (liveTimer) {
    clearInterval(liveTimer)
    liveTimer = null
  }
  try {
    await recorder.stop()
    const recId = (recorder as any).recordingId?.value
    if (recId) {
      const sample = await v3Api.registerFromRecording(recId)
      currentAudioSample.value = sample
      // Persist what the models produced DURING the recording (no re-run).
      const solutions = Object.entries(liveTargetMap.value).map(([target_id, sol]: [string, any]) => ({
        target_id, model_id: sol.model_id, technique_ids: sol.technique_ids,
      }))
      let sess = await v3Api.persistLiveExperiment({ recording_id: recId, audio_sample_id: sample.id, solutions })
      currentSession.value = sess
      // Solutions whose techniques are not applied live run as Batch on the same recording, same session.
      const after = liveSplit.value.batchAfter
      if (after.length) {
        running.value = true
        infoMsg.value = `Đang chạy ${after.length} giải pháp Batch trên bản ghi âm (kỹ thuật không áp dụng khi ghi trực tiếp)...`
        try {
          sess = await v3Api.runExperiment({
            mode: 'live',
            audio_sample_id: sample.id,
            solutions: after.map((s: any) => ({ model_id: s.model_id, technique_ids: s.technique_ids })),
            confirm_cloud: after.some((s: any) => s.runtime_type === 'cloud'),
            session_id: sess.id,
          })
          currentSession.value = sess
        } finally {
          running.value = false
        }
      }
      const firstOk = (sess.runs || []).find((r: any) => r.status === 'success')
      if (!refDraft.value && firstOk) refDraft.value = firstOk.processed_text || firstOk.raw_text || ''
      infoMsg.value = 'Đã lưu kết quả ghi âm trực tiếp vào lịch sử thử nghiệm.'
    }
  } catch (e: any) {
    errorMsg.value = e?.message || 'Lỗi khi hoàn tất ghi âm.'
  }
}

// Inline reference editor (script chuẩn) shown next to the audio, before any recognition has run.
const inlineRef = ref('')
watch(
  [() => currentAudioSample.value?.id, () => currentSession.value?.active_reference?.text],
  () => {
    inlineRef.value = currentSession.value?.active_reference?.text || currentAudioSample.value?.ref_text || ''
  },
  { immediate: true },
)

async function loadRefFile(ev: Event) {
  const input = ev.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  try {
    inlineRef.value = (await file.text()).replace(/^\uFEFF/, '').trim()
  } finally {
    input.value = ''
  }
}

async function saveInlineRef(status: 'draft' | 'verified') {
  refDraft.value = inlineRef.value
  await submitReference(status)
  if (!errorMsg.value && currentAudioSample.value) {
    currentAudioSample.value = { ...currentAudioSample.value, ref_text: inlineRef.value.trim(), ref_status: status }
  }
}

async function handleFileUpload(ev: Event) {
  const input = ev.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  errorMsg.value = ''
  infoMsg.value = 'Đang tải và chuẩn hóa âm thanh 16kHz WAV...'
  try {
    const sample = await v3Api.uploadAudio(file)
    currentAudioSample.value = sample
    currentSession.value = null
    infoMsg.value = `Đã tải file "${sample.filename}" (${sample.duration_s.toFixed(1)}s). Chọn mô hình và nhấn Bắt đầu nhận diện.`
    const aRes = await v3Api.listAudio()
    existingAudios.value = aRes.items || []
  } catch (e: any) {
    errorMsg.value = e?.message || 'Tải file thất bại.'
    infoMsg.value = ''
  } finally {
    input.value = ''
  }
}

function selectExistingAudio(sample: any) {
  currentAudioSample.value = sample
  currentSession.value = null
  refDraft.value = sample.ref_text || ''
  infoMsg.value = `Đã chọn "${sample.filename}" (${sample.duration_s?.toFixed(1) || 0}s).`
}

async function runRecognitionOnCurrentAudio(modeOverride?: string) {
  errorMsg.value = ''
  if (!currentAudioSample.value) {
    errorMsg.value = 'Chưa có nguồn âm thanh. Hãy ghi âm, tải file hoặc chọn âm thanh có sẵn.'
    return
  }
  if (!selectedModelIds.value.length) {
    errorMsg.value = 'Vui lòng chọn ít nhất một mô hình trước khi nhận diện.'
    showModelModal.value = true
    return
  }
  const hasCloud = activeSolutionsSpec.value.some((s) => s.runtime_type === 'cloud')
  if (hasCloud && !(await confirmCloudUse('nhận diện'))) {
    return
  }
  running.value = true
  infoMsg.value = ''
  try {
    const sess = await v3Api.runExperiment({
      mode: modeOverride || sourceTab.value,
      audio_sample_id: currentAudioSample.value.id,
      solutions: activeSolutionsSpec.value.map((s) => ({
        model_id: s.model_id,
        technique_ids: s.technique_ids,
      })),
      confirm_cloud: hasCloud,
      session_id: currentSession.value?.id || null,
    })
    currentSession.value = sess
    if (!refDraft.value && sess.runs?.length) {
      const firstOk = sess.runs.find((r: any) => r.status === 'success')
      if (firstOk) refDraft.value = firstOk.processed_text || firstOk.raw_text || ''
    }
    infoMsg.value = 'Đã hoàn tất nhận diện.'
  } catch (e: any) {
    errorMsg.value = e?.message || 'Nhận diện thất bại.'
  } finally {
    running.value = false
  }
}

// Compare texts ignoring case, punctuation and spacing (same idea as the normalized WER).
function normForCompare(t: string): string {
  return (t || '').normalize('NFC').toLowerCase().replace(/[^\p{L}\p{N}\s]/gu, ' ').replace(/\s+/g, ' ').trim()
}

async function submitReference(status: 'draft' | 'verified') {
  if (!currentAudioSample.value) return
  if (!refDraft.value.trim()) {
    errorMsg.value = 'Vui lòng nhập văn bản chuẩn trước khi lưu.'
    return
  }
  // A reference that is just one model's unedited output makes that model score 0% and every other model
  // look wrong: warn before verifying, and record where the reference came from.
  let origin = 'manual'
  let notes = ''
  if (status === 'verified') {
    const ref = normForCompare(refDraft.value)
    const same = (currentSession.value?.runs || []).filter(
      (r: any) => r.status === 'success' && normForCompare(r.processed_text || r.raw_text || '') === ref,
    )
    if (same.length) {
      const labels = same.map((r: any) => r.solution_label)
      const ok = await confirmDialog({
        title: 'Văn bản chuẩn đang trùng 100% với kết quả của mô hình',
        message: 'Văn bản chuẩn phải là lời nói đúng do người nghe lại và sửa. Nếu xác minh nguyên kết quả của một mô hình, mô hình đó sẽ luôn đạt WER 0% và các mô hình khác bị tính lỗi ở mọi chỗ khác nó, nên kết quả so sánh không còn khách quan.',
        details: [...labels.map((l: string) => `Trùng với: ${l}`), 'Hãy bấm "Nghe lại" và sửa các từ nhận diện sai trước khi xác minh.'],
        confirmText: 'Vẫn xác minh',
        cancelText: 'Quay lại sửa',
        tone: 'warning',
      })
      if (!ok) return
      origin = 'model_output_unedited'
      notes = `Văn bản chuẩn trùng nguyên văn kết quả của: ${labels.join(', ')}`
    }
  }
  savingRef.value = true
  errorMsg.value = ''
  try {
    await v3Api.saveReference(currentAudioSample.value.id, {
      text: refDraft.value.trim(),
      status,
      origin,
      notes,
      session_id: currentSession.value?.id,
    })
    if (currentSession.value?.id) {
      currentSession.value = await v3Api.getExperiment(currentSession.value.id)
    }
    infoMsg.value = status === 'verified'
      ? 'Đã xác minh văn bản chuẩn và tính WER/CER cho tất cả giải pháp.'
      : 'Đã lưu bản nháp văn bản chuẩn.'
  } catch (e: any) {
    errorMsg.value = e?.message || 'Lỗi lưu văn bản chuẩn.'
  } finally {
    savingRef.value = false
  }
}

async function addCurrentToDataset() {
  if (!currentAudioSample.value || !targetDatasetId.value) return
  try {
    await v3Api.modifyDatasetSamples(targetDatasetId.value, {
      add_ids: [currentAudioSample.value.id],
      notes: `Thêm từ phiên thử nghiệm ${currentSession.value?.code || ''}`,
    })
    if (currentSession.value?.id) {
      currentSession.value = await v3Api.getExperiment(currentSession.value.id)
    }
    showAddDatasetModal.value = false
    infoMsg.value = 'Đã thêm mẫu âm thanh vào bộ dữ liệu nghiên cứu.'
  } catch (e: any) {
    errorMsg.value = e?.message || 'Không thể thêm vào bộ dữ liệu.'
  }
}

function toggleModelSelection(mid: string) {
  const idx = selectedModelIds.value.indexOf(mid)
  if (idx >= 0) selectedModelIds.value.splice(idx, 1)
  else selectedModelIds.value.push(mid)
}

function toggleTechForModel(mid: string, tid: string) {
  const cur = modelTechMap.value[mid] ? [...modelTechMap.value[mid]] : []
  const idx = cur.indexOf(tid)
  if (idx >= 0) cur.splice(idx, 1)
  else cur.push(tid)
  modelTechMap.value = { ...modelTechMap.value, [mid]: cur }
}

function openConfigPopup() {
  if (!selectedModelIds.value.length) {
    showModelModal.value = true
    return
  }
  activeConfigModelId.value = selectedModelIds.value[0]
  showConfigModal.value = true
}

function copyText(txt: string) {
  navigator.clipboard?.writeText(txt || '')
  infoMsg.value = 'Đã sao chép văn bản vào clipboard.'
}

function toggleFullscreen(cardId?: string) {
  if (document.fullscreenElement) {
    document.exitFullscreen?.()
    fullscreenCardId.value = null
  } else {
    fullscreenCardId.value = cardId || 'all'
    transcriptAreaRef.value?.requestFullscreen?.().catch(() => {})
  }
}

function useAsDraft(text: string) {
  refDraft.value = text
  bottomTab.value = 'reference'
  showRefDrawer.value = true
}

function playCommonAudio() {
  bottomTab.value = 'audio'
}

watch(() => route.query.session, (sid) => {
  if (typeof sid === 'string' && sid) loadSessionById(sid)
})

onMounted(loadInitial)
onUnmounted(() => {
  if (liveTimer) clearInterval(liveTimer)
})
</script>

<template>
  <div class="v3-page">
    <BackButton v-if="route.query.session" to="/history" label="Quay lại lịch sử thử nghiệm" />
    <div class="v3-page-head">
      <div>
        <h1 class="v3-page-title">Thử nghiệm nhận diện giọng nói</h1>
        <p class="v3-page-sub">Thử nghiệm giọng nói trực tiếp hoặc tải file âm thanh với Gemini, Parakeet (ONNX) và Gipformer 1.5 RNN-T.</p>
      </div>
    </div>

    <!-- 3 Focused Source Tabs: Live Voice, File Upload, Sample Files -->
    <div class="v3-tabs">
      <button class="v3-tab" :class="{ active: sourceTab === 'live' }" @click="sourceTab = 'live'">
        <Mic :size="15" /> Ghi âm trực tiếp
      </button>
      <button class="v3-tab" :class="{ active: sourceTab === 'upload' }" @click="sourceTab = 'upload'">
        <Upload :size="15" /> Tải file âm thanh
      </button>
      <button class="v3-tab" :class="{ active: sourceTab === 'existing' }" @click="sourceTab = 'existing'">
        <FileAudio :size="15" /> File mẫu có sẵn
      </button>
    </div>

    <!-- Compact Toolbar -->
    <div class="v3-filter-bar" style="justify-content:space-between;">
      <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
        <button class="v3-btn" @click="showModelModal = true">
          <Layers :size="14" /> Mô hình ({{ selectedModelIds.length }}) <ChevronDown :size="13" />
        </button>
        <router-link to="/models?tab=connections" class="v3-btn" style="text-decoration:none;">
          <Settings2 :size="14" /> API Key (Gemini / OpenAI)
        </router-link>

        <!-- Live source controls -->
        <template v-if="sourceTab === 'live'">
          <select v-model="selectedMicId" class="v3-select" style="max-width:220px;">
            <option v-if="!micDevices.length" value="">Microphone mặc định</option>
            <option v-for="d in micDevices" :key="d.deviceId" :value="d.deviceId">
              {{ d.label || 'Microphone' }}
            </option>
          </select>
          <LiveRecorderBar
            :state="recorder.recState.value"
            :levels="recorder.levels.value"
            :level="recorder.level.value"
            :duration-s="recorder.durationS.value"
            :level-db="recorder.levelDb.value"
            :peak-db="recorder.peakDb.value"
            @start="handleLiveToggle"
            @stop="handleLiveToggle"
            @pause="recorder.pause()"
            @resume="recorder.resume()"
          />
          <button v-if="currentAudioSample" class="v3-btn v3-btn-sm" title="Nghe lại bản ghi" @click="playCommonAudio">
            <Play :size="13" />
          </button>
        </template>

        <!-- Upload source controls -->
        <template v-else-if="sourceTab === 'upload'">
          <label class="v3-btn" style="cursor:pointer;">
            <Upload :size="14" /> Chọn file (WAV/MP3/M4A...)
            <input type="file" accept=".wav,.mp3,.m4a,.flac,.ogg,.webm,.opus" style="display:none;" @change="handleFileUpload" />
          </label>
          <span v-if="currentAudioSample" class="v3-badge v3-badge-gray">{{ currentAudioSample.filename }} ({{ currentAudioSample.duration_s?.toFixed(1) }}s)</span>
          <button class="v3-btn v3-btn-primary" :disabled="running || !currentAudioSample" @click="runRecognitionOnCurrentAudio('upload')">
            <Play :size="14" /> {{ running ? 'Đang nhận diện...' : 'Bắt đầu nhận diện' }}
          </button>
        </template>

        <!-- Existing audio controls -->
        <template v-else>
          <select
            class="v3-select"
            style="min-width:280px; max-width:380px;"
            :value="currentAudioSample?.id || ''"
            @change="(e: any) => { const s = existingAudios.find(x => x.id === e.target.value); if (s) selectExistingAudio(s) }"
          >
            <option value="">— Chọn file mẫu có sẵn —</option>
            <option v-for="a in existingAudios" :key="a.id" :value="a.id">
              {{ a.filename }} ({{ a.duration_s?.toFixed(1) }}s){{ a.ref_text ? ' · Có script chuẩn' : '' }}
            </option>
          </select>
          <button class="v3-btn v3-btn-primary" :disabled="running || !currentAudioSample" @click="runRecognitionOnCurrentAudio('existing')">
            <Play :size="14" /> {{ running ? 'Đang nhận diện...' : 'Bắt đầu nhận diện' }}
          </button>
        </template>
      </div>

      <div style="display:flex; align-items:center; gap:8px;">
        <button v-if="currentAudioSample" class="v3-btn" style="color:var(--v3-green); border-color:var(--v3-green-border);" :disabled="running" @click="runRecognitionOnCurrentAudio()">
          <Plus :size="14" /> Thử nghiệm thêm
        </button>
      </div>
    </div>

    <div v-if="errorMsg" class="v3-card" style="margin-bottom:12px; border-color:#fecaca; background:#fef2f2; color:#991b1b;">{{ errorMsg }}</div>
    <div v-if="infoMsg" class="v3-card" style="margin-bottom:12px; border-color:#bbf7d0; background:#f0fdf4; color:#166534;">{{ infoMsg }}</div>

    <!-- Always-visible Audio Player & Script Chuẩn for current sample/upload/recording -->
    <div v-if="currentAudioSample && !liveActive" class="v3-card exp-preview-card">
      <div class="exp-preview-audio">
        <div style="display:flex; align-items:center; justify-content:space-between; gap:8px; margin-bottom:6px;">
          <div style="display:flex; align-items:center; gap:8px; min-width:0;">
            <AudioLines :size="15" color="#16794c" />
            <strong style="font-size:13.5px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">{{ currentAudioSample.filename }}</strong>
            <span class="v3-badge v3-badge-gray">{{ currentAudioSample.duration_s?.toFixed(1) }}s</span>
          </div>
          <a :href="v3Api.audioStreamUrl(currentAudioSample.id)" download class="v3-btn v3-btn-sm">
            <Download :size="13" /> Tải WAV
          </a>
        </div>
        <audio controls :src="v3Api.audioStreamUrl(currentAudioSample.id)" style="width:100%; height:36px;"></audio>
      </div>
      <div class="exp-preview-ref">
        <div style="display:flex; align-items:center; justify-content:space-between; gap:8px; margin-bottom:6px;">
          <div style="display:flex; align-items:center; gap:6px;">
            <FileCheck2 :size="15" color="#16794c" />
            <strong style="font-size:13.5px;">Script chuẩn (Văn bản gốc)</strong>
            <span
              v-if="(currentSession?.active_reference?.status || currentAudioSample.ref_status) === 'verified'"
              class="v3-badge v3-badge-green"
            >
              ✓ Đã xác minh
            </span>
          </div>
          <label class="v3-btn v3-btn-sm" style="cursor:pointer;" title="Nạp script chuẩn từ file .txt">
            <Upload :size="12" /> Nạp file .txt
            <input type="file" accept=".txt,text/plain" style="display:none;" data-testid="ref-file" @change="loadRefFile" />
          </label>
        </div>
        <textarea
          v-model="inlineRef"
          class="exp-inline-ref"
          rows="3"
          data-testid="inline-ref"
          placeholder="Dán script chuẩn (lời nói đúng, do người nghe lại và sửa) để tính WER/CER. Không dùng kết quả của model làm chuẩn."
        ></textarea>
        <div style="display:flex; align-items:center; gap:8px; margin-top:6px; flex-wrap:wrap;">
          <button class="v3-btn v3-btn-sm v3-btn-primary" :disabled="savingRef || !inlineRef.trim()" data-testid="inline-ref-verify" @click="saveInlineRef('verified')">
            <FileCheck2 :size="12" /> Lưu chuẩn &amp; tính WER
          </button>
          <button class="v3-btn v3-btn-sm" :disabled="savingRef || !inlineRef.trim()" data-testid="inline-ref-draft" @click="saveInlineRef('draft')">Lưu nháp</button>
          <span class="muted" style="font-size:12px;">
            {{ currentSession ? 'Lưu xong sẽ tính lại WER cho các giải pháp đã chạy.' : 'Lưu trước, rồi nhận diện: WER được tính tự động.' }}
          </span>
        </div>
      </div>
    </div>

    <!-- Active solutions chips bar -->
    <div class="exp-chips-bar">
      <span style="font-size:13px; color:var(--v3-text-secondary);">
        Giải pháp {{ currentSession ? 'đã chạy' : 'đã chọn' }}:
        <strong>{{ currentSession?.runs?.length || activeSolutionsSpec.length }}</strong>
      </span>
      <span
        v-for="(sol, i) in (currentSession?.runs || activeSolutionsSpec)"
        :key="i"
        class="v3-badge v3-badge-green"
      >
        {{ sol.solution_label || `${sol.display_name} · ${sol.config_label}` }}
      </span>
      <button
        v-if="audioQuality && !liveActive"
        class="exp-aq-chip"
        :class="`exp-aq-${audioQuality.verdict}`"
        title="Xem đánh giá chất lượng âm thanh thu được"
        @click="bottomTab = 'audio'"
      >
        Âm thanh: <strong>{{ audioQuality.verdict_label }}</strong>
        <span v-if="audioQuality.level_vs_target"> · {{ audioQuality.level_vs_target.text }}</span>
      </button>
      <div style="margin-left:auto; display:flex; align-items:center; gap:10px; font-size:12.5px;">
        <label style="display:flex; align-items:center; gap:4px; cursor:pointer;">
          <input type="checkbox" v-model="showTimestamps" /> Mốc thời gian
        </label>
        <label style="display:flex; align-items:center; gap:4px; cursor:pointer;">
          <input type="checkbox" v-model="showChunks" /> Xem từng đoạn
        </label>
        <label v-if="hasSpeakerResults" style="display:flex; align-items:center; gap:4px; cursor:pointer;">
          <input type="checkbox" v-model="speakerView" data-testid="speaker-view" /> Theo người nói
        </label>
        <button
          class="v3-btn v3-btn-sm"
          data-testid="btn-split-speakers"
          :disabled="!canSplitSpeakers || splittingSpeakers"
          title="Tách lời nói thành từng người (người nói được gán nhãn ẩn danh)"
          @click="splitSpeakers"
        >
          <Loader2 v-if="splittingSpeakers" :size="13" class="exp-spin" />
          <Users v-else :size="13" />
          {{ splittingSpeakers ? 'Đang tách...' : 'Tách giọng từng người' }}
        </button>
        <button class="v3-btn v3-btn-sm" @click="toggleFullscreen()">
          <Maximize2 :size="13" /> Toàn màn hình
        </button>
      </div>
    </div>

    <!-- Transcript Comparison Cards (SCR-02.1 & SCR-02.6) -->
    <div v-if="sourceTab === 'live' && !isRecording && liveSplit.batchAfter.length" class="exp-live-note">
      <AlertTriangle :size="14" />
      <span>
        Chạy trực tiếp khi ghi: <strong>{{ liveSplit.live.map((s: any) => `${s.display_name} · ${s.config_label}`).join(', ') || 'không có' }}</strong>.
        Chạy Batch sau khi ghi (kỹ thuật A/C/D không áp dụng trực tiếp):
        <strong>{{ liveSplit.batchAfter.map((s: any) => `${s.display_name} · ${s.config_label}`).join(', ') }}</strong>.
      </span>
    </div>

    <div ref="transcriptAreaRef" class="exp-transcript-grid" :class="showPlannedCards ? (plannedCards.length === 1 ? 'exp-grid-1' : plannedCards.length === 3 ? 'exp-grid-3' : 'exp-grid-2') : gridClass">
      <template v-if="showPlannedCards">
        <div v-for="c in plannedCards" :key="c.id" class="v3-card exp-card">
          <div class="exp-card-head">
            <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
              <ProviderBadgeIcon :model-id="c.modelId" :size="16" />
              <strong style="font-size:14px;">{{ c.label }}</strong>
              <span class="v3-badge" :class="c.status === 'failed' || c.status === 'ineligible' ? 'v3-badge-red' : (c.status === 'running' || c.status === 'batch_running') ? 'v3-badge-green' : 'v3-badge-gray'">
                <Loader2 v-if="c.status === 'loading' || c.status === 'batch_running' || c.status === 'finishing'" :size="12" class="exp-spin" />
                {{ targetStatusLabel(c.status) }}
              </span>
              <span class="v3-badge v3-badge-gray">{{ c.modeLabel }}</span>
            </div>
          </div>
          <div :ref="(el) => scrollLive(el as Element)" class="exp-card-body exp-live-body">
            <div v-if="c.status === 'failed' || c.status === 'ineligible'" style="color:var(--v3-red); font-size:13px;">
              <strong>Lỗi:</strong> {{ c.reason }}
            </div>
            <div v-else class="v3-diff-flow">
              <template v-for="(f, fi) in c.finals" :key="fi">
                <span v-if="showTimestamps" class="exp-ts">[{{ (f.start || 0).toFixed(1) }}s]</span>
                <span class="exp-live-text">{{ f.display_text || f.text }}</span>{{ ' ' }}
              </template>
              <span v-if="c.partial" class="exp-live-partial">{{ c.partial }}</span>
              <span v-if="c.status === 'running'" class="exp-live-caret"></span>
              <span v-if="!c.finals.length && !c.partial" class="exp-live-placeholder" style="color:var(--v3-text-secondary);">{{ cardIdleText(c.status) }}</span>
            </div>
          </div>
        </div>
      </template>
      <template v-else-if="currentSession?.runs?.length">
        <div v-for="run in currentSession.runs" :key="run.id" class="v3-card exp-card">
          <div class="exp-card-head">
            <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
              <ProviderBadgeIcon :model-id="run.model_config_id" :size="16" />
              <strong style="font-size:14px;">{{ run.solution_label }}</strong>
              <span class="v3-badge" :class="run.status === 'success' ? 'v3-badge-green' : 'v3-badge-red'">
                <CheckCircle2 v-if="run.status === 'success'" :size="12" />
                {{ run.status === 'success' ? 'Hoàn tất' : 'Lỗi' }}
              </span>
              <span class="v3-badge v3-badge-gray">
                {{ streamingKindLabel(run.streaming_kind) }}
              </span>
              <span
                v-if="run.evaluation"
                class="v3-badge"
                :class="run.evaluation.wer === 0 ? 'v3-badge-green' : 'v3-badge-amber'"
                :title="run.evaluation.wer === 0 ? 'Khớp hoàn toàn với văn bản chuẩn (không có từ sai/thiếu/thừa)' : 'Tỷ lệ lỗi từ so với văn bản chuẩn đã xác minh'"
              >
                WER {{ run.evaluation.wer }}%{{ run.evaluation.wer === 0 ? ' · khớp hoàn toàn' : '' }}
              </span>
              <span v-else-if="run.status === 'success'" class="v3-badge v3-badge-gray" title="Cần văn bản chuẩn đã xác minh để tính WER">Chưa đánh giá</span>
            </div>
            <div style="display:flex; gap:6px;">
              <button class="v3-btn v3-btn-sm" title="Sao chép" @click="copyText(run.processed_text || run.raw_text)">
                <Copy :size="13" />
              </button>
              <button class="v3-btn v3-btn-sm" title="Dùng làm nháp văn bản chuẩn" @click="useAsDraft(run.processed_text || run.raw_text)">
                <Edit3 :size="13" />
              </button>
            </div>
          </div>

          <div class="exp-card-body">
            <div v-if="run.status === 'failed'" style="color:var(--v3-red); font-size:13px;">
              <strong>Lỗi nhận diện:</strong> {{ run.error_message }}
            </div>
            <template v-else>
              <div v-if="speakerView && run.speakers?.utterances?.length" class="exp-speakers" data-testid="speaker-turns">
                <div class="exp-spk-legend">
                  <span
                    v-for="sp in run.speakers.speakers" :key="sp" class="exp-spk-chip"
                    :style="{ background: speakerColor(run, sp).bg, color: speakerColor(run, sp).fg }"
                  >{{ sp }}</span>
                  <span class="exp-spk-method">{{ run.speakers.method === 'gemini' ? 'Gemini' : 'Sortformer (cục bộ)' }}</span>
                </div>
                <div v-for="(u, ui) in run.speakers.utterances" :key="ui" class="exp-spk-row">
                  <span class="exp-spk-chip" :style="{ background: speakerColor(run, u.speaker).bg, color: speakerColor(run, u.speaker).fg }">{{ u.speaker }}</span>
                  <span v-if="showTimestamps && u.start != null" class="exp-ts">[{{ fmtClock(u.start) }}]</span>
                  <span>{{ u.text }}</span>
                </div>
                <p v-if="run.speakers.note" class="exp-spk-note">{{ run.speakers.note }}</p>
              </div>
              <InlineDiffView
                v-else-if="run.evaluation?.alignment?.length"
                :alignment="run.evaluation.alignment"
                :fallback-text="run.processed_text || run.raw_text"
              />
              <div v-else-if="showChunks && run.segments?.length" class="exp-chunks">
                <div v-for="(seg, si) in run.segments" :key="si" class="exp-chunk-row">
                  <span v-if="showTimestamps" class="exp-ts">[{{ (seg.start || 0).toFixed(1) }}s – {{ (seg.end || 0).toFixed(1) }}s]</span>
                  <span>{{ seg.text }}</span>
                </div>
              </div>
              <div v-else class="v3-diff-flow">{{ run.processed_text || run.raw_text || '(Không phát hiện lời nói)' }}</div>
            </template>
          </div>
        </div>
      </template>

      <div v-else class="v3-card" style="grid-column: 1 / -1;">
        <div class="v3-empty">
          <Mic :size="28" style="opacity:0.45;" />
          <h4>Sẵn sàng thử nghiệm nhận diện</h4>
          <p>Chọn mô hình ở thanh công cụ phía trên, sau đó ghi âm trực tiếp, tải file hoặc chọn âm thanh có sẵn để so sánh kết quả song song.</p>
        </div>
      </div>
    </div>

    <!-- Diff Legend Bar (only when reference evaluation is present) -->
    <div v-if="currentSession?.runs?.some((r: any) => r.evaluation?.alignment?.length)" class="exp-legend">
      <span><i class="leg-box leg-green"></i> <strong>Chữ xanh:</strong> Từ đúng (theo văn bản chuẩn)</span>
      <span><strong style="color:#dc2626; text-decoration:line-through;">Chữ đỏ gạch:</strong> Từ nhận diện sai</span>
      <span><i class="v3-diff-del" style="font-size:11px;">từ</i> Khung nét đứt: Từ bị thiếu</span>
      <span><i class="v3-diff-ins" style="font-size:11px;">từ</i> Từ thừa</span>
    </div>

    <!-- Bottom Focused Tabs: Comparison & Audio Playback -->
    <div class="v3-card" style="margin-top:12px;">
      <div class="v3-tabs" style="margin-bottom:12px;">
        <button class="v3-tab" :class="{ active: bottomTab === 'compare' }" @click="bottomTab = 'compare'">
          <BarChart2 :size="14" /> So sánh kết quả
        </button>
        <button class="v3-tab" :class="{ active: bottomTab === 'audio' }" @click="bottomTab = 'audio'">
          <AudioLines :size="14" /> Bản ghi âm chung
        </button>
        <button class="v3-tab" :class="{ active: bottomTab === 'reference' }" @click="bottomTab = 'reference'">
          <FileCheck2 :size="14" /> Script chuẩn &amp; tính WER
        </button>
      </div>

      <!-- Tab: Compare Results -->
      <div v-if="bottomTab === 'compare'">
        <table class="v3-table">
          <thead>
            <tr>
              <th>Giải pháp</th>
              <th>Trạng thái</th>
              <th class="v3-num">Độ trễ (TTFT)</th>
              <th class="v3-num">RTF</th>
              <th class="v3-num">Tổng số từ</th>
              <th class="v3-num">Sai từ</th>
              <th class="v3-num">Thiếu từ</th>
              <th class="v3-num">Thừa từ</th>
              <th class="v3-num">WER</th>
              <th class="v3-num">CER</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in (currentSession?.runs || [])" :key="r.id">
              <td style="display:flex; align-items:center; gap:8px;">
                <ProviderBadgeIcon :model-id="r.model_config_id" :size="14" />
                <strong>{{ r.solution_label }}</strong>
              </td>
              <td>
                <span class="v3-badge" :class="r.status === 'success' ? 'v3-badge-green' : 'v3-badge-red'">
                  {{ r.status === 'success' ? 'Hoàn tất' : 'Lỗi' }}
                </span>
              </td>
              <td class="v3-num">{{ r.ttft_ms != null ? `${(r.ttft_ms / 1000).toFixed(2)} s` : '—' }}</td>
              <td class="v3-num">{{ r.rtf != null ? `${r.rtf.toFixed(2)}×` : '—' }}</td>
              <td class="v3-num">{{ r.evaluation?.hyp_words ?? (r.processed_text ? r.processed_text.split(/\s+/).length : '—') }}</td>
              <td class="v3-num">{{ r.evaluation?.substitutions ?? '—' }}</td>
              <td class="v3-num">{{ r.evaluation?.deletions ?? '—' }}</td>
              <td class="v3-num">{{ r.evaluation?.insertions ?? '—' }}</td>
              <td class="v3-num">
                <span v-if="r.evaluation?.wer != null" class="v3-badge v3-badge-green">{{ r.evaluation.wer }}%</span>
                <span v-else>—</span>
              </td>
              <td class="v3-num">{{ r.evaluation?.cer != null ? `${r.evaluation.cer}%` : '—' }}</td>
            </tr>
            <tr v-if="!(currentSession?.runs?.length)">
              <td colspan="10" style="text-align:center; color:var(--v3-text-muted); padding:20px;">Chưa có lượt nhận diện nào trong phiên hiện tại.</td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Tab: Error Stats -->
      <div v-else-if="bottomTab === 'errors'">
        <div v-if="currentSession?.runs?.some((r: any) => r.evaluation)">
          <div class="v3-grid-2">
            <div v-for="r in currentSession.runs.filter((x: any) => x.evaluation)" :key="r.id" class="v3-card">
              <div style="font-weight:700; margin-bottom:8px;">{{ r.solution_label }}</div>
              <div style="display:flex; gap:14px; font-size:13px;">
                <span>Thay thế (S): <strong style="color:#dc2626;">{{ r.evaluation.substitutions }}</strong></span>
                <span>Thiếu (D): <strong style="color:#16a34a;">{{ r.evaluation.deletions }}</strong></span>
                <span>Thừa (I): <strong style="color:#d97706;">{{ r.evaluation.insertions }}</strong></span>
                <span>Từ chuẩn (N): <strong>{{ r.evaluation.ref_words }}</strong></span>
              </div>
            </div>
          </div>
        </div>
        <div v-else class="v3-empty">
          <p>Chưa có văn bản chuẩn đã xác minh để thống kê lỗi S/D/I.</p>
        </div>
      </div>

      <!-- Tab: Common Audio Player -->
      <div v-else-if="bottomTab === 'audio'">
        <div v-if="currentAudioSample" style="display:flex; flex-direction:column; gap:10px;">
          <div style="display:flex; align-items:center; justify-content:space-between;">
            <strong>{{ currentAudioSample.filename }}</strong>
            <a :href="v3Api.audioStreamUrl(currentAudioSample.id)" download class="v3-btn v3-btn-sm">
              <Download :size="13" /> Tải WAV
            </a>
          </div>
          <audio controls :src="v3Api.audioStreamUrl(currentAudioSample.id)" style="width:100%;"></audio>
          <AudioQualityPanel :quality="audioQuality" :loading="audioQualityLoading" :error="audioQualityError" />
        </div>
        <div v-else class="v3-empty"><p>Chưa có bản ghi âm nào.</p></div>
      </div>

      <!-- Tab: Reference Verification & Evaluation -->
      <div v-else>
        <div style="display:flex; flex-direction:column; gap:10px;">
          <p style="margin:0; font-size:13px; color:var(--v3-text-secondary);">
            Nghe lại bản ghi âm, chỉnh sửa văn bản chuẩn chính xác theo lời nói thực tế, sau đó nhấn <strong>Xác minh & Tính WER/CER</strong>.
          </p>
          <textarea
            v-model="refDraft"
            rows="4"
            class="v3-input"
            style="height:auto; padding:10px; width:100%; line-height:1.5;"
            placeholder="Nhập hoặc dán văn bản chuẩn tiếng Việt..."
          ></textarea>
          <div style="display:flex; gap:8px; justify-content:flex-end;">
            <button class="v3-btn" :disabled="savingRef || !currentAudioSample" @click="submitReference('draft')">Lưu nháp</button>
            <button class="v3-btn v3-btn-primary" :disabled="savingRef || !currentAudioSample" @click="submitReference('verified')">
              <CheckCircle2 :size="14" /> Xác minh & Tính điểm WER/CER
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Bottom Collapsible Bars (temporarily hidden in focused UI) -->
    <div v-if="false" class="v3-card exp-collapse-bar" style="margin-top:10px;">
      <div style="display:flex; align-items:center; gap:10px; cursor:pointer;" @click="bottomTab = 'reference'">
        <ChevronRight :size="15" />
        <strong>Văn bản chuẩn & đánh giá</strong>
        <span v-if="currentSession?.active_reference?.status === 'verified'" class="v3-badge v3-badge-green">
          <CheckCircle2 :size="12" /> Đã xác minh • {{ currentSession.active_reference.text.split(/\s+/).length }} từ
        </span>
        <span v-else class="v3-badge v3-badge-gray">Chưa xác minh</span>
      </div>
      <div style="display:flex; gap:8px;">
        <button class="v3-btn v3-btn-sm" @click="bottomTab = 'reference'"><Edit3 :size="13" /> Chỉnh sửa</button>
        <button class="v3-btn v3-btn-sm" @click="bottomTab = 'audio'"><RotateCcw :size="13" /> Nghe lại</button>
        <button
          v-if="currentSession?.datasets?.length"
          class="v3-btn v3-btn-sm"
          style="background:var(--v3-green-soft); color:var(--v3-green); border-color:var(--v3-green-border);"
          @click="showAddDatasetModal = true"
        >
          <CheckCircle2 :size="13" /> Đã thêm vào bộ dữ liệu ({{ currentSession.datasets.length }})
        </button>
        <button
          v-else
          class="v3-btn v3-btn-sm v3-btn-primary"
          :disabled="!currentSession?.can_add_to_dataset"
          :title="currentSession?.can_add_to_dataset ? 'Thêm mẫu này vào bộ dữ liệu nghiên cứu' : 'Cần xác minh văn bản chuẩn và có kết quả đánh giá hợp lệ'"
          @click="showAddDatasetModal = true"
        >
          <Database :size="13" /> Thêm vào bộ dữ liệu
        </button>
      </div>
    </div>

    <div class="v3-card" style="margin-top:8px; padding:10px 16px;">
      <div style="display:flex; align-items:center; gap:8px; cursor:pointer;" @click="showTechDetails = !showTechDetails">
        <ChevronDown v-if="showTechDetails" :size="15" />
        <ChevronRight v-else :size="15" />
        <strong>Chi tiết kỹ thuật</strong>
        <span style="font-size:12.5px; color:var(--v3-text-muted);">Kết nối, hàng đợi, độ trễ, tài nguyên, nhật ký sự kiện</span>
      </div>
      <div v-if="showTechDetails" style="margin-top:10px; font-size:12.5px; color:var(--v3-text-secondary);">
        <p style="margin:0 0 6px;">Lưu ý: Khi chạy song song nhiều mô hình trên cùng máy, tài nguyên CPU/RAM có thể chia sẻ giữa các tiến trình.</p>
        <pre v-if="currentSession" style="background:#f8fafc; padding:10px; border-radius:4px; overflow-x:auto; margin:0;">{{ JSON.stringify(currentSession.runs.map((r: any) => ({ solution: r.solution_label, rtf: r.rtf, ttft_ms: r.ttft_ms, cpu_pct: r.cpu_pct, ram_mb: r.ram_mb, env: r.execution_env })), null, 2) }}</pre>
      </div>
    </div>

    <!-- ==================== MODAL: SELECT MODELS (SCR-02.4) ==================== -->
    <div v-if="showModelModal" class="v3-modal-backdrop" @click.self="showModelModal = false">
      <div class="v3-modal">
        <div class="v3-modal-head">
          <h3>Chọn mô hình nhận diện</h3>
          <button class="v3-btn v3-btn-sm" @click="showModelModal = false"><X :size="14" /></button>
        </div>
        <div class="v3-modal-body exp-model-modal-body">
          <div class="exp-model-count">Mô hình khả dụng: <strong>{{ availableModels.length }}</strong> · Đã chọn: <strong>{{ selectedModelIds.length }}</strong></div>
          <div class="exp-model-list">
          <div v-if="!availableModels.length" class="v3-empty" style="padding:24px;"><p>Chưa có mô hình nào sẵn sàng.</p></div>
          <label
            v-for="m in availableModels"
            :key="m.id"
            class="exp-pick-row"
            :class="{ checked: selectedModelIds.includes(m.id) }"
          >
            <input
              type="checkbox"
              :checked="selectedModelIds.includes(m.id)"
              @change="toggleModelSelection(m.id)"
            />
            <ProviderBadgeIcon :model-id="m.id" :provider="m.provider" />
            <div style="flex:1;">
              <div style="font-weight:600;">{{ m.display_name }} <span style="font-weight:400; color:var(--v3-text-muted);">({{ m.version }})</span></div>
              <div style="font-size:12px; color:var(--v3-text-muted);">{{ m.runtime_type === 'local' ? 'Local' : 'Cloud' }} • {{ m.status_reason }}</div>
            </div>
            <span class="v3-badge" :class="m.status === 'ready' ? 'v3-badge-green' : 'v3-badge-amber'">
              {{ m.status === 'ready' ? 'Sẵn sàng' : 'Chưa sẵn sàng' }}
            </span>
          </label>
          </div>
          <details v-if="unavailableModels.length" class="exp-model-unavail">
            <summary>{{ unavailableModels.length }} mô hình chưa khả dụng (không thể chọn)</summary>
            <div v-for="m in unavailableModels" :key="m.id" class="exp-model-unavail-row">
              <strong>{{ m.display_name }}</strong> — {{ m.status_reason }}
            </div>
            <router-link to="/models" class="exp-model-unavail-link" @click="showModelModal = false">Cấu hình kết nối &amp; API Key →</router-link>
          </details>
        </div>
        <div class="v3-modal-foot">
          <button class="v3-btn" @click="showModelModal = false">Đóng</button>
          <button class="v3-btn v3-btn-primary" @click="showModelModal = false">Xác nhận ({{ selectedModelIds.length }})</button>
        </div>
      </div>
    </div>

    <!-- ==================== MODAL: 2-COL CONFIG (SCR-02.5) ==================== -->
    <div v-if="showConfigModal" class="v3-modal-backdrop" @click.self="showConfigModal = false">
      <div class="v3-modal v3-modal-lg">
        <div class="v3-modal-head">
          <h3>Cấu hình kỹ thuật xử lý riêng từng mô hình</h3>
          <button class="v3-btn v3-btn-sm" @click="showConfigModal = false"><X :size="14" /></button>
        </div>
        <div class="v3-modal-body" style="display:grid; grid-template-columns: 240px 1fr; gap:16px;">
          <div style="display:flex; flex-direction:column; gap:6px;">
            <div
              v-for="mid in selectedModelIds"
              :key="mid"
              class="exp-pick-row"
              :class="{ checked: activeConfigModelId === mid }"
              style="cursor:pointer;"
              @click="activeConfigModelId = mid"
            >
              <ProviderBadgeIcon :model-id="mid" :size="15" />
              <div style="flex:1; font-weight:600; font-size:13px;">{{ models.find(x => x.id === mid)?.display_name }}</div>
              <span class="v3-badge v3-badge-green">{{ (modelTechMap[mid]?.length || 0) ? `${modelTechMap[mid].length} KT` : 'RAW' }}</span>
            </div>
          </div>

          <div v-if="activeConfigModelId" style="display:flex; flex-direction:column; gap:8px;">
            <div style="font-size:13px; color:var(--v3-text-secondary); margin-bottom:4px;">
              Mặc định <strong>RAW</strong> (không áp dụng kỹ thuật bổ sung). Chọn thêm kỹ thuật tương thích để bật trên pipeline của mô hình này:
            </div>
            <label
              v-for="t in techniques"
              :key="t.id"
              class="exp-pick-row"
              :class="{ disabled: !t.enabled || !t.compatible_models.includes(activeConfigModelId) }"
            >
              <input
                type="checkbox"
                :checked="(modelTechMap[activeConfigModelId] || []).includes(t.id)"
                :disabled="!t.enabled || !t.compatible_models.includes(activeConfigModelId)"
                @change="toggleTechForModel(activeConfigModelId, t.id)"
              />
              <span class="v3-badge v3-badge-green">{{ t.short_code }}</span>
              <div style="flex:1;">
                <div style="font-weight:600; font-size:13px;">{{ t.name }}</div>
                <div style="font-size:12px; color:var(--v3-text-muted);">{{ t.description }}</div>
              </div>
            </label>
          </div>
        </div>
        <div class="v3-modal-foot">
          <button class="v3-btn v3-btn-primary" @click="showConfigModal = false">Áp dụng cấu hình</button>
        </div>
      </div>
    </div>

    <!-- ==================== MODAL: ADD TO DATASET ==================== -->
    <div v-if="showAddDatasetModal" class="v3-modal-backdrop" @click.self="showAddDatasetModal = false">
      <div class="v3-modal" style="max-width:480px;">
        <div class="v3-modal-head">
          <h3>Thêm mẫu vào bộ dữ liệu nghiên cứu</h3>
          <button class="v3-btn v3-btn-sm" @click="showAddDatasetModal = false"><X :size="14" /></button>
        </div>
        <div class="v3-modal-body">
          <p style="margin:0 0 10px; font-size:13px; color:var(--v3-text-secondary);">
            Mẫu âm thanh đã có văn bản chuẩn xác minh và kết quả đánh giá hợp lệ. File âm thanh gốc sẽ được liên kết mà không nhân bản.
          </p>
          <select v-model="targetDatasetId" class="v3-select" style="width:100%;">
            <option v-for="d in datasets" :key="d.id" :value="d.id">{{ d.name }} ({{ d.current_version }})</option>
          </select>
        </div>
        <div class="v3-modal-foot">
          <button class="v3-btn" @click="showAddDatasetModal = false">Hủy</button>
          <button class="v3-btn v3-btn-primary" :disabled="!targetDatasetId" @click="addCurrentToDataset">Thêm vào bộ dữ liệu</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.exp-rec-btn { background: #fef2f2; border-color: #fecaca; color: #b91c1c; }
.exp-preview-card { display: grid; grid-template-columns: 1fr 1.2fr; gap: 16px; margin-bottom: 12px; align-items: start; }
.exp-inline-ref { width: 100%; box-sizing: border-box; resize: vertical; background: #fff; border: 1px solid var(--v3-border); border-radius: 6px; padding: 8px 10px; font: inherit; font-size: 13.5px; line-height: 1.5; color: var(--v3-text); min-height: 64px; }
.exp-preview-ref-text { background: #f8fafc; border: 1px solid var(--v3-border); border-radius: 6px; padding: 8px 10px; font-size: 13.5px; line-height: 1.5; color: var(--v3-text); max-height: 84px; overflow-y: auto; }
@media (max-width: 900px) { .exp-preview-card { grid-template-columns: 1fr; } }
.exp-rec-dot { width: 10px; height: 10px; border-radius: 50%; background: #dc2626; display: inline-block; }
.exp-timer { font-variant-numeric: tabular-nums; font-weight: 700; font-size: 14px; padding: 0 8px; }
.exp-chips-bar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 10px; }
.exp-transcript-grid { display: grid; gap: 14px; }
.exp-grid-1 { grid-template-columns: 1fr; }
.exp-grid-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.exp-grid-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.exp-live-note { display: flex; gap: 8px; align-items: flex-start; font-size: 12.5px; color: #92400e; background: #fffbeb; border: 1px solid #fde68a; border-radius: 4px; padding: 8px 12px; margin-bottom: 10px; }
.exp-live-body { max-height: 320px; overflow-y: auto; }
.exp-spin { animation: exp-spin 1s linear infinite; }
@keyframes exp-spin { to { transform: rotate(360deg); } }
.exp-live-partial { color: #6b7280; font-style: italic; }
.exp-live-caret { display: inline-block; width: 2px; height: 1.1em; margin-left: 2px; vertical-align: text-bottom; background: var(--v3-green, #16794c); animation: exp-caret 1s steps(1) infinite; }
@keyframes exp-caret { 50% { opacity: 0; } }
.exp-model-modal-body { display: flex; flex-direction: column; gap: 10px; }
.exp-model-count { font-size: 12.5px; color: var(--v3-text-secondary); }
.exp-model-list { height: 360px; overflow-y: auto; display: flex; flex-direction: column; gap: 8px; padding-right: 4px; }
.exp-model-unavail { font-size: 12.5px; color: var(--v3-text-secondary); border: 1px dashed var(--v3-border); border-radius: 4px; padding: 8px 10px; }
.exp-model-unavail summary { cursor: pointer; font-weight: 600; }
.exp-model-unavail-row { margin-top: 6px; }
.exp-model-unavail-link { display: inline-block; margin-top: 8px; color: var(--v3-green); font-weight: 600; }
.exp-aq-chip { border: 1px solid; border-radius: 4px; padding: 3px 8px; font-size: 12px; cursor: pointer; background: #fff; }
.exp-aq-good { color: #15803d; border-color: #bbf7d0; background: #f0fdf4; }
.exp-aq-fair { color: #92400e; border-color: #fde68a; background: #fffbeb; }
.exp-aq-poor { color: #991b1b; border-color: #fecaca; background: #fef2f2; }
.exp-card { display: flex; flex-direction: column; min-height: 180px; }
.exp-card-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding-bottom: 10px; border-bottom: 1px solid #f1f5f9; margin-bottom: 10px; }
.exp-spk-legend { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-bottom: 8px; }
.exp-spk-chip { display: inline-block; padding: 1px 7px; border-radius: 4px; font-size: 11.5px; font-weight: 600; white-space: nowrap; }
.exp-spk-method { margin-left: auto; font-size: 11.5px; color: #64748b; }
.exp-spk-row { display: flex; gap: 6px; align-items: baseline; padding: 4px 0; border-bottom: 1px solid #f1f5f9; font-size: 13.5px; line-height: 1.5; }
.exp-spk-row > .exp-spk-chip { flex: none; }
.exp-spk-note { margin: 8px 0 0; font-size: 11.5px; color: #64748b; }
.exp-card-body { flex: 1; max-height: 300px; overflow-y: auto; padding-right: 4px; }
/* Fullscreen: the grid fills the screen and every card stretches to the full height; the text area takes all the
   room that is left (the 300 px / 320 px caps only apply to the normal page layout). */
.exp-transcript-grid:fullscreen {
  box-sizing: border-box; width: 100vw; height: 100vh; padding: 16px; overflow: auto; background: var(--v3-bg);
  grid-auto-rows: minmax(0, 1fr);
}
.exp-transcript-grid:fullscreen .exp-card { min-height: 0; height: 100%; box-sizing: border-box; }
.exp-transcript-grid:fullscreen .exp-card-body,
.exp-transcript-grid:fullscreen .exp-live-body { max-height: none; min-height: 0; font-size: 15px; line-height: 1.65; }
.exp-transcript-grid:fullscreen .exp-chunks,
.exp-transcript-grid:fullscreen .exp-spk-row { font-size: 15px; }
.exp-chunks { display: flex; flex-direction: column; gap: 6px; font-size: 13.5px; }
.exp-chunk-row { display: flex; gap: 8px; }
.exp-ts { font-family: monospace; font-size: 12px; color: var(--v3-text-muted); white-space: nowrap; }
.exp-legend {
  display: flex; align-items: center; gap: 18px; flex-wrap: wrap;
  margin-top: 10px; padding: 8px 14px; background: var(--v3-surface);
  border: 1px solid var(--v3-border); border-radius: 4px; font-size: 12.5px; color: var(--v3-text-secondary);
}
.leg-box { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 4px; }
.leg-green { background: #16a34a; }
.exp-collapse-bar { display: flex; align-items: center; justify-content: space-between; padding: 10px 16px; flex-wrap: wrap; gap: 10px; }
.exp-pick-row {
  display: flex; align-items: center; gap: 10px; padding: 10px 12px;
  border: 1px solid var(--v3-border); border-radius: 4px;
}
.exp-pick-row.checked { background: #f3faf6; border-color: var(--v3-green-border); }
.exp-pick-row.disabled { opacity: 0.55; }
@media (max-width: 900px) { .exp-grid-2, .exp-grid-3 { grid-template-columns: 1fr; } }
</style>
