/** Typed REST API client for Speech AI Lab V3 (/api/v3/*). */
import { api, apiUrl } from './client'

export interface V3Connection {
  id: string
  provider: string
  provider_label: string
  name: string
  region: string
  endpoint: string
  auth_mode: string
  masked_key: string
  has_credentials: boolean
  status: string
  last_checked_at: string | null
  last_error: string | null
  enabled: boolean
  model_count: number
  created_at: string
  updated_at: string
}

export interface V3Model {
  id: string
  provider: string
  provider_label: string
  adapter_id: string
  connection_id: string | null
  connection: { id: string; provider: string; name: string; status: string; region: string; masked_key: string } | null
  model_id: string
  version: string
  display_name: string
  description: string
  runtime_type: 'local' | 'cloud'
  modes: string[]
  languages: string[]
  timeout_s: number
  max_concurrency: number
  params: Record<string, any>
  compatible_techniques: { id: string; short_code: string; name: string }[]
  compatible_technique_ids: string[]
  streaming_kind: 'native_streaming' | 'buffered_streaming' | 'batch'
  enabled: boolean
  status: 'ready' | 'unconfigured' | 'paused' | 'error'
  status_reason: string
  last_test: any | null
  performance: {
    has_data: boolean
    total_runs: number
    eval_count: number
    wer: number | null
    cer: number | null
    avg_rtf: number | null
    avg_ttft_ms: number | null
  }
}

export interface V3Technique {
  id: string
  short_code: string
  name: string
  name_en: string
  group: string
  group_label: string
  stage: string
  order: number
  version: string
  description: string
  implemented: boolean
  enabled: boolean
  compatible_modes: string[]
  compatible_models: string[]
  parameters_schema: any[]
  default_params: Record<string, any>
  doc_ref: string
}

export interface AlignmentToken {
  op: 'equal' | 'replace' | 'delete' | 'insert'
  hyp: string
  ref: string
}

function qs(params: Record<string, any>): string {
  const sp = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== '') sp.set(k, String(v))
  }
  const s = sp.toString()
  return s ? `?${s}` : ''
}

