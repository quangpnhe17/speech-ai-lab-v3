import { describe, it, expect, vi, afterEach, beforeEach } from 'vitest'
import { wordDiff, normWords } from '@/utils/diff'
import { fmtDuration, fmtBytes, fmtPct, fmtNum, fmtDurationHuman, fmtSpeed, fmtUsd } from '@/utils/format'
import { api, ApiError, errMsg } from '@/api/client'
import { describeError } from '@/utils/errors'
import { setLocale, LOCALE_STORAGE_KEY } from '@/i18n'

describe('word diff', () => {
  it('normalizes and marks substitutions / insertions / deletions', () => {
    expect(normWords('Xin chào, các bạn!')).toEqual(['xin', 'chào', 'các', 'bạn'])
    const ops = wordDiff('một hai ba', 'một hay ba bốn')
    expect(ops.map((o) => o.cls)).toEqual(['', 'diff-sub', '', 'diff-ins'])
    expect(wordDiff('một hai ba', 'một ba').map((o) => o.cls)).toContain('diff-del')
  })
})

describe('locale formatting', () => {
  beforeEach(() => setLocale('en'))
  it('formats values and missing values', () => {
    expect(fmtDuration(3725)).toBe('1:02:05')
    expect(fmtDuration(65)).toBe('01:05')
    expect(fmtBytes(1536)).toBe('1.5 KB')
    expect(fmtPct(0.0576, 2)).toBe('5.76%')
    expect(fmtNum(null)).toBe('—')
  })
  it('uses Vietnamese conventions', () => {
    setLocale('vi')
    expect(fmtPct(0.0576, 2)).toBe('5,76%')
    expect(fmtBytes(4832 * 1024 * 1024)).toBe('4,7 GB')
    expect(fmtDurationHuman(1800)).toBe('30 phút')
    expect(fmtDurationHuman(123)).toBe('2 phút 03 giây')
    expect(fmtSpeed(0.15)).toBe('nhanh gấp 6,7 lần thời gian thực')
    expect(fmtSpeed(0.0683)).toBe('nhanh gấp 14,6 lần thời gian thực')
    expect(fmtUsd(36)).toMatch(/36,00.USD/)
  })
  it('human durations and speed in English', () => {
    expect(fmtDurationHuman(123)).toBe('2 min 03 s')
    expect(fmtDurationHuman(4.25)).toBe('4.3 s')
    expect(fmtSpeed(0.15)).toBe('6.7× faster than real time')
    expect(fmtSpeed(2)).toContain('slower')
    expect(fmtSpeed(null)).toBe('—')
  })
  it('persists the chosen language', () => {
    setLocale('vi')
    expect(localStorage.getItem(LOCALE_STORAGE_KEY)).toBe('vi')
    expect(document.documentElement.lang).toBe('vi')
  })
})

describe('api client error envelope + localization', () => {
  afterEach(() => vi.restoreAllMocks())
  it('turns {error:{code,message}} into ApiError and a localized explanation', async () => {
    setLocale('en')
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ error: { code: 'provider_not_configured', message: 'GEMINI_API_KEY not set' } }), { status: 412, headers: { 'content-type': 'application/json' } })))
    await expect(api.get('/api/x')).rejects.toBeInstanceOf(ApiError)
    try {
      await api.get('/api/x')
    } catch (e) {
      expect((e as ApiError).code).toBe('provider_not_configured')
      expect(errMsg(e)).toContain('Service connection not configured')
      const info = describeError(e)
      expect(info.technical).toBe('GEMINI_API_KEY not set')
      expect(info.help).toBe('/guide/troubleshooting#provider-not-configured')
    }
  })
  it('falls back to a generic explanation for unknown codes', () => {
    setLocale('vi')
    expect(describeError({ code: 'weird_code', message: 'x' }).title).toBe('Đã xảy ra lỗi không mong muốn')
  })
})
