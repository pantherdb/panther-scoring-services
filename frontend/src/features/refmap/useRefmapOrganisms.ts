import { useGetRefmapOrganismsQuery } from '@/app/api/refmapOrganisms'
import { type CodeList, codeListOf } from '@/components/codeList'

/**
 * The organism list of a release, empty for the default's, as the form needs it, sorted by name.
 * `currentData`, so another release's list never shows while this one's loads.
 */
export function useRefmapOrganisms(release: string): CodeList {
  const { currentData, isError, refetch } = useGetRefmapOrganismsQuery(release)
  return codeListOf({ data: currentData, isError, refetch })
}
