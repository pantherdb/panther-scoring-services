import { http, HttpResponse, type AnyHandler } from 'msw'

import { jobNotFound } from '@/mocks/data/jobs'
import { organisms, organismsByRelease } from '@/mocks/data/organisms'
import { species } from '@/mocks/data/species'
import { versions } from '@/mocks/data/versions'
import { createJob, pollJob } from '@/mocks/jobs'

const PROBLEM = { 'Content-Type': 'application/problem+json' }

// A request's `input`, or none when the body has no object there.
function inputOf(body: unknown): object | undefined {
  if (typeof body !== 'object' || body === null || !('input' in body)) return undefined
  const { input } = body
  return typeof input === 'object' && input !== null ? input : undefined
}

// A refmap request's `input.ids`, or none when the body has no list of strings there.
function submittedIds(body: unknown): string[] {
  const input = inputOf(body)
  if (input === undefined || !('ids' in input)) return []
  const { ids } = input
  return Array.isArray(ids) ? ids.filter((id): id is string => typeof id === 'string') : []
}

// A request's string field in `input`, such as a refmap job's `organism` or any job's `panther`,
// or undefined when it has no string there.
function submittedText(body: unknown, field: string): string | undefined {
  const input = inputOf(body)
  if (input === undefined || !(field in input)) return undefined
  const value: unknown = (input as Record<string, unknown>)[field]
  return typeof value === 'string' ? value : undefined
}

// Mock API handlers, shared by the dev server, the e2e build and Vitest.
export const handlers: AnyHandler[] = [
  http.get('/api/v1/versions', () => HttpResponse.json(versions)),

  http.get('/api/v1/csnp/species', () => HttpResponse.json(species)),

  // Each release's organisms, the default's without `?panther=`, and a 404 for any other release,
  // as the API answers.
  http.get('/api/v1/refmap/organisms', ({ request }) => {
    const panther = new URL(request.url).searchParams.get('panther')
    if (panther === null) return HttpResponse.json(organisms)
    const listed = organismsByRelease[panther]
    if (listed) return HttpResponse.json(listed)
    return HttpResponse.json(
      {
        type: 'about:blank',
        title: 'Not Found',
        status: 404,
        detail: "refmap doesn't serve that PANTHER release. It serves 19 or 20.",
      },
      { status: 404, headers: PROBLEM }
    )
  }),

  http.post('/api/v1/jobs', async ({ request }) => {
    const body: unknown = await request.json()
    const service =
      typeof body === 'object' && body !== null && 'service' in body ? body.service : undefined
    // A csnp, refmap, hmmscore or treegrafter job is accepted as the API accepts it, and gets a
    // mock result: a refmap job maps the IDs it was sent, against the organism it was sent, and
    // each job names the release it was sent, or its service's default. No input is validated.
    if (
      service !== 'tools' &&
      service !== 'csnp' &&
      service !== 'refmap' &&
      service !== 'hmmscore' &&
      service !== 'treegrafter'
    ) {
      return HttpResponse.json(
        {
          type: 'about:blank',
          title: 'Unprocessable Content',
          status: 422,
          detail: 'The request is not valid.',
          errors: [
            {
              loc: ['body'],
              msg: 'Only tools, csnp, refmap, hmmscore and treegrafter jobs are mocked',
              type: 'union_tag_invalid',
            },
          ],
        },
        { status: 422, headers: PROBLEM }
      )
    }
    const job = createJob(service, submittedIds(body), submittedText(body, 'organism'), {
      panther: submittedText(body, 'panther'),
    })
    return HttpResponse.json(job, { status: 202, headers: { Location: `/api/v1/jobs/${job.id}` } })
  }),

  http.get('/api/v1/jobs/:id', ({ params }) => {
    const job = typeof params.id === 'string' ? pollJob(params.id) : undefined
    if (!job) return HttpResponse.json(jobNotFound, { status: 404, headers: PROBLEM })
    return HttpResponse.json(job)
  }),
]
