import { describe, it, expect } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import vi from '@/i18n/locales/vi'
import en from '@/i18n/locales/en'

function flatten(o: any, p = ''): Record<string, string> {
  const out: Record<string, string> = {}
  for (const [k, v] of Object.entries(o)) {
    const key = p ? `${p}.${k}` : k
    if (v && typeof v === 'object') Object.assign(out, flatten(v, key))
    else out[key] = String(v)
  }
  return out
}
const fvi = flatten(vi)
const fen = flatten(en)

function walk(dir: string): string[] {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((d) => (d.isDirectory() ? walk(path.join(dir, d.name)) : [path.join(dir, d.name)]))
}

describe('i18n catalogues', () => {
  it('vi and en have exactly the same keys', () => {
    expect(Object.keys(fvi).filter((k) => !(k in fen))).toEqual([])
    expect(Object.keys(fen).filter((k) => !(k in fvi))).toEqual([])
  })
  it('no empty messages and placeholders match between languages', () => {
    for (const k of Object.keys(fvi)) {
      expect(fvi[k].trim(), k).not.toBe('')
      const ph = (s: string) => (s.match(/\{\w+\}/g) || []).sort().join(',')
      expect(ph(fvi[k]), k).toBe(ph(fen[k]))
    }
  })
  it('every static t("…") key used in the source exists in both catalogues', () => {
    const src = path.resolve(__dirname, '../../src')
    const files = walk(src).filter((f) => /\.(vue|ts)$/.test(f) && !f.includes(`${path.sep}locales${path.sep}`))
    const missing: string[] = []
    const prefixes = new Set(Object.keys(fvi).flatMap((k) => k.split('.').map((_, i, a) => a.slice(0, i + 1).join('.'))))
    for (const f of files) {
      const text = fs.readFileSync(f, 'utf-8')
      for (const m of text.matchAll(/\bt\(\s*['`]([a-zA-Z][\w.-]*?)(\$\{|['`])/g)) {
        const key = m[1]
        if (m[2] === '${') {
          // dynamic key: the static prefix must exist
          const prefix = key.replace(/\.$/, '')
          if (!prefixes.has(prefix)) missing.push(`${path.basename(f)}: ${key}…`)
        } else if (!(key in fvi) || !(key in fen)) missing.push(`${path.basename(f)}: ${key}`)
      }
    }
    expect(missing).toEqual([])
  })
  it('enumerated dynamic keys are complete', () => {
    for (const s of ['queued', 'running', 'completed', 'failed', 'cancelled', 'interrupted']) expect(fvi[`status.job.${s}`]).toBeTruthy()
    for (const s of ['loaded', 'ready', 'needs_download', 'downloading', 'loading', 'not_configured', 'unavailable', 'error']) expect(fen[`status.model.${s}`]).toBeTruthy()
    for (const s of ['idle', 'connecting', 'loading', 'recording', 'paused', 'stopping', 'stopped', 'error']) {
      expect(fvi[`live.state.${s}`]).toBeTruthy()
      expect(fvi[`live.stateHint.${s}`]).toBeTruthy()
    }
    for (const g of ['workspace', 'research', 'tools', 'learning', 'system']) expect(fen[`nav.groups.${g}`]).toBeTruthy()
    for (const c of ['provider_not_configured', 'gpu_out_of_memory', 'invalid_audio', 'unsupported_format', 'model_load_failed', 'network_error', 'cloud_confirmation_required'])
      expect(fvi[`errors.${c}.title`] && fvi[`errors.${c}.action`]).toBeTruthy()
  })
})
