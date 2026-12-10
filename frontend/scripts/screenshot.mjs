// node e2e/shot1.mjs <out.png> <path> [lang] [width] [scrollToSelector] [action]
import { chromium } from '@playwright/test'
const [out, path, lang = 'vi', width = '1440', sel, action] = process.argv.slice(2)
const b = await chromium.launch()
const ctx = await b.newContext({ viewport: { width: Number(width), height: 900 } })
await ctx.addInitScript((l) => localStorage.setItem('uiLocale', l), lang)
const p = await ctx.newPage()
const errs = []
p.on('pageerror', (e) => errs.push(e.message))
await p.goto(`http://localhost:5173/${path}`, { waitUntil: 'networkidle' })
await p.waitForTimeout(2500)
if (action === 'technical') { await p.getByTestId('level-technical').click(); await p.waitForTimeout(2000) }
if (sel) { await p.locator(sel).first().scrollIntoViewIfNeeded(); await p.evaluate(() => window.scrollBy(0, -80)); await p.waitForTimeout(800) }
await p.screenshot({ path: out })
console.log(errs.join('\n') || 'ok')
await b.close()
