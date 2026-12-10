<script setup lang="ts">
// Localized error: what happened, what the user can do, and technical details on demand (no stack traces).
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { describeError } from '@/utils/errors'
import HelpLink from './HelpLink.vue'
const props = defineProps<{ error: unknown; compact?: boolean }>()
const { t, locale } = useI18n()
const showTech = ref(false)
const info = computed(() => (void locale.value, describeError(props.error)))
</script>

<template>
  <div class="err" role="alert" data-testid="error-notice" :data-code="info.code">
    <div class="err-title">{{ info.title }}</div>
    <div class="err-action">{{ info.action }}</div>
    <div class="row err-links">
      <HelpLink v-if="info.help" :to="info.help" :label="t('common.viewGuide')" with-text />
      <button v-if="info.technical" type="button" class="link-btn" @click="showTech = !showTech" :aria-expanded="showTech">{{ showTech ? t('common.hideTechnical') : t('common.showTechnical') }}</button>
    </div>
    <pre v-if="showTech" class="mono err-tech">{{ t('common.errorCode') }}: {{ info.code }}
{{ info.technical }}</pre>
  </div>
</template>

<style scoped>
.err { border: 1px solid #fecaca; background: #fef2f2; border-radius: 6px; padding: 10px 12px; font-size: 13px; color: #7f1d1d; margin-top: 8px; }
.err-title { font-weight: 600; }
.err-action { margin-top: 2px; color: #7f1d1d; }
.err-links { margin-top: 6px; }
.err-tech { white-space: pre-wrap; word-break: break-word; margin: 8px 0 0; background: #fff; border: 1px solid #fecaca; padding: 8px; border-radius: 4px; max-height: 200px; overflow: auto; color: var(--text-2); }
</style>
