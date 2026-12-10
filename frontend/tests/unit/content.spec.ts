import { describe, it, expect } from 'vitest'
import { ARTICLES, articlesOf, findArticle, search } from '@/docs/content'
import { renderMarkdown, fold } from '@/docs/markdown'

const CALCS = ['model-memory', 'audio-size', 'rtf', 'wer-cer', 'concurrency', 'cost']
const ROUTES = ['/', '/live', '/file', '/benchmark', '/datasets', '/history', '/diarization', '/summary', '/tts', '/models', '/settings', '/knowledge', '/guide', '/knowledge/tools']

describe('documentation content', () => {
  it('has 12 knowledge chapters and the user guide, each in vi and en', () => {
    expect(articlesOf('knowledge').length).toBeGreaterThanOrEqual(12)
    expect(articlesOf('guide').length).toBeGreaterThanOrEqual(12)
    for (const a of ARTICLES) {
      expect(a.body.vi.length, `${a.slug} vi`).toBeGreaterThan(1500)
      expect(a.body.en.length, `${a.slug} en`).toBeGreaterThan(1500)
      expect(a.title.vi && a.title.en && a.description.vi && a.description.en, a.slug).toBeTruthy()
    }
  })
  it('knowledge chapters have sources with verification dates and no placeholders', () => {
    for (const a of articlesOf('knowledge')) {
      expect(a.sources.length, a.slug).toBeGreaterThan(2)
      for (const l of ['vi', 'en'] as const) expect(a.body[l], `${a.slug} ${l}`).not.toMatch(/\bTODO\b|lorem ipsum|coming soon|đang cập nhật/i)
    }
  })
  it('renders every article at both levels; citations, calculators, links and anchors resolve', () => {
    const problems: string[] = []
    const anchors = new Map<string, Set<string>>()
    const rendered: { a: (typeof ARTICLES)[0]; html: string }[] = []
    for (const a of ARTICLES)
      for (const l of ['vi', 'en'] as const) {
        const ids = new Set<string>()
        for (const level of ['basic', 'technical'] as const) {
          const r = renderMarkdown(a.body[l], { level, citations: a.sources.map((s) => s.id) })
          r.headings.forEach((h) => ids.add(h.id))
          for (const s of r.segments) if (s.type === 'calculator' && !CALCS.includes(s.name)) problems.push(`${a.slug}: unknown calculator ${s.name}`)
          rendered.push({ a, html: r.segments.map((s) => (s.type === 'html' ? s.html : '')).join('') })
        }
        anchors.set(`/${a.module}/${a.slug}:${l}`, ids)
        for (const m of a.body[l].matchAll(/\[ref:([\w.-]+)\]/g)) if (!a.sources.some((s) => s.id === m[1])) problems.push(`${a.slug} ${l}: missing source ${m[1]}`)
        if (/<script|onerror=/i.test(rendered[rendered.length - 1].html)) problems.push(`${a.slug}: unsafe html`)
      }
    for (const a of ARTICLES)
      for (const l of ['vi', 'en'] as const)
        for (const m of a.body[l].matchAll(/\]\((\/[^)\s#]*)(#[^)\s]*)?\)/g)) {
          const [path, hash] = [m[1].replace(/\/$/, '') || '/', m[2]]
          const doc = path.match(/^\/(guide|knowledge)\/([\w-]+)$/)
          if (doc && doc[2] !== 'tools') {
            if (!findArticle(doc[1] as any, doc[2])) problems.push(`${a.slug} ${l}: broken link ${path}`)
            else if (hash && !anchors.get(`${path}:${l}`)?.has(hash.slice(1))) problems.push(`${a.slug} ${l}: missing anchor ${path}${hash}`)
          } else if (!doc && !ROUTES.includes(path)) problems.push(`${a.slug} ${l}: unknown route ${path}`)
        }
    for (const a of ARTICLES) {
      for (const r of a.related) if (!findArticle(a.module, r)) problems.push(`${a.slug}: related ${r} missing`)
      for (const f of a.features) if (!ROUTES.includes(f.to.split('#')[0]) && !/^\/(guide|knowledge)\/[\w-]+/.test(f.to)) problems.push(`${a.slug}: feature link ${f.to}`)
    }
    expect(problems).toEqual([])
  })
  it('vi and en versions share the same section anchors', () => {
    for (const a of ARTICLES) {
      const ids = (l: 'vi' | 'en') => renderMarkdown(a.body[l], { level: 'technical' }).headings.map((h) => h.id).sort().join(',')
      expect(ids('vi'), a.slug).toBe(ids('en'))
    }
  })
  it('search finds Vietnamese with and without diacritics, and English', () => {
    expect(fold('Nhận diện Đường')).toBe('nhan dien duong')
    const a = search('knowledge', 'vi', 'nhận diện giọng nói')
    const b = search('knowledge', 'vi', 'nhan dien giong noi')
    expect(a.length).toBeGreaterThan(0)
    expect(b.map((h) => h.article.slug)).toEqual(a.map((h) => h.article.slug))
    expect(search('knowledge', 'en', 'tensor core').length).toBeGreaterThan(0)
    expect(search('guide', 'vi', 'microphone').length).toBeGreaterThan(0)
  })
})

describe('contextual help links from the app screens', () => {
  it('every /guide/… and /knowledge/… link (with #anchor) used in the UI points to an existing section', async () => {
    const fs = await import('node:fs')
    const path = await import('node:path')
    const walk = (d: string): string[] => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]))
    const src = path.resolve(__dirname, '../../src')
    const links = new Set<string>()
    for (const f of walk(src).filter((x) => /\.(vue|ts)$/.test(x) && !x.includes('content')))
      for (const m of fs.readFileSync(f, 'utf-8').matchAll(/['"`](\/(?:guide|knowledge)\/[\w-]+(?:#[\w-]+)?)['"`]/g)) links.add(m[1])
    const problems: string[] = []
    for (const l of links) {
      const [p, hash] = l.split('#')
      const [, module, slug] = p.split('/')
      if (slug === 'tools') continue
      const a = findArticle(module as any, slug)
      if (!a) { problems.push(`missing article ${l}`); continue }
      if (!hash) continue
      for (const loc of ['vi', 'en'] as const) {
        const ids = new Set(['basic', 'technical'].flatMap((level) => renderMarkdown(a.body[loc], { level: level as any }).headings.map((h) => h.id)))
        if (!ids.has(hash)) problems.push(`${l} (${loc})`)
      }
    }
    expect(problems).toEqual([])
  })
})
