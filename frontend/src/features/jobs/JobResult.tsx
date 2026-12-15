import type { Job } from '@/app/api/wire'
import { askedRelease, useServiceReleases } from '@/features/versions'

import { CsnpScores } from './CsnpScores'
import { HmmscoreHit } from './HmmscoreHit'
import { RefmapMappings } from './RefmapMappings'
import { ToolsResult } from './ToolsResult'
import { TreegrafterHit } from './TreegrafterHit'
import { useOrganismLabel } from './useOrganismLabel'

type Props = {
  job: Job
}

/** The services whose forms offer a choice of release, so whose results name theirs. */
const RELEASE_NAMED = new Set<Job['service']>(['refmap', 'hmmscore', 'treegrafter'])

/**
 * The PANTHER release a job read, from its own service's entry in its versions; empty when it
 * names none, as an API from before the release choice may not.
 */
export function jobRelease(job: Job): string {
  // The schema requires `data`, but an older API may leave it out, as the version list allows.
  return (job.versions.data ?? []).find(data => data.service === job.service)?.panther ?? ''
}

// A succeeded job's result, in its service's form, and the PANTHER release it read for the
// services that offer a choice of release, so a result is never read as another release's. The
// organism list is fetched here, not in the result's component, only for a refmap job, and for
// its release: by no name when that's the default, so the form's cached list serves.
export function JobResult({ job }: Props) {
  const release = jobRelease(job)
  const organism = useOrganismLabel(
    job.service === 'refmap' && job.result ? job.result.organism : null,
    askedRelease(useServiceReleases('refmap'), release)
  )
  const result = <ServiceResult job={job} organism={organism} />
  if (!RELEASE_NAMED.has(job.service) || release === '') return result
  return (
    <div className="flex flex-col gap-4">
      <p>Results from PANTHER {release}.</p>
      {result}
    </div>
  )
}

type ServiceResultProps = {
  job: Job
  /** A refmap job's organism, as the page names it. */
  organism: string | null
}

// The result in its service's form. A new service adds a case.
function ServiceResult({ job, organism }: ServiceResultProps) {
  switch (job.service) {
    case 'tools':
      return job.result && <ToolsResult result={job.result} />
    case 'csnp':
      return job.result && <CsnpScores result={job.result} />
    case 'refmap':
      return (
        job.result && (
          <RefmapMappings
            jobId={job.id}
            result={job.result}
            organism={organism ?? job.result.organism}
          />
        )
      )
    case 'hmmscore':
      return job.result && <HmmscoreHit result={job.result} />
    case 'treegrafter':
      return job.result && <TreegrafterHit result={job.result} />
  }
}
