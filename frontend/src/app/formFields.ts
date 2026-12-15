// Each form's boxes, by name. The form's draft uses them, and so does "Edit and resubmit"
// (features/jobs/keptInput.ts), which fills a form only from an input that has every box the
// form has now. A new box is added here. `panther` is the PANTHER release the form used, empty
// when it knew none and sent none, so an input kept before the release choice fills no form.

export const CSNP_FIELDS = ['sequence', 'substitutions', 'species'] as const

export const REFMAP_FIELDS = ['ids', 'organism', 'panther'] as const

export const HMMSCORE_FIELDS = ['sequence', 'panther'] as const

export const TREEGRAFTER_FIELDS = ['sequence', 'panther'] as const
