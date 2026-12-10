import { test, expect, type Page } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'

const fixtures = path.resolve('e2e/fixtures')
const mic = JSON.parse(fs.readFileSync(path.join(fixtures, 'fake_mic.json'), 'utf-8'))
const API = process.env.E2E_API_URL || 'http://127.0.0.1:8000'
const BASE = process.env.E2E_BASE_URL || 'http://localhost:5173'

// Vietnamese syllables recognised from the fake mic must overlap the reference strongly.
function overlap(hyp: string, ref: string): number {
  const norm = (s: string) => s.normalize('NFC').toLowerCase().replace(/[.,!?;:"]/g, ' ').split(/\s+/).filter(Boolean)
  const r = new Set(norm(ref))
  const h = norm(hyp)
  return h.length ? h.filter((w) => r.has(w)).length / r.size : 0
}

// Existing tests run in English; the UI default (Vietnamese) is covered by the i18n tests below.
test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => { if (!localStorage.getItem('uiLocale')) localStorage.setItem('uiLocale', 'en') })
})

async function pickParakeet(page: Page) {
  await expect(page.getByTestId('provider-select')).toBeVisible()
}

test('navigation and backend health', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByTestId('backend-health')).toHaveAttribute('data-online', 'true')
  // V3: 9 items; summarization / diarization / TTS are deferred and not in the navigation
  for (const label of ['Overview', 'Live Transcription', 'File Transcription', 'Quality Benchmark', 'Test Datasets', 'Benchmark History', 'AI Knowledge Center', 'User Guide', 'Settings']) {
    await page.getByRole('complementary', { name: 'Main navigation' }).getByRole('link', { name: label, exact: true }).click()
    await expect(page.locator('h1').first()).toBeVisible()
  }
})

test('cloud credentials missing: providers report not configured and API refuses', async ({ page, request }) => {
  const models = await (await request.get(`${API}/api/models`)).json()
  const gemini = models.find((m: any) => m.id === 'gemini')
  test.skip(gemini.configured, 'Gemini is configured on this machine')
  await page.goto('/models') // redirects to Settings > AI models
  await expect(page).toHaveURL(/\/settings\?tab=models/)
  await expect(page.getByTestId('cloud-table').locator('[data-status="not_configured"]').first()).toBeVisible()
  const r = await request.post(`${API}/api/transcriptions`, { data: { source: { type: 'dataset', name: 'vivos-test' }, provider: 'gemini', confirm_cloud: true } })
  expect(r.status()).toBe(412)
  expect((await r.json()).error.code).toBe('provider_not_configured')
})

test('invalid audio upload is rejected with a clear error', async ({ page }) => {
  await page.goto('/file')
  await page.getByTestId('file-input').setInputFiles(path.join(fixtures, 'invalid.mp3'))
  await expect(page.locator('.el-message--error')).toContainText(/could not be read|not supported/i)
})

test('MP3 upload → Parakeet CPU transcription with WER against reference', async ({ page }) => {
  await page.goto('/file')
  await pickParakeet(page)
  await page.getByTestId('file-input').setInputFiles(path.join(fixtures, 'sample.mp3'))
  await expect(page.getByTestId('audio-meta')).toContainText(/44[,.]?100 Hz/)
  await page.getByText('Accuracy evaluation').click()
  await page.getByTestId('reference-input').fill(mic.reference)
  await page.getByTestId('btn-transcribe').click()
  await expect(page.getByTestId('job-status')).toHaveAttribute('data-status', 'completed', { timeout: 180_000 })
  const text = await page.getByTestId('transcript').innerText()
  expect(overlap(text, mic.reference)).toBeGreaterThan(0.8)
  await expect(page.getByTestId('wer')).toContainText('%')
  await expect(page.getByTestId('speed')).toContainText('faster than real time')
})

