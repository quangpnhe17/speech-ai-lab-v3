import { describe, it, expect } from 'vitest'
import { modelMemory, pcmSize, realTimeFactor, werCer, concurrency, monthlyCost, normalizeText } from '@/utils/calculators'

describe('calculators', () => {
  it('model memory: 0.6B params in FP32 is 2.4 GB of weights, INT4 is 300 MB', () => {
    expect(modelMemory(600e6, 32)).toEqual({ ok: true, bytes: 2.4e9 })
    expect(modelMemory(600e6, 4)).toEqual({ ok: true, bytes: 3e8 })
    expect(modelMemory(0, 32)).toMatchObject({ ok: false, error: 'positive' })
    expect(modelMemory(null, 32)).toMatchObject({ ok: false, error: 'required' })
  })
  it('PCM size: 16 kHz, 16-bit, mono, 30 min = 57.6 MB', () => {
    const r = pcmSize(16000, 16, 1, 1800)
    expect(r).toMatchObject({ ok: true, bytes: 57_600_000, bytesPerSecond: 32_000 })
    expect(pcmSize(48000, 16, 2, 60)).toMatchObject({ bytes: 11_520_000 })
    expect(pcmSize(16000, 16, 1.5, 10)).toMatchObject({ ok: false, error: 'range' })
  })
  it('RTF and speed', () => {
    const r = realTimeFactor(1800, 123) as any
    expect(r.rtf).toBeCloseTo(0.0683, 4)
    expect(r.speed).toBeCloseTo(14.63, 2)
    expect(realTimeFactor(10, 0)).toMatchObject({ ok: false })
  })
  it('WER/CER uses the backend normalization and counts S/D/I', () => {
    expect(normalizeText('Xin chào, các bạn!')).toBe('xin chào các bạn')
    const r = werCer('một hai ba bốn', 'một hay ba') as any
    expect(r.words).toMatchObject({ substitutions: 1, deletions: 1, insertions: 0, n: 4 })
    expect(r.wer).toBeCloseTo(0.5)
    const many = werCer('a', 'x y z') as any
    expect(many.wer).toBeGreaterThan(1) // WER can exceed 100%
    expect(werCer('', 'x')).toMatchObject({ ok: false, error: 'empty' })
    expect((werCer('chào', 'chao') as any).words.substitutions).toBe(1) // tone marks preserved
  })
  it('concurrency estimate', () => {
    const r = concurrency(10, 1, 1, 4) as any
    expect(r.utilization).toBeCloseTo(0.4)
    expect(r.maxRecordings).toBe(10)
    expect(r.stable).toBe(true)
    const o = concurrency(10, 1, 1, 15) as any
    expect(o.stable).toBe(false)
    expect(o.backlogGrowthPerMinute).toBeCloseTo(30)
  })
  it('monthly cost has no built-in prices', () => {
    expect(monthlyCost(100, null, null, 100)).toMatchObject({ ok: true, total: 0 })
    const r = monthlyCost(100, 0.36, 200, 50) as any
    expect(r.api).toBeCloseTo(36)
    expect(r.infra).toBeCloseTo(100)
    expect(r.perHour).toBeCloseTo(1.36)
    expect(monthlyCost(100, 1, 1, 150)).toMatchObject({ ok: false, error: 'range' })
  })
})
