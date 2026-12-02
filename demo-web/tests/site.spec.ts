import { expect, test, type Page } from '@playwright/test'

async function english(page: Page) {
  await page.goto('./')
  await page.getByRole('button', { name: 'Switch to English' }).click()
}

async function range(page: Page, label: string, value: number) {
  const input = page.getByRole('slider', { name: new RegExp(label) })
  await input.fill(String(value))
}

const routes = ['overview', 'research', 'trace', 'retrieval', 'context', 'memory', 'debate', 'harness', 'benchmark']
const headings = ['TradingAgents-Lite', 'Research workspace', 'Agent Trace', 'Retrieval Lab', 'Context Engineering',
  'Memory Lab', 'Conditional Debate', 'Agent Harness', 'Benchmark']

test('all routes render, refresh and avoid provider requests', async ({ page, baseURL }) => {
  const exceptions: string[] = []
  const external: string[] = []
  const assetErrors: string[] = []
  page.on('pageerror', (error) => exceptions.push(error.message))
  page.on('request', (request) => {
    if (request.url().startsWith('http') && new URL(request.url()).origin !== new URL(baseURL!).origin) external.push(request.url())
  })
  page.on('response', (response) => {
    if (response.status() >= 400) assetErrors.push(response.url())
  })
  await page.goto('./')
  await expect(page.locator('html')).toHaveAttribute('lang', 'zh-CN')
  await page.getByRole('button', { name: 'Switch to English' }).click()
  for (const [index, route] of routes.entries()) {
    await page.goto('./#/' + route)
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(headings[index])
  }
  await page.reload()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Benchmark')
  expect(exceptions).toEqual([])
  expect(external).toEqual([])
  expect(assetErrors).toEqual([])
})

