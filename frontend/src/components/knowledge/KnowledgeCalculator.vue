<script setup lang="ts">
// Interactive learning calculators embedded in articles (```calculator fence) and on /knowledge/tools.
import { ref, computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { Calculator } from 'lucide-vue-next'
import { modelMemory, pcmSize, realTimeFactor, werCer, concurrency, monthlyCost, PRECISION_BITS } from '@/utils/calculators'
import { fmtBytes, fmtNum, fmtPct, fmtUsd, fmtDurationHuman } from '@/utils/format'

const props = defineProps<{ name: string }>()
const { t } = useI18n()
const known = ['model-memory', 'audio-size', 'rtf', 'wer-cer', 'concurrency', 'cost']

// model memory
const mmParamsM = ref<number | null>(600)
const mmPrecision = ref('FP32')
const mmBits = ref<number | null>(32)
const mm = computed(() => modelMemory(mmParamsM.value == null ? null : mmParamsM.value * 1e6, mmBits.value))
function setPrecision(p: string) {
  mmPrecision.value = p
  if (PRECISION_BITS[p]) mmBits.value = PRECISION_BITS[p]
}
// audio size
const asRate = ref<number | null>(16000)
const asBits = ref<number | null>(16)
const asCh = ref<number | null>(1)
const asMin = ref<number | null>(30)
const as = computed(() => pcmSize(asRate.value, asBits.value, asCh.value, asMin.value == null ? null : asMin.value * 60))
// rtf
const rtfAudio = ref<number | null>(1800)
const rtfProc = ref<number | null>(123)
const rtf = computed(() => realTimeFactor(rtfAudio.value, rtfProc.value))
// wer/cer
const wcRef = ref('hôm nay chúng ta học bài mới')
const wcHyp = ref('hôm nay chúng ta học bài mơi rồi')
const wc = computed(() => werCer(wcRef.value, wcHyp.value))
// concurrency
const ccChunk = ref<number | null>(10)
const ccInfer = ref<number | null>(1)
const ccWorkers = ref<number | null>(1)
const ccRec = ref<number | null>(4)
const cc = computed(() => concurrency(ccChunk.value, ccInfer.value, ccWorkers.value, ccRec.value))
// cost
const coHours = ref<number | null>(100)
const coUnit = ref<number | null>(null)
const coInfra = ref<number | null>(null)
const coUtil = ref<number | null>(100)
const co = computed(() => monthlyCost(coHours.value, coUnit.value, coInfra.value, coUtil.value))

const errText = (r: any) => (r && r.ok === false ? t(`calc.errors.${r.error}`) : '')
</script>

<template>
  <div class="calc" :data-calculator="name" role="group" :aria-label="known.includes(name) ? t(`calc.${name}.title`) : name">
    <div class="calc-head"><Calculator :size="16" aria-hidden="true" /><span>{{ known.includes(name) ? t(`calc.${name}.title`) : t('calc.unknown', { name }) }}</span></div>

    <template v-if="name === 'model-memory'">
      <p class="calc-desc">{{ t('calc.model-memory.desc') }}</p>
      <div class="calc-grid">
        <label>{{ t('calc.model-memory.params') }}<el-input-number v-model="mmParamsM" :min="0" :step="100" controls-position="right" /></label>
        <label>{{ t('calc.model-memory.precision') }}
          <el-select :model-value="mmPrecision" @update:model-value="setPrecision"><el-option v-for="(b, p) in PRECISION_BITS" :key="p" :value="p" :label="`${p} (${b} bit)`" /><el-option value="custom" :label="t('calc.model-memory.custom')" /></el-select></label>
        <label>{{ t('calc.model-memory.bits') }}<el-input-number v-model="mmBits" :min="1" :max="64" controls-position="right" @change="mmPrecision = 'custom'" /></label>
      </div>
      <div class="calc-out" aria-live="polite">
        <template v-if="mm.ok"><span class="big" data-testid="calc-result">{{ fmtBytes(mm.bytes) }}</span><span class="muted">{{ t('calc.model-memory.formula', { p: fmtNum(mmParamsM), b: mmBits }) }}</span></template>
        <span v-else class="calc-err">{{ errText(mm) }}</span>
      </div>
      <p class="calc-note">{{ t('calc.model-memory.note') }}</p>
    </template>

    <template v-else-if="name === 'audio-size'">
      <p class="calc-desc">{{ t('calc.audio-size.desc') }}</p>
      <div class="calc-grid">
        <label>{{ t('calc.audio-size.rate') }}<el-select v-model="asRate" filterable allow-create><el-option v-for="r in [8000, 16000, 22050, 44100, 48000]" :key="r" :value="r" :label="`${fmtNum(r)} Hz`" /></el-select></label>
        <label>{{ t('calc.audio-size.bits') }}<el-select v-model="asBits"><el-option v-for="b in [8, 16, 24, 32]" :key="b" :value="b" :label="`${b} bit`" /></el-select></label>
        <label>{{ t('calc.audio-size.channels') }}<el-input-number v-model="asCh" :min="1" :max="8" controls-position="right" /></label>
        <label>{{ t('calc.audio-size.minutes') }}<el-input-number v-model="asMin" :min="0" :step="5" controls-position="right" /></label>
      </div>
      <div class="calc-out" aria-live="polite">
        <template v-if="as.ok"><span class="big" data-testid="calc-result">{{ fmtBytes(as.bytes) }}</span><span class="muted">{{ t('calc.audio-size.perSecond', { v: fmtBytes(as.bytesPerSecond) }) }}</span></template>
        <span v-else class="calc-err">{{ errText(as) }}</span>
      </div>
      <p class="calc-note">{{ t('calc.audio-size.note') }}</p>
    </template>

    <template v-else-if="name === 'rtf'">
      <p class="calc-desc">{{ t('calc.rtf.desc') }}</p>
      <div class="calc-grid">
        <label>{{ t('calc.rtf.audio') }}<el-input-number v-model="rtfAudio" :min="0" controls-position="right" /></label>
        <label>{{ t('calc.rtf.processing') }}<el-input-number v-model="rtfProc" :min="0" :step="0.1" controls-position="right" /></label>
      </div>
      <div class="calc-out" aria-live="polite">
        <template v-if="rtf.ok"><span class="big" data-testid="calc-result">RTF = {{ fmtNum(rtf.rtf, 4) }}</span>
          <span>{{ rtf.rtf <= 1 ? t('metrics.speedFaster', { x: fmtNum(rtf.speed, 1) }) : t('metrics.speedSlower', { x: fmtNum(rtf.rtf, 1) }) }}</span>
          <span class="muted">{{ t('calc.rtf.example', { a: fmtDurationHuman(rtfAudio), p: fmtDurationHuman(rtfProc) }) }}</span></template>
        <span v-else class="calc-err">{{ errText(rtf) }}</span>
      </div>
      <p class="calc-note">{{ t('calc.rtf.note') }}</p>
    </template>

    <template v-else-if="name === 'wer-cer'">
      <p class="calc-desc">{{ t('calc.wer-cer.desc') }}</p>
      <label class="full">{{ t('calc.wer-cer.reference') }}<el-input v-model="wcRef" type="textarea" :rows="2" /></label>
      <label class="full">{{ t('calc.wer-cer.hypothesis') }}<el-input v-model="wcHyp" type="textarea" :rows="2" /></label>
      <div class="calc-out" aria-live="polite">
        <template v-if="wc.ok">
          <span class="big" data-testid="calc-result">WER {{ fmtPct(wc.wer, 2) }} · CER {{ fmtPct(wc.cer, 2) }}</span>
          <span>{{ t('calc.wer-cer.counts', { s: wc.words.substitutions, d: wc.words.deletions, i: wc.words.insertions, n: wc.words.n }) }}</span>
          <span class="muted">WER = (S + D + I) / N = ({{ wc.words.substitutions }} + {{ wc.words.deletions }} + {{ wc.words.insertions }}) / {{ wc.words.n }}</span>
        </template>
        <span v-else class="calc-err">{{ errText(wc) }}</span>
      </div>
      <p class="calc-note">{{ t('calc.wer-cer.note') }}</p>
    </template>

    <template v-else-if="name === 'concurrency'">
      <p class="calc-desc">{{ t('calc.concurrency.desc') }}</p>
      <div class="calc-grid">
        <label>{{ t('calc.concurrency.chunk') }}<el-input-number v-model="ccChunk" :min="0.5" :step="1" controls-position="right" /></label>
        <label>{{ t('calc.concurrency.infer') }}<el-input-number v-model="ccInfer" :min="0.01" :step="0.1" :precision="2" controls-position="right" /></label>
        <label>{{ t('calc.concurrency.workers') }}<el-input-number v-model="ccWorkers" :min="1" :max="64" controls-position="right" /></label>
        <label>{{ t('calc.concurrency.recordings') }}<el-input-number v-model="ccRec" :min="0" :max="10000" controls-position="right" /></label>
      </div>
      <div class="calc-out" aria-live="polite">
        <template v-if="cc.ok">
          <span class="big" data-testid="calc-result">{{ t('calc.concurrency.utilization', { u: fmtPct(cc.utilization, 0) }) }}</span>
          <span>{{ t('calc.concurrency.capacity', { n: cc.maxRecordings }) }}</span>
          <span :class="cc.stable ? '' : 'calc-err'">{{ cc.stable ? t('calc.concurrency.stable') : t('calc.concurrency.backlog', { s: fmtNum(cc.backlogGrowthPerMinute, 0) }) }}</span>
        </template>
        <span v-else class="calc-err">{{ errText(cc) }}</span>
      </div>
      <p class="calc-note">{{ t('calc.concurrency.note') }}</p>
    </template>

    <template v-else-if="name === 'cost'">
      <p class="calc-desc">{{ t('calc.cost.desc') }}</p>
      <div class="calc-grid">
        <label>{{ t('calc.cost.hours') }}<el-input-number v-model="coHours" :min="0" :step="10" controls-position="right" /></label>
        <label>{{ t('calc.cost.unit') }}<el-input-number v-model="coUnit" :min="0" :step="0.01" :precision="4" controls-position="right" :placeholder="t('calc.cost.unitPh')" /></label>
        <label>{{ t('calc.cost.infra') }}<el-input-number v-model="coInfra" :min="0" :step="10" controls-position="right" :placeholder="t('calc.cost.infraPh')" /></label>
        <label>{{ t('calc.cost.util') }}<el-input-number v-model="coUtil" :min="0" :max="100" controls-position="right" /></label>
      </div>
      <div class="calc-out" aria-live="polite">
        <template v-if="co.ok">
          <span class="big" data-testid="calc-result">{{ t('calc.cost.total', { v: fmtUsd(co.total) }) }}</span>
          <span>{{ t('calc.cost.breakdown', { api: fmtUsd(co.api), infra: fmtUsd(co.infra) }) }}</span>
          <span class="muted" v-if="co.perHour !== null">{{ t('calc.cost.perHour', { v: fmtUsd(co.perHour) }) }}</span>
        </template>
        <span v-else class="calc-err">{{ errText(co) }}</span>
      </div>
      <p class="calc-note">{{ t('calc.cost.note') }}</p>
    </template>
  </div>
</template>

<style scoped>
.calc { border: 1px solid var(--border); border-radius: 8px; background: #fbfcfe; padding: 14px 16px; margin: 18px 0; font-size: 14px; }
.calc-head { display: flex; align-items: center; gap: 8px; font-weight: 600; color: var(--el-color-primary); margin-bottom: 6px; }
.calc-desc { margin: 0 0 10px; color: var(--text-2); font-size: 13.5px; }
.calc-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 10px 14px; }
.calc label { display: flex; flex-direction: column; gap: 4px; font-size: 12.5px; color: var(--muted); }
.calc label.full { margin-bottom: 8px; }
.calc :deep(.el-input-number), .calc :deep(.el-select) { width: 100%; }
.calc-out { display: flex; flex-direction: column; gap: 3px; margin-top: 12px; padding: 10px 12px; background: var(--panel); border: 1px solid var(--border); border-radius: 6px; }
.big { font-size: 18px; font-weight: 600; font-variant-numeric: tabular-nums; }
.calc-err { color: var(--danger); }
.calc-note { margin: 8px 0 0; font-size: 12.5px; color: var(--muted); }
</style>
