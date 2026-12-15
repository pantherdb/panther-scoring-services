import { expect, test, type Page } from '@playwright/test'

import { APOE_SEQUENCE } from '../src/components/apoe'
import { treegrafterResult } from '../src/mocks/data/jobs'
import { expectNoSidewaysScroll } from './layout'
import { chooseRelease } from './release'

const BUILD_DETAILS = /localhost|127\.0\.0\.1|:\d{4,5}\b|VITE_|API_PROXY|npm |npx /
const JOB_URL = /\/jobs\/[0-9a-f-]{36}$/
const FORM_URL = /\/treegrafter$/

async function expectNoBuildDetails(page: Page) {
  await expect(page.locator('body')).not.toHaveText(BUILD_DETAILS)
}

function fields(page: Page) {
  const main = page.getByRole('main')
  return {
    sequence: main.getByRole('textbox', { name: /protein sequence/i }),
    submit: main.getByRole('button', { name: /graft sequence/i }),
    example: main.getByRole('button', { name: /use an example/i }),
  }
}

// From the home page, through its card's link, to the form filled with the example.
async function openFormWithExample(page: Page) {
  await page.goto('/')
  await page
    .getByRole('main')
    .getByRole('link', { name: /graft a protein sequence/i })
    .click()
  await expect(page).toHaveURL(FORM_URL)
  await fields(page).example.click()
  await expect(fields(page).sequence).toHaveValue(APOE_SEQUENCE)
}

// Untagged: the client checks send nothing, so these hold in every mode.
test('checks an empty form', async ({ page }) => {
  await page.goto('/treegrafter')
  const { sequence, submit } = fields(page)
  await expect(sequence).toBeVisible()

  await submit.click()

  await expect(sequence).toHaveAttribute('aria-invalid', 'true')
  await expect(page.getByRole('main').getByRole('alert')).toHaveCount(0)
  await expect(page).toHaveURL(FORM_URL)
  await expectNoBuildDetails(page)
  await expectNoSidewaysScroll(page)
})

test('refuses a tilde before sending', async ({ page }) => {
  let sent = false
  page.on('request', request => {
    if (request.url().endsWith('/api/v1/jobs') && request.method() === 'POST') sent = true
  })
  await page.goto('/treegrafter')
  const { sequence, submit } = fields(page)
  await sequence.fill('MKV~L')

  await submit.click()

  await expect(sequence).toHaveAttribute('aria-invalid', 'true')
  await expect(page).toHaveURL(FORM_URL)
  expect(sent).toBe(false)
})

test(
  'grafts the example from the home page, and shows the mocked graft with its links',
  { tag: '@mock' },
  async ({ page }) => {
    const hit = treegrafterResult.hit!
    await openFormWithExample(page)
    await chooseRelease(page, '19')
    const request = page.waitForRequest(
      request => request.url().endsWith('/api/v1/jobs') && request.method() === 'POST'
    )

    await fields(page).submit.click()

    const body = (await request).postDataJSON() as unknown
    expect(body).toEqual({
      service: 'treegrafter',
      input: { sequence: APOE_SEQUENCE, panther: '19' },
    })
    await expect(page).toHaveURL(JOB_URL)
    const main = page.getByRole('main')
    await expect(main.getByRole('status')).toHaveText(/succeeded/i)
    await expect(main.getByText('Results from PANTHER 19.')).toBeVisible()
    await expect(main.getByRole('link', { name: /pantherdb\.org.*new tab/i }).first()).toHaveText(
      hit.panther_id
    )
    await expect(main.getByText(hit.node_id!, { exact: true })).toBeVisible()
    await expect(main.getByText(hit.graft_point!, { exact: true })).toBeVisible()
    for (const term of hit.go_terms) {
      const link = main.getByRole('link', { name: new RegExp(`${term} on AmiGO`) })
      await expect(link).toHaveAttribute('target', '_blank')
    }
    await expect(main.getByText(hit.evalue, { exact: true })).toBeVisible()
    await expectNoBuildDetails(page)
    await expectNoSidewaysScroll(page)
  }
)

test(
  'grafts the example against the real API, onto its golden node',
  { tag: '@api' },
  async ({ page }) => {
    // The job can wait for the one running treegrafter job, the one HMM library job and a worker,
    // behind other specs' jobs.
    test.setTimeout(150_000)
    await openFormWithExample(page)
    // Release 19's golden node, on its fixture.
    await chooseRelease(page, '19')

    await fields(page).submit.click()

    await expect(page).toHaveURL(JOB_URL)
    const main = page.getByRole('main')
    // A graft on the engine's fixture takes a few seconds, but a cold start can take longer.
    await expect(main.getByRole('status')).toHaveText(/succeeded/i, { timeout: 120_000 })
    await expect(main.getByRole('link', { name: /pantherdb\.org.*new tab/i }).first()).toHaveText(
      'PTHR18976:SF2'
    )
    await expect(main.getByText('Results from PANTHER 19.')).toBeVisible()
    await expect(main.getByText('AN163', { exact: true })).toBeVisible()
    await expect(main.getByText('PTN002498710', { exact: true })).toBeVisible()
    await expect(main.getByRole('link', { name: /GO:0005543 on AmiGO/ })).toBeVisible()
    await expectNoBuildDetails(page)
  }
)

test(
  "shows the API's 422 on the sequence, when a request gets past the client checks",
  { tag: '@api' },
  async ({ page }) => {
    // Rewrite the request after the client checks have passed it, so the real API's validation
    // answers: a tilde, which the form would have refused, and HMM scoring takes.
    await page.route('**/api/v1/jobs', async route => {
      const body = route.request().postDataJSON() as { input: { sequence: string } }
      const input = { sequence: `${body.input.sequence}~` }
      await route.continue({ postData: JSON.stringify({ ...body, input }) })
    })
    await openFormWithExample(page)
    const { sequence, submit } = fields(page)

    await submit.click()

    await expect(sequence).toHaveAttribute('aria-invalid', 'true')
    await expect(sequence).toHaveValue(APOE_SEQUENCE)
    await expect(page.getByRole('main').getByRole('alert')).toHaveCount(0)
    await expect(page).toHaveURL(FORM_URL)
    await expectNoBuildDetails(page)
  }
)
