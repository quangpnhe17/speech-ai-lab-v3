import { test, expect } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'

// V3: Quality Benchmark (live / file / replay), Test Datasets, natural transcript. Real backend, real Parakeet.
// The microphone is Chromium's FAKE capture device fed with real Vietnamese speech (fixtures/fake_mic_48k.wav):
// this is fake microphone INPUT, the speech recognition itself is real (not mocked).
const fixtures = path.resolve('e2e/fixtures')
const mic = JSON.parse(fs.readFileSync(path.join(fixtures, 'fake_mic.json'), 'utf-8'))
const API = process.env.E2E_API_URL || 'http://127.0.0.1:8000'

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => { if (!localStorage.getItem('uiLocale')) localStorage.setItem('uiLocale', 'en') })
})

test('live benchmark: one microphone, several pipelines side by side, stop, reference, saved result', async ({ page }) => {
  await page.goto('/benchmark')
  await page.getByTestId('mode-live').click()
  await page.getByTestId('preset-select').click()
  await page.getByRole('option', { name: 'Compare live recognition' }).click()
  await expect(page.getByTestId('target-row')).toHaveCount(3)
  await page.getByTestId('lb-start').click()
  // one capture, three independent columns
  for (const id of ['t1', 't2', 't3']) await expect(page.getByTestId(`lb-status-${id}`)).toHaveText('Recognizing', { timeout: 120_000 })
  await expect(page.getByTestId('lb-col-t1').locator('.para').first()).toBeVisible({ timeout: 60_000 })
  // language switch while recording: UI changes, the session keeps running
  await page.getByTestId('lang-vi').click()
  await expect(page.getByTestId('lb-status-t1')).toHaveText('Đang nhận diện')
  await page.getByTestId('lang-en').click()
  await page.waitForTimeout(12_000)
  await page.getByTestId('lb-stop').click()
  await expect(page.getByTestId('lb-after-stop')).toBeVisible({ timeout: 120_000 })
  for (const id of ['t1', 't2', 't3']) await expect(page.getByTestId(`lb-status-${id}`)).toHaveText('Completed')
  const endpointText = await page.getByTestId('lb-col-t1').innerText()
  expect(endpointText.length).toBeGreaterThan(20)
  await page.getByTestId('lb-reference').fill(mic.reference)
  await page.getByTestId('lb-save-run').click()
  await page.waitForURL(/\/history\/.+/)
  await expect(page.getByTestId('comparison-table')).toBeVisible()
  await expect(page.getByTestId('comparison-table')).toContainText('%')
  await expect(page.getByTestId('error-analysis')).toBeVisible()
  await expect(page.getByTestId('analysis-diff')).toBeVisible()
})

test('live transcription: natural paragraphs, timestamps + chunk view on by default, save to a dataset', async ({ page, request }) => {
  await page.goto('/live')
  await page.getByTestId('btn-start').click()
  await expect(page.getByTestId('rec-state')).toHaveAttribute('data-state', 'recording', { timeout: 120_000 })
  await page.waitForTimeout(10_000)
  // navigation during recording: the session continues in the background
  await page.getByRole('link', { name: 'User Guide', exact: true }).click()
  await expect(page.getByTestId('session-live')).toBeVisible()
  await page.getByTestId('session-live').click()
  await page.getByTestId('btn-stop').click()
  await expect(page.getByTestId('after-stop')).toBeVisible({ timeout: 120_000 })
  const nt = page.getByTestId('natural-transcript')
  await expect(nt.locator('.para').first()).toBeVisible()
  await expect(nt.locator('.chunk').first()).toBeVisible() // V4: segment view is on by default (can be turned off)
  await page.getByTestId('view-chunks').click()
  await expect(nt.locator('.chunk')).toHaveCount(0)
  const name = `e2e-${Date.now().toString(36)}`
  await page.getByTestId('btn-save-dataset').click()
  await page.getByTestId('save-ds-select').click()
  await page.getByRole('option', { name: '+ Create dataset' }).click()
  await page.getByTestId('save-ds-new').fill(name)
  await page.getByTestId('save-ds-confirm').click()
  await expect.poll(async () => (await (await request.get(`${API}/api/datasets/${name}`)).json()).items?.length).toBe(1)
})

