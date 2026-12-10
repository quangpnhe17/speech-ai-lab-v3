import { chromium } from '@playwright/test'
const b = await chromium.launch()
const ctx = await b.newContext({ viewport: { width: 390, height: 844 } })
const p = await ctx.newPage()
for (const path of process.argv.slice(2)) {
  let url = path
  if (path === 'detail') { const l = await (await fetch('http://127.0.0.1:8000/api/benchmarks')).json(); url = `history/${l.find((x) => x.id.startsWith('984090bf')).id}` }
  await p.goto(`http://localhost:5173/${url}`, { waitUntil: 'networkidle' }); await p.waitForTimeout(1500)
  const r = await p.evaluate(() => {
    const W = document.documentElement.clientWidth
    const out = []
    for (const el of document.querySelectorAll('body *')) {
      const rc = el.getBoundingClientRect()
      if (rc.right > W + 1 && rc.width > 0 && !el.closest('.el-table__body-wrapper, .el-table__header-wrapper, .el-scrollbar, .table-wrap, pre, .diagram, .katex-display')) out.push(`${el.tagName}.${String(el.className).slice(0, 40)} right=${Math.round(rc.right)}`)
    }
    return { over: document.documentElement.scrollWidth - W, els: out.slice(0, 6) }
  })
  console.log(path, JSON.stringify(r))
}
await b.close()
