import { screen, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import type { TreegrafterHit, WireJob } from '@/app/api/wire'
import { jobError, treegrafterJob, treegrafterResult } from '@/mocks/data/jobs'
import { versions } from '@/mocks/data/versions'

import { server } from '../../mocks/server'
import { renderRoute } from '../../utils/render'

const ID = '0b6f5ad2-5d1e-4f63-9f4e-3c1de2a8f002'
const HIT = treegrafterResult.hit!
const TIME_LIMIT_DETAIL =
  'The graft took longer than this service allows. The server may be busy: try again later, or with a shorter sequence.'

function main() {
  return within(screen.getByRole('main'))
}

function serveJob(job: WireJob) {
  server.use(http.get('/api/v1/jobs/:id', () => HttpResponse.json(job)))
}

function succeeded(hit: TreegrafterHit | null): WireJob {
  return { ...treegrafterJob(ID, 'succeeded'), result: { hit, annotations: '2026-08-28' } }
}

async function opened(job: WireJob) {
  serveJob(job)
  const rendered = renderRoute(`/jobs/${ID}`)
  await main().findByRole('status')
  return rendered
}

// What the page shows for a row of the hit's list, by the row's term.
function row(term: string) {
  return main().getByText(term, { selector: 'dt' }).nextElementSibling as HTMLElement
}

describe('a treegrafter job with a placed hit', () => {
  it('shows each value exactly as the API gives it, the GO terms in order', async () => {
    await opened(treegrafterJob(ID, 'succeeded'))

    expect(row('PANTHER ID')).toHaveTextContent('PTHR00000:SF1')
    expect(row('Graft node')).toHaveTextContent('AN1')
    expect(row('Graft point')).toHaveTextContent('PTN000000001')
    expect(row('Protein class')).toHaveTextContent('PC00000')
    const terms = within(main().getByRole('list', { name: /go terms/i })).getAllByRole('listitem')
    expect(terms.map(term => term.textContent)).toEqual(['GO:0000001', 'GO:0000002'])
    expect(row('Bit score')).toHaveTextContent('172.6')
    expect(row('E-value')).toHaveTextContent('5.7e-47')
    expect(row('Annotations')).toHaveTextContent('2026-08-28')
  })

  it('links the PANTHER ID, the protein class and each GO term in a new tab, saying so', async () => {
    await opened(
      succeeded({
        ...HIT,
        panther_id: 'PTHR10000:SF1 &x',
        protein_class: 'PC00052',
        go_terms: ['GO:0005515'],
      })
    )

    const links = [
      [
        /PTHR10000:SF1 &x on pantherdb.org/i,
        'https://www.pantherdb.org/panther/family.do?clsAccession=PTHR10000%3ASF1%20%26x',
      ],
      [
        /PC00052 on pantherdb.org/i,
        'https://www.pantherdb.org/panther/category.do?categoryAcc=PC00052',
      ],
      [/GO:0005515 on AmiGO/i, 'https://amigo.geneontology.org/amigo/term/GO%3A0005515'],
    ] as const
    for (const [name, href] of links) {
      const link = main().getByRole('link', { name })
      expect(link).toHaveAccessibleName(/opens in a new tab/i)
      expect(link).toHaveAttribute('href', href)
      expect(link).toHaveAttribute('target', '_blank')
      expect(link).toHaveAttribute('rel', 'noopener noreferrer')
    }
  })

  it('says the graft point has no GO terms, with no list', async () => {
    await opened(succeeded({ ...HIT, go_terms: [] }))

    expect(row('GO terms')).toHaveTextContent(/graft point has no go terms/i)
    expect(main().queryByRole('list', { name: /go terms/i })).not.toBeInTheDocument()
    expect(main().queryByRole('link', { name: /amigo/i })).not.toBeInTheDocument()
  })

  it('says the graft point has no protein class, or that its ID is not known, with no link', async () => {
    await opened(succeeded({ ...HIT, protein_class: null, graft_point: null }))

    expect(row('Protein class')).toHaveTextContent(/graft point has no protein class/i)
    expect(row('Graft point')).toHaveTextContent(/isn.t known/i)
    expect(main().queryByRole('link', { name: /PC0/ })).not.toBeInTheDocument()
    expect(main().queryByText(/^null$/)).not.toBeInTheDocument()
  })

  it("shows the job's versions with it, and is headed as TreeGrafter", async () => {
    await opened(treegrafterJob(ID, 'succeeded'))

    expect(main().getByRole('heading', { level: 2, name: /^treegrafter$/i })).toBeVisible()
    const shown = main()
      .getByRole('heading', { name: /versions used/i })
      .closest('section')!
    expect(within(shown).getByText('API').nextSibling).toHaveTextContent(versions.api)
    expect(within(shown).getByText('Engine').nextSibling).toHaveTextContent(versions.engine)
    expect(within(shown).getByText('epa-ng').nextSibling).toHaveTextContent('0.3.8')
    expect(within(shown).getByText('treegrafter data').nextSibling).toHaveTextContent('PANTHER 19')
    expect(within(shown).queryByText(/hmmscore data|csnp data/i)).not.toBeInTheDocument()
  })
})

describe('a treegrafter job whose family the sequence could not be placed in', () => {
  it('keeps the family, score and E-value, says why, and shows nothing else', async () => {
    await opened(
      succeeded({
        ...HIT,
        panther_id: 'PTHR11034',
        node_id: null,
        graft_point: null,
        protein_class: null,
        go_terms: [],
      })
    )

    expect(row('PANTHER ID')).toHaveTextContent('PTHR11034')
    expect(row('Bit score')).toHaveTextContent('172.6')
    expect(row('E-value')).toHaveTextContent('5.7e-47')
    expect(main().getByText(/couldn.t be placed in its tree/i)).toBeInTheDocument()
    for (const term of ['Graft node', 'Graft point', 'Protein class', 'GO terms']) {
      expect(main().queryByText(term, { selector: 'dt' })).not.toBeInTheDocument()
    }
  })
})

describe('a treegrafter job with no hit', () => {
  it('says no PANTHER family matched, with no links', async () => {
    await opened(succeeded(null))

    expect(main().getByText(/no panther family matched/i)).toBeInTheDocument()
    expect(main().queryByRole('link', { name: /pantherdb\.org/i })).not.toBeInTheDocument()
  })
})

describe('a running treegrafter job', () => {
  it('shows no hit', async () => {
    await opened(treegrafterJob(ID, 'running'))

    expect(main().getByRole('status')).toHaveTextContent(/running/i)
    expect(main().queryByText('PTHR00000:SF1')).not.toBeInTheDocument()
    expect(main().queryByText(/no panther family matched/i)).not.toBeInTheDocument()
  })
})

describe('a treegrafter job past its time limit', () => {
  it('says it failed, with the detail and no hit, and not that the service is unreachable', async () => {
    await opened({
      ...treegrafterJob(ID, 'failed'),
      error: { ...jobError, title: 'Service Unavailable', status: 503, detail: TIME_LIMIT_DETAIL },
    })

    expect(main().getByRole('status')).toHaveTextContent(/failed/i)
    expect(main().getByText(TIME_LIMIT_DETAIL)).toBeInTheDocument()
    expect(main().queryByText('PTHR00000:SF1')).not.toBeInTheDocument()
    expect(main().queryByText(/can.t be reached/i)).not.toBeInTheDocument()
    expect(main().queryByText(/\b503\b/)).not.toBeInTheDocument()
  })
})

describe("a treegrafter job's next step", () => {
  it('links to an empty TreeGrafter form', async () => {
    const { user, router } = await opened(treegrafterJob(ID, 'running'))

    await user.click(main().getByRole('link', { name: /new treegrafter search/i }))

    expect(router.state.location.pathname).toBe('/treegrafter')
    expect(main().getByRole('textbox', { name: /protein sequence/i })).toHaveValue('')
  })
})
