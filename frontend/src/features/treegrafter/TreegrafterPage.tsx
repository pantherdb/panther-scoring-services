import { useLocation } from 'react-router'

import { service } from '@/app/services'

import { TreegrafterForm } from './TreegrafterForm'

// /treegrafter: one protein grafted onto its PANTHER family's tree.
export function TreegrafterPage() {
  const { key } = useLocation()
  return (
    <section className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        <h2 className="text-lg font-semibold">{service('treegrafter').title}</h2>
        <p className="text-ink-muted">
          Finds the PANTHER family that best matches one protein sequence, places the sequence in
          that family’s tree, and gives the subfamily, protein class and GO terms of where it lands.
        </p>
      </div>
      {/* Remounted on each visit, such as its tab clicked while it's open, so the form starts
          afresh: empty, or filled by "Edit and resubmit". */}
      <TreegrafterForm key={key} />
    </section>
  )
}
