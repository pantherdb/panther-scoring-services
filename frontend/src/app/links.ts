// The links out of the app, to pantherdb.org and AmiGO, from every result that shows a PANTHER
// family, a protein class or a GO term. Each ID is encoded in the URL. A link built here opens in
// a new tab, with rel="noopener noreferrer", and its accessible name says so.

/** pantherdb.org's page for a family or subfamily, as the legacy site linked to it. */
export function familyUrl(pantherId: string) {
  return `https://www.pantherdb.org/panther/family.do?clsAccession=${encodeURIComponent(pantherId)}`
}

/** pantherdb.org's page for a PANTHER protein class, such as `PC00052`. */
export function proteinClassUrl(classId: string) {
  return `https://www.pantherdb.org/panther/category.do?categoryAcc=${encodeURIComponent(classId)}`
}

/** AmiGO's page for a GO term, such as `GO:0005515`. */
export function goTermUrl(termId: string) {
  return `https://amigo.geneontology.org/amigo/term/${encodeURIComponent(termId)}`
}
