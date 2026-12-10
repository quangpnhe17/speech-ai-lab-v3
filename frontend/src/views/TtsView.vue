<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessageBox } from 'element-plus'
import { Download, Info } from 'lucide-vue-next'
import PageHeader from '@/components/common/PageHeader.vue'
import Collapsible from '@/components/common/Collapsible.vue'
import ErrorNotice from '@/components/common/ErrorNotice.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import { api, apiUrl } from '@/api/client'
import { useAppStore } from '@/stores/app'
import { fmtNum, fmtUsd, fmtSeconds } from '@/utils/format'

const store = useAppStore()
const { t } = useI18n()
const voices = ref<any[]>([])
const viSupported = ref<boolean | null>(null)
const lang = ref('')
const voiceId = ref('')
const engine = ref('standard')
const text = ref('')
const result = ref<any>(null)
const loading = ref(false)
const error = ref<unknown>(null)
const polly = computed(() => store.models.find((m) => m.id === 'polly'))

async function loadVoices() {
  try {
    const r = await api.get('/api/tts/voices')
    voices.value = r.voices
    viSupported.value = r.vietnamese_supported
  } catch (e) {
    error.value = e
  }
}
// only ask Polly for voices once it is known to be configured (no failing request otherwise)
watch(() => polly.value?.configured, (ok) => ok && !voices.value.length && loadVoices(), { immediate: true })
const langs = computed(() => [...new Map(voices.value.map((v) => [v.language_code, v.language_name])).entries()].sort())
const langVoices = computed(() => voices.value.filter((v) => v.language_code === lang.value))
const engines = computed<string[]>(() => voices.value.find((v) => v.id === voiceId.value)?.engines || ['standard'])

async function synth() {
  error.value = null
  try {
    await ElMessageBox.confirm(t('tts.cloudConfirm'), t('common.cloudConfirmTitle'), { type: 'warning', confirmButtonText: t('common.continue'), cancelButtonText: t('common.cancel') })
  } catch {
    return
  }
  loading.value = true
  try {
    result.value = await api.post('/api/tts', { text: text.value, voice_id: voiceId.value, engine: engine.value, confirm_cloud: true })
  } catch (e) {
    error.value = e
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="page">
    <PageHeader :title="t('tts.title')" :description="t('tts.description')" help="/guide/ai-tools#text-to-speech" :help-label="t('tts.helpLabel')" />
    <div class="inline-note" style="margin-bottom: 16px"><Info :size="15" aria-hidden="true" /><span>{{ t('tts.noVietnamese') }} {{ t('tts.notAsr') }}</span></div>
    <EmptyState v-if="!polly?.configured" class="panel" :title="t('tts.notConfiguredTitle')" :text="t('provider.notConfiguredLong')">
      <router-link to="/guide/setup-aws"><el-button type="primary">{{ t('provider.setupGuide') }}</el-button></router-link>
    </EmptyState>
    <div v-else class="side">
      <div class="panel">
        <ErrorNotice v-if="error" :error="error" />
        <el-form label-position="top">
          <el-form-item :label="t('tts.text')"><el-input v-model="text" type="textarea" :rows="6" maxlength="3000" show-word-limit :placeholder="t('tts.textPh')" /></el-form-item>
          <el-form-item :label="t('tts.language')"><el-select v-model="lang" filterable style="width: 100%" @change="voiceId = ''"><el-option v-for="[c, n] in langs" :key="c" :value="c" :label="`${n} (${c})`" /></el-select></el-form-item>
          <el-form-item :label="t('tts.voice')"><el-select v-model="voiceId" style="width: 100%" :disabled="!lang"><el-option v-for="v in langVoices" :key="v.id" :value="v.id" :label="`${v.name} · ${v.gender}`" /></el-select></el-form-item>
          <el-form-item :label="t('tts.engine')"><el-select v-model="engine"><el-option v-for="e in engines" :key="e" :value="e" :label="e" /></el-select></el-form-item>
        </el-form>
        <el-button type="primary" :disabled="!voiceId || !text" :loading="loading" @click="synth">{{ t('tts.generate') }}</el-button>
        <div class="muted" v-if="viSupported !== null" style="margin-top: 8px">{{ t('tts.viInRegion') }}: <b>{{ viSupported ? t('common.yes') : t('common.no') }}</b></div>
      </div>
      <div class="panel">
        <h2>{{ t('tts.result') }}</h2>
        <EmptyState v-if="!result" :title="t('tts.emptyTitle')" :text="t('tts.emptyText')" />
        <template v-else>
          <audio :src="apiUrl(`/api/tts/${result.id}/audio`)" controls style="width: 100%" :aria-label="t('file.player')" />
          <a :href="apiUrl(`/api/tts/${result.id}/audio`)" download><el-button style="margin-top: 10px"><Download :size="15" style="margin-right: 6px" aria-hidden="true" />{{ t('common.download') }}</el-button></a>
          <Collapsible :title="t('common.technicalDetails')" flush storage-key="tts.tech">
            <dl class="kv">
              <dt>{{ t('summary.tech.latency') }}</dt><dd>{{ fmtSeconds(result.latency_s, 3) }}</dd>
              <dt>{{ t('tts.characters') }}</dt><dd>{{ fmtNum(result.characters, 0) }}</dd>
              <dt>{{ t('metrics.apiCost') }}</dt><dd>{{ fmtUsd(result.cost?.usd) }} <span class="muted">{{ result.cost?.basis }}</span></dd>
            </dl>
          </Collapsible>
        </template>
      </div>
    </div>
  </div>
</template>
