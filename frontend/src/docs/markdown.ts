// Safe Markdown renderer for the User Guide and the Knowledge Center (syntax: docs/KNOWLEDGE_CENTER_DESIGN.md).
// Raw HTML is disabled in the source, the output is sanitized with DOMPurify, scripts never run,
// external links open in a new tab with noopener, and only https / internal links are kept.
import MarkdownIt from 'markdown-it'
import container from 'markdown-it-container'
// @ts-expect-error - no type declarations
import texmath from 'markdown-it-texmath'
import katex from 'katex'
import hljs from 'highlight.js/lib/core'
import python from 'highlight.js/lib/languages/python'
import typescript from 'highlight.js/lib/languages/typescript'
import javascript from 'highlight.js/lib/languages/javascript'
import java from 'highlight.js/lib/languages/java'
import bash from 'highlight.js/lib/languages/bash'
import powershell from 'highlight.js/lib/languages/powershell'
import json from 'highlight.js/lib/languages/json'
import yaml from 'highlight.js/lib/languages/yaml'
import ini from 'highlight.js/lib/languages/ini'
import DOMPurify from 'dompurify'

hljs.registerLanguage('python', python)
hljs.registerLanguage('typescript', typescript)
hljs.registerLanguage('ts', typescript)
hljs.registerLanguage('javascript', javascript)
hljs.registerLanguage('js', javascript)
hljs.registerLanguage('java', java)
hljs.registerLanguage('bash', bash)
hljs.registerLanguage('sh', bash)
hljs.registerLanguage('powershell', powershell)
hljs.registerLanguage('json', json)
hljs.registerLanguage('yaml', yaml)
hljs.registerLanguage('ini', ini)
hljs.registerLanguage('dotenv', ini)

export type Level = 'basic' | 'technical'
export interface Heading { id: string; text: string; level: number }
export type Segment = { type: 'html'; html: string } | { type: 'calculator'; name: string }
export interface RenderOptions { level?: Level; citations?: string[]; labels?: Record<string, string> }
export interface Rendered { segments: Segment[]; headings: Heading[] }

const CALLOUTS = ['note', 'tip', 'warning', 'vendor', 'project', 'unverified']
const escapeHtml = (s: string) => s.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]!)

/** Strip diacritics for ids and search: "Nhận diện" → "nhan dien" (length-preserving per character). */
export function foldChar(c: string): string {
  if (c === 'đ') return 'd'
  if (c === 'Đ') return 'd'
  return c.normalize('NFD')[0].toLowerCase()
}
export function fold(s: string): string {
  return Array.from(s.normalize('NFC'), foldChar).join('')
}
export function slugify(s: string): string {
  return fold(s).replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'section'
}

