// Readable presentation of live finals. Inference chunks are NOT sentences: consecutive finals are joined into
// running text; a new paragraph starts only where the server marked a sentence end followed by a long pause.
export interface FinalLike {
  start: number
  end: number
  text: string
  display_text?: string
  new_paragraph?: boolean
  failed?: boolean
  silence?: boolean
}

export interface Paragraph {
  start: number
  end: number
  parts: { text: string; failed?: { from: number; to: number } }[]
}

export function paragraphsFromFinals(finals: FinalLike[]): Paragraph[] {
  const out: Paragraph[] = []
  const sorted = [...finals].sort((a, b) => a.start - b.start)
  for (const f of sorted) {
    const text = (f.display_text ?? f.text ?? '').trim()
    if (!text && !f.failed) continue
    const part = f.failed ? { text: '', failed: { from: f.start, to: f.end } } : { text }
    const cur = out[out.length - 1]
    if (!cur || f.new_paragraph) out.push({ start: f.start, end: f.end, parts: [part] })
    else {
      cur.parts.push(part)
      cur.end = f.end
    }
  }
  return out
}

export function plainText(finals: FinalLike[]): string {
  return paragraphsFromFinals(finals)
    .map((p) => p.parts.filter((x) => x.text).map((x) => x.text).join(' '))
    .join('\n\n')
}
