import { describe, it, expect } from 'vitest'
import { renderMarkdown, parseFrontMatter } from '@/docs/markdown'

const html = (md: string, level: 'basic' | 'technical' = 'basic', citations: string[] = []) =>
  renderMarkdown(md, { level, citations }).segments.map((s) => (s.type === 'html' ? s.html : `[calc:${s.name}]`)).join('')

describe('markdown renderer', () => {
  it('parses front matter', () => {
    expect(parseFrontMatter('---\ntitle: A: b\n---\nbody')).toEqual({ attrs: { title: 'A: b' }, body: 'body' })
  })
  it('never renders raw HTML or scripts', () => {
    const out = html('<script>alert(1)</script>\n\n<img src=x onerror=alert(1)>\n\n[x](javascript:alert(1))')
    expect(out).not.toMatch(/<script|<img|href="javascript/i)
    expect(out).toContain('&lt;script&gt;') // shown as text, never executed
  })
  it('keeps internal links for the router, opens https links safely, drops other schemes', () => {
    const out = html('[a](/live) [b](https://example.com) [c](http://x.y) [d](docs/x.md)')
    expect(out).toContain('href="/live" data-internal="1"')
    expect(out).toMatch(/href="https:\/\/example.com"[^>]*target="_blank"[^>]*rel="noopener noreferrer"|rel="noopener noreferrer"[^>]*target="_blank"/)
    expect(out).not.toContain('http://x.y')
    expect(out).not.toContain('href="docs/x.md"')
  })
  it('explicit heading ids, citations, levels, callouts, calculators, math and diagrams', () => {
    const md = '## Tổng quan {#overview}\n\nText [ref:src2]\n\n::: technical\n## Deep {#deep}\nsecret\n:::\n\n::: basic\neasy\n:::\n\n::: vendor\nclaim\n:::\n\n```calculator\nrtf\n```\n\n$$\nE=mc^2\n$$\n\n```mermaid\nflowchart LR\nA-->B\n```'
    const basic = renderMarkdown(md, { level: 'basic', citations: ['src1', 'src2'] })
    expect(basic.headings.map((h) => h.id)).toEqual(['overview'])
    const b = basic.segments.map((s) => (s.type === 'html' ? s.html : `[calc:${s.name}]`)).join('')
    expect(b).toContain('id="overview"')
    expect(b).toContain('href="#ref-src2"')
    expect(b).toContain('[2]')
    expect(b).toContain('easy')
    expect(b).not.toContain('secret')
    expect(b).toContain('callout-vendor')
    expect(b).toContain('[calc:rtf]')
    expect(b).toContain('katex')
    expect(b).toContain('mermaid-src')
    const tech = html(md, 'technical')
    expect(tech).toContain('secret')
    expect(tech).not.toContain('easy')
  })
  it('wraps tables for horizontal scroll and highlights code', () => {
    const out = html('| a | b |\n|---|---|\n| 1 | 2 |\n\n```python\nx = 1\n```')
    expect(out).toContain('class="table-wrap"')
    expect(out).toContain('code-block')
    expect(out).toContain('hljs-')
  })
})