export function parseFrontMatter(raw: string): { attrs: Record<string, string>; body: string } {
  const m = raw.replace(/^﻿/, '').match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n?/)
  if (!m) return { attrs: {}, body: raw }
  const attrs: Record<string, string> = {}
  for (const line of m[1].split(/\r?\n/)) {
    const i = line.indexOf(':')
    if (i > 0) attrs[line.slice(0, i).trim()] = line.slice(i + 1).trim().replace(/^["']|["']$/g, '')
  }
  return { attrs, body: raw.slice(m[0].length) }
}

function createMd() {
  const md = new MarkdownIt({
    html: false,
    linkify: false,
    typographer: false,
    highlight: (code: string, lang: string) => {
      if (lang && hljs.getLanguage(lang)) {
        try {
          return hljs.highlight(code, { language: lang, ignoreIllegals: true }).value
        } catch {
          /* fall through */
        }
      }
      return escapeHtml(code)
    },
  })
  md.use(texmath, { engine: katex, delimiters: 'dollars', katexOptions: { throwOnError: false, strict: 'ignore', output: 'htmlAndMathml' } })

  // level containers render as plain wrappers (their content is filtered by the core rule below)
  for (const lvl of ['basic', 'technical'])
    md.use(container, lvl, {
      render: (tokens: any[], idx: number, _o: any, env: any) =>
        tokens[idx].nesting === 1 ? `<div class="lvl lvl-${lvl}"><div class="lvl-badge">${escapeHtml(env.labels?.[lvl] || lvl)}</div>\n` : '</div>\n',
    })
  for (const kind of CALLOUTS)
    md.use(container, kind, {
      render: (tokens: any[], idx: number, _o: any, env: any) => {
        if (tokens[idx].nesting !== 1) return '</div></aside>\n'
        const title = tokens[idx].info.trim().slice(kind.length).trim()
        const label = env.labels?.[kind] || kind
        return `<aside class="callout callout-${kind}"><div class="callout-title">${escapeHtml(title ? `${label}: ${title}` : label)}</div><div class="callout-body">\n`
      },
    })

  // drop the blocks of the other reading level
  md.core.ruler.push('level_filter', (state: any) => {
    const level: Level = state.env.level || 'basic'
    const drop = level === 'basic' ? 'container_technical' : 'container_basic'
    const out: any[] = []
    let depth = 0
    for (const tok of state.tokens) {
      if (tok.type === `${drop}_open`) depth++
      if (depth === 0) out.push(tok)
      if (tok.type === `${drop}_close`) depth--
    }
    state.tokens = out
  })

  // heading ids ({#id} or slug), heading list, and [ref:id] citations
  md.core.ruler.push('ids_and_refs', (state: any) => {
    const used = new Set<string>()
    const headings: Heading[] = state.env.headings
    const cites: string[] = state.env.citations || []
    state.tokens.forEach((tok: any, i: number) => {
      if (tok.type === 'heading_open') {
        const inline = state.tokens[i + 1]
        let id = ''
        const m = inline.content.match(/\s*\{#([a-z0-9][a-z0-9-]*)\}\s*$/)
        if (m) {
          id = m[1]
          inline.content = inline.content.slice(0, m.index)
          const last = inline.children[inline.children.length - 1]
          if (last?.type === 'text') last.content = last.content.replace(/\s*\{#[a-z0-9][a-z0-9-]*\}\s*$/, '')
        }
        if (!id) id = slugify(inline.content)
        let unique = id
        for (let n = 2; used.has(unique); n++) unique = `${id}-${n}`
        used.add(unique)
        tok.attrSet('id', unique)
        tok.meta = { id: unique }
        state.tokens[i + 2].meta = { id: unique }
        const lvl = Number(tok.tag.slice(1))
        if (lvl === 2 || lvl === 3) headings.push({ id: unique, text: inline.content.replace(/\[ref:[\w.-]+\]/g, '').replace(/[*_`]/g, '').trim(), level: lvl })
      }
      if (tok.type === 'inline' && tok.children) {
        const kids: any[] = []
        for (const ch of tok.children) {
          if (ch.type !== 'text' || !ch.content.includes('[ref:')) {
            kids.push(ch)
            continue
          }
          let last = 0
          const re = /\[ref:([\w.-]+)\]/g
          let mm: RegExpExecArray | null
          while ((mm = re.exec(ch.content))) {
            if (mm.index > last) {
              const t = new state.Token('text', '', 0)
              t.content = ch.content.slice(last, mm.index)
              kids.push(t)
            }
            const n = cites.indexOf(mm[1]) + 1
            const h = new state.Token('html_inline', '', 0)
            h.content = n > 0 ? `<sup class="cite"><a href="#ref-${escapeHtml(mm[1])}" title="${escapeHtml(mm[1])}">[${n}]</a></sup>` : ''
            kids.push(h)
            last = re.lastIndex
          }
          if (last < ch.content.length) {
            const t = new state.Token('text', '', 0)
            t.content = ch.content.slice(last)
            kids.push(t)
          }
        }
        tok.children = kids
      }
    })
  })

  const defaultHeadingClose = md.renderer.rules.heading_close || ((t: any, i: number, o: any, _e: any, s: any) => s.renderToken(t, i, o))
  md.renderer.rules.heading_close = (tokens: any, idx: number, opts: any, env: any, self: any) => {
    const id = tokens[idx].meta?.id
    const tag = tokens[idx].tag
    const anchor = id && (tag === 'h2' || tag === 'h3') ? `<a class="h-anchor" href="#${id}" aria-label="#">#</a>` : ''
    return anchor + defaultHeadingClose(tokens, idx, opts, env, self)
  }

  md.renderer.rules.link_open = (tokens: any, idx: number, opts: any, _env: any, self: any) => {
    const tok = tokens[idx]
    const href = tok.attrGet('href') || ''
    if (href.startsWith('/') || href.startsWith('#')) tok.attrSet('data-internal', '1')
    else if (/^https:\/\//i.test(href)) {
      tok.attrSet('target', '_blank')
      tok.attrSet('rel', 'noopener noreferrer')
      tok.attrSet('class', 'ext')
    } else tok.attrs = (tok.attrs || []).filter((a: string[]) => a[0] !== 'href') // drop http:, mailto:, relative paths…
    return self.renderToken(tokens, idx, opts)
  }

  md.renderer.rules.table_open = () => '<div class="table-wrap"><table>\n'
  md.renderer.rules.table_close = () => '</table></div>\n'

  const defaultFence = md.renderer.rules.fence!
  md.renderer.rules.fence = (tokens: any, idx: number, opts: any, env: any, self: any) => {
    const tok = tokens[idx]
    const lang = (tok.info || '').trim().split(/\s+/)[0]
    if (lang === 'mermaid') return `<div class="diagram"><pre class="mermaid-src">${escapeHtml(tok.content)}</pre></div>\n`
    if (lang === 'calculator') return `<div data-calculator="${escapeHtml(tok.content.trim().split(/\s+/)[0])}"></div>\n`
    const html = defaultFence(tokens, idx, opts, env, self)
    return `<div class="code-block" data-lang="${escapeHtml(lang || 'text')}">${html}</div>\n`
  }
  md.renderer.rules.image = () => '' // no remote images in documentation content
  return md
}

let _md: ReturnType<typeof createMd> | null = null
const getMd = () => (_md ||= createMd())

const PURIFY_CFG = {
  ADD_ATTR: ['target', 'data-internal', 'data-calculator', 'data-lang', 'aria-label', 'aria-hidden'],
  FORBID_TAGS: ['style', 'script', 'iframe', 'object', 'embed', 'form', 'input', 'img'],
  FORBID_ATTR: ['onerror', 'onload', 'onclick'],
}

export function sanitize(html: string): string {
  return DOMPurify.sanitize(html, PURIFY_CFG) as unknown as string
}

/** Render a Markdown body into sanitized HTML segments (split at calculator placeholders) plus its h2/h3 list. */
export function renderMarkdown(body: string, opts: RenderOptions = {}): Rendered {
  const env = { level: opts.level || 'basic', headings: [] as Heading[], citations: opts.citations || [], labels: opts.labels || {} }
  const html = sanitize(getMd().render(body, env))
  const segments: Segment[] = []
  const re = /<div data-calculator="([a-z-]+)"><\/div>/g
  let last = 0
  let m: RegExpExecArray | null
  while ((m = re.exec(html))) {
    if (m.index > last) segments.push({ type: 'html', html: html.slice(last, m.index) })
    segments.push({ type: 'calculator', name: m[1] })
    last = re.lastIndex
  }
  if (last < html.length) segments.push({ type: 'html', html: html.slice(last) })
  return { segments, headings: env.headings }
}

/** Markdown → plain text for search (keeps headings separate). */
export function plainSections(body: string): { id: string; title: string; text: string }[] {
  const lines = body.replace(/```[\s\S]*?```/g, ' ').split(/\r?\n/)
  const out: { id: string; title: string; text: string }[] = [{ id: '', title: '', text: '' }]
  for (const line of lines) {
    const h = line.match(/^(#{2,3})\s+(.*?)\s*(\{#([a-z0-9-]+)\})?\s*$/)
    if (h) {
      out.push({ id: h[4] || slugify(h[2]), title: h[2].replace(/[*_`]/g, ''), text: '' })
      continue
    }
    const clean = line
      .replace(/^:{3,}.*$/, '')
      .replace(/\[ref:[\w.-]+\]/g, '')
      .replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1')
      .replace(/[`*_>#|]/g, ' ')
      .replace(/\s+/g, ' ')
      .trim()
    if (clean) out[out.length - 1].text += clean + ' '
  }
  return out.filter((s) => s.title || s.text.trim())
}

