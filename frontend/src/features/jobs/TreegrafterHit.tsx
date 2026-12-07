import type { TreegrafterHit as Hit, TreegrafterResult } from '@/app/api/wire'
import { familyUrl, goTermUrl, proteinClassUrl } from '@/app/links'
import { ExternalLink } from '@/components/ExternalLink'

type Props = {
  result: TreegrafterResult
}

// A treegrafter job's result: the family or subfamily the graft landed in, linking to its
// family page, then where in the tree, with the graft point's protein class and GO terms, each
// linked, then the scores exactly as the API gives them and the annotation release. A family the
// sequence couldn't be placed in keeps its ID and scores, and says why there's nothing else.
export function TreegrafterHit({ result }: Props) {
  const { hit, annotations } = result
  if (hit === null) return <p className="italic">No PANTHER family matched this sequence.</p>
  const placed = hit.node_id !== null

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
        {placed && <Placement hit={hit} />}
        <dt className="font-medium">E-value</dt>
        <dd className="font-mono">{hit.evalue}</dd>
        <dt className="font-medium">Bit score</dt>
        <dd className="font-mono">{hit.score}</dd>
        {placed && (
          <>
            <dt className="font-medium">Annotations</dt>
            <dd>PAINT release of {annotations}</dd>
          </>
        )}
      </dl>
      {!placed && (
        <p>
          The sequence matched this family, but couldn’t be placed in its tree, so there’s no graft
          point, protein class or GO terms.
        </p>
      )}
    </section>
  )
}

type PlacementProps = {
  hit: Hit
}

// Where the graft landed, and the graft point's annotations: each row says when it has none.
function Placement({ hit }: PlacementProps) {
  return (
    <>
      <dt className="font-medium">Graft node</dt>
      <dd className="font-mono">{hit.node_id}</dd>
      <dt className="font-medium">Graft point</dt>
      <dd className={hit.graft_point === null ? 'italic' : 'font-mono'}>
        {hit.graft_point ?? 'The graft point’s ID isn’t known'}
      </dd>
      <dt className="font-medium">Protein class</dt>
      <dd>
        {hit.protein_class === null ? (
          <span className="italic">The graft point has no protein class</span>
        ) : (
          <ExternalLink
            href={proteinClassUrl(hit.protein_class)}
            name={`${hit.protein_class} on pantherdb.org`}
          >
            {hit.protein_class}
          </ExternalLink>
        )}
      </dd>
      <dt className="font-medium">GO terms</dt>
      <dd>
        {hit.go_terms.length === 0 ? (
          <span className="italic">The graft point has no GO terms</span>
        ) : (
          <ul aria-label="GO terms" className="flex flex-wrap gap-x-3 gap-y-1">
            {hit.go_terms.map(term => (
              <li key={term}>
                <ExternalLink href={goTermUrl(term)} name={`${term} on AmiGO`}>
                  {term}
                </ExternalLink>
              </li>
            ))}
          </ul>
        )}
      </dd>
    </>
  )
}
