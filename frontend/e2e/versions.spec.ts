import { expect, test, type Page } from '@playwright/test'

import type { components } from '../src/app/api/schema'
import { versions as mocked } from '../src/mocks/data/versions'
import { expectNoSidewaysScroll } from './layout'

type Versions = components['schemas']['Versions']

// Each service's data as one entry, in the order reported: its releases, with the default
// marked when there's another, such as "PANTHER 19 (default), PANTHER 20".
function dataShown(versions: Versions): [string, string][] {
  const services = [...new Set(versions.data.map(data => data.service))]
  return services.map(service => {
    const releases = versions.data.filter(data => data.service === service)
    const named = releases.map(data =>
      data.default && releases.length > 1
        ? `PANTHER ${data.panther} (default)`
        : `PANTHER ${data.panther}`
    )
    return [`${service} data`, named.join(', ')]
  })
}

// Each label with its value, in the order the API reports them. A null version shows as
// not available.
async function expectVersionsShown(page: Page, versions: Versions) {
  const footer = page.getByRole('contentinfo')
  await expect(footer.getByRole('term')).toHaveText([
    'API',
    'Engine',
    ...versions.tools.map(tool => tool.name),
    ...dataShown(versions).map(([label]) => label),
  ])
  await expect(footer.getByRole('definition')).toHaveText([
    versions.api,
    versions.engine,
    ...versions.tools.map(tool => tool.version ?? /not available/i),
    ...dataShown(versions).map(([, value]) => value),
  ])
}

test('shows the mocked versions without scrolling sideways', { tag: '@mock' }, async ({ page }) => {
  await page.goto('/')

  await expectVersionsShown(page, mocked)
  // The mocks serve 19 and 20 for three services, with 19 the default.
  await expect(page.getByRole('contentinfo').getByRole('definition')).toContainText([
    'PANTHER 9',
    'PANTHER 19 (default), PANTHER 20',
  ])
  await expectNoSidewaysScroll(page)
})

// Untagged: the versions answer is replaced in the page before any API sees the request, so
// this runs in every mode. page.route can't do it in mock mode: MSW's service worker answers
// first. Before the fix, the footer threw and React Router's developer screen replaced the page.
test('keeps the page when the versions answer has no tools or data', async ({ page }) => {
  await page.addInitScript(() => {
    const realFetch = window.fetch
    window.fetch = (input, init) => {
      const url = input instanceof Request ? input.url : String(input)
      if (new URL(url, location.href).pathname === '/api/v1/versions') {
        return Promise.resolve(
          Response.json(
            { api: '1.2.3', engine: '4.5.6' },
            { headers: { 'Cache-Control': 'no-store' } }
          )
        )
      }
      return realFetch(input, init)
    }
  })

  await page.goto('/csnp')

  const footer = page.getByRole('contentinfo')
  await expect(footer.getByRole('term')).toHaveText(['API', 'Engine'])
  await expect(footer.getByRole('definition')).toHaveText(['1.2.3', '4.5.6'])
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  await expect(page.getByRole('main').getByLabel(/protein sequence/i)).toBeVisible()
  await expect(page.locator('body')).not.toHaveText(/hey developer|unexpected application error/i)
})

test('shows the versions the API reports', { tag: '@api' }, async ({ page }) => {
  const response = await page.request.get('/api/v1/versions')
  expect(response.ok()).toBe(true)
  const reported: Versions = await response.json()

  await page.goto('/')

  await expectVersionsShown(page, reported)
})
