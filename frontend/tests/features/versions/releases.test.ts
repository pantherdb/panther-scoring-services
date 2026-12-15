import { describe, expect, it } from 'vitest'

import { askedRelease, sentRelease, serviceReleases } from '@/features/versions/releases'
import { versions } from '@/mocks/data/versions'

const report = {
  ...versions,
  data: [
    { service: 'csnp', panther: '9', default: true },
    { service: 'hmmscore', panther: '19', default: false },
    { service: 'hmmscore', panther: '20', default: true },
  ],
}

describe("a service's releases", () => {
  it('are listed newest first, with the default', () => {
    expect(serviceReleases(report, 'hmmscore')).toEqual({ releases: ['20', '19'], default: '20' })
    expect(serviceReleases(report, 'csnp')).toEqual({ releases: ['9'], default: '9' })
  })

  it('are unknown without the report, or when it lists none for the service', () => {
    expect(serviceReleases(undefined, 'hmmscore')).toBeUndefined()
    expect(serviceReleases(report, 'refmap')).toBeUndefined()
    expect(serviceReleases({ api: '1', engine: '1' } as typeof report, 'hmmscore')).toBeUndefined()
  })

  it('default to the newest when none is marked', () => {
    const unmarked = { ...report, data: report.data.map(data => ({ ...data, default: false })) }

    expect(serviceReleases(unmarked, 'hmmscore')?.default).toBe('20')
  })
})

describe('the release a form sends', () => {
  const releases = { releases: ['20', '19'], default: '20' }

  it('is the one picked, if the service lists it', () => {
    expect(sentRelease(releases, '19')).toBe('19')
  })

  it("is the default when none is picked, or the picked one isn't listed", () => {
    expect(sentRelease(releases, '')).toBe('20')
    expect(sentRelease(releases, '18')).toBe('20')
  })

  it('is none while the releases are unknown', () => {
    expect(sentRelease(undefined, '19')).toBe('')
  })
})

describe('the release a list is fetched for', () => {
  const releases = { releases: ['20', '19'], default: '20' }

  it("is none for the default's, which a request naming none reads", () => {
    expect(askedRelease(releases, '20')).toBe('')
  })

  it('is the release otherwise, or none when none is known', () => {
    expect(askedRelease(releases, '19')).toBe('19')
    expect(askedRelease(undefined, '19')).toBe('19')
    expect(askedRelease(undefined, '')).toBe('')
  })
})
