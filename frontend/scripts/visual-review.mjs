// Visual review helper (not part of the test suite):
//   node scripts/visual-review.mjs <outDir> [names...]
// Env: VR_BASE (default http://localhost:5173), VR_API (default http://127.0.0.1:8000), VR_RUN (benchmark id prefix).
// Screenshots in vi/en desktop and vi mobile; reports horizontal overflow, raw i18n keys, console/page errors.
import { chromium } from '@playwright/test'
import fs from 'node:fs'

const out = process.argv[2] || 'visual'
const only = process.argv.slice(3)
const BASE = process.env.VR_BASE || 'http://localhost:5173'
const API = process.env.VR_API || 'http://127.0.0.1:8000'
fs.mkdirSync(out, { recursive: true })
const pages = [
  ['overview', '/'], ['live', '/live'], ['file', '/file'], ['benchmark', '/benchmark'], ['benchmark-live', '/benchmark?mode=live'],
  ['benchmark-replay', '/benchmark?mode=replay'], ['datasets', '/datasets'], ['datasets-concat', '/datasets?name=vivos-50-concat'],
  ['history', '/history'], ['detail', 'DETAIL'], ['settings', '/settings'], ['settings-models', '/settings?tab=models'],
  ['guide', '/guide'], ['guide-datasets', '/guide/datasets'], ['guide-benchmark', '/guide/benchmark#three-modes'],
  ['knowledge', '/knowledge'], ['kc-segmentation', '/knowledge/segmentation-quality'],
]
const keyRe = /\b(?:common|nav|live|file|benchmark|history|metrics|provider|docs|calc|errors|status|settings|models|overview|upload|audio|cost|compare|pipeline|natural|lb|bench|quality|analysis|datasets|settings2|overview2)\.[a-zA-Z]+(?:\.[\w-]+)*\b/g
const browser = await chromium.launch()
const errors = []
const list = await (await fetch(`${API}/api/benchmarks`)).json()
const run = (process.env.VR_RUN && list.find((b) => b.id.startsWith(process.env.VR_RUN))) || list.find((b) => b.status === 'completed' && b.summary?.some((s) => s.wer != null)) || list[0]
for (const [lang, vp, tag] of [['vi', { width: 1440, height: 900 }, 'd'], ['en', { width: 1440, height: 900 }, 'd'], ['vi', { width: 390, height: 844 }, 'm']]) {
  const ctx = await browser.newContext({ viewport: vp })
  await ctx.addInitScript((l) => localStorage.setItem('uiLocale', l), lang)
  const page = await ctx.newPage()
  page.on('pageerror', (e) => errors.push(`${lang}/${tag}: ${e.message}`))
  page.on('console', (m) => m.type() === 'error' && errors.push(`${lang}/${tag} console: ${m.text().slice(0, 200)}`))
  for (const [name, path] of pages) {
    if (only.length && !only.includes(name)) continue
    const p = path === 'DETAIL' ? `/history/${run.id}` : path
    await page.goto(`${BASE}${p}`, { waitUntil: 'networkidle' })
    await page.waitForTimeout(name.startsWith('kc') || name.startsWith('guide') || name === 'detail' ? 2500 : 1200)
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
    if (overflow > 2) errors.push(`${lang}/${tag} ${name}: horizontal overflow ${overflow}px`)
    const raw = await page.evaluate((src) => (document.body.innerText.match(new RegExp(src, 'g')) || []).slice(0, 5), keyRe.source)
    if (raw.length) errors.push(`${lang}/${tag} ${name}: raw keys ${raw.join(', ')}`)
    await page.screenshot({ path: `${out}/${tag}-${lang}-${name}.png`, fullPage: tag === 'd' })
  }
  await ctx.close()
}
await browser.close()
console.log(`run used for detail: ${run?.id}`)
console.log(errors.length ? errors.join('\n') : 'NO ERRORS')
