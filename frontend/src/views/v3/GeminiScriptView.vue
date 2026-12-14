<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import {
  Sparkles, Upload, FileAudio, SlidersHorizontal, Play, Copy, Download, Mic,
  AudioLines, FileCheck2, Users, MessageSquareText, Code2, Scissors, Loader2, CheckCircle2, KeyRound, BarChart2
} from 'lucide-vue-next'
import { v3Api } from '../../api/v3'
import { confirmDialog } from '../../composables/useConfirm'
import { useRecorder } from '../../composables/useRecorder'
import LiveRecorderBar from '../../components/v3/LiveRecorderBar.vue'
import ProviderBadgeIcon from '../../components/v3/ProviderBadgeIcon.vue'
import InlineDiffView from '../../components/v3/InlineDiffView.vue'

const sourceMode = ref<'live' | 'upload' | 'existing'>('live')
const existingAudios = ref<any[]>([])
const currentSample = ref<any | null>(null)

// Live voice recorder
const recorder = useRecorder()
const micDevices = ref<MediaDeviceInfo[]>([])
const selectedMicId = ref('')
const isRecording = computed(() => recorder.recState.value === 'recording' || recorder.recState.value === 'paused')
const liveActive = computed(() =>
  sourceMode.value === 'live' && ['connecting', 'loading', 'recording', 'paused', 'stopping'].includes(recorder.recState.value)
)
const livePreviewText = computed(() => {
  const firstId = recorder.targetOrder.value[0]
  const t = firstId ? recorder.targets.value[firstId] : null
  if (!t) return ''
  const finals = (t.finals || []).filter((f: any) => !f.silence && !f.failed).map((f: any) => f.display_text || f.text).join(' ')
  const partial = t.partial?.text || ''
  return [finals, partial].filter(Boolean).join(' ').trim()
})

// Part 1: FFmpeg & Silence Chunking params
const enableFfmpeg = ref(true)
const highpassHz = ref(80)
const lowpassHz = ref(8000)
const dynaudnormF = ref(150)
const dynaudnormG = ref(15)
const sampleRate = ref(24000)
const bitrateKbps = ref(64)
const chunkThresholdMin = ref(15)
const targetChunkMin = ref(8)

// Part 2 & 3: Gemini Structured Output & Context Carry-over
const modelId = ref('')
const modelChoice = ref('') // a model_id from the catalog, or CUSTOM_MODEL to type any model id
const CUSTOM_MODEL = '__custom__'
const catalogModels = ref<any[]>([])
const temperature = ref(0.1)
const contextHint = ref('')

// Runtime state
const preprocessing = ref(false)
const running = ref(false)
const comparing = ref(false)
const errorMsg = ref('')
const infoMsg = ref('')
const prepResult = ref<any | null>(null)
const scriptResult = ref<any | null>(null)
const compareRuns = ref<any[]>([])
const outputTab = ref<'script' | 'compare' | 'json' | 'chunks'>('script')
const cleanedAudioRef = ref<HTMLAudioElement | null>(null)

// The Gemini model that writes the script: any cloud Gemini model of the catalog (Mô hình & API Key), or a typed id.
const geminiCatalog = computed(() => {
  const seen = new Set<string>() // several catalog entries can point at the same model id (e.g. a fixed-chunking variant)
  return catalogModels.value.filter((m: any) => {
    // The dedicated speech models only transcribe: they reject the JSON mode that returns speaker-labelled turns.
    if (m.adapter_id !== 'gemini' || m.runtime_type !== 'cloud' || !m.model_id || m.enabled === false || seen.has(m.model_id)) return false
    if (String(m.model_id).includes('transcribe')) return false
    seen.add(m.model_id)
    return true
  })
})
watch(modelChoice, (v) => { if (v && v !== CUSTOM_MODEL) modelId.value = v })

// Baseline models to compare against FFmpeg + Gemini JSON Schema: every ready model of the catalog.
const NOT_COMPARABLE = new Set(['openai-placeholder', 'gemini-live'])
const COMPARE_OPTIONS = computed(() =>
  catalogModels.value
    .filter((m: any) => m.status === 'ready' && m.enabled !== false && !NOT_COMPARABLE.has(m.id))
    .map((m: any) => ({ id: m.id as string, label: m.display_name as string, runtime: m.runtime_type as string })),
)
const DEFAULT_COMPARE = ['gemini', 'parakeet-ctc-0.6b-vi-onnx', 'gipformer1.5-68m-rnnt']
const selectedCompareIds = ref<string[]>([])
const compareHasCloud = () =>
  selectedCompareIds.value.some((id) => COMPARE_OPTIONS.value.find((o) => o.id === id)?.runtime === 'cloud')

const allCompareRows = computed(() => {
  const rows: any[] = []
  if (scriptResult.value) {
    rows.push({
      id: 'gemini-script-ffmpeg',
      model_config_id: 'gemini',
      solution_label: 'Gemini Kịch bản (FFmpeg + JSON Schema)',
      status: 'success',
      processing_s: scriptResult.value.elapsed_s,
      rtf: scriptResult.value.rtf,
      text: scriptResult.value.plain_text || scriptResult.value.full_script || '',
      evaluation: scriptResult.value.evaluation || null,
      isHighlight: true,
    })
  }
  for (const r of compareRuns.value) {
    rows.push({
      id: r.id,
      model_config_id: r.model_config_id,
      solution_label: r.solution_label,
      status: r.status,
      error_message: r.error_message,
      processing_s: r.processing_s,
      rtf: r.rtf,
      text: r.processed_text || r.raw_text || '',
      evaluation: r.evaluation || null,
      isHighlight: false,
    })
  }
  return rows
})

