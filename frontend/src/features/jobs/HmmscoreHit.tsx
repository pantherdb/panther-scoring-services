import type { HmmscoreResult } from '@/app/api/wire'
import { familyUrl } from '@/app/links'
import { ExternalLink } from '@/components/ExternalLink'

import { AlignmentText } from './AlignmentText'

type Props = {
  result: HmmscoreResult
}

// An hmmscore job's result: the hit's PANTHER ID, linking to its family page, its name, and its
// E-value and bit score exactly as the API gives them, then the alignment. No threshold, label
// or relatedness mark: the legacy page's sentence about the cutoff stated it backwards.
export function HmmscoreHit({ result }: Props) {
  const { hit } = result
  if (hit === null) return <p className="italic">No hits to PANTHER for this sequence.</p>

  return (
    <section className="flex flex-col gap-4">
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
        <dt className="font-medium">PANTHER ID</dt>
        <dd>
          <ExternalLink
            href={familyUrl(hit.panther_id)}
            name={`${hit.panther_id} on pantherdb.org`}
          >
            {hit.panther_id}
          </ExternalLink>
        </dd>
        <dt className="font-medium">Name</dt>
        <dd className="break-words">{hit.name}</dd>
        <dt className="font-medium">E-value</dt>
        <dd className="font-mono">{hit.evalue}</dd>
        <dt className="font-medium">Bit score</dt>
        <dd className="font-mono">{hit.score}</dd>
      </dl>
      <AlignmentText alignment={hit.alignment} />
    </section>
  )
}