test('live transcription: start, pause/resume, stop, playback (fake mic, real model)', async ({ page, request }) => {
  await page.goto('/live')
  await expect(page.getByTestId('engine-check-parakeet-ctc-0.6b-vi').locator('input')).toBeChecked() // V4: engine checklist
  await page.getByTestId('btn-start').click()
  await expect(page.getByTestId('rec-state')).toHaveAttribute('data-state', 'recording', { timeout: 120_000 })
  await page.getByText('Technical details').first().click()
  await expect(page.getByTestId('ws-state')).toHaveText('open')
  // first final chunk arrives while recording
  await expect(page.getByTestId('transcript').locator('.para').first()).toBeVisible({ timeout: 60_000 })
  await page.getByTestId('btn-pause').click()
  await expect(page.getByTestId('rec-state')).toHaveAttribute('data-state', 'paused')
  await page.waitForTimeout(1500)
  await page.getByTestId('btn-resume').click()
  await expect(page.getByTestId('rec-state')).toHaveAttribute('data-state', 'recording')
  await page.waitForTimeout(20000) // record most of the 32 s clip: speech during the pause is (by design) not recorded
  await page.getByTestId('btn-stop').click()
  await expect(page.getByTestId('after-stop')).toBeVisible({ timeout: 120_000 })
  const text = await page.getByTestId('transcript').innerText()
  expect(overlap(text, mic.reference)).toBeGreaterThan(0.4)
  const src = await page.getByTestId('player').getAttribute('src')
  const wav = await request.get(src!.startsWith('http') ? src! : `${BASE}${src}`)
  expect(wav.status()).toBe(200)
  expect((await wav.body()).subarray(0, 4).toString()).toBe('RIFF')
})

test('live: stop before one full chunk still transcribes the last audio', async ({ page }) => {
  await page.goto('/live')
  await page.getByTestId('btn-start').click()
  await expect(page.getByTestId('rec-state')).toHaveAttribute('data-state', 'recording', { timeout: 120_000 })
  await page.waitForTimeout(6000) // short recording: flushed at stop
  await page.getByTestId('btn-stop').click()
  await expect(page.getByTestId('after-stop')).toBeVisible({ timeout: 60_000 })
  const text = await page.getByTestId('transcript').innerText()
  await expect(page.getByTestId('transcript-empty')).toHaveCount(0)
  expect(text.trim().length).toBeGreaterThan(0)
})

test('benchmark CPU vs GPU on uploaded audio, open results and download report', async ({ page, request }) => {
  const sys = await (await request.get(`${API}/api/system/info`)).json()
  await page.goto('/benchmark')
  await page.getByTestId('file-input').setInputFiles(path.join(fixtures, 'sample.mp3'))
  await page.getByTestId('reference-input').fill(mic.reference)
  if (sys.cuda.available) await page.getByTestId('add-target').click() // second target defaults to GPU
  await page.getByTestId('btn-run-benchmark').click()
  await page.waitForURL(/\/history\/.+/, { timeout: 200_000 })
  await expect(page.getByTestId('comparison-table')).toBeVisible()
  await expect(page.getByTestId('comparison-table')).toContainText('parakeet-ctc-0.6b-vi/cpu')
  await expect(page.getByTestId('error-analysis')).toBeVisible()
  await expect(page.getByTestId('transcript-compare')).toBeVisible()
  const id = page.url().split('/').pop()
  const md = await request.get(`${API}/api/benchmarks/${id}/report?format=md`)
  expect(md.status()).toBe(200)
  expect(await md.text()).toContain('| Target |')
  expect(await md.text()).toContain('Reproducibility')
  const csv = await request.get(`${API}/api/benchmarks/${id}/report?format=csv`)
  expect((await csv.text()).split('\n')[0]).toContain('wer_normalized')
  await page.goto('/history')
  await expect(page.getByTestId('history-table')).toContainText(id!.slice(0, 8))
})

test('benchmark cancellation', async ({ request }) => {
  const r = await request.post(`${API}/api/benchmarks`, {
    data: { source: { type: 'dataset', name: 'vivos-test' }, targets: [{ provider: 'parakeet-ctc-0.6b-vi', device: 'cpu' }], repeats: 3 },
  })
  const { job, benchmark_id } = await r.json()
  await new Promise((res) => setTimeout(res, 3000))
  const c = await request.post(`${API}/api/jobs/${job.id}/cancel`)
  expect(c.status()).toBe(200)
  let status = ''
  for (let i = 0; i < 60 && !['cancelled', 'completed', 'failed'].includes(status); i++) {
    await new Promise((res) => setTimeout(res, 1000))
    status = (await (await request.get(`${API}/api/jobs/${job.id}`)).json()).status
  }
  expect(status).toBe('cancelled')
  const b = await (await request.get(`${API}/api/benchmarks/${benchmark_id}`)).json()
  expect(b.metadata.status).toBe('cancelled') // partial results are still saved
  expect(b.results).not.toBeNull()
})

test('model management: unload and load Parakeet', async ({ page }) => {
  await page.goto('/settings?tab=models')
  const row = page.getByTestId('models-table').locator('tr', { hasText: 'parakeet-ctc-0.6b-vi' }).first()
  if (await row.getByTestId('btn-unload').isEnabled()) await row.getByTestId('btn-unload').click()
  await row.getByTestId('btn-load').click()
  await expect(row.getByTestId('model-state')).toHaveAttribute('data-status', 'loaded', { timeout: 120_000 })
})
