// Live screen: the engines offered for parallel recognition and their processing configuration.
import type { LiveCfg } from '@/components/pipeline/LivePipelineFields.vue'

export interface LiveEngineDef {
  id: string
  label: string
  /** single-letter fallback badge */
  badge: string
  /** accent colour, light tint and a generic icon (no vendor logos) */
  color: string
  tint: string
  icon: 'waveform' | 'sparkles' | 'cloud'
}

/** Parakeet (local, chunked), Gemini (cloud, chunked) and Amazon Transcribe (cloud, native streaming). */
export const LIVE_ENGINES: LiveEngineDef[] = [
  { id: 'parakeet-ctc-0.6b-vi', label: 'Parakeet Vietnamese', badge: 'P', color: '#16a34a', tint: '#ecfdf3', icon: 'waveform' },
  { id: 'gemini', label: 'Gemini', badge: 'G', color: '#2563eb', tint: '#eff6ff', icon: 'sparkles' },
  { id: 'aws-transcribe-streaming', label: 'Amazon Transcribe', badge: 'A', color: '#d97706', tint: '#fffbeb', icon: 'cloud' },
]

export const engineDef = (id: string): LiveEngineDef =>
  LIVE_ENGINES.find((e) => e.id === id) || { id, label: id, badge: id.slice(0, 1).toUpperCase(), color: '#64748b', tint: '#f1f5f9', icon: 'cloud' }

export const engineLabel = (id: string) => LIVE_ENGINES.find((e) => e.id === id)?.label || id

export interface LiveEngineCfg {
  live: LiveCfg
  preprocessing: { dc_remove: boolean; highpass_hz: number; lowpass_hz: number; normalize: string; target_dbfs: number }
  postprocessing: { repair_boundaries: boolean; paragraphs: boolean }
}

/** Baseline: segmentation only, no extra audio or transcript processing (the control condition). */
export function baselineCfg(chunkSeconds = 10, partials = true): LiveEngineCfg {
  return {
    live: { strategy: 'endpoint', chunk_seconds: chunkSeconds, min_pause_s: 0.6, min_segment_s: 1.5, max_segment_s: 20, detector: 'energy', partials },
    preprocessing: { dc_remove: false, highpass_hz: 0, lowpass_hz: 0, normalize: 'none', target_dbfs: -20 },
    postprocessing: { repair_boundaries: false, paragraphs: false },
  }
}

export const cloneCfg = (c: LiveEngineCfg): LiveEngineCfg => JSON.parse(JSON.stringify(c))

/** Short list of the techniques switched on ([] = baseline). Segmentation strategy is listed separately. */
export function enabledTechniques(c: LiveEngineCfg): string[] {
  const p = c.preprocessing
  const out: string[] = []
  if (p.normalize !== 'none') out.push(p.normalize === 'rms' ? `RMS ${p.target_dbfs} dBFS` : 'peak norm')
  if (p.highpass_hz > 0) out.push(`HP ${p.highpass_hz} Hz`)
  if (p.lowpass_hz > 0) out.push(`LP ${p.lowpass_hz} Hz`)
  if (p.dc_remove) out.push('DC')
  if (c.postprocessing.repair_boundaries) out.push('repair')
  if (c.postprocessing.paragraphs) out.push('paragraphs')
  return out
}

export function wordCount(text: string): number {
  return text.split(/\s+/).filter((w) => /[\p{L}\p{N}]/u.test(w)).length
}
