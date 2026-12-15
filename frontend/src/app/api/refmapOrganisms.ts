import { api } from '@/app/api/api'
import type { RefmapOrganism } from '@/app/api/wire'

// Here rather than in features/refmap: the form offers the organisms, and the job page names
// the one a job mapped against. One cached request per release serves both.
export const refmapOrganismsApi = api.injectEndpoints({
  endpoints: build => ({
    // The organisms refmap maps for in a PANTHER release, with their names and gene counts, in
    // the API's order. An empty release asks for the default's, without `?panther=`.
    getRefmapOrganisms: build.query<RefmapOrganism[], string>({
      query: panther =>
        panther === '' ? 'refmap/organisms' : { url: 'refmap/organisms', params: { panther } },
    }),
  }),
})

export const { useGetRefmapOrganismsQuery } = refmapOrganismsApi