const speakerPalette = [
  { bg: '#e8f5ee', fg: '#166534', border: '#bbf7d0' },
  { bg: '#eff6ff', fg: '#1d4ed8', border: '#bfdbfe' },
  { bg: '#fef3c7', fg: '#92400e', border: '#fde68a' },
  { bg: '#f3e8ff', fg: '#6b21a8', border: '#e9d5ff' },
  { bg: '#fee2e2', fg: '#991b1b', border: '#fecaca' },
  { bg: '#ecfeff', fg: '#155e75', border: '#a5f3fc' },
]

const speakerColorMap = computed(() => {
  const map: Record<string, { bg: string; fg: string; border: string }> = {}
  const segs = scriptResult.value?.segments || []
  let idx = 0
  for (const s of segs) {
    const key = s.speaker || 'Người nói'
    if (!map[key]) {
      map[key] = speakerPalette[idx % speakerPalette.length]
      idx += 1
    }
  }
  return map
})

function fmtBytes(b: number | undefined) {
  if (!b) return '0 KB'
  if (b < 1024 * 1024) return `${(b / 1024).toFixed(1)} KB`
  return `${(b / (1024 * 1024)).toFixed(2)} MB`
}

async function loadInitial() {
  try {
    const [aRes, mRes] = await Promise.all([v3Api.listAudio(), v3Api.listModels()])
    existingAudios.value = aRes.items || []
    catalogModels.value = mRes.items || []
    const gem = catalogModels.value.find((m: any) => m.id === 'gemini') || geminiCatalog.value[0]
    if (!modelId.value && gem?.model_id) modelId.value = gem.model_id
    modelChoice.value = geminiCatalog.value.some((m: any) => m.model_id === modelId.value) ? modelId.value : CUSTOM_MODEL
    selectedCompareIds.value = DEFAULT_COMPARE.filter((id) => COMPARE_OPTIONS.value.some((o) => o.id === id))
  } catch (e: any) {
    errorMsg.value = e?.message || 'Không tải được dữ liệu ban đầu.'
  }

  try {
    if (navigator.mediaDevices?.enumerateDevices) {
      const devs = await navigator.mediaDevices.enumerateDevices()
      micDevices.value = devs.filter((d) => d.kind === 'audioinput')
      if (micDevices.value.length && !selectedMicId.value) {
        selectedMicId.value = micDevices.value[0].deviceId
      }
    }
  } catch {
    // ignore before mic permission granted
  }
}

async function handleLiveToggle() {
  errorMsg.value = ''
  if (isRecording.value) {
    try {
      await recorder.stop()
      const recId = recorder.recordingId.value
      if (recId) {
        const sample = await v3Api.registerFromRecording(recId)
        currentSample.value = sample
        prepResult.value = null
        scriptResult.value = null
        compareRuns.value = []
        infoMsg.value = `Đã ghi âm xong "${sample.filename}" (${sample.duration_s?.toFixed(1)}s). Hãy bấm "1. Lọc FFmpeg" hoặc "2. Bóc băng & So sánh tất cả"!`
        const aRes = await v3Api.listAudio()
        existingAudios.value = aRes.items || []
      }
    } catch (e: any) {
      errorMsg.value = e?.message || 'Lỗi khi lưu bản ghi âm.'
    }
    return
  }

  try {
    prepResult.value = null
    scriptResult.value = null
    compareRuns.value = []
    infoMsg.value = 'Đang ghi âm trực tiếp (nhận diện xem trước cục bộ bằng Gipformer 68M)...'
    await recorder.start({
      deviceId: selectedMicId.value || undefined,
      targets: [
        {
          id: 'live-preview-gipformer',
          provider: 'gipformer1.5-68m-rnnt',
          label: 'Gipformer 1.5 68M (Xem trước trực tiếp)',
          preprocessing: {},
          postprocessing: { repair_boundaries: false, paragraphs: false },
        },
      ],
      confirmCloud: false,
    } as any)
  } catch (e: any) {
    errorMsg.value = e?.message || 'Không khởi động được microphone. Kiểm tra quyền trình duyệt.'
    infoMsg.value = ''
  }
}

async function handleFileUpload(ev: Event) {
  const input = ev.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  errorMsg.value = ''
  infoMsg.value = 'Đang tải file lên hệ thống...'
  prepResult.value = null
  scriptResult.value = null
  compareRuns.value = []
  try {
    const sample = await v3Api.uploadAudio(file)
    currentSample.value = sample
    infoMsg.value = `Đã tải "${sample.filename}" (${sample.duration_s?.toFixed(1)}s). Bạn có thể chạy lọc FFmpeg trước hoặc bóc băng ngay.`
    const aRes = await v3Api.listAudio()
    existingAudios.value = aRes.items || []
  } catch (e: any) {
    errorMsg.value = e?.message || 'Tải file thất bại.'
    infoMsg.value = ''
  } finally {
    input.value = ''
  }
}

function selectExisting(sample: any) {
  currentSample.value = sample
  prepResult.value = null
  scriptResult.value = null
  compareRuns.value = []
  errorMsg.value = ''
  infoMsg.value = `Đã chọn file mẫu "${sample.filename}" (${sample.duration_s?.toFixed(1)}s).`
}

