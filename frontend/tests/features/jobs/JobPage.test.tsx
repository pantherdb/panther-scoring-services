import { act, screen, waitFor, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { WireJob } from '@/app/api/wire'
import {
  csnpJob,
  csnpResult,
  hmmscoreJob,
  jobError,
  jobNotFound,
  refmapJob,
  toolsJob,
  toolsResult,
} from '@/mocks/data/jobs'
import { keepInput } from '@/features/jobs'
import { versions } from '@/mocks/data/versions'
import { createJob } from '@/mocks/jobs'

import { server } from '../../mocks/server'
import { renderRoute } from '../../utils/render'

const ID = '0b6f5ad2-5d1e-4f63-9f4e-3c1de2a8f001'
const BUILD_DETAILS = /localhost|:\d{4,5}\b|VITE_|API_PROXY|npm |npx |\/usr\/|\/opt\/|[A-Z]:\\/
const PROBLEM = { 'Content-Type': 'application/problem+json' }

// The page polls once a second, so a status change can take that long to show.
const POLL = { timeout: 3000 }

function sleep(ms: number) {
  return new Promise(resolve => setTimeout(resolve, ms))
}

// Answers every poll of the job with `body`, and counts the polls.
function serveJob(body: WireJob | (() => Response)) {
  const calls = { count: 0 }
  server.use(
    http.get('/api/v1/jobs/:id', () => {
      calls.count += 1
      return typeof body === 'function' ? body() : HttpResponse.json(body)
    })
  )
  return calls
}

function serveProblem(status: number, problem = jobNotFound) {
  return serveJob(() => HttpResponse.json({ ...problem, status }, { status, headers: PROBLEM }))
}

function main() {
  return within(screen.getByRole('main'))
}

async function shownStatus() {
  return (await main().findByRole('status')).textContent
}

// The result table's rows as [tool, version] pairs, without the header row.
function resultRows() {
  const table = main().getByRole('table', { name: /tools/i })
  return within(table)
    .getAllByRole('row')
    .slice(1)
    .map(row =>
      within(row)
        .getAllByRole('cell')
        .map(cell => cell.textContent)
    )
}

// The job's own versions, on the page rather than in the footer.
function jobVersions() {
  const labels = main().getAllByRole('term')
  const values = main().getAllByRole('definition')
  return labels.map((label, i) => [label.textContent, values[i]?.textContent])
}

describe('the job page', () => {
  it('says the job is loading, then shows its service and status', async () => {
    const { id } = createJob()
    renderRoute(`/jobs/${id}`)

    expect(main().getByText(/loading the job/i)).toBeInTheDocument()
    expect(
      await main().findByRole('heading', { level: 2, name: /tools check/i })
    ).toBeInTheDocument()
    expect(await shownStatus()).toMatch(/queued/i)
    expect(main().queryByText(/loading the job/i)).not.toBeInTheDocument()
  })

  it('shows queued, then running, then succeeded, without a reload', async () => {
    const { id } = createJob()
    renderRoute(`/jobs/${id}`)

    expect(await shownStatus()).toMatch(/queued/i)
    await waitFor(() => expect(main().getByRole('status')).toHaveTextContent(/running/i), POLL)
    expect(main().queryByRole('table')).not.toBeInTheDocument()
    await waitFor(() => expect(main().getByRole('status')).toHaveTextContent(/succeeded/i), POLL)
    expect(main().getByRole('table', { name: /tools/i })).toBeInTheDocument()
  }, 10_000)

  it.each(['succeeded', 'failed'] as const)(
    'stops checking the job once it has %s',
    async status => {
      const calls = serveJob(toolsJob(ID, status))
      renderRoute(`/jobs/${ID}`)

      await waitFor(() =>
        expect(main().getByRole('status')).toHaveTextContent(new RegExp(status, 'i'))
      )
      await sleep(1500)

      expect(calls.count).toBe(1)
    },
    10_000
  )

  it("shows a succeeded tools job's tools in order, how long it ran, and its versions", async () => {
    serveJob(toolsJob(ID, 'succeeded'))
    renderRoute(`/jobs/${ID}`)

    expect(await shownStatus()).toMatch(/succeeded/i)
    expect(resultRows()).toEqual(toolsResult.tools.map(tool => [tool.name, tool.version]))
    expect(main().getByText(/1\.5 s/)).toBeInTheDocument()
    expect(main().getByRole('heading', { name: /versions/i })).toBeInTheDocument()
    // A tools job reads no data, so the API gives it no data versions.
    expect(jobVersions()).toEqual([
      ['API', versions.api],
      ['Engine', versions.engine],
      ...versions.tools.map(tool => [tool.name, tool.version]),
    ])
  })

  it('shows a tool with a null version as not available, and the other tools', async () => {
    const job = toolsJob(ID, 'succeeded')
    serveJob({
      ...job,
      result: { tools: [...toolsResult.tools.slice(0, 3), { name: 'epa-ng', version: null }] },
    })
    renderRoute(`/jobs/${ID}`)

    expect(await shownStatus()).toMatch(/succeeded/i)
    const rows = resultRows()
    expect(rows).toContainEqual(['epa-ng', 'not available'])
    expect(rows).toContainEqual(['blastp', '2.17.0'])
    expect(rows).toContainEqual(['hmmscan', '3.4'])
    expect(rows).toContainEqual(['hmmsearch', '3.4'])
  })

  it("says a failed job failed, with its error's detail, and shows no result", async () => {
    serveJob(toolsJob(ID, 'failed'))
    renderRoute(`/jobs/${ID}`)

    expect(await shownStatus()).toMatch(/failed/i)
    const alert = main().getByRole('alert')
    expect(alert).toHaveTextContent(/failed/i)
    expect(alert).toHaveTextContent(jobError.detail)
    expect(main().queryByRole('table')).not.toBeInTheDocument()
  })

  it('says an unknown or expired job was not found, links home, and stops checking', async () => {
    const calls = serveProblem(404)
    renderRoute('/jobs/not-a-job')

    expect(
      await main().findByRole('heading', { level: 2, name: /job not found/i })
    ).toBeInTheDocument()
    expect(main().getByText(/expired/i)).toBeInTheDocument()
    expect(main().getByRole('link', { name: /home/i })).toHaveAttribute('href', '/')
    expect(main().queryByRole('status')).not.toBeInTheDocument()
    expect(screen.getByRole('main').textContent).not.toMatch(BUILD_DETAILS)

    await sleep(1500)
    expect(calls.count).toBe(1)
  }, 10_000)

  it('finds an unknown id in the mocked API not found too', async () => {
    renderRoute(`/jobs/${ID}`)

    expect(
      await main().findByRole('heading', { level: 2, name: /job not found/i })
    ).toBeInTheDocument()
  })

  it('says the job could not be loaded when the request fails, with no status or build details', async () => {
    serveProblem(500, { ...jobNotFound, title: 'Internal Server Error', detail: 'at /opt/app' })
    renderRoute(`/jobs/${ID}`)

    const alert = await main().findByRole('alert')
    expect(alert).toHaveTextContent(/couldn.t be loaded/i)
    expect(main().getByRole('button', { name: /try again/i })).toBeEnabled()
    expect(main().queryByRole('status')).not.toBeInTheDocument()
    expect(main().queryByRole('table')).not.toBeInTheDocument()
    expect(screen.getByRole('main').textContent).not.toMatch(BUILD_DETAILS)
    expect(screen.getByRole('main').textContent).not.toMatch(/500|internal server error/i)
  })

  it.each([
    ['the network fails', () => HttpResponse.error()],
    [
      'the dev proxy has no API behind it',
      () => new HttpResponse(null, { status: 500, headers: { 'Content-Type': 'text/plain' } }),
    ],
  ])(
    "says the scoring service can't be reached when %s, and offers to try again",
    async (_, answer) => {
      serveJob(answer)
      renderRoute(`/jobs/${ID}`)

      const alert = await main().findByRole('alert')
      expect(alert).toHaveTextContent(/can.t be reached/i)
      expect(alert).not.toHaveTextContent(/couldn.t be loaded/i)
      expect(main().getByRole('button', { name: /try again/i })).toBeEnabled()
      expect(screen.getByRole('main').textContent).not.toMatch(BUILD_DETAILS)
    }
  )

  it('shows the job after trying again, once the API answers', async () => {
    serveProblem(500)
    const { user } = renderRoute(`/jobs/${ID}`)
    await main().findByRole('alert')

    serveJob(toolsJob(ID, 'succeeded'))
    await user.click(main().getByRole('button', { name: /try again/i }))

    expect(await shownStatus()).toMatch(/succeeded/i)
    expect(main().queryByRole('alert')).not.toBeInTheDocument()
  })
})

// The score table's body rows, each as its cells' text.
function scoreRows() {
  const table = main().getByRole('table', { name: /scores/i })
  return within(table)
    .getAllByRole('row')
    .slice(1)
    .map(row =>
      within(row)
        .getAllByRole('cell')
        .map(cell => cell.textContent)
    )
}

describe('an hmmscore job past its time limit', () => {
  // The API's detail for a search that ran past its time limit: a 503 in the job's error, inside a
  // 200 poll.
  const PAST_ITS_TIME_LIMIT = {
    type: 'about:blank',
    title: 'Service Unavailable',
    status: 503,
    detail:
      'The search took longer than this service allows. The server may be busy: try again later, or with a shorter sequence.',
  }

  it("says the job failed with the error's detail, and shows no hit or alignment", async () => {
    serveJob({ ...hmmscoreJob(ID, 'failed'), error: PAST_ITS_TIME_LIMIT })
    renderRoute(`/jobs/${ID}`)

    expect(await shownStatus()).toMatch(/failed/i)
    const alert = main().getByRole('alert')
    expect(alert).toHaveTextContent(/the job failed/i)
    expect(alert).toHaveTextContent(PAST_ITS_TIME_LIMIT.detail)
    expect(main().queryByText(/can.t be reached/i)).not.toBeInTheDocument()
    expect(main().queryByRole('region', { name: /alignment/i })).not.toBeInTheDocument()
    expect(main().queryByText(/no hits to panther/i)).not.toBeInTheDocument()
    expect(screen.getByRole('main').textContent).not.toMatch(/\b503\b|service unavailable/i)
  })

  it('shows a succeeded job its hit and alignment', async () => {
    serveJob(hmmscoreJob(ID, 'succeeded'))
    renderRoute(`/jobs/${ID}`)

    expect(await shownStatus()).toMatch(/succeeded/i)
    expect(main().queryByRole('alert')).not.toBeInTheDocument()
    expect(main().getByText('PTHR00000:SF1')).toBeInTheDocument()
    expect(main().getByRole('region', { name: /alignment/i })).toBeInTheDocument()
  })
})

describe('a csnp job on the job page', () => {
  it("shows a succeeded job's family, each score as given, in order, and its versions", async () => {
    serveJob(csnpJob(ID, 'succeeded'))
    renderRoute(`/jobs/${ID}`)

    expect(await shownStatus()).toMatch(/succeeded/i)
    expect(
      main().getByRole('heading', { level: 2, name: /coding snp impact scoring/i })
    ).toBeInTheDocument()
    expect(main().getByText(csnpResult.family ?? '')).toBeInTheDocument()
    expect(scoreRows()).toEqual(
      csnpResult.scores.map(score => [
        score.substitution,
        score.age === null ? '' : String(score.age),
        score.message,
        score.pdel ?? '',
      ])
    )
    expect(jobVersions()).toEqual([
      ['API', versions.api],
      ['Engine', versions.engine],
      ...versions.tools.map(tool => [tool.name, tool.version]),
      ['csnp data', 'PANTHER 9'],
    ])
  })

  it("shows the data version the job reports, not the service's current one", async () => {
    serveJob({
      ...csnpJob(ID, 'succeeded'),
      versions: { ...versions, data: [{ service: 'csnp', panther: '8', default: true }] },
    })
    renderRoute(`/jobs/${ID}`)

    expect(await shownStatus()).toMatch(/succeeded/i)
    expect(jobVersions()).toContainEqual(['csnp data', 'PANTHER 8'])
    expect(jobVersions()).not.toContainEqual(['csnp data', 'PANTHER 9'])
  })

  it('shows a substitution that was not scored with its message, and empty age and pDel', async () => {
    serveJob({
      ...csnpJob(ID, 'succeeded'),
      result: {
        family: 'PTHR00000',
        scores: [
          { substitution: 'G129R', age: 91, message: 'a message', pdel: '0.19' },
          {
            substitution: 'XYZ',
            age: null,
            message: 'Not scored: Invalid substitution',
            pdel: null,
          },
          { substitution: 'R5C', age: 0, message: 'another message', pdel: '0.50' },
        ],
      },
    })
    renderRoute(`/jobs/${ID}`)

    expect(await shownStatus()).toMatch(/succeeded/i)
    expect(scoreRows()).toEqual([
      ['G129R', '91', 'a message', '0.19'],
      ['XYZ', '', 'Not scored: Invalid substitution', ''],
      ['R5C', '0', 'another message', '0.50'],
    ])
  })

  it('says there is no PANTHER family when the family is null, and still shows the scores', async () => {
    serveJob({ ...csnpJob(ID, 'succeeded'), result: { ...csnpResult, family: null } })
    renderRoute(`/jobs/${ID}`)

    expect(await shownStatus()).toMatch(/succeeded/i)
    expect(main().getByText(/no panther family/i)).toBeInTheDocument()
    expect(main().queryByText(/PTHR/)).not.toBeInTheDocument()
    expect(scoreRows()).toHaveLength(csnpResult.scores.length)
  })

  it('shows the family it was placed in, not "no family", when there is one', async () => {
    serveJob(csnpJob(ID, 'succeeded'))
    renderRoute(`/jobs/${ID}`)

    expect(await shownStatus()).toMatch(/succeeded/i)
    expect(main().getByText(/panther family/i)).toHaveTextContent('PTHR00000')
    expect(main().queryByText(/no panther family/i)).not.toBeInTheDocument()
  })

  it('shows no score table while the job is running', async () => {
    serveJob(csnpJob(ID, 'running'))
    renderRoute(`/jobs/${ID}`)

    expect(await shownStatus()).toMatch(/running/i)
    expect(main().queryByRole('table')).not.toBeInTheDocument()
  })
})

describe("a job page's next step", () => {
  it.each(['running', 'succeeded'] as const)(
    'offers a new cSNP search while a csnp job is %s',
    async status => {
      serveJob(csnpJob(ID, status))
      renderRoute(`/jobs/${ID}`)

      expect(await shownStatus()).toMatch(new RegExp(status, 'i'))
      expect(main().getByRole('link', { name: /new csnp search/i })).toHaveAttribute(
        'href',
        '/csnp'
      )
    }
  )

  it('offers a new ID mapping for a refmap job', async () => {
    serveJob(refmapJob(ID, 'succeeded'))
    renderRoute(`/jobs/${ID}`)

    expect(await shownStatus()).toMatch(/succeeded/i)
    expect(main().getByRole('link', { name: /new id mapping/i })).toHaveAttribute('href', '/refmap')
  })

  it('links home from the tools check', async () => {
    serveJob(toolsJob(ID, 'succeeded'))
    renderRoute(`/jobs/${ID}`)

    expect(await shownStatus()).toMatch(/succeeded/i)
    expect(main().getByRole('link', { name: /back to home/i })).toHaveAttribute('href', '/')
  })

  it.each([
    ['refmap', refmapJob(ID, 'succeeded', ['U1G4Q5'], 'ENDPU', '20')],
    ['hmmscore', hmmscoreJob(ID, 'succeeded', undefined, '19')],
  ] as const)('names the PANTHER release a %s job read beside its result', async (_name, job) => {
    serveJob(job)
    renderRoute(`/jobs/${ID}`)

    expect(await shownStatus()).toMatch(/succeeded/i)
    const release = job.versions.data[0]?.panther ?? ''
    expect(main().getByText(`Results from PANTHER ${release}.`)).toBeVisible()
  })

  it('shows the result and no release for a job whose versions name no data', async () => {
    serveJob({ ...refmapJob(ID, 'succeeded', ['U1G4Q5']), versions: { ...versions, data: [] } })
    renderRoute(`/jobs/${ID}`)

    expect(await shownStatus()).toMatch(/succeeded/i)
    expect(await main().findByText(/mapped against/i)).toBeVisible()
    expect(main().queryByText(/results from panther/i)).not.toBeInTheDocument()
  })

  it('offers no "Edit and resubmit" for an hmmscore input kept before the release choice', async () => {
    window.sessionStorage.setItem(
      `panther-scoring:input:${ID}`,
      JSON.stringify({ service: 'hmmscore', values: { sequence: 'MKV' } })
    )
    serveJob(hmmscoreJob(ID, 'succeeded'))
    renderRoute(`/jobs/${ID}`)

    expect(await shownStatus()).toMatch(/succeeded/i)
    expect(main().queryByRole('link', { name: /edit and resubmit/i })).not.toBeInTheDocument()
  })

  it('offers "Edit and resubmit" for a job whose input this tab kept', async () => {
    keepInput(ID, 'csnp', { sequence: 'MKV', substitutions: 'K2A', species: 'HUMAN' })
    serveJob(csnpJob(ID, 'succeeded'))
    renderRoute(`/jobs/${ID}`)

    expect(await shownStatus()).toMatch(/succeeded/i)
    expect(main().getByRole('link', { name: /edit and resubmit/i })).toHaveAttribute(
      'href',
      '/csnp'
    )
  })

  it('offers no "Edit and resubmit" for an input kept before the form had a box it has now', async () => {
    window.sessionStorage.setItem(
      `panther-scoring:input:${ID}`,
      JSON.stringify({ service: 'csnp', values: { sequence: 'MKV', substitutions: 'K2A' } })
    )
    serveJob(csnpJob(ID, 'succeeded'))
    renderRoute(`/jobs/${ID}`)

    expect(await shownStatus()).toMatch(/succeeded/i)
    expect(main().queryByRole('link', { name: /edit and resubmit/i })).not.toBeInTheDocument()
  })

  it('offers no "Edit and resubmit" for a job opened from a link', async () => {
    serveJob(csnpJob(ID, 'succeeded'))
    renderRoute(`/jobs/${ID}`)

    expect(await shownStatus()).toMatch(/succeeded/i)
    expect(main().getByRole('link', { name: /new csnp search/i })).toBeInTheDocument()
    expect(main().queryByRole('link', { name: /edit and resubmit/i })).not.toBeInTheDocument()
  })
})

describe('checking a long job', () => {
  // The mocks' jobs were created at this time.
  const CREATED_AT = Date.parse(hmmscoreJob(ID, 'queued').created_at)

  afterEach(() => {
    vi.useRealTimers()
  })

  // Opens the job's page at `now`, then counts its checks in the 29 seconds that follow, and in
  // the 31 seconds after those.
  async function checksOver(job: WireJob, now: number) {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    vi.setSystemTime(now)
    const calls = serveJob(job)
    renderRoute(`/jobs/${ID}`)
    expect(await shownStatus()).toMatch(/running/i)

    const before = calls.count
    await vi.advanceTimersByTimeAsync(29_000)
    const first = calls.count - before
    await vi.advanceTimersByTimeAsync(31_000)
    return { first, then: calls.count - before - first }
  }

  it('checks an hmmscore job every second for its first 30 seconds, then every 5 seconds', async () => {
    const { first, then } = await checksOver(hmmscoreJob(ID, 'running'), CREATED_AT)

    // About 29 checks in the first 29 seconds, then about 6 in the next 31.
    expect(first).toBeGreaterThanOrEqual(25)
    expect(then).toBeGreaterThanOrEqual(5)
    expect(then).toBeLessThanOrEqual(9)
  })

  it('times the 30 seconds from when the job was created, not from when its page opened', async () => {
    const { first, then } = await checksOver(hmmscoreJob(ID, 'running'), CREATED_AT + 600_000)

    expect(first).toBeGreaterThanOrEqual(5)
    expect(first).toBeLessThanOrEqual(8)
    expect(then).toBeLessThanOrEqual(9)
  })

  it('switches to every 5 seconds partway, for a job created 20 seconds before', async () => {
    const { first } = await checksOver(hmmscoreJob(ID, 'running'), CREATED_AT + 20_000)

    // About 10 checks a second apart, then about 4 five seconds apart.
    expect(first).toBeGreaterThanOrEqual(11)
    expect(first).toBeLessThanOrEqual(18)
  })

  it.each([
    ['cSNP', csnpJob(ID, 'running')],
    ['refmap', refmapJob(ID, 'running')],
    ['tools', toolsJob(ID, 'running')],
  ])('checks a %s job every second throughout', async (_name, job) => {
    const { first, then } = await checksOver(job, CREATED_AT)

    expect(first).toBeGreaterThanOrEqual(25)
    expect(then).toBeGreaterThanOrEqual(27)
  })
})

describe("a job the page can't show", () => {
  // Casts: the schema has no such service or status, as an API newer than this build can send.
  const future = { ...toolsJob(ID, 'queued'), service: 'future' } as unknown as WireJob
  const paused = { ...csnpJob(ID, 'running'), status: 'paused' } as unknown as WireJob

  it.each([
    ['a service', 'future', future],
    ['a status', 'paused', paused],
  ])(
    "says it can't show a job with %s it doesn't know, shows no status, and stops checking",
    async (_what, unknown, body) => {
      const calls = serveJob(body)
      renderRoute(`/jobs/${ID}`)

      expect(
        await main().findByRole('heading', { level: 2, name: /can.t be shown/i })
      ).toBeInTheDocument()
      expect(main().getByText(/newer version of the scoring service/i)).toBeInTheDocument()
      expect(main().getByRole('button', { name: /reload the page/i })).toBeInTheDocument()
      expect(main().queryByRole('status')).not.toBeInTheDocument()
      expect(main().queryByRole('table')).not.toBeInTheDocument()
      expect(main().queryByText(new RegExp(unknown, 'i'))).not.toBeInTheDocument()
      await sleep(2500)

      expect(calls.count).toBe(1)
    },
    10_000
  )

  it('shows a job with a known service and status as usual', async () => {
    serveJob(csnpJob(ID, 'running'))
    renderRoute(`/jobs/${ID}`)

    expect(await shownStatus()).toMatch(/running/i)
    expect(main().queryByRole('heading', { name: /can.t be shown/i })).not.toBeInTheDocument()
  })
})

describe("going from one job's page to another's", () => {
  const OTHER = '0b6f5ad2-5d1e-4f63-9f4e-3c1de2a8f002'

  // The header's service tab marked as the job's: its name, or none.
  function currentTab() {
    const tabs = within(screen.getByRole('navigation', { name: /services/i })).getAllByRole('link')
    return tabs.find(tab => tab.getAttribute('aria-current') === 'true')?.textContent ?? null
  }

  it('starts from loading, shows nothing of the first job, then shows the next', async () => {
    let release = () => {}
    const held = new Promise<void>(resolve => {
      release = resolve
    })
    server.use(
      http.get('/api/v1/jobs/:id', async ({ params }) => {
        if (params.id === ID) return HttpResponse.json(csnpJob(ID, 'succeeded'))
        await held
        return HttpResponse.json(refmapJob(OTHER, 'succeeded', ['P04217']))
      })
    )
    // StrictMode, as main.tsx renders the app: the remount must hold under its double effects.
    const { router } = renderRoute(`/jobs/${ID}`, { strict: true })
    expect(
      await main().findByRole('heading', { level: 2, name: /coding snp impact scoring/i })
    ).toBeInTheDocument()

    await act(() => router.navigate(`/jobs/${OTHER}`))

    expect(main().getByText(/loading the job/i)).toBeInTheDocument()
    expect(
      main().queryByRole('heading', { level: 2, name: /coding snp impact scoring/i })
    ).not.toBeInTheDocument()
    expect(main().queryByRole('status')).not.toBeInTheDocument()
    expect(main().queryByRole('table')).not.toBeInTheDocument()
    expect(currentTab()).toBeNull()

    release()

    expect(
      await main().findByRole('heading', { level: 2, name: /protein id mapping/i })
    ).toBeInTheDocument()
    expect(currentTab()).toMatch(/id mapping/i)

    await act(() => router.navigate(`/jobs/${ID}`))

    expect(
      await main().findByRole('heading', { level: 2, name: /coding snp impact scoring/i })
    ).toBeInTheDocument()
  })

  it("marks no service tab on the next job's not-found page", async () => {
    server.use(
      http.get('/api/v1/jobs/:id', ({ params }) =>
        params.id === ID
          ? HttpResponse.json(csnpJob(ID, 'succeeded'))
          : HttpResponse.json({ ...jobNotFound, status: 404 }, { status: 404, headers: PROBLEM })
      )
    )
    const { router } = renderRoute(`/jobs/${ID}`, { strict: true })
    expect(
      await main().findByRole('heading', { level: 2, name: /coding snp impact scoring/i })
    ).toBeInTheDocument()
    expect(currentTab()).toMatch(/csnp scoring/i)

    await act(() => router.navigate(`/jobs/${OTHER}`))

    expect(
      await main().findByRole('heading', { level: 2, name: /job not found/i })
    ).toBeInTheDocument()
    expect(currentTab()).toBeNull()
  })
})
