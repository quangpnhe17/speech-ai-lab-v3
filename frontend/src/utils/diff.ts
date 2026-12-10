// Word-level diff (Levenshtein alignment) between a reference and a hypothesis, for display only.
// Uses the same normalization idea as the backend "normalized" mode (NFC, lowercase, no punctuation).
export function normWords(s: string): string[] {
  return s.normalize('NFC').toLowerCase().replace(/[.,!?;:…"'“”‘’()[\]{}«»\/\\]/g, ' ').split(/\s+/).filter(Boolean)
}

export interface DiffOp { text: string; cls: string; title: string }

export function wordDiff(reference: string, hypothesis: string): DiffOp[] {
  const r = normWords(reference)
  const h = normWords(hypothesis)
  const n = r.length
  const m = h.length
  const d: number[][] = Array.from({ length: n + 1 }, (_, i) => Array.from({ length: m + 1 }, (_, j) => (i === 0 ? j : j === 0 ? i : 0)))
  for (let i = 1; i <= n; i++)
    for (let j = 1; j <= m; j++)
      d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (r[i - 1] === h[j - 1] ? 0 : 1))
  const ops: DiffOp[] = []
  let i = n
  let j = m
  while (i > 0 || j > 0) {
    if (i > 0 && j > 0 && d[i][j] === d[i - 1][j - 1] + (r[i - 1] === h[j - 1] ? 0 : 1)) {
      if (r[i - 1] === h[j - 1]) ops.push({ text: h[j - 1], cls: '', title: '' })
      else ops.push({ text: h[j - 1], cls: 'diff-sub', title: r[i - 1] })
      i--
      j--
    } else if (j > 0 && d[i][j] === d[i][j - 1] + 1) {
      ops.push({ text: h[j - 1], cls: 'diff-ins', title: 'insertion' })
      j--
    } else {
      ops.push({ text: r[i - 1], cls: 'diff-del', title: 'deletion (missing in hypothesis)' })
      i--
    }
  }
  return ops.reverse()
}
