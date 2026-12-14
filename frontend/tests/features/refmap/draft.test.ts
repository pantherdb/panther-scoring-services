import { describe, expect, it } from 'vitest'

import {
  type Draft,
  draftInput,
  draftReducer,
  initialDraft,
  startingDraft,
} from '@/features/refmap/draft'
import { example } from '@/features/refmap/example'
import { splitIds } from '@/features/refmap/ids'

const withErrors: Draft = {
  values: { ids: 'P04217', organism: 'endpu', panther: '' },
  errors: { fields: { ids: ['Bad ID.'], organism: ['Bad organism.'] }, form: ['Other.'] },
  filledFromJob: false,
}

describe('the refmap draft', () => {
  it('starts with no IDs, no organism and no release picked', () => {
    expect(initialDraft.values).toEqual({ ids: '', organism: '', panther: '' })
    expect(initialDraft.errors).toEqual({ fields: {}, form: [] })
  })

  it("clears an edited field's errors and the form's, and keeps the other field's", () => {
    const draft = draftReducer(withErrors, { type: 'edited', field: 'organism', value: 'ENDPU' })

    expect(draft.values).toEqual({ ids: 'P04217', organism: 'ENDPU', panther: '' })
    expect(draft.errors).toEqual({ fields: { ids: ['Bad ID.'] }, form: [] })
  })

  it('fills both fields with the example, keeps the release, and clears every error', () => {
    const draft = draftReducer(
      { ...withErrors, values: { ...withErrors.values, panther: '20' } },
      { type: 'exampleUsed' }
    )

    expect(draft.values).toEqual({ ...example, panther: '20' })
    expect(draft.values.organism).toBe('ENDPU')
    expect(splitIds(draft.values.ids).ids).toEqual([
      'U1G4Q5',
      'U1GCA1',
      'U1HRR6',
      'U1GLV9',
      'U1GJ40',
      'U1HQ27',
    ])
    expect(draft.errors).toEqual({ fields: {}, form: [] })
  })

  it("puts a refused file's message on the IDs, and keeps the box's text", () => {
    const draft = draftReducer(withErrors, { type: 'fileRefused', message: 'Too large.' })

    expect(draft.values).toEqual(withErrors.values)
    expect(draft.errors).toEqual({
      fields: { ids: ['Too large.'], organism: ['Bad organism.'] },
      form: [],
    })
  })

  it("replaces every error with the checks' findings", () => {
    const draft = draftReducer(withErrors, { type: 'checked', fields: { organism: ['Again.'] } })

    expect(draft.errors).toEqual({ fields: { organism: ['Again.'] }, form: [] })
  })

  it("words the API's errors, naming an ID by its place, line and as sent", () => {
    const sent = splitIds('P04217\n\nP01023 P02649')

    const draft = draftReducer(initialDraft, {
      type: 'rejected',
      fields: {
        ids: [
          { msg: 'Refused.', item: 2 },
          { msg: 'Whole list.', item: null },
          { msg: 'Unknown.', item: 7 },
        ],
        organism: [{ msg: 'Bad organism.', item: null }],
      },
      other: ['Extra input.'],
      sent,
    })

    expect(draft.errors).toEqual({
      fields: {
        ids: ['ID 3 (P02649, line 3): Refused.', 'Whole list.', 'ID 8: Unknown.'],
        organism: ['Bad organism.'],
      },
      form: ['Extra input.'],
    })
  })

  it('sends the organism trimmed and the IDs as split', () => {
    const values = { ids: 'P04217, p04217\tvalue', organism: ' ENDPU ', panther: '' }

    expect(draftInput(values, splitIds(values.ids))).toEqual({
      organism: 'ENDPU',
      ids: ['P04217', 'p04217'],
    })
  })
})

