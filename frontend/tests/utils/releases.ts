import { http, HttpResponse } from 'msw'

import { versions } from '@/mocks/data/versions'

import { server } from '../mocks/server'

/**
 * Answers GET /versions with the mocked report, `service`'s data replaced by `releases`, in
 * ascending order as the API lists them, with `defaultRelease` marked.
 */
export function serveReleases(service: string, releases: string[], defaultRelease: string) {
  server.use(
    http.get('/api/v1/versions', () =>
      HttpResponse.json({
        ...versions,
        data: [
          ...versions.data.filter(data => data.service !== service),
          ...releases.map(panther => ({ service, panther, default: panther === defaultRelease })),
        ],
      })
    )
  )
}

/** Fails GET /versions, as an unreachable or broken API would. */
export function failVersions() {
  server.use(http.get('/api/v1/versions', () => new HttpResponse(null, { status: 500 })))
}
