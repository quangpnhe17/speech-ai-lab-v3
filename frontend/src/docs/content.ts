// Version-controlled documentation content, bundled at build time (no CMS, no runtime translation).
import { parseFrontMatter, plainSections, fold } from './markdown'

export type DocModule = 'guide' | 'knowledge'
export type Loc = 'vi' | 'en'
export interface Source { id: string; title: string; publisher?: string; url: string; type?: string; verified?: string }
export interface Article {
  module: DocModule
  id: string
  slug: string
  order: number
  category: string
  level?: string
  title: Record<Loc, string>
  description: Record<Loc, string>
  related: string[]
  features: { to: string; label: Record<Loc, string> }[]
  lastVerified?: string
  models?: string[]
  sources: Source[]
  body: Record<Loc, string>
}

const metas = import.meta.glob('../content/*/meta/*.json', { eager: true, import: 'default' }) as Record<string, any>
const bodies = import.meta.glob('../content/*/*/*.md', { eager: true, query: '?raw', import: 'default' }) as Record<string, string>

function build(): Article[] {
  const out: Article[] = []
  for (const [path, m] of Object.entries(metas)) {
    const mm = path.match(/content\/(guide|knowledge)\/meta\/(\d+)-([\w-]+)\.json$/)
    if (!mm) continue
    const [, module, num, slug] = mm
    const body = (l: Loc) => {
      const raw = bodies[`../content/${module}/${l}/${num}-${slug}.md`]
      return raw ? parseFrontMatter(raw).body : ''
    }
    out.push({
      module: module as DocModule,
      id: String(m.id ?? num),
      slug: m.slug || slug,
      order: Number(num),
      category: m.category,
      level: m.level,
      title: m.title,
      description: m.description,
      related: m.related || [],
      features: m.features || [],
      lastVerified: m.lastVerified,
      models: m.models,
      sources: m.sources || [],
      body: { vi: body('vi'), en: body('en') },
    })
  }
  return out.sort((a, b) => a.order - b.order)
}

export const ARTICLES: Article[] = build()

export const CATEGORIES: Record<DocModule, string[]> = {
  knowledge: ['foundations', 'audio', 'models', 'engineering'],
  guide: ['start', 'features', 'setup', 'help'],
}

export function articlesOf(module: DocModule): Article[] {
  return ARTICLES.filter((a) => a.module === module)
}
export function findArticle(module: DocModule, slug: string): Article | undefined {
  return ARTICLES.find((a) => a.module === module && a.slug === slug)
}

// ---------- search ----------
export interface SearchHit { article: Article; sectionId: string; sectionTitle: string; snippet: string; score: number }
interface IndexEntry { article: Article; id: string; title: string; text: string; ftitle: string; ftext: string; farticle: string }
const indexCache = new Map<string, IndexEntry[]>()

function indexOf(module: DocModule, loc: Loc): IndexEntry[] {
  const key = `${module}:${loc}`
  if (!indexCache.has(key)) {
    const entries: IndexEntry[] = []
    for (const a of articlesOf(module)) {
      const farticle = fold(`${a.title[loc]} ${a.description[loc]}`)
      for (const s of plainSections(a.body[loc] || ''))
        entries.push({ article: a, id: s.id, title: s.title, text: s.text.normalize('NFC'), ftitle: fold(s.title), ftext: fold(s.text), farticle })
    }
    indexCache.set(key, entries)
  }
  return indexCache.get(key)!
}

/** Accent-insensitive search: "nhan dien" matches "nhận diện"; every query word must appear. */
export function search(module: DocModule, loc: Loc, query: string, limit = 20): SearchHit[] {
  const terms = fold(query).split(/\s+/).filter((x) => x.length > 1)
  if (!terms.length) return []
  const hits: SearchHit[] = []
  for (const e of indexOf(module, loc)) {
    const all = `${e.farticle} ${e.ftitle} ${e.ftext}`
    if (!terms.every((tm) => all.includes(tm))) continue
    let score = 0
    for (const tm of terms) {
      if (e.farticle.includes(tm)) score += 4
      if (e.ftitle.includes(tm)) score += 6
      score += Math.min(5, e.ftext.split(tm).length - 1)
    }
    const pos = e.ftext.indexOf(terms[0])
    const start = Math.max(0, pos - 60)
    const snippet = pos >= 0 ? (start > 0 ? '…' : '') + e.text.slice(start, pos + 120).trim() + '…' : e.text.slice(0, 140)
    hits.push({ article: e.article, sectionId: e.id, sectionTitle: e.title, snippet, score })
  }
  hits.sort((a, b) => b.score - a.score)
  // at most 3 sections per article so results stay varied
  const per = new Map<string, number>()
  return hits.filter((h) => {
    const n = (per.get(h.article.slug) || 0) + 1
    per.set(h.article.slug, n)
    return n <= 3
  }).slice(0, limit)
}
