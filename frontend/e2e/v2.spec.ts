import { test, expect } from '@playwright/test'

// V2: internationalization, state preservation, User Guide, AI Knowledge Center, calculators.
// Runs against the real backend + Vite dev server (see playwright.config.ts). No cloud API is called.

test('default language is Vietnamese; switching is instant, keeps the route and persists after reload', async ({ page }) => {
  await page.goto('/datasets')
  await expect(page.locator('html')).toHaveAttribute('lang', 'vi')
  await expect(page.locator('h1')).toHaveText('Bộ dữ liệu kiểm thử')
  const navigations: string[] = []
  page.on('framenavigated', (f) => f === page.mainFrame() && navigations.push(f.url()))
  await page.getByTestId('lang-en').click()
  await expect(page.locator('h1')).toHaveText('Test Datasets')
  await expect(page).toHaveURL(/\/datasets/)
  expect(navigations).toEqual([]) // no reload, no route change
  await page.reload()
  await expect(page.locator('h1')).toHaveText('Test Datasets')
  expect(await page.evaluate(() => localStorage.getItem('uiLocale'))).toBe('en')
  await page.getByTestId('lang-vi').click()
  await expect(page.locator('h1')).toHaveText('Bộ dữ liệu kiểm thử')
})

test('no raw translation keys on any screen in either language', async ({ page }) => {
  const routes = ['/', '/live', '/file', '/benchmark', '/datasets', '/history', '/settings', '/settings?tab=models', '/guide', '/knowledge', '/knowledge/tools', '/knowledge/segmentation-quality', '/guide/datasets']
  const keyRe = /\b(?:common|nav|live|file|benchmark|history|metrics|provider|docs|calc|errors|status|settings|models|overview|summary|tts|diarization|upload|audio|cost|compare|app|transcript|pipeline|natural|lb|bench|quality|analysis|datasets|settings2|overview2)\.[a-z][\w-]*(?:\.[\w-]+)*\b/
  for (const lang of ['vi', 'en']) {
    await page.addInitScript((l) => localStorage.setItem('uiLocale', l), lang)
    for (const r of routes) {
      await page.goto(r)
      await page.waitForLoadState('networkidle')
      const text = await page.locator('#main-content, .sidebar, .header').allInnerTexts()
      // URLs such as docs.nvidia.com in documentation text are not translation keys
      const keys = (text.join(' ').match(new RegExp(keyRe.source, 'g')) || []).filter((k) => !/\.(com|org|net|io|ai|dev|vn|py|vue|ts|md|json)$/.test(k))
      expect(keys, `${lang} ${r}`).toEqual([])
    }
  }
})

test('recording survives a language switch and opening the guide (WebSocket stays open)', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('uiLocale', 'vi'))
  await page.goto('/live')
  await page.getByTestId('btn-start').click()
  await expect(page.getByTestId('rec-state')).toHaveAttribute('data-state', 'recording', { timeout: 120_000 })
  await page.getByTestId('lang-en').click()
  await expect(page.getByTestId('btn-stop')).toContainText('Stop')
  await expect(page.getByTestId('rec-state')).toHaveAttribute('data-state', 'recording')
  // open the user guide while recording: the header shows the running recording
  await page.getByRole('link', { name: 'User Guide', exact: true }).click()
  await expect(page.getByTestId('session-live')).toBeVisible()
  await page.waitForTimeout(12_000) // > one 10 s chunk, recognized while away
  await page.getByTestId('session-live').click()
  await expect(page).toHaveURL(/\/live$/)
  await expect(page.getByTestId('rec-state')).toHaveAttribute('data-state', 'recording')
  await expect(page.getByTestId('transcript').locator('.para').first()).toBeVisible({ timeout: 60_000 })
  await page.getByText('Technical details').first().click()
  await expect(page.getByTestId('ws-state')).toHaveText('open')
  await page.getByTestId('btn-stop').click()
  await expect(page.getByTestId('after-stop')).toBeVisible({ timeout: 120_000 })
})

test('benchmark result: human-readable overview, language switch keeps the result', async ({ page, request }) => {
  const list = await (await request.get(`${process.env.E2E_API_URL || 'http://127.0.0.1:8000'}/api/benchmarks`)).json()
  const run = list.find((b: any) => b.status === 'completed' && b.summary?.some((s: any) => s.wer !== null)) || list.find((b: any) => b.status === 'completed')
  test.skip(!run, 'no completed benchmark run on this machine')
  await page.addInitScript(() => localStorage.setItem('uiLocale', 'vi'))
  await page.goto(`/history/${run.id}`)
  // V3: quality first in the overview table; speed ("N× faster") lives in Technical details
  await expect(page.getByTestId('comparison-table')).toContainText('Độ đầy đủ')
  await expect(page.getByTestId('observations')).toBeVisible()
  await page.getByText('Chi tiết kỹ thuật').first().click()
  await expect(page.getByTestId('technical-table')).toContainText('nhanh gấp')
  await page.getByTestId('lang-en').click()
  await expect(page.getByTestId('comparison-table')).toContainText('Completeness')
  await expect(page.getByTestId('technical-table')).toContainText('faster than real time')
  await expect(page).toHaveURL(new RegExp(run.id))
})