function buildPayload() {
  return {
    audio_sample_id: currentSample.value.id,
    enable_ffmpeg: enableFfmpeg.value,
    highpass_hz: Number(highpassHz.value) || 0,
    lowpass_hz: Number(lowpassHz.value) || 0,
    dynaudnorm_f: Number(dynaudnormF.value) || 150,
    dynaudnorm_g: Number(dynaudnormG.value) || 15,
    sample_rate: Number(sampleRate.value) || 24000,
    bitrate_kbps: Number(bitrateKbps.value) || 64,
    chunk_threshold_s: Math.max(30, Number(chunkThresholdMin.value) * 60),
    target_chunk_s: Math.max(30, Number(targetChunkMin.value) * 60),
  }
}

async function runPreprocess() {
  if (!currentSample.value) return
  preprocessing.value = true
  errorMsg.value = ''
  infoMsg.value = 'Đang chạy FFmpeg (highpass / lowpass / dynaudnorm) & phân tích khoảng lặng...'
  try {
    const res = await v3Api.preprocessGeminiScript(buildPayload())
    prepResult.value = res
    infoMsg.value = `FFmpeg xử lý xong trong ${res.elapsed_s}s (${fmtBytes(res.original_size_bytes)} → ${fmtBytes(res.cleaned_size_bytes)}, ${res.chunks.length} đoạn). Hãy nghe thử bản đã lọc bên dưới!`
  } catch (e: any) {
    errorMsg.value = e?.message || 'Lỗi khi chạy tiền xử lý FFmpeg.'
    infoMsg.value = ''
  } finally {
    preprocessing.value = false
  }
}

async function runFullScript() {
  if (!currentSample.value) return
  const ok = await confirmDialog({
    title: 'Xác nhận gọi Gemini API (Structured Output)',
    message: 'Hệ thống sẽ gửi âm thanh đã làm sạch bằng FFmpeg tới Google Gemini API với JSON Schema để bóc băng kịch bản.',
    details: [
      `Model: ${modelId.value || 'mặc định'}`,
      `Temperature: ${temperature.value}`,
      `Tiền xử lý FFmpeg: ${enableFfmpeg.value ? `highpass=${highpassHz.value}Hz, lowpass=${lowpassHz.value}Hz, dynaudnorm=${dynaudnormF.value}:${dynaudnormG.value}` : 'Tắt'}`,
    ],
    confirmText: 'Đồng ý, bắt đầu bóc băng',
    tone: 'warning',
  })
  if (!ok) return

  running.value = true
  errorMsg.value = ''
  infoMsg.value = 'Đang xử lý FFmpeg & gọi Gemini Structured Output...'
  try {
    const res = await v3Api.runGeminiScript({
      ...buildPayload(),
      run_id: prepResult.value?.run_id || null,
      model_id: modelId.value.trim() || null,
      temperature: Number(temperature.value),
      context_hint: contextHint.value.trim(),
      confirm_cloud: true,
    })
    prepResult.value = res.preprocess
    scriptResult.value = res
    outputTab.value = 'script'
    infoMsg.value = `Hoàn tất bóc băng trong ${res.elapsed_s}s (${res.segments.length} lượt nói, ${res.chunks.length} đoạn).`
  } catch (e: any) {
    errorMsg.value = e?.message || 'Gọi Gemini bóc băng thất bại.'
    infoMsg.value = ''
  } finally {
    running.value = false
  }
}

async function runCompareBaselines(skipConfirm = false) {
  if (!currentSample.value || !selectedCompareIds.value.length) return
  const hasCloud = compareHasCloud()
  if (hasCloud && !skipConfirm) {
    const ok = await confirmDialog({
      title: 'Xác nhận chạy đối chiếu các mô hình',
      message: 'Sẽ chạy nhận diện đối chiếu trên cùng file âm thanh này (có gọi mô hình Cloud qua API).',
      details: COMPARE_OPTIONS.value.filter((o) => selectedCompareIds.value.includes(o.id)).map((o) => o.label),
      confirmText: 'Đồng ý, chạy đối chiếu',
      tone: 'warning',
    })
    if (!ok) return
  }
  comparing.value = true
  errorMsg.value = ''
  try {
    const sess = await v3Api.runExperiment({
      mode: sourceMode.value,
      audio_sample_id: currentSample.value.id,
      solutions: selectedCompareIds.value.map((mid) => ({ model_id: mid, technique_ids: [] })),
      confirm_cloud: hasCloud,
    })
    compareRuns.value = sess.runs || []
    if (!scriptResult.value) outputTab.value = 'compare'
    infoMsg.value = `Đã hoàn tất đối chiếu ${compareRuns.value.length} mô hình.`
  } catch (e: any) {
    errorMsg.value = e?.message || 'Chạy đối chiếu thất bại.'
  } finally {
    comparing.value = false
  }
}

