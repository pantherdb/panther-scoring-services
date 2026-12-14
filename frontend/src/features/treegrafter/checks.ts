import type { TREEGRAFTER_FIELDS } from '@/app/formFields'
import { checkSequence, TREEGRAFTER_SEQUENCE } from '@/components/sequence'

// The client's copy of scoring-input's treegrafter rules, so mistakes show before anything is
// sent. The rules are in components/sequence.ts, shared with HMM scoring's and cSNP's; the API
// checks again, and its 422s, such as a server's lower residue limit, are shown on the field.

export type TreegrafterField = (typeof TREEGRAFTER_FIELDS)[number]

/** The box's text, as typed, and the release the form used. */
export type TreegrafterValues = Record<TreegrafterField, string>

/** The sequence's errors, if any. */
export function checkTreegrafter({ sequence }: Pick<TreegrafterValues, 'sequence'>): string[] {
  return checkSequence(sequence, TREEGRAFTER_SEQUENCE)
}