test('missing reference: no WER, a clear message instead', async ({ page, request }) => {
  const list = await (await request.get(`${process.env.E2E_API_URL || 'http://127.0.0.1:8000'}/api/benchmarks`)).json()
  const run = list.find((b: any) => b.status === 'completed' && b.summary?.every((s: any) => s.wer === null))
  test.skip(!run, 'no run without reference')
  await page.addInitScript(() => localStorage.setItem('uiLocale', 'vi'))
  await page.goto(`/history/${run.id}`)
  await expect(page.getByTestId('comparison-table')).toContainText('Chưa có văn bản chuẩn')
  await expect(page.getByTestId('observations')).toContainText('Chưa có văn bản chuẩn để đánh giá độ chính xác.')
})

test('user guide: index, search, article, internal links, contextual help', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('uiLocale', 'vi'))
  await page.goto('/guide')
  await expect(page.getByTestId('docs-index')).toContainText('Hướng dẫn sử dụng')
  await page.getByTestId('docs-search').fill('quyen micro')
  await expect(page.getByTestId('docs-hits').locator('.hit').first()).toBeVisible()
  await page.getByTestId('docs-hits').locator('.hit').first().click()
  await expect(page.getByTestId('docs-article')).toBeVisible()
  await page.goto('/guide/setup-gemini')
  await expect(page.getByTestId('docs-article')).toContainText('GEMINI_API_KEY')
  await page.getByTestId('docs-next').click()
  await expect(page).toHaveURL(/\/guide\/setup-aws/)
  // contextual help from a feature screen
  await page.goto('/file')
  await page.getByRole('link', { name: 'Hướng dẫn nhận diện file' }).click()
  await expect(page).toHaveURL(/\/guide\/file-transcription/)
})

test('knowledge center: search with and without diacritics, levels, TOC anchors, references, language switch', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('uiLocale', 'vi'))
  await page.goto('/knowledge')
  for (const q of ['nhận diện giọng nói', 'nhan dien giong noi']) {
    await page.getByTestId('docs-search').fill(q)
    await expect(page.getByTestId('docs-hits').locator('.hit').first()).toBeVisible()
  }
  await page.getByTestId('docs-search').fill('')
  await page.goto('/knowledge/nvidia-parakeet')
  const article = page.getByTestId('docs-article')
  await expect(article).toHaveAttribute('data-slug', 'nvidia-parakeet')
  await expect(article.locator('.diagram.rendered').first()).toBeVisible({ timeout: 20_000 })
  const basicHeadings = await article.locator('.doc-body h2, .doc-body h3').count()
  await page.getByTestId('level-technical').click()
  await expect.poll(async () => article.locator('.doc-body h2, .doc-body h3').count()).toBeGreaterThanOrEqual(basicHeadings)
  await expect(article.locator('.lvl-technical').first()).toBeVisible()
  await expect(page.getByTestId('docs-references').locator('a[target="_blank"][rel*="noopener"]').first()).toBeVisible()
  // TOC anchor keeps working after a language switch (ids are identical in vi and en)
  await page.goto('/knowledge/nvidia-parakeet#limitations')
  await expect(page.locator('#limitations')).toBeInViewport({ timeout: 10_000 })
  await page.getByTestId('lang-en').click()
  await expect(page.locator('#limitations')).toBeVisible()
  await expect(page.getByTestId('docs-article').locator('h1')).not.toHaveText(/Phân tích/)
})

test('calculators compute real values and validate input', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('uiLocale', 'en'))
  await page.goto('/knowledge/tools')
  const audio = page.locator('[data-calculator="audio-size"]')
  await expect(audio.getByTestId('calc-result')).toHaveText('54.9 MB') // 16 kHz × 16 bit × mono × 30 min = 57,600,000 B
  const rtf = page.locator('[data-calculator="rtf"]')
  await expect(rtf).toContainText('14.6× faster than real time') // 1800 s in 123 s
  const wer = page.locator('[data-calculator="wer-cer"]')
  await wer.locator('textarea').first().fill('')
  await expect(wer).toContainText('Enter a reference transcript.')
  await wer.locator('textarea').first().fill('một hai ba bốn')
  await wer.locator('textarea').nth(1).fill('một hay ba')
  await expect(wer.getByTestId('calc-result')).toContainText('WER 50.00%')
})