async function runScriptAndCompare() {
  if (!currentSample.value) return
  const chosenLabels = COMPARE_OPTIONS.value.filter((o) => selectedCompareIds.value.includes(o.id)).map((o) => o.label)
  const ok = await confirmDialog({
    title: 'Xác nhận bóc băng & đối chiếu mô hình',
    message: 'Hệ thống sẽ chạy FFmpeg + Gemini JSON Schema đồng thời đối chiếu với các mô hình bạn đã chọn.',
    details: [
      `Gemini Kịch bản (${modelId.value || 'mặc định'}, temp=${temperature.value})`,
      ...chosenLabels.map((l) => `Đối chiếu: ${l}`),
    ],
    confirmText: 'Đồng ý, chạy ngay',
    tone: 'warning',
  })
  if (!ok) return

  running.value = true
  comparing.value = selectedCompareIds.value.length > 0
  errorMsg.value = ''
  infoMsg.value = 'Đang chạy FFmpeg + Gemini Kịch bản và các mô hình đối chiếu...'
  try {
    const scriptPromise = v3Api.runGeminiScript({
      ...buildPayload(),
      run_id: prepResult.value?.run_id || null,
      model_id: modelId.value.trim() || null,
      temperature: Number(temperature.value),
      context_hint: contextHint.value.trim(),
      confirm_cloud: true,
    })
    const comparePromise = selectedCompareIds.value.length
      ? v3Api.runExperiment({
          mode: sourceMode.value,
          audio_sample_id: currentSample.value.id,
          solutions: selectedCompareIds.value.map((mid) => ({ model_id: mid, technique_ids: [] })),
          confirm_cloud: compareHasCloud(),
        })
      : Promise.resolve(null)

    const [scriptRes, compareRes] = await Promise.all([scriptPromise, comparePromise])
    prepResult.value = scriptRes.preprocess
    scriptResult.value = scriptRes
    if (compareRes) compareRuns.value = compareRes.runs || []
    outputTab.value = selectedCompareIds.value.length ? 'compare' : 'script'
    infoMsg.value = `Hoàn tất bóc băng (${scriptRes.elapsed_s}s) và đối chiếu ${compareRuns.value.length} mô hình.`
  } catch (e: any) {
    errorMsg.value = e?.message || 'Chạy bóc băng / đối chiếu thất bại.'
    infoMsg.value = ''
  } finally {
    running.value = false
    comparing.value = false
  }
}

function toggleCompareId(id: string) {
  const idx = selectedCompareIds.value.indexOf(id)
  if (idx >= 0) selectedCompareIds.value.splice(idx, 1)
  else selectedCompareIds.value.push(id)
}

function seekTo(sec: number) {
  const el = cleanedAudioRef.value
  if (!el) return
  el.currentTime = Math.max(0, sec)
  el.play().catch(() => {})
}

function copyText(txt: string, label: string) {
  navigator.clipboard?.writeText(txt || '')
  infoMsg.value = `Đã sao chép ${label} vào clipboard.`
}

