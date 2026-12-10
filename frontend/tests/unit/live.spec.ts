import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import { i18n } from '@/i18n'
import NaturalTranscript from '@/components/NaturalTranscript.vue'
import { baselineCfg, cloneCfg, enabledTechniques, wordCount, LIVE_ENGINES } from '@/utils/liveEngines'

describe('live engines configuration', () => {
  it('offers the three engines and a baseline with no extra processing', () => {
    expect(LIVE_ENGINES.map((e) => e.id)).toEqual(['parakeet-ctc-0.6b-vi', 'gemini', 'aws-transcribe-streaming'])
    const b = baselineCfg()
    expect(enabledTechniques(b)).toEqual([])
    expect(b.postprocessing).toEqual({ repair_boundaries: false, paragraphs: false })
    expect(b.preprocessing.normalize).toBe('none')
  })
  it('an engine copy is independent from the shared configuration', () => {
    const shared = baselineCfg()
    const own = cloneCfg(shared)
    own.preprocessing.normalize = 'peak'
    own.preprocessing.lowpass_hz = 4000
    own.postprocessing.repair_boundaries = true
    expect(enabledTechniques(shared)).toEqual([])
    expect(enabledTechniques(own)).toEqual(['peak norm', 'LP 4000 Hz', 'repair'])
  })
  it('counts words, not punctuation', () => {
    expect(wordCount('Áo một hai ba bốn ô alo.')).toBe(7)
    expect(wordCount(' - , ')).toBe(0)
  })
})

describe('NaturalTranscript controlled view', () => {
  const finals = [{ start: 0, end: 2, text: 'xin chào', cut_reason: 'pause' }, { start: 2, end: 4, text: 'các bạn', cut_reason: 'end' }]
  it('shows timestamps and segments when the parent turns them on, without its own toolbar', () => {
    const w = mount(NaturalTranscript, { props: { finals, view: { times: true, chunks: true } }, global: { plugins: [i18n, ElementPlus] } })
    expect(w.find('.nt-tools').exists()).toBe(false)
    expect(w.findAll('.chunk')).toHaveLength(2)
    expect(w.find('.para .ts').exists()).toBe(true)
  })
  it('keeps its own toolbar (off by default) elsewhere', () => {
    const w = mount(NaturalTranscript, { props: { finals }, global: { plugins: [i18n, ElementPlus] } })
    expect(w.find('.nt-tools').exists()).toBe(true)
    expect(w.findAll('.chunk')).toHaveLength(0)
  })
})