export const v3Api = {
  // ---- Models, Connections & Techniques (SCR-07)
  listModels: () => api.get<{ items: V3Model[] }>('/api/v3/models'),
  getModel: (id: string) => api.get<V3Model>(`/api/v3/models/${id}`),
  createModel: (body: any) => api.post<V3Model>('/api/v3/models', body),
  updateModel: (id: string, body: any) => fetch(apiUrl(`/api/v3/models/${id}`), {
    method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  }).then(async (r) => { const d = await r.json(); if (!r.ok) throw new Error(d?.error?.message || 'Error'); return d as V3Model }),
  testModel: (id: string, confirm_cloud = false) => api.post<any>(`/api/v3/models/${id}/test`, { confirm_cloud }),

  listConnectionProviders: () => api.get<{ providers: Record<string, any> }>('/api/v3/connections/providers'),
  listConnections: () => api.get<{ items: V3Connection[] }>('/api/v3/connections'),
  createConnection: (body: any) => api.post<V3Connection>('/api/v3/connections', body),
  updateConnection: (id: string, body: any) => fetch(apiUrl(`/api/v3/connections/${id}`), {
    method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  }).then(async (r) => { const d = await r.json(); if (!r.ok) throw new Error(d?.error?.message || 'Error'); return d as V3Connection }),
  deleteConnection: (id: string) => api.del<any>(`/api/v3/connections/${id}`),
  testConnection: (id: string) => api.post<any>(`/api/v3/connections/${id}/test`, {}),

  listTechniques: () => api.get<{ items: V3Technique[] }>('/api/v3/techniques'),
  toggleTechnique: (id: string, enabled: boolean) => fetch(apiUrl(`/api/v3/techniques/${id}`), {
    method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ enabled }),
  }).then(async (r) => { const d = await r.json(); if (!r.ok) throw new Error(d?.error?.message || 'Error'); return d as V3Technique }),
  previewCombinations: (body: any) => api.post<any>('/api/v3/combinations/preview', body),

  // ---- Audio & Experiments (SCR-02, SCR-06.1)
  uploadAudio: (file: File, meta?: { content_type?: string; accent?: string; environment?: string }) => {
    const fd = new FormData()
    fd.append('file', file)
    if (meta?.content_type) fd.append('content_type', meta.content_type)
    if (meta?.accent) fd.append('accent', meta.accent)
    if (meta?.environment) fd.append('environment', meta.environment)
    return fetch(apiUrl('/api/v3/audio/upload'), { method: 'POST', body: fd }).then(async (r) => {
      const d = await r.json()
      if (!r.ok) throw new Error(d?.error?.message || 'Upload failed')
      return d
    })
  },
  registerFromRecording: (recording_id: string, filename?: string) =>
    api.post<any>('/api/v3/audio/from-recording', { recording_id, filename }),
  /** Persist the transcripts produced live (one run per recorder target) as a 'live' experiment session. */
  persistLiveExperiment: (body: {
    recording_id: string
    audio_sample_id: string
    solutions: { target_id: string; model_id: string; technique_ids: string[] }[]
  }) => api.post<any>('/api/v3/experiments/from-recording', body),
  listAudio: (params: Record<string, any> = {}) => api.get<{ items: any[] }>(`/api/v3/audio${qs(params)}`),
  getAudioDetail: (id: string) => api.get<any>(`/api/v3/audio/${id}`),
  audioStreamUrl: (id: string) => apiUrl(`/api/v3/audio/${id}/stream`),
  /** Post-recording quality report of an audio sample (level, clipping, noise, verdict, suggestions). */
  getAudioQuality: (id: string) => api.get<any>(`/api/v3/audio/${id}/quality`),
  saveReference: (sampleId: string, body: { text: string; status: string; origin?: string; notes?: string; session_id?: string }) =>
    api.post<any>(`/api/v3/audio/${sampleId}/reference`, body),

  listExperiments: (params: Record<string, any> = {}) => api.get<{ items: any[] }>(`/api/v3/experiments${qs(params)}`),
  runExperiment: (body: any) => api.post<any>('/api/v3/experiments/run', body),
  splitSpeakers: (sessionId: string, body: { confirm_cloud?: boolean; run_id?: string | null } = {}) =>
    api.post<any>(`/api/v3/experiments/${sessionId}/speakers`, body),
  getExperiment: (id: string) => api.get<any>(`/api/v3/experiments/${id}`),

  // ---- Datasets (SCR-03, SCR-04)
  listDatasets: (params: Record<string, any> = {}) => api.get<any>(`/api/v3/datasets${qs(params)}`),
  createDataset: (body: any) => api.post<any>('/api/v3/datasets', body),
  getDataset: (id: string) => api.get<any>(`/api/v3/datasets/${id}`),
  updateDataset: (id: string, body: any) => fetch(apiUrl(`/api/v3/datasets/${id}`), {
    method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  }).then(async (r) => { const d = await r.json(); if (!r.ok) throw new Error(d?.error?.message || 'Error'); return d }),
  modifyDatasetSamples: (id: string, body: { add_ids?: string[]; remove_ids?: string[]; notes?: string }) =>
    api.post<any>(`/api/v3/datasets/${id}/samples`, body),
  cloneDataset: (id: string, name?: string) => api.post<any>(`/api/v3/datasets/${id}/clone`, { name }),
  deleteDataset: (id: string) => api.del<any>(`/api/v3/datasets/${id}`),
  datasetExportCsvUrl: (id: string) => apiUrl(`/api/v3/datasets/${id}/export.csv`),
  datasetExportZipUrl: (id: string) => apiUrl(`/api/v3/datasets/${id}/export.zip`),

  // ---- Benchmarks & HTML Reports (SCR-05, SCR-06.2)
  listBenchmarks: (params: Record<string, any> = {}) => api.get<{ items: any[] }>(`/api/v3/benchmarks${qs(params)}`),
  previewBenchmark: (body: any) => api.post<any>('/api/v3/benchmarks/preview', body),
  startBenchmark: (body: any) => api.post<any>('/api/v3/benchmarks', body),
  getBenchmark: (id: string) => api.get<any>(`/api/v3/benchmarks/${id}`),
  pauseBenchmark: (id: string) => api.post<any>(`/api/v3/benchmarks/${id}/pause`, {}),
  resumeBenchmark: (id: string) => api.post<any>(`/api/v3/benchmarks/${id}/resume`, {}),
  cancelBenchmark: (id: string) => api.post<any>(`/api/v3/benchmarks/${id}/cancel`, {}),
  retryFailedBenchmark: (id: string) => api.post<any>(`/api/v3/benchmarks/${id}/retry-failed`, {}),
  regenerateReport: (id: string) => api.post<any>(`/api/v3/benchmarks/${id}/report/regenerate`, {}),
  reportHtmlUrl: (id: string, download = false) => apiUrl(`/api/v3/benchmarks/${id}/report.html${download ? '?download=true' : ''}`),
  benchmarkExportCsvUrl: (id: string) => apiUrl(`/api/v3/benchmarks/${id}/export.csv`),
  benchmarkExportJsonUrl: (id: string) => apiUrl(`/api/v3/benchmarks/${id}/export.json`),

  // ---- Gemini Script Studio (FFmpeg Clean + Silence Chunking + Structured JSON)
  preprocessGeminiScript: (body: any) => api.post<any>('/api/v3/gemini-script/preprocess', body),
  runGeminiScript: (body: any) => api.post<any>('/api/v3/gemini-script/run', body),
  geminiScriptAudioUrl: (runId: string) => apiUrl(`/api/v3/gemini-script/${runId}/audio`),

  // ---- Dashboard (SCR-01)
  getResourceProfile: (params: Record<string, any> = {}) => api.get<any>(`/api/v3/dashboard/resources${qs(params)}`),
  getDashboard: (params: Record<string, any> = {}) => api.get<any>(`/api/v3/dashboard${qs(params)}`),
}

