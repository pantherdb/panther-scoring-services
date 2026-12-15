import type { components } from '@/app/api/schema'

type Versions = components['schemas']['Versions']

// The mocked GET /api/v1/versions body: the tool versions pinned in the API image, cSNP's frozen
// PANTHER 9 data, and refmap's, hmmscore's and treegrafter's PANTHER 19 and 20, with 19 the
// default, as the API serves them from step 3 of add-panther-20 until PANTHER 20's release. Also
// read by the @mock e2e spec, so keep this file free of runtime imports.
export const versions: Versions = {
  api: '0.1.0',
  engine: '0.1.0',
  tools: [
    { name: 'blastp', version: '2.17.0' },
    { name: 'hmmscan', version: '3.4' },
    { name: 'hmmsearch', version: '3.4' },
    { name: 'epa-ng', version: '0.3.8' },
  ],
  data: [
    { service: 'csnp', panther: '9', default: true },
    { service: 'refmap', panther: '19', default: true },
    { service: 'refmap', panther: '20', default: false },
    { service: 'hmmscore', panther: '19', default: true },
    { service: 'hmmscore', panther: '20', default: false },
    { service: 'treegrafter', panther: '19', default: true },
    { service: 'treegrafter', panther: '20', default: false },
  ],
}

/**
 * A job's versions, as the API gives them: the report's, with only the data entry of the release
 * the job read, the one its request named, or its service's default.
 */
export function jobVersions(service: string, panther?: string): Versions {
  const own = versions.data.filter(data => data.service === service)
  const read = own.find(data => data.panther === panther) ?? own.find(data => data.default)
  return { ...versions, data: read ? [read] : [] }
}