test('research plays, pauses, steps, resets and inspects real Mock chronology', async ({ page }) => {
  await english(page)
  await page.getByRole('link', { name: 'Research', exact: true }).click()
  await page.getByRole('button', { name: 'Step Forward' }).click()
  await expect(page.getByRole('progressbar', { name: 'Replay progress' })).toHaveAttribute('value', '1')
  await page.getByText('JSON Schema', { exact: true }).click()
  const schema = page.locator('details').filter({ has: page.getByText('JSON Schema', { exact: true }) })
  await expect(schema.locator('pre')).toBeVisible()
  await expect(schema.locator('pre')).toContainText('horizon_sessions')
  await page.getByRole('button', { name: 'Run Demo' }).click()
  await page.getByRole('button', { name: 'Pause', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Run Demo' })).toBeEnabled()
  await page.getByRole('button', { name: 'Reset', exact: true }).click()
  await expect(page.getByRole('progressbar', { name: 'Replay progress' })).toHaveAttribute('value', '0')
  await page.getByRole('combobox', { name: 'Demo case' }).selectOption('pit')
  await page.getByRole('button', { name: 'Run Demo' }).click()
  await expect(page.getByText('REJECTED', { exact: true }).first()).toBeVisible()
  await page.getByRole('combobox', { name: 'Demo case' }).selectOption('debate')
  await page.getByRole('link', { name: 'Agent Trace', exact: true }).click()
  await page.getByRole('button', { name: 'Optional Memory / Debate', exact: true }).click()
  await expect(page.getByText(/See the related recorded event/)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Bull', exact: true })).toBeVisible()
})

test('retrieval, context, memory and debate controls recompute their examples', async ({ page }) => {
  await english(page)
  await page.goto('./#/retrieval')
  const table = page.getByRole('region', { name: 'Candidate ranks' })
  const initial = await table.innerText()
  await range(page, 'RRF k', 1)
  await expect(table).not.toHaveText(initial)
  await page.getByRole('button', { name: 'Dense', exact: true }).click()
  await expect(table.getByRole('button', { name: /D06/ })).toHaveCount(0)
  await range(page, 'Top-K', 3)
  await expect(table.getByRole('row')).toHaveCount(4)
  await table.getByRole('button', { name: /D03/ }).click()
  await expect(page.getByText(/Cash interest paid/)).toBeVisible()
  await page.goto('./#/context')
  await expect(page.locator('mark').first()).toBeVisible()
  await page.getByRole('combobox', { name: 'Sample query' }).selectOption('2')
  await expect(page.locator('.delivered')).toContainText('Capital expenditure')
  await range(page, 'Evidence budget', 100)
  await expect(page.locator('.delivered')).toContainText('Increase the budget')
  await page.getByRole('button', { name: 'Selection only' }).click()
  await expect(page.locator('.source-text')).toContainText('No excerpt fits')
  await page.goto('./#/memory')
  const memory = page.getByRole('region', { name: 'Memory ranking' })
  const first = await memory.getByRole('row').nth(1).innerText()
  await range(page, 'Semantic', 0)
  await range(page, 'Recency', 1)
  await range(page, 'Evidence Quality', 0)
  await expect(memory.getByRole('row').nth(1)).not.toHaveText(first)
  await expect(memory.getByRole('row').nth(1)).toContainText('MEM-04')
  await expect(memory).not.toContainText('MEM-05')
  await page.getByRole('link', { name: 'Open Debate' }).click()
  await expect(page.getByText('D2 triggered', { exact: true })).toBeVisible()
  await range(page, 'Available budget', 0)
  await expect(page.getByText('Debate skipped', { exact: true })).toBeVisible()
  await expect(page.getByText('Insufficient budget', { exact: true })).toBeVisible()
})

test('harness exposes seven fault paths and archived replay with unknown usage', async ({ page }) => {
  await english(page)
  await page.goto('./#/harness')
  const options = ['Normal', 'Invalid JSON', 'Tool Timeout', 'Provider Timeout', 'Invalid Citation', 'Future Evidence', 'Budget Exhausted']
  const select = page.getByRole('combobox', { name: 'Fault type' })
  const advance = page.getByRole('button', { name: 'Advance state' })
  for (const option of options) {
    await select.selectOption(option)
    for (let i = 0; i < 8 && await advance.isEnabled(); i++) await advance.click()
    await expect(advance).toBeDisabled()
  }
  await expect(page.getByText('budget_denied', { exact: true })).toBeVisible()
  await expect(page.getByText('9,435', { exact: true })).toBeVisible()
  await expect(page.getByText('5,067', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Open archived replay' }).click()
  await expect(page.getByText('Archived Replay', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Step Forward' }).click()
  await page.getByText('Output', { exact: true }).click()
  await expect(page.getByText(/"providerUsage": "UNKNOWN"/)).toBeVisible()
})

test('benchmark cohorts, sources, chart controls and interview navigation', async ({ page }) => {
  await english(page)
  await page.goto('./#/benchmark')
  const v7Panel = page.locator('.panel').filter({ has: page.getByRole('heading', { name: 'V7 public re-evaluation' }) })
  const calibrationPanel = page.locator('.panel').filter({ has: page.getByRole('heading', { name: 'Calibration · configuration-selection split' }) })
  await expect(v7Panel).toContainText('68.01%')
  await expect(calibrationPanel).toContainText('80.61%')
  await page.getByRole('button', { name: 'FinanceBench', exact: true }).click()
  await expect(page.getByRole('region', { name: 'FinanceBench' })).toContainText('68.7%')
  await page.getByRole('button', { name: 'Financial decisions' }).click()
  const task = page.getByRole('combobox', { name: 'Cohort' })
  for (const [cohort, value] of [['pilot', '/20'], ['development', '/80'], ['additional', '/60'], ['holdout', '/100']]) {
    await task.selectOption(cohort)
    await expect(page.getByRole('region', { name: 'Financial decision arm statistics' })).toContainText(value)
  }
  await page.getByRole('combobox', { name: 'Chart metric' }).selectOption('p95')
  await expect(page.getByRole('img', { name: 'P95 (s)' })).toBeVisible()
  await expect(page.getByText('+7.4 bp', { exact: true })).toBeVisible()
  await page.getByText('Source and definition', { exact: true }).first().click()
  await expect(page.getByRole('link', { name: /holdout\/summary/ })).toBeVisible()
  await page.getByRole('button', { name: /Interview Mode/ }).click()
  await expect(page).toHaveURL(/#\/overview/)
  await page.getByRole('button', { name: 'Next', exact: true }).click()
  await expect(page).toHaveURL(/#\/research/)
  await page.getByRole('button', { name: 'Previous' }).click()
  await expect(page).toHaveURL(/#\/overview/)
  for (let i = 0; i < 6; i++) await page.getByRole('button', { name: 'Next', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Next', exact: true })).toBeDisabled()
  await page.getByRole('button', { name: 'Reset tour' }).click()
  await expect(page.getByText('1 / 7 · 40s')).toBeVisible()
  await page.getByRole('button', { name: 'Exit tour' }).click()
  await expect(page.getByRole('region', { name: 'Interview Mode' })).toHaveCount(0)
})

test('V7 retrieval data stays sourced and bilingual on Overview and Retrieval Lab', async ({ page }) => {
  await english(page)
  await page.goto('./#/overview')
  await expect(page.getByText('39.90% → 68.01%')).toBeVisible()
  await expect(page.getByText(/Oracle@5 93.43%/)).toBeVisible()
  await page.goto('./#/retrieval')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Retrieval Lab')
  await expect(page.getByText('68.01%', { exact: true }).first()).toBeVisible()
  await expect(page.getByText('25.42 pp', { exact: true })).toBeVisible()
  await expect(page.getByText('6.57 pp', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: '切换为中文' }).click()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('检索实验室')
  await expect(page.getByText('68.01%', { exact: true }).first()).toBeVisible()
  await expect(page.getByText('Candidate Oracle@5 · 标签依赖理论上限', { exact: true })).toBeVisible()
})

test('mobile navigation, light theme, persistence and page width', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await english(page)
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await page.getByRole('navigation', { name: 'Workspace navigation' }).getByRole('link', { name: 'Retrieval Lab', exact: true }).click()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Retrieval Lab')
  await page.getByRole('button', { name: 'Switch to light theme' }).click()
  await page.reload()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light')
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  await page.getByRole('button', { name: '切换为中文' }).click()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('检索实验室')
})

test('1280px and 1920px workstation layouts keep charts and tables in the viewport', async ({ page }) => {
  await english(page)
  for (const width of [1280, 1920]) {
    await page.setViewportSize({ width, height: width === 1280 ? 800 : 1080 })
    for (const route of ['overview', 'research', 'retrieval', 'benchmark']) {
      await page.goto('./#/' + route)
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
      for (const chart of await page.locator('.chart').all()) {
        const box = await chart.boundingBox()
        expect(box?.width).toBeGreaterThan(100)
      }
    }
  }
})

test('capture actual desktop and mobile previews', async ({ page }) => {
  test.skip(!process.env.DEMO_CAPTURE, 'Set DEMO_CAPTURE=1 to refresh checked-in screenshots.')
  test.setTimeout(60000)
  await page.setViewportSize({ width: 1440, height: 900 })
  for (const route of routes) {
    await page.goto('./#/' + route)
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    if (route === 'research' || route === 'trace') {
      await page.getByRole('combobox', { name: '演示案例' }).selectOption(route === 'research' ? 'rag' : 'debate')
      await page.getByRole('button', { name: '运行演示' }).click()
      await expect(page.getByRole('button', { name: '步进', exact: true })).toBeDisabled({ timeout: 12000 })
      if (route === 'trace') await page.getByRole('button', { name: 'Bull', exact: true }).click()
    }
    if (route === 'harness') {
      await page.getByRole('combobox', { name: '故障类型' }).selectOption('Provider Timeout')
      await page.getByRole('button', { name: '推进状态' }).click({ clickCount: 1 })
      await page.getByRole('button', { name: '推进状态' }).click()
      await page.getByRole('button', { name: '推进状态' }).click()
    }
    await page.mouse.move(8, 8)
    await page.screenshot({ path: 'screenshots/' + route + '.png', animations: 'disabled' })
  }
  await page.goto('./#/retrieval')
  const v7Heading = page.getByRole('heading', { name: 'V7 多粒度候选与页级排序' })
  await v7Heading.scrollIntoViewIfNeeded()
  await expect(v7Heading).toBeVisible()
  await page.mouse.move(8, 8)
  await page.screenshot({ path: 'screenshots/retrieval-v7.png', animations: 'disabled' })
  await page.goto('./#/overview')
  await page.getByRole('button', { name: '开始面试导览' }).click()
  await page.getByRole('button', { name: '下一步' }).click()
  await page.getByRole('button', { name: '下一步' }).click()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('检索实验室')
  await expect(page.getByText(/Qwen3-Reranker/).first()).toBeVisible()
  await page.mouse.move(8, 8)
  await page.screenshot({ path: 'screenshots/interview.png', animations: 'disabled' })
  await page.getByRole('button', { name: '退出导览' }).click()
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('./#/overview')
  await page.mouse.move(8, 8)
  await page.screenshot({ path: 'screenshots/mobile.png', animations: 'disabled' })
})
