import { REFMAP_FIELDS } from '@/app/formFields'
import { type InputError, type RefmapInput, withRelease } from '@/app/api/wire'

import { example } from './example'
import { shownId, type SplitIds } from './ids'

// The refmap form's draft: what's in each box, the release picked, and what's wrong with them. A
// reducer, as cSNP's is: editing a box clears what was said about it, and a file read fills a box.
// The organism follows the release: when the organism list of another release arrives, an
// organism it lacks is cleared, with a note.

export { REFMAP_FIELDS }
export type RefmapField = (typeof REFMAP_FIELDS)[number]

/** Each box's text, as typed, and the release picked: empty for none. */
export type RefmapValues = Record<RefmapField, string>

export type DraftErrors = {
  /** Each field's messages; a field with none is left out. */
  fields: Partial<Record<RefmapField, string[]>>
  /** Messages that belong to no field of the form. */
  form: string[]
}

export type Draft = {
  values: RefmapValues
  errors: DraftErrors
  /** Filled in by "Edit and resubmit", until the example replaces it. */
  filledFromJob: boolean
  /**
   * The organism list the organism was last checked against, by the release it was fetched for,
   * empty for the default's; undefined until a list has loaded.
   */
  listedFor?: string
}

export type DraftAction =
  | { type: 'edited'; field: RefmapField; value: string }
  | { type: 'releaseChosen'; release: string }
  /**
   * The organism list fetched for `list`, empty for the default's, has loaded: `codes` are its
   * organisms. `release` is the one the form sends, to name, empty when none is known.
   */
  | { type: 'organismsListed'; list: string; release: string; codes: ReadonlySet<string> }
  | { type: 'exampleUsed' }
  | { type: 'fileRefused'; message: string }
  | { type: 'checked'; fields: DraftErrors['fields'] }
  | {
      type: 'rejected'
      fields: Partial<Record<RefmapField, InputError[]>>
      other: string[]
      /** The IDs as sent, with their lines, to name the one an error is about. */
      sent: SplitIds
    }

const NO_ERRORS: DraftErrors = { fields: {}, form: [] }

// No organism to start with: the API has no default, so that a list is never mapped against
// an organism nobody chose.
export const initialDraft: Draft = {
  values: { ids: '', organism: '', panther: '' },
  errors: NO_ERRORS,
  filledFromJob: false,
}

const number = new Intl.NumberFormat('en-US')

// An API message about one ID names it by its place, counted from 1, its line and the ID as
// sent, from the client's own copy: the API never echoes one.
function messageOf(field: RefmapField, { msg, item }: InputError, sent: SplitIds) {
  if (field !== 'ids' || item === null) return msg
  const id = sent.ids[item]
  const line = sent.lines[item]
  const place = number.format(item + 1)
  return id === undefined || line === undefined
    ? `ID ${place}: ${msg}`
    : `ID ${place} (${shownId(id)}, line ${number.format(line)}): ${msg}`
}

export function draftReducer(draft: Draft, action: DraftAction): Draft {
  switch (action.type) {
    case 'edited': {
      const { [action.field]: _cleared, ...fields } = draft.errors.fields
      return {
        ...draft,
        values: { ...draft.values, [action.field]: action.value },
        errors: { fields, form: [] },
      }
    }
    case 'releaseChosen': {
      // What was said about the last release, the API's messages on no field, no longer applies.
      const { panther: _cleared, ...fields } = draft.errors.fields
      return {
        ...draft,
        values: { ...draft.values, panther: action.release },
        errors: { fields, form: [] },
      }
    }
    case 'organismsListed': {
      const listed = { ...draft, listedFor: action.list }
      const organism = draft.values.organism.trim()
      // Only when another release's list arrives: an organism the first list lacks, such as an
      // earlier job's, is left for the checks to report, as it was before the release choice.
      if (draft.listedFor === undefined || organism === '' || action.codes.has(organism)) {
        return listed
      }
      const release = action.release === '' ? 'this release' : `PANTHER ${action.release}`
      return {
        ...listed,
        values: { ...draft.values, organism: '' },
        errors: {
          fields: {
            ...draft.errors.fields,
            organism: [`${organism} isn’t in ${release}. Choose an organism from its list.`],
          },
          form: draft.errors.form,
        },
      }
    }
    case 'exampleUsed':
      return {
        ...draft,
        values: { ...example, panther: draft.values.panther },
        errors: NO_ERRORS,
        filledFromJob: false,
      }
    case 'fileRefused':
      return {
        ...draft,
        errors: { fields: { ...draft.errors.fields, ids: [action.message] }, form: [] },
      }
    case 'checked':
      return { ...draft, errors: { fields: action.fields, form: [] } }
    case 'rejected': {
      const fields: DraftErrors['fields'] = {}
      for (const field of REFMAP_FIELDS) {
        const errors = action.fields[field]
        if (errors) fields[field] = errors.map(error => messageOf(field, error, action.sent))
      }
      // The release has no box of its own to show a message on, so its go with the rest.
      const { panther = [], ...shown } = fields
      return { ...draft, errors: { fields: shown, form: [...panther, ...action.other] } }
    }
  }
}

/**
 * The draft a form starts from: the earlier job's input as typed, from "Edit and resubmit",
 * already checked to have every box (features/jobs/keptInput.ts); otherwise empty.
 */
export function startingDraft(kept: RefmapValues | undefined): Draft {
  return kept ? { values: kept, errors: NO_ERRORS, filledFromJob: true } : initialDraft
}

/** The request's input: the organism trimmed, the IDs as split, and the release, if any. */
export function draftInput(values: RefmapValues, split: SplitIds): RefmapInput {
  return withRelease<RefmapInput>(
    { organism: values.organism.trim(), ids: split.ids },
    values.panther
  )
}
