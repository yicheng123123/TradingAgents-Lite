import { expect, test } from '@playwright/test'

const token = process.env.DEMO_LIVE_TOKEN
const live = Boolean(process.env.DEMO_BASE_URL && token)

test('Live can use the real Quality queue, recover SSE, and return to Replay', async ({ page }) => {
  test.skip(!live, 'requires the local Backend Engineering acceptance stack')
  test.setTimeout(180_000)
  await page.addInitScript(() => localStorage.setItem('talite-demo-lang','en'))
  await page.goto('./#/agent-playground/live')
  await expect(page.getByRole('heading',{name:'Live research workspace'})).toBeVisible()
  await page.getByLabel('Service bearer token').fill(token!)
  await page.getByRole('button',{name:'Connect / refresh'}).click()
  await expect(page.getByRole('button',{name:/Quality · V8 LoRA Ready/})).toHaveAttribute('aria-pressed','true')
  let connectionAttempts = 0
  await page.route('**/api/v1/tasks/*/events', async (route) => {
    connectionAttempts++
    if (connectionAttempts===1) await route.abort()
    else await route.continue()
  })
  await page.getByRole('button',{name:'Submit Live task'}).click()
  await expect(page.getByText('Top-5 ranked evidence')).toBeVisible({timeout:120_000})
  await expect(page.getByRole('heading',{name:/Mock decision result/})).toBeVisible({timeout:30_000})
  await expect(page.getByText(/Qwen3-Reranker-0.6B · pilot-v1/)).toBeVisible()
  await expect(page.getByText('task_completed',{exact:true})).toHaveCount(1)
  expect(connectionAttempts).toBeGreaterThanOrEqual(2)
  await expect(page.getByRole('button',{name:/nvda-annual.*SUCCEEDED/i})).toBeVisible({timeout:15_000})
  if (process.env.DEMO_CAPTURE_LIVE) {
    await page.screenshot({path:'screenshots/backend/quality-live.png',fullPage:true,animations:'disabled'})
  }
  await page.getByRole('link',{name:'Open Replay'}).click()
  await expect(page.getByRole('heading',{level:1})).toContainText('NVIDIA')
  if (process.env.DEMO_CAPTURE_LIVE) {
    await page.screenshot({path:'screenshots/backend/replay.png',fullPage:true,animations:'disabled'})
  }
})

test('static Live route reports an unavailable API and keeps Replay accessible', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('talite-demo-lang','en'))
  await page.route('**/api/v1/capabilities',(route) => route.abort())
  await page.goto('./#/agent-playground/live')
  await page.getByLabel('Service bearer token').fill('offline-example')
  await page.getByRole('button',{name:'Connect / refresh'}).click()
  await expect(page.getByRole('alert')).toContainText('Live backend unavailable')
  await expect(page.getByRole('button',{name:'Submit Live task'})).toBeDisabled()
  await page.getByRole('link',{name:'Open Replay'}).click()
  await expect(page.getByRole('heading',{level:1})).toContainText('NVIDIA')
})
