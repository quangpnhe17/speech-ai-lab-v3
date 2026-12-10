import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { api } from '@/api/client'

export interface ModelEntry {
  id: string
  name: string
  kind?: string
  type: 'local' | 'cloud'
  vendor?: string
  model_name?: string
  model_version?: string
  capabilities?: any
  configured: boolean
  configured_reason?: string
  license?: string
  docs_url?: string
  status: any
  notes?: string
}

export interface RuntimeSettings {
  default_provider: string
  default_device: 'cpu' | 'cuda'
  sample_rate: number
  live_chunk_seconds: number
  live_partials: boolean
  max_concurrency: number
  api_base_url: string
  aws_region: string | null
  benchmark_repeats: number
  benchmark_warmup_runs: number
  storage_retention_days: number | null
  cost_server_per_month: number | null
  cost_ops_per_month: number | null
  cost_audio_hours_per_month: number
}

export const useAppStore = defineStore('app', () => {
  const health = ref<any>(null)
  const healthError = ref<string | null>(null)
  const models = ref<ModelEntry[]>([])
  const settings = ref<RuntimeSettings | null>(null)
  const sysinfo = ref<any>(null)

  const sttProviders = computed(() => models.value.filter((m) => !m.kind || m.kind === 'stt'))
  const cudaAvailable = computed(() => !!sysinfo.value?.cuda?.available)

  async function refreshHealth() {
    try {
      health.value = await api.get('/api/health')
      healthError.value = null
    } catch (e: any) {
      health.value = null
      healthError.value = e.message
    }
  }
  async function refreshModels() {
    models.value = await api.get('/api/models')
  }
  async function loadSettings() {
    settings.value = await api.get('/api/settings')
  }
  async function loadSysinfo() {
    sysinfo.value = await api.get('/api/system/info')
  }
  async function init() {
    await refreshHealth()
    if (health.value) await Promise.allSettled([refreshModels(), loadSettings(), loadSysinfo()])
  }
  return { health, healthError, models, settings, sysinfo, sttProviders, cudaAvailable, refreshHealth, refreshModels, loadSettings, loadSysinfo, init }
})
