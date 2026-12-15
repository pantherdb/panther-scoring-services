import type { components } from '../../app/api/schema'

type RefmapOrganism = components['schemas']['RefmapOrganism']

// The mocked GET /api/v1/refmap/organisms bodies, by release: seven of the organisms refmap maps
// for in each, with their real codes, names and gene counts
// (engine/src/panther_engine/refmap/pins/<release>-organisms.json), in the engine's order, by long
// name. Six are in both releases. AJECA is in 19 only and ACAPH in 20 only, so the form's
// organism follows the release. `pusill` finds two, and `eco57` one of two E. coli strains. Also
// read by the @mock e2e spec, so keep to type imports and relative imports.
export const organismsByRelease: Readonly<Record<string, RefmapOrganism[]>> = {
  '19': [
    { code: 'ABRPR', name: 'Abrus precatorius', genes: 24653, genes_with_panther_id: 24474 },
    { code: 'AJECA', name: 'Ajellomyces capsulatus', genes: 9413, genes_with_panther_id: 6031 },
    { code: 'ARAVE', name: 'Araneus ventricosus', genes: 246021, genes_with_panther_id: 126890 },
    { code: 'ENDPU', name: 'Endocarpon pusillum', genes: 9228, genes_with_panther_id: 7665 },
    { code: 'ECO57', name: 'Escherichia coli O157:H7', genes: 5049, genes_with_panther_id: 3922 },
    { code: 'ECOK1', name: 'Escherichia coli O1:K1', genes: 4870, genes_with_panther_id: 3884 },
    { code: 'MICPC', name: 'Micromonas pusilla', genes: 10246, genes_with_panther_id: 8789 },
  ],
  '20': [
    { code: 'ABRPR', name: 'Abrus precatorius', genes: 24654, genes_with_panther_id: 24474 },
    { code: 'ACAPH', name: 'Acanthosepion pharaonis', genes: 51538, genes_with_panther_id: 37310 },
    { code: 'ARAVE', name: 'Araneus ventricosus', genes: 246042, genes_with_panther_id: 129882 },
    { code: 'ENDPU', name: 'Endocarpon pusillum', genes: 9228, genes_with_panther_id: 7678 },
    { code: 'ECO57', name: 'Escherichia coli O157:H7', genes: 5056, genes_with_panther_id: 3933 },
    { code: 'ECOK1', name: 'Escherichia coli O1:K1', genes: 4870, genes_with_panther_id: 3879 },
    { code: 'MICPC', name: 'Micromonas pusilla', genes: 10246, genes_with_panther_id: 8802 },
  ],
}

/** The default release's organisms, which the API lists without `?panther=`. */
export const organisms = organismsByRelease['19']
