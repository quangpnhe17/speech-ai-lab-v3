<script setup lang="ts">
// Recognition technology picker (Basic view). Says plainly where audio is processed and whether it costs money.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { HardDrive, Cloud, TriangleAlert } from 'lucide-vue-next'
import { useAppStore } from '@/stores/app'
import { setupGuide, knowledgeArticle, userStatus } from '@/utils/providers'

const props = defineProps<{ modelValue: string; liveOnly?: boolean; disabled?: boolean; label?: string }>()
const emit = defineEmits<{ 'update:modelValue': [v: string] }>()
const store = useAppStore()
const { t } = useI18n()

const providers = computed(() =>
  store.sttProviders.filter((p) => !props.liveOnly || p.capabilities?.buffered_streaming || p.capabilities?.native_streaming),
)
const selected = computed(() => store.models.find((m) => m.id === props.modelValue))
const status = computed(() => userStatus(selected.value))
</script>

<template>
  <div class="ps">
    <label class="ps-label" for="provider-select-input">{{ label || t('provider.technology') }}</label>
    <el-select id="provider-select-input" :model-value="modelValue" @update:model-value="emit('update:modelValue', $event)" style="width: 100%"
      :disabled="disabled" data-testid="provider-select" :aria-label="label || t('provider.technology')">
      <el-option v-for="p in providers" :key="p.id" :value="p.id" :label="p.name" :disabled="!p.configured">
        <div class="opt">
          <span class="opt-name">{{ p.name }}</span>
          <span class="opt-tags">
            <span class="tag" :class="p.type">{{ p.type === 'local' ? t('provider.local') : t('provider.cloud') }}</span>
            <span v-if="!p.configured" class="tag off">{{ p.type === 'cloud' ? t('provider.notConfiguredShort') : t('provider.unavailableShort') }}</span>
          </span>
        </div>
      </el-option>
    </el-select>
    <div v-if="selected" class="ps-info" data-testid="provider-info">
      <template v-if="!selected.configured">
        <TriangleAlert :size="15" class="ic warn" aria-hidden="true" />
        <div>
          <div>{{ selected.type === 'cloud' ? t('provider.notConfiguredLong') : t('provider.unavailableLong') }}
            <router-link :to="setupGuide(selected.id)">{{ t('provider.setupGuide') }}</router-link></div>
          <div class="muted" :title="selected.configured_reason">{{ t('common.technicalReason') }}: {{ selected.configured_reason }}</div>
        </div>
      </template>
      <template v-else-if="selected.type === 'local'">
        <HardDrive :size="15" class="ic" aria-hidden="true" />
        <div>{{ t('provider.localInfo') }}
          <span v-if="status === 'needs_download'" class="muted"> {{ t('provider.needsDownloadInfo') }}</span>
          <router-link :to="knowledgeArticle(selected.id)" class="learn">{{ t('provider.learnMore') }}</router-link></div>
      </template>
      <template v-else>
        <Cloud :size="15" class="ic cloud" aria-hidden="true" />
        <div>{{ t('provider.cloudInfo') }} <router-link :to="knowledgeArticle(selected.id)" class="learn">{{ t('provider.learnMore') }}</router-link></div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.ps-label { display: block; font-size: 13px; font-weight: 500; margin-bottom: 6px; color: var(--text-2); }
.opt { display: flex; align-items: center; gap: 8px; width: 100%; }
.opt-name { flex: 1; overflow: hidden; text-overflow: ellipsis; }
.opt-tags { display: flex; gap: 4px; }
.tag { font-size: 11px; padding: 0 6px; border-radius: 4px; border: 1px solid var(--border); color: var(--muted); line-height: 18px; }
.tag.cloud { color: #92400e; border-color: #fde68a; background: #fffbeb; }
.tag.off { color: var(--danger); border-color: #fecaca; background: #fef2f2; }
.ps-info { display: flex; gap: 8px; margin-top: 8px; font-size: 12.5px; color: var(--text-2); line-height: 1.5; }
.ic { flex-shrink: 0; margin-top: 2px; color: var(--muted); }
.ic.cloud, .ic.warn { color: var(--warning); }
.learn { margin-left: 4px; white-space: nowrap; }
</style>
