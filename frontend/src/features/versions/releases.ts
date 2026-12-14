import type { Versions } from './versionsApi'
import { useGetVersionsQuery } from './versionsApi'

// The PANTHER releases a service serves, as the versions report lists them, for the forms that
// offer a choice of release (openspec add-panther-20, design.md, decision 6).

export type ServiceReleases = {
  /** Newest first. The report lists them in ascending order. */
  releases: string[]
  /** The one a request that names none reads. */
  default: string
}

/**
 * A service's releases and its default, from the versions report; none while the report loads,
 * when it failed, or when it lists no release for the service.
 */
export function serviceReleases(
  versions: Versions | undefined,
  service: string
): ServiceReleases | undefined {
  const own = (versions?.data ?? []).filter(data => data.service === service)
  const newest = own.at(-1)
  if (newest === undefined) return undefined
  return {
    releases: own.map(data => data.panther).reverse(),
    default: (own.find(data => data.default) ?? newest).panther,
  }
}

/** `serviceReleases` for the report the app has loaded. */
export function useServiceReleases(service: string): ServiceReleases | undefined {
  const { data } = useGetVersionsQuery()
  return serviceReleases(data, service)
}

/**
 * The release a form sends: `picked` if the service lists it, otherwise the default. Empty when
 * the releases aren't known, so the request names none and reads the service's default.
 */
export function sentRelease(releases: ServiceReleases | undefined, picked: string): string {
  if (releases === undefined) return ''
  return releases.releases.includes(picked) ? picked : releases.default
}

/**
 * The release to fetch a list of, such as refmap's organisms, for `release`: empty for the
 * default's, which a request naming none reads. So the list fetched before the versions report
 * has loaded is the one used once it has, and isn't fetched again under the default's name.
 */
export function askedRelease(releases: ServiceReleases | undefined, release: string): string {
  return releases !== undefined && release === releases.default ? '' : release
}