function downloadText(content: string, filename: string, mime = 'text/plain;charset=utf-8') {
  const blob = new Blob([content], { type: mime })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

onMounted(loadInitial)
</script>

<template>
  <div class="v3-page">
    <div class="v3-page-head">
      <div>
        <h1 class="v3-page-title" style="display:flex; align-items:center; gap:8px;">
          <Sparkles :size="20" color="#2563eb" /> Bóc băng kịch bản (FFmpeg + Gemini JSON Schema)
        </h1>
        <p class="v3-page-sub">
          Pipeline 3 bước: Lọc tạp âm &amp; kéo giọng xa bằng FFmpeg (highpass/lowpass/dynaudnorm) → Cắt theo khoảng lặng (silencedetect) → Gemini Structured Output (JSON Schema, temperature=0.1) có nối ngữ cảnh người nói.
        </p>
      </div>
      <router-link to="/models?tab=connections" class="v3-btn" style="text-decoration:none;">
        <KeyRound :size="14" /> Cấu hình Gemini API Key
      </router-link>
    </div>

    <!-- Source Picker -->
    <div class="v3-card" style="margin-bottom:12px;">
      <div class="v3-tabs" style="margin-bottom:12px;">
        <button class="v3-tab" :class="{ active: sourceMode === 'live' }" @click="sourceMode = 'live'">
          <Mic :size="14" /> Nói trực tiếp (Microphone)
        </button>
        <button class="v3-tab" :class="{ active: sourceMode === 'upload' }" @click="sourceMode = 'upload'">
          <Upload :size="14" /> Tải file ghi âm (M4A / MP3 / WAV...)
        </button>
        <button class="v3-tab" :class="{ active: sourceMode === 'existing' }" @click="sourceMode = 'existing'">
          <FileAudio :size="14" /> Chọn file mẫu có sẵn
        </button>
      </div>

      <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
        <template v-if="sourceMode === 'live'">
          <select v-model="selectedMicId" class="v3-select" style="max-width:240px;">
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
        </template>
        <template v-else-if="sourceMode === 'upload'">
          <label class="v3-btn v3-btn-primary" style="cursor:pointer;">
            <Upload :size="14" /> Chọn file âm thanh
            <input type="file" accept=".wav,.mp3,.m4a,.flac,.ogg,.webm,.opus" style="display:none;" @change="handleFileUpload" />
          </label>
        </template>
        <template v-else>
          <select
            class="v3-select"
            style="min-width:300px; max-width:440px;"
            :value="currentSample?.id || ''"
            @change="(e: any) => { const s = existingAudios.find(x => x.id === e.target.value); if (s) selectExisting(s) }"
          >
            <option value="">— Chọn file mẫu có sẵn —</option>
            <option v-for="a in existingAudios" :key="a.id" :value="a.id">
              {{ a.filename }} ({{ a.duration_s?.toFixed(1) }}s){{ a.ref_text ? ' · Có script chuẩn' : '' }}
            </option>
          </select>
        </template>

        <span v-if="currentSample && !liveActive" class="v3-badge v3-badge-green">
          {{ currentSample.filename }} ({{ currentSample.duration_s?.toFixed(1) }}s)
        </span>
      </div>

      <!-- Live preview transcript while speaking -->
      <div v-if="liveActive" class="gs-live-box">
        <div style="font-size:12px; font-weight:600; color:#166534; margin-bottom:4px;">
          Đang nghe trực tiếp (xem trước cục bộ — dừng ghi để chạy FFmpeg &amp; Gemini Kịch bản):
        </div>
        <div style="font-size:14px; line-height:1.5; color:var(--v3-text);">
          {{ livePreviewText || 'Hãy bắt đầu nói vào microphone...' }}
        </div>
      </div>

      <!-- Original Audio Preview + Reference Script if present -->
      <div v-if="currentSample && !liveActive" class="gs-preview-row">
        <div>
          <div style="font-size:12.5px; font-weight:600; margin-bottom:4px; color:var(--v3-text-secondary);">
            <AudioLines :size="13" style="vertical-align:middle;" /> Âm thanh gốc
          </div>
          <audio controls :src="v3Api.audioStreamUrl(currentSample.id)" style="width:100%; height:34px;"></audio>
        </div>
        <div v-if="currentSample.ref_text">
          <div style="font-size:12.5px; font-weight:600; margin-bottom:4px; color:var(--v3-text-secondary);">
            <FileCheck2 :size="13" style="vertical-align:middle;" /> Script chuẩn của file mẫu
          </div>
          <div class="gs-ref-box">{{ currentSample.ref_text }}</div>
        </div>
      </div>
    </div>

    <div v-if="errorMsg" class="v3-card" style="margin-bottom:12px; border-color:#fecaca; background:#fef2f2; color:#991b1b;">{{ errorMsg }}</div>
    <div v-if="infoMsg" class="v3-card" style="margin-bottom:12px; border-color:#bbf7d0; background:#f0fdf4; color:#166534;">{{ infoMsg }}</div>

    <!-- Configuration Grid: Part 1 (FFmpeg & Chunking) + Part 2/3 (Gemini JSON Schema) -->
    <div class="v3-grid-2" style="margin-bottom:12px;">
      <!-- Part 1: FFmpeg -->
      <div class="v3-card">
        <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:10px;">
          <h3 class="v3-card-title" style="display:flex; align-items:center; gap:6px; margin:0;">
            <SlidersHorizontal :size="15" color="#16794c" /> Phần 1: Lọc FFmpeg &amp; Cắt khoảng lặng
          </h3>
          <label style="display:flex; align-items:center; gap:6px; font-size:12.5px; cursor:pointer;">
            <input type="checkbox" v-model="enableFfmpeg" /> Bật bộ lọc FFmpeg
          </label>
        </div>

        <div class="gs-form-grid">
          <label class="gs-field">
            <span>Highpass (Hz) — cắt tiếng ù</span>
            <input v-model.number="highpassHz" type="number" class="v3-input" :disabled="!enableFfmpeg" />
          </label>
          <label class="gs-field">
            <span>Lowpass (Hz) — cắt rít</span>
            <input v-model.number="lowpassHz" type="number" class="v3-input" :disabled="!enableFfmpeg" />
          </label>
          <label class="gs-field">
            <span>dynaudnorm f (ms)</span>
            <input v-model.number="dynaudnormF" type="number" class="v3-input" :disabled="!enableFfmpeg" />
          </label>
          <label class="gs-field">
            <span>dynaudnorm g (lẻ)</span>
            <input v-model.number="dynaudnormG" type="number" class="v3-input" :disabled="!enableFfmpeg" />
          </label>
          <label class="gs-field">
            <span>Sample Rate (Mono)</span>
            <select v-model.number="sampleRate" class="v3-select">
              <option :value="16000">16 kHz</option>
              <option :value="24000">24 kHz (Khuyên dùng)</option>
            </select>
          </label>
          <label class="gs-field">
            <span>Bitrate MP3</span>
            <select v-model.number="bitrateKbps" class="v3-select">
              <option :value="64">64 kbps (Khuyên dùng)</option>
              <option :value="96">96 kbps</option>
              <option :value="128">128 kbps</option>
            </select>
          </label>
          <label class="gs-field">
            <span>Tự cắt khi dài hơn (phút)</span>
            <input v-model.number="chunkThresholdMin" type="number" min="1" max="120" class="v3-input" />
          </label>
          <label class="gs-field">
            <span>Độ dài mỗi đoạn (phút)</span>
            <input v-model.number="targetChunkMin" type="number" min="1" max="30" class="v3-input" />
          </label>
        </div>

        <div style="margin-top:12px; display:flex; justify-content:flex-end;">
          <button class="v3-btn" :disabled="!currentSample || preprocessing || running" @click="runPreprocess">
            <Loader2 v-if="preprocessing" :size="14" class="gs-spin" />
            <Scissors v-else :size="14" />
            1. Lọc FFmpeg &amp; Nghe thử (Miễn phí)
          </button>
        </div>
      </div>

      <!-- Part 2 & 3: Gemini Structured Output -->
      <div class="v3-card" style="display:flex; flex-direction:column;">
        <h3 class="v3-card-title" style="display:flex; align-items:center; gap:6px; margin:0 0 10px;">
          <Sparkles :size="15" color="#2563eb" /> Phần 2 &amp; 3: Gemini JSON Schema &amp; Nối ngữ cảnh
        </h3>

        <div class="gs-form-grid">
          <label class="gs-field">
            <span>Model Gemini viết kịch bản</span>
            <select v-model="modelChoice" class="v3-select" data-testid="script-model">
              <option v-for="m in geminiCatalog" :key="m.id" :value="m.model_id">{{ m.display_name }} ({{ m.model_id }})</option>
              <option :value="CUSTOM_MODEL">Khác (nhập tay)…</option>
            </select>
            <input v-if="modelChoice === CUSTOM_MODEL" v-model="modelId" type="text" class="v3-input" style="margin-top:6px;" placeholder="gemini-3.5-flash-lite" data-testid="script-model-custom" />
          </label>
          <label class="gs-field">
            <span>Temperature (0.0 – 0.2 khuyên dùng)</span>
            <input v-model.number="temperature" type="number" step="0.05" min="0" max="1" class="v3-input" />
          </label>
        </div>

        <label class="gs-field" style="margin-top:10px; flex:1;">
          <span>Gợi ý bối cảnh / danh sách người nói (tùy chọn)</span>
          <textarea
            v-model="contextHint"
            rows="3"
            class="v3-input"
            style="height:auto; padding:8px; width:100%;"
            placeholder="Ví dụ: Lớp học môn Sinh học về tưới nhỏ giọt, gồm Cô giáo (nữ) và các bạn học sinh Nam, Khánh..."
          ></textarea>
        </label>

        <div style="margin-top:10px; font-size:12px; color:var(--v3-text-muted); line-height:1.45;">
          • Tự động ép JSON Schema (<code>start_time</code>, <code>end_time</code>, <code>speaker</code>, <code>text</code>).<br />
          • File dài tự động truyền lại <strong>danh sách nhân vật &amp; chủ đề</strong> từ đoạn trước sang đoạn sau.
        </div>

        <div style="margin-top:10px; padding-top:10px; border-top:1px solid var(--v3-border);">
          <div style="font-size:12.5px; font-weight:600; color:var(--v3-text-secondary); margin-bottom:6px;">
            So sánh đối chiếu cùng lúc với:
          </div>
          <div style="display:flex; gap:10px; flex-wrap:wrap;">
            <label v-for="opt in COMPARE_OPTIONS" :key="opt.id" style="display:flex; align-items:center; gap:5px; font-size:12.5px; cursor:pointer;">
              <input type="checkbox" :checked="selectedCompareIds.includes(opt.id)" @change="toggleCompareId(opt.id)" />
              <span>{{ opt.label }}</span>
            </label>
          </div>
        </div>

        <div style="margin-top:12px; display:flex; justify-content:flex-end; gap:8px; flex-wrap:wrap;">
          <button class="v3-btn" :disabled="!currentSample || running || comparing || !selectedCompareIds.length" @click="runCompareBaselines(false)">
            <Loader2 v-if="comparing && !running" :size="14" class="gs-spin" />
            <BarChart2 v-else :size="14" />
            Chỉ chạy đối chiếu ({{ selectedCompareIds.length }})
          </button>
          <button class="v3-btn" :disabled="!currentSample || running" @click="runFullScript">
            <Play :size="14" /> Chỉ bóc băng kịch bản
          </button>
          <button class="v3-btn v3-btn-primary" :disabled="!currentSample || running || comparing" @click="runScriptAndCompare">
            <Loader2 v-if="running || comparing" :size="14" class="gs-spin" />
            <Sparkles v-else :size="14" />
            {{ running || comparing ? 'Đang chạy...' : '2. Bóc băng & So sánh tất cả' }}
          </button>
        </div>
      </div>
    </div>

    <!-- FFmpeg Before/After Comparison Card -->
    <div v-if="prepResult" class="v3-card" style="margin-bottom:12px;">
      <div style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px; margin-bottom:10px;">
        <strong style="font-size:14px; display:flex; align-items:center; gap:6px;">
          <CheckCircle2 :size="16" color="#16794c" /> Kết quả tiền xử lý FFmpeg ({{ prepResult.elapsed_s }}s)
        </strong>
        <div style="display:flex; gap:8px; flex-wrap:wrap; font-size:12.5px;">
          <span class="v3-badge v3-badge-gray">Gốc: {{ fmtBytes(prepResult.original_size_bytes) }}</span>
          <span class="v3-badge v3-badge-green">Sau lọc MP3: {{ fmtBytes(prepResult.cleaned_size_bytes) }}</span>
          <span class="v3-badge v3-badge-green">{{ prepResult.chunks.length }} đoạn cắt thông minh</span>
        </div>
      </div>

      <code class="gs-cmd">{{ prepResult.ffmpeg_cmd }}</code>

      <div class="v3-grid-2" style="margin-top:10px;">
        <div>
          <div style="font-size:12px; font-weight:600; color:var(--v3-text-secondary); margin-bottom:4px;">Trước lọc (Âm thanh gốc)</div>
          <audio controls :src="v3Api.audioStreamUrl(prepResult.audio_sample_id)" style="width:100%; height:34px;"></audio>
        </div>
        <div>
          <div style="font-size:12px; font-weight:600; color:#166534; margin-bottom:4px;">Sau lọc FFmpeg (Gửi lên Gemini)</div>
          <audio ref="cleanedAudioRef" controls :src="v3Api.geminiScriptAudioUrl(prepResult.run_id)" style="width:100%; height:34px;"></audio>
        </div>
      </div>
    </div>

    <!-- Structured Script & Side-by-Side Comparison Output -->
    <div v-if="scriptResult || compareRuns.length" class="v3-card">
      <div v-if="scriptResult" style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:10px; margin-bottom:12px;">
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          <strong style="font-size:15px;">Kịch bản đã bóc băng</strong>
          <span class="v3-badge v3-badge-green">{{ scriptResult.model }}</span>
          <span class="v3-badge v3-badge-gray">{{ scriptResult.segments.length }} lượt nói</span>
          <span class="v3-badge v3-badge-gray">{{ scriptResult.elapsed_s }}s</span>
          <span v-if="scriptResult.evaluation?.wer != null" class="v3-badge v3-badge-green">
            WER {{ scriptResult.evaluation.wer }}%
          </span>
          <span v-if="scriptResult.usage?.output_tokens" class="v3-badge v3-badge-gray">
            {{ scriptResult.usage.input_tokens }} in / {{ scriptResult.usage.output_tokens }} out tokens
          </span>
        </div>
        <div style="display:flex; gap:6px; flex-wrap:wrap;">
          <button class="v3-btn v3-btn-sm" @click="copyText(scriptResult.full_script, 'kịch bản')">
            <Copy :size="13" /> Sao chép Script
          </button>
          <button class="v3-btn v3-btn-sm" @click="copyText(JSON.stringify(scriptResult.segments, null, 2), 'JSON')">
            <Code2 :size="13" /> Sao chép JSON
          </button>
          <button class="v3-btn v3-btn-sm" @click="downloadText(scriptResult.full_script, `${currentSample?.filename || 'script'}.txt`)">
            <Download :size="13" /> Tải .TXT
          </button>
          <button class="v3-btn v3-btn-sm" @click="downloadText(JSON.stringify(scriptResult, null, 2), `${currentSample?.filename || 'script'}.json`, 'application/json')">
            <Download :size="13" /> Tải .JSON
          </button>
        </div>
      </div>

      <!-- Topic & Speakers Summary -->
      <div v-if="scriptResult" class="gs-meta-bar">
        <div v-if="scriptResult.topic">
          <strong>Chủ đề:</strong> {{ scriptResult.topic }}
        </div>
        <div v-if="scriptResult.speakers?.length" style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
          <Users :size="14" /> <strong>Nhân vật nhận diện:</strong>
          <span v-for="spk in scriptResult.speakers" :key="spk" class="v3-badge v3-badge-gray">{{ spk }}</span>
        </div>
      </div>

      <div class="v3-tabs" style="margin-bottom:12px;">
        <button v-if="scriptResult" class="v3-tab" :class="{ active: outputTab === 'script' }" @click="outputTab = 'script'">
          <MessageSquareText :size="14" /> Kịch bản ngắt nghỉ ({{ scriptResult.segments.length }})
        </button>
        <button class="v3-tab" :class="{ active: outputTab === 'compare' }" @click="outputTab = 'compare'">
          <BarChart2 :size="14" /> So sánh đối chiếu ({{ allCompareRows.length }})
        </button>
        <button v-if="scriptResult" class="v3-tab" :class="{ active: outputTab === 'json' }" @click="outputTab = 'json'">
          <Code2 :size="14" /> JSON Schema
        </button>
        <button v-if="scriptResult" class="v3-tab" :class="{ active: outputTab === 'chunks' }" @click="outputTab = 'chunks'">
          <Scissors :size="14" /> Các đoạn cắt &amp; Nối ngữ cảnh ({{ scriptResult.chunks.length }})
        </button>
      </div>

      <!-- Tab: Script View -->
      <div v-if="outputTab === 'script' && scriptResult" class="gs-script-list">
        <div v-for="(seg, idx) in scriptResult.segments" :key="idx" class="gs-seg-row">
          <button class="gs-ts-btn" title="Nghe từ mốc thời gian này" @click="seekTo(seg.start_s)">
            {{ seg.start_time }} – {{ seg.end_time }}
          </button>
          <span
            class="gs-spk-pill"
            :style="{
              background: speakerColorMap[seg.speaker]?.bg || '#f1f5f9',
              color: speakerColorMap[seg.speaker]?.fg || '#334155',
              borderColor: speakerColorMap[seg.speaker]?.border || '#e2e8f0',
            }"
          >
            {{ seg.speaker }}
          </span>
          <div class="gs-seg-text">{{ seg.text }}</div>
        </div>
      </div>

      <!-- Tab: Side-by-Side Comparison with Gemini RAW + Parakeet ONNX + Gipformer -->
      <div v-else-if="outputTab === 'compare'">
        <div class="v3-grid-2" style="margin-bottom:14px;">
          <div
            v-for="row in allCompareRows"
            :key="row.id"
            class="v3-card"
            :style="row.isHighlight ? 'border-color:#93c5fd; background:#f8fbff;' : ''"
          >
            <div style="display:flex; align-items:center; justify-content:space-between; gap:8px; padding-bottom:8px; border-bottom:1px solid #f1f5f9; margin-bottom:8px;">
              <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                <ProviderBadgeIcon :model-id="row.model_config_id" :size="15" />
                <strong style="font-size:13.5px;">{{ row.solution_label }}</strong>
                <span v-if="row.evaluation?.wer != null" class="v3-badge" :class="row.evaluation.wer === 0 ? 'v3-badge-green' : 'v3-badge-amber'">
                  WER {{ row.evaluation.wer }}%
                </span>
              </div>
              <button class="v3-btn v3-btn-sm" title="Sao chép" @click="copyText(row.text, row.solution_label)">
                <Copy :size="12" />
              </button>
            </div>
            <div v-if="row.status !== 'success'" style="color:var(--v3-red); font-size:13px;">
              <strong>Lỗi:</strong> {{ row.error_message || 'Thất bại' }}
            </div>
            <div v-else style="font-size:13.5px; line-height:1.55; max-height:240px; overflow-y:auto;">
              <InlineDiffView
                v-if="row.evaluation?.alignment?.length"
                :alignment="row.evaluation.alignment"
                :fallback-text="row.text"
              />
              <div v-else style="white-space:pre-wrap;">{{ row.text || '(Không phát hiện lời nói)' }}</div>
            </div>
          </div>
        </div>

        <table class="v3-table">
          <thead>
            <tr>
              <th>Giải pháp</th>
              <th>Trạng thái</th>
              <th class="v3-num">Thời gian xử lý</th>
              <th class="v3-num">RTF</th>
              <th class="v3-num">Tổng số từ</th>
              <th class="v3-num">Sai / Thiếu / Thừa</th>
              <th class="v3-num">WER</th>
              <th class="v3-num">CER</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in allCompareRows" :key="row.id">
              <td style="display:flex; align-items:center; gap:8px;">
                <ProviderBadgeIcon :model-id="row.model_config_id" :size="14" />
                <strong>{{ row.solution_label }}</strong>
              </td>
              <td>
                <span class="v3-badge" :class="row.status === 'success' ? 'v3-badge-green' : 'v3-badge-red'">
                  {{ row.status === 'success' ? 'Hoàn tất' : 'Lỗi' }}
                </span>
              </td>
              <td class="v3-num">{{ row.processing_s != null ? `${Number(row.processing_s).toFixed(2)} s` : '—' }}</td>
              <td class="v3-num">{{ row.rtf != null ? `${Number(row.rtf).toFixed(2)}×` : '—' }}</td>
              <td class="v3-num">{{ row.evaluation?.hyp_words ?? (row.text ? row.text.trim().split(/\s+/).length : '—') }}</td>
              <td class="v3-num">
                <span v-if="row.evaluation">{{ row.evaluation.substitutions }} / {{ row.evaluation.deletions }} / {{ row.evaluation.insertions }}</span>
                <span v-else>—</span>
              </td>
              <td class="v3-num">
                <span v-if="row.evaluation?.wer != null" class="v3-badge v3-badge-green">{{ row.evaluation.wer }}%</span>
                <span v-else>—</span>
              </td>
              <td class="v3-num">{{ row.evaluation?.cer != null ? `${row.evaluation.cer}%` : '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Tab: JSON View -->
      <pre v-else-if="outputTab === 'json' && scriptResult" class="gs-json">{{ JSON.stringify({ topic: scriptResult.topic, speakers: scriptResult.speakers, segments: scriptResult.segments }, null, 2) }}</pre>

      <!-- Tab: Chunk Carry-over Details -->
      <table v-else-if="scriptResult" class="v3-table">
        <thead>
          <tr>
            <th>Đoạn</th>
            <th>Khoảng thời gian</th>
            <th>Lý do cắt</th>
            <th>Nối ngữ cảnh đoạn trước</th>
            <th>Chủ đề đoạn</th>
            <th class="v3-num">Số lượt nói</th>
            <th class="v3-num">Thời gian gọi</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="c in scriptResult.chunks" :key="c.index">
            <td><strong>Đoạn {{ c.index + 1 }}</strong></td>
            <td><code>{{ c.start_mmss }} – {{ c.end_mmss }}</code></td>
            <td>{{ c.cut_reason === 'silence' ? 'Khoảng lặng (silencedetect)' : c.cut_reason === 'single_file' ? 'Gửi nguyên file' : c.cut_reason }}</td>
            <td>
              <span class="v3-badge" :class="c.prompt_context_used ? 'v3-badge-green' : 'v3-badge-gray'">
                {{ c.prompt_context_used ? 'Có truyền nhân vật + chủ đề' : 'Đoạn đầu' }}
              </span>
            </td>
            <td>{{ c.topic || '—' }}</td>
            <td class="v3-num">{{ c.segment_count }}</td>
            <td class="v3-num">{{ c.elapsed_s }}s</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.gs-preview-row { display: grid; grid-template-columns: 1fr 1.2fr; gap: 14px; margin-top: 12px; padding-top: 12px; border-top: 1px solid var(--v3-border); }
.gs-live-box { margin-top: 12px; padding: 10px 12px; background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 6px; }
.gs-ref-box { background: #f8fafc; border: 1px solid var(--v3-border); border-radius: 6px; padding: 8px 10px; font-size: 13px; line-height: 1.5; max-height: 76px; overflow-y: auto; }
.gs-form-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.gs-field { display: flex; flex-direction: column; gap: 4px; font-size: 12.5px; color: var(--v3-text-secondary); }
.gs-cmd { display: block; background: #0f172a; color: #e2e8f0; padding: 8px 12px; border-radius: 6px; font-size: 12px; overflow-x: auto; white-space: nowrap; }
.gs-meta-bar { display: flex; flex-direction: column; gap: 6px; background: #f8fafc; border: 1px solid var(--v3-border); border-radius: 6px; padding: 10px 12px; margin-bottom: 12px; font-size: 13px; }
.gs-script-list { display: flex; flex-direction: column; gap: 8px; }
.gs-seg-row { display: grid; grid-template-columns: 104px 136px 1fr; gap: 10px; align-items: baseline; padding: 8px 10px; border: 1px solid #f1f5f9; border-radius: 6px; background: #fff; }
.gs-seg-row:hover { background: #f8fafc; }
.gs-ts-btn { font-family: monospace; font-size: 12px; color: #2563eb; background: #eff6ff; border: 1px solid #bfdbfe; border-radius: 4px; padding: 2px 6px; cursor: pointer; white-space: nowrap; }
.gs-ts-btn:hover { background: #dbeafe; }
.gs-spk-pill { font-size: 12px; font-weight: 600; padding: 2px 8px; border-radius: 99px; border: 1px solid; text-align: center; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.gs-seg-text { font-size: 14px; line-height: 1.55; color: var(--v3-text); }
.gs-json { background: #0f172a; color: #e2e8f0; padding: 12px; border-radius: 6px; font-size: 12.5px; max-height: 460px; overflow: auto; margin: 0; }
.gs-spin { animation: gs-spin 1s linear infinite; }
@keyframes gs-spin { to { transform: rotate(360deg); } }
@media (max-width: 900px) {
  .gs-preview-row, .gs-form-grid { grid-template-columns: 1fr; }
  .gs-seg-row { grid-template-columns: 1fr; gap: 4px; }
}
</style>