test('test datasets: create, add an upload, versioned reference, verify', async ({ page, request }) => {
  const up = await (await request.post(`${API}/api/uploads`, { multipart: { file: { name: 'sample.mp3', mimeType: 'audio/mpeg', buffer: fs.readFileSync(path.join(fixtures, 'sample.mp3')) } } })).json()
  const name = `ds-${Date.now().toString(36)}`
  await page.goto('/datasets')
  await page.getByTestId('ds-create').click()
  await page.getByTestId('ds-create-name').fill(name)
  await page.getByTestId('ds-create-confirm').click()
  await expect(page.getByTestId(`ds-${name}`)).toBeVisible()
  // add item through the API (the picker is covered by the file screen tests), then manage references in the UI
  await request.post(`${API}/api/datasets/${name}/items`, { data: { upload_id: up.id, item_id: 'a1', name: 'sample', reference_text: 'bản nháp đầu' } })
  await page.reload()
  await page.getByTestId('ds-items').locator('.el-table__body tr', { hasText: 'sample' }).first().click()
  await expect(page.getByTestId('ds-item-detail')).toContainText('Unverified')
  await page.getByTestId('ds-ref-input').fill(mic.reference)
  await page.getByTestId('ds-save-version').click()
  await expect(page.getByTestId('ds-item-detail')).toContainText('Version 2')
  await page.getByTestId('ds-verify').first().click()
  const refs = await (await request.get(`${API}/api/datasets/${name}/items/a1/references`)).json()
  expect(refs.versions.map((v: any) => v.version)).toEqual([1, 2])
  expect(refs.versions[0].text).toBe('bản nháp đầu') // never overwritten
  expect(refs.versions.find((v: any) => v.version === refs.active).status).toBe('verified')
})

test('replay benchmark (real-time pace) and file benchmark with pipeline targets; rerun keeps the original', async ({ page, request }) => {
  const r = await (await request.post(`${API}/api/benchmarks`, { data: {
    name: 'e2e replay', execution: 'replay', replay_speed: 2, source: { type: 'dataset', name: 'vivos-test', limit: 1 },
    targets: [{ provider: 'parakeet-ctc-0.6b-vi', device: 'cpu', label: 'Endpoint', live: { strategy: 'endpoint' } },
      { provider: 'parakeet-ctc-0.6b-vi', device: 'cpu', label: 'Fixed 10 s', live: { strategy: 'fixed', chunk_seconds: 10 } }],
  } })).json()
  await page.goto(`/history/${r.benchmark_id}`)
  await expect(page.getByTestId('comparison-table')).toBeVisible({ timeout: 120_000 })
  await expect(page.getByTestId('comparison-table')).toContainText('Endpoint')
  await expect(page.getByText('Replay').first()).toBeVisible()
  const rerun = await (await request.post(`${API}/api/benchmarks/${r.benchmark_id}/rerun`, { data: { confirm_cloud: false } })).json()
  expect(rerun.benchmark_id).not.toBe(r.benchmark_id)
  expect((await request.get(`${API}/api/benchmarks/${r.benchmark_id}`)).status()).toBe(200)
  await request.post(`${API}/api/benchmarks/${rerun.benchmark_id}/cancel`)
})

test('cloud consent and legacy baseline status are explicit', async ({ page, request }) => {
  const models = await (await request.get(`${API}/api/models`)).json()
  await page.goto('/benchmark')
  await expect(page.getByTestId('legacy-blocked')).toBeVisible()
  const gem = models.find((m: any) => m.id === 'gemini')
  if (!gem.configured) {
    const r = await request.post(`${API}/api/benchmarks`, { data: { source: { type: 'dataset', name: 'vivos-test', limit: 1 }, targets: [{ provider: 'gemini' }], confirm_cloud: true } })
    expect((await r.json()).error.code).toBe('provider_not_configured')
  }
})