describe('the release', () => {
  const chosen = (draft: Draft, release: string) =>
    draftReducer(draft, { type: 'releaseChosen', release })
  const listed = (draft: Draft, release: string, codes: string[], list = release) =>
    draftReducer(draft, { type: 'organismsListed', list, release, codes: new Set(codes) })
  const endpu: Draft = {
    ...initialDraft,
    values: { ids: 'U1G4Q5', organism: 'ENDPU', panther: '' },
  }

  it("is picked, clearing the form's messages and the release's, and keeping the fields'", () => {
    const draft = chosen(
      {
        ...withErrors,
        errors: {
          fields: { ...withErrors.errors.fields, panther: ['Old release.'] },
          form: ['Other.'],
        },
      },
      '20'
    )

    expect(draft.values.panther).toBe('20')
    expect(draft.errors).toEqual({
      fields: { ids: ['Bad ID.'], organism: ['Bad organism.'] },
      form: [],
    })
  })

  it('leaves the organism alone on the first list, even one the list lacks, for the checks', () => {
    const draft = listed(endpu, '19', ['ABRPR'])

    expect(draft.values.organism).toBe('ENDPU')
    expect(draft.errors).toEqual({ fields: {}, form: [] })
    expect(draft.listedFor).toBe('19')
  })

  it("keeps an organism the next release's list has", () => {
    const draft = listed(listed(endpu, '19', ['ENDPU']), '20', ['ENDPU', 'ACAPH'])

    expect(draft.values.organism).toBe('ENDPU')
    expect(draft.errors).toEqual({ fields: {}, form: [] })
    expect(draft.listedFor).toBe('20')
  })

  it("clears an organism the next release's list lacks, and says so", () => {
    const ajeca = { ...endpu, values: { ...endpu.values, organism: 'AJECA' } }

    const draft = listed(listed(ajeca, '19', ['AJECA', 'ENDPU']), '20', ['ENDPU', 'ACAPH'])

    expect(draft.values).toEqual({ ids: 'U1G4Q5', organism: '', panther: '' })
    expect(draft.errors.fields).toEqual({
      organism: ['AJECA isn’t in PANTHER 20. Choose an organism from its list.'],
    })
  })

  it('notes the list by the release it was fetched for, empty for the default’s', () => {
    const draft = listed(listed(endpu, '', ['ENDPU']), '20', ['ENDPU'])

    expect(listed(endpu, '19', ['ENDPU'], '').listedFor).toBe('')
    expect(draft.listedFor).toBe('20')
  })

  it('names the release sent when the default’s list lacks the organism', () => {
    const ajeca = { ...endpu, values: { ...endpu.values, organism: 'AJECA' }, listedFor: '20' }

    expect(listed(ajeca, '19', ['ENDPU'], '').errors.fields.organism).toEqual([
      'AJECA isn’t in PANTHER 19. Choose an organism from its list.',
    ])
  })

  it('names no release when none is known', () => {
    const ajeca = { ...endpu, values: { ...endpu.values, organism: 'AJECA' }, listedFor: '19' }

    expect(listed(ajeca, '', ['ENDPU']).errors.fields.organism).toEqual([
      'AJECA isn’t in this release. Choose an organism from its list.',
    ])
  })

  it("puts the API's messages on the release with the form's, since it has no box", () => {
    const draft = draftReducer(initialDraft, {
      type: 'rejected',
      fields: {
        panther: [
          { msg: 'The PANTHER release must be one that refmap serves: 19 or 20.', item: null },
        ],
      },
      other: ['Other.'],
      sent: splitIds(''),
    })

    expect(draft.errors).toEqual({
      fields: {},
      form: ['The PANTHER release must be one that refmap serves: 19 or 20.', 'Other.'],
    })
  })

  it('is sent when the form has one, and left out when it has none', () => {
    const values = { ids: 'P04217', organism: 'ENDPU', panther: '20' }

    expect(draftInput(values, splitIds(values.ids))).toEqual({
      organism: 'ENDPU',
      ids: ['P04217'],
      panther: '20',
    })
    expect(draftInput({ ...values, panther: '' }, splitIds(values.ids))).not.toHaveProperty(
      'panther'
    )
  })
})

describe('the starting draft', () => {
  const kept = { ids: 'P04217\nQ9H2F3', organism: 'ARAVE', panther: '19' }

  it('starts from a kept input, as typed, and says it was filled from a job', () => {
    expect(startingDraft(kept)).toEqual({
      values: kept,
      errors: { fields: {}, form: [] },
      filledFromJob: true,
    })
  })

  it('starts empty without one', () => {
    expect(startingDraft(undefined)).toBe(initialDraft)
  })

  it('is no longer filled from the job once the example replaces it', () => {
    const next = draftReducer(startingDraft(kept), { type: 'exampleUsed' })

    expect(next.values).toEqual({ ...example, panther: '19' })
    expect(next.filledFromJob).toBe(false)
  })
})
