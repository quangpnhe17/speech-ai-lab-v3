import { describe, it, expect } from 'vitest'
import { paragraphsFromFinals, plainText } from '@/utils/transcript'
import { navGroups, navItems } from '@/router'
import vi from '@/i18n/locales/vi'
import en from '@/i18n/locales/en'

describe('natural transcript presentation', () => {
  const f = (start: number, text: string, extra: any = {}) => ({ start, end: start + 3, text, ...extra })
  it('joins consecutive chunks into running text (no line break per inference chunk)', () => {
    const p = paragraphsFromFinals([f(0, 'Hôm nay chúng ta sẽ thảo luận về trí tuệ nhân tạo trong'), f(3, 'giáo dục và học sinh.')])
    expect(p).toHaveLength(1)
    expect(plainText([f(0, 'A b'), f(3, 'c d.')])).toBe('A b c d.')
  })
  it('starts a paragraph only where the server marked a sentence end + long pause', () => {
    const p = paragraphsFromFinals([f(0, 'Câu một.'), f(3, 'Câu hai.', { new_paragraph: true })])
    expect(p.map((x) => x.parts.map((y) => y.text).join(' '))).toEqual(['Câu một.', 'Câu hai.'])
  })
  it('uses the repaired display text and keeps failed chunks visible', () => {
    const p = paragraphsFromFinals([f(0, 'trong.', { display_text: 'trong' }), f(3, '', { failed: true }), f(6, 'x', { silence: true, text: '' })])
    expect(p[0].parts[0].text).toBe('trong')
    expect(p[0].parts[1].failed).toEqual({ from: 3, to: 6 })
  })
})

describe('V3 navigation', () => {
  it('has the unified 6 main items and no standalone benchmark or deferred AI tools', () => {
    expect(navItems.map((n) => n.key)).toEqual(['overview', 'experiments', 'datasets', 'history', 'models', 'knowledge'])
    expect(navGroups.map((g) => g.key)).toEqual(['experiment', 'resources'])
    for (const k of ['summary', 'diarization', 'tts', 'benchmark']) expect(navItems.some((n) => n.key === k)).toBe(false)
  })
  it('every nav item and group has VI and EN labels', () => {
    for (const n of navItems) expect(n.label && n.labelEn).toBeTruthy()
    for (const g of navGroups) expect(g.label && g.labelEn).toBeTruthy()
  })
  it('enumerated V3 keys exist (strategies, statuses, categories)', () => {
    for (const s of ['full', 'fixed', 'adaptive', 'vad', 'overlap', 'silence', 'silero_vad', 'hybrid']) expect((vi as any).pipeline.strategies[s] && (en as any).pipeline.strategyHelp[s]).toBeTruthy()
    for (const s of ['pending', 'loading', 'running', 'finishing', 'completed', 'failed', 'ineligible']) expect((en as any).lb.status[s]).toBeTruthy()
    for (const s of ['none', 'verified', 'unverified', 'draft']) expect((vi as any).datasets.refStatus[s]).toBeTruthy()
    for (const c of ['pause', 'forced', 'end', 'provider']) expect((vi as any).natural.cut[c] && (en as any).natural.cut[c]).toBeTruthy()
  })
})
