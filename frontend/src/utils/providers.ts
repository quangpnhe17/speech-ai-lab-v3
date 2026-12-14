// User-facing view of providers/models: status in plain words, where to set them up, where to learn more.
import type { ModelEntry } from '@/stores/app'

export type UserModelStatus = 'loaded' | 'ready' | 'needs_download' | 'downloading' | 'loading' | 'not_configured' | 'unavailable' | 'error'

export function userStatus(m: ModelEntry | undefined | null): UserModelStatus {
  if (!m) return 'unavailable'
  if (m.type === 'cloud') return m.configured ? 'ready' : 'not_configured'
  if (!m.configured) return 'unavailable'
  const st = m.status || {}
  if (st.error) return 'error'
  if (st.state === 'downloading') return 'downloading'
  if (st.state === 'loading') return 'loading'
  if (st.loaded) return 'loaded'
  if (st.downloaded === false) return 'needs_download'
  return 'ready'
}

export function setupGuide(id: string): string {
  if (id.includes('gemini')) return '/guide/setup-gemini'
  if (id.startsWith('aws') || id === 'polly' || id.includes('bedrock')) return '/guide/setup-aws'
  if (id === 'faster-whisper' || id === 'pyannote') return '/guide/models-settings#model-statuses'
  return '/guide/setup-parakeet'
}

export function knowledgeArticle(id: string): string {
  if (id.startsWith('parakeet')) return '/knowledge/nvidia-parakeet'
  if (id.includes('whisper')) return '/knowledge/whisper-ecosystem'
  if (id.includes('gemini')) return '/knowledge/gemini-multimodal'
  if (id.startsWith('aws') || id === 'polly' || id.includes('bedrock')) return '/knowledge/aws-speech-genai'
  if (id === 'sortformer' || id === 'pyannote') return '/knowledge/realtime-speech#speakers'
  return '/knowledge/ai-fundamentals'
}

/** Short technology name for tables and charts ("NVIDIA Parakeet", "Gemini"…), falling back to the backend name. */
export function shortName(id: string, models: ModelEntry[]): string {
  const known: Record<string, string> = {
    'parakeet-ctc-0.6b-vi': 'NVIDIA Parakeet',
    'parakeet-ctc-0.6b-vi-onnx': 'Parakeet ONNX',
    'gipformer1.5-68m-rnnt': 'Gipformer 1.5 68M RNN-T',
    gemini: 'Google Gemini',
    'openai-placeholder': 'OpenAI (Placeholder)',
    'aws-transcribe-batch': 'Amazon Transcribe',
    'aws-transcribe-streaming': 'Amazon Transcribe Streaming',
    phowhisper: 'PhoWhisper',
    'faster-whisper': 'Faster Whisper',
  }
  return known[id] || models.find((m) => m.id === id)?.name || id
}
