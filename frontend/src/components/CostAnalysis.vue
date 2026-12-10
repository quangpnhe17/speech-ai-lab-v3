<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { useI18n } from 'vue-i18n'
import { api, errMsg } from '@/api/client'
import { useAppStore } from '@/stores/app'
import { fmtUsd } from '@/utils/format'
import HelpLink from '@/components/common/HelpLink.vue'

const props = defineProps<{ measuredRtf?: Record<string, number> }>()
const store = useAppStore()
const { t } = useI18n()
const form = ref({ audio_hours_per_month: 100, concurrent_recordings: 4, sessions_per_month: 200 as number | null,
  server_cost_per_month: null as number | null, ops_cost_per_month: null as number | null, region: 'ap-southeast-1' })
const overrides = ref<Record<string, number | null>>({})
const result = ref<any>(null)
const pricing = ref<any>(null)
const loading = ref(false)

onMounted(async () => {
  const s = store.settings
  if (s) {
    form.value.audio_hours_per_month = s.cost_audio_hours_per_month
    form.value.server_cost_per_month = s.cost_server_per_month
    form.value.ops_cost_per_month = s.cost_ops_per_month
    form.value.region = s.aws_region || form.value.region
  }
  pricing.value = await api.get('/api/pricing').catch(() => null)
  await calc()
})

async function calc() {
  loading.value = true
  try {
    result.value = await api.post('/api/cost/estimate', { ...form.value, cloud_unit_prices: overrides.value, measured_rtf: props.measuredRtf || {} })
  } catch (e) {
    ElMessage.error(errMsg(e))
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="side">
    <div class="panel">
      <div class="panel-head"><h2>{{ t('cost.scenario') }}</h2><span class="spacer" /><HelpLink to="/knowledge/benchmark-evaluation#cost" :label="t('cost.help')" /></div>
      <el-form label-position="top" @submit.prevent>
        <el-form-item :label="t('cost.hoursPerMonth')"><el-input-number v-model="form.audio_hours_per_month" :min="0" style="width: 100%" /></el-form-item>
        <el-form-item :label="t('cost.concurrent')"><el-input-number v-model="form.concurrent_recordings" :min="1" style="width: 100%" /></el-form-item>
        <el-form-item :label="t('cost.sessions')"><el-input-number v-model="form.sessions_per_month" :min="1" style="width: 100%" /></el-form-item>
        <el-form-item :label="t('cost.serverCost')"><el-input-number v-model="form.server_cost_per_month" :min="0" style="width: 100%" :placeholder="t('cost.serverCostPh')" /></el-form-item>
        <el-form-item :label="t('cost.opsCost')"><el-input-number v-model="form.ops_cost_per_month" :min="0" style="width: 100%" :placeholder="t('cost.opsCostPh')" /></el-form-item>
        <el-form-item :label="t('cost.region')"><el-select v-model="form.region"><el-option value="ap-southeast-1" label="ap-southeast-1 (Singapore)" /><el-option value="us-east-1" label="us-east-1 (N. Virginia)" /></el-select></el-form-item>
        <el-form-item :label="t('cost.override')">
          <div v-for="k in ['aws-transcribe-batch', 'aws-transcribe-streaming', 'gemini-3.5-flash-lite']" :key="k" class="row" style="width: 100%; margin-bottom: 4px">
            <span class="mono" style="flex: 1">{{ k }}</span><el-input-number v-model="overrides[k]" :min="0" :step="0.01" size="small" :placeholder="t('cost.verified')" />
          </div>
        </el-form-item>
        <el-button type="primary" @click="calc" :loading="loading">{{ t('cost.calculate') }}</el-button>
      </el-form>
    </div>
    <div>
      <div class="panel" v-if="result">
        <h2>{{ t('cost.monthly') }}</h2>
        <el-table :data="result.rows" size="small">
          <el-table-column prop="provider" :label="t('cost.option')" min-width="200" />
          <el-table-column :label="t('cost.perHour')" width="130"><template #default="{ row }">{{ fmtUsd(row.usd_per_audio_hour) }}</template></el-table-column>
          <el-table-column :label="t('cost.apiMonth')" width="130"><template #default="{ row }">{{ fmtUsd(row.api_usd_per_month) }}</template></el-table-column>
          <el-table-column :label="t('cost.infraMonth')" width="150"><template #default="{ row }">{{ row.infra_usd_per_month === null ? t('cost.enterServer') : fmtUsd(row.infra_usd_per_month) }}</template></el-table-column>
          <el-table-column :label="t('cost.totalMonth')" width="130"><template #default="{ row }">{{ fmtUsd(row.total_usd_per_month) }}</template></el-table-column>
          <el-table-column :label="t('cost.perSession')" width="120"><template #default="{ row }">{{ fmtUsd(row.usd_per_session) }}</template></el-table-column>
          <el-table-column :label="t('cost.source')" min-width="200"><template #default="{ row }"><span class="muted">{{ row.source }}</span>
            <div v-if="row.capacity_note" class="muted"><div v-for="(v, k) in row.capacity_note" :key="k">{{ k }}: {{ v }}</div></div></template></el-table-column>
        </el-table>
        <ul class="muted"><li>{{ t('cost.zeroApiNote') }}</li><li v-for="n in result.notes" :key="n">{{ n }}</li><li>{{ t('cost.verifiedOn', { date: result.assumptions.pricing_verified_at }) }}</li></ul>
      </div>
      <div class="panel" v-if="pricing">
        <h2>{{ t('cost.catalog') }}</h2>
        <el-table :data="pricing.items" size="small">
          <el-table-column prop="label" :label="t('cost.item')" min-width="220" />
          <el-table-column prop="unit" :label="t('cost.unit')" width="110" />
          <el-table-column :label="t('cost.source')" min-width="260"><template #default="{ row }"><span class="mono">{{ row.source }}</span></template></el-table-column>
        </el-table>
        <div class="muted" style="margin-top: 6px">{{ pricing.note }}</div>
      </div>
    </div>
  </div>
</template>
