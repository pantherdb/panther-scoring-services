// The four scoring services, in the project's priority order: the header's tabs and the home
// page's cards read this list. A service's name or page changes here, and nowhere else.

export type ServiceId = 'csnp' | 'refmap' | 'hmmscore' | 'treegrafter'

export type Service = {
  id: ServiceId
  /** The tab's label: short, so four fit a phone's header. */
  label: string
  /** The heading on the home page's card and on the service's page. */
  title: string
  /** What the service does, in one or two sentences. */
  summary: string
  /** The service's page: its form. */
  path: string
  /** The home page's link to the form. */
  action: string
}

export const SERVICES: readonly Service[] = [
  {
    id: 'csnp',
    label: 'cSNP scoring',
    title: 'Coding SNP impact scoring',
    summary:
      'Estimates how long an amino-acid position has been preserved in evolution, to predict whether a substitution there is likely to be damaging.',
    path: '/csnp',
    action: 'Score coding SNPs',
  },
  {
    id: 'refmap',
    label: 'ID mapping',
    title: 'Protein ID mapping',
    summary:
      'Maps protein IDs, such as UniProt accessions, to their PANTHER families and subfamilies in one organism.',
    path: '/refmap',
    action: 'Map protein IDs',
  },
  {
    id: 'hmmscore',
    label: 'HMM scoring',
    title: 'HMM scoring',
    summary:
      'Scores protein sequences against the PANTHER HMM library, to find the family and subfamily each belongs to.',
    path: '/hmmscore',
    action: 'Score a protein sequence',
  },
  {
    id: 'treegrafter',
    label: 'TreeGrafter',
    title: 'TreeGrafter',
    summary:
      'Places a protein sequence in its PANTHER family tree, and infers its subfamily and GO annotations from where it lands.',
    path: '/treegrafter',
    action: 'Graft a protein sequence',
  },
]

export function service(id: ServiceId): Service {
  // Every id is in the list, so find always succeeds.
  return SERVICES.find(entry => entry.id === id)!
}
