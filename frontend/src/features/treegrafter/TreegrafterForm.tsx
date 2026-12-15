import { Alert, Button, Textarea } from '@mantine/core'
import { type FormEvent, useState } from 'react'

import { service } from '@/app/services'
import { APOE_SEQUENCE } from '@/components/apoe'
import { ReleaseField } from '@/components/ReleaseField'
import { SubmitAlert } from '@/components/SubmitAlert'
import { FilledFromJob, useEditedInput } from '@/features/jobs'
import { sentRelease, useServiceReleases } from '@/features/versions'

import { checkTreegrafter } from './checks'
import { type Rejection, useSubmitTreegrafter } from './useSubmitTreegrafter'

/** What's wrong with the input: the sequence's messages, and those on no field of the form. */
type Errors = { sequence: string[]; form: string[] }

const NO_ERRORS: Errors = { sequence: [], form: [] }

// The TreeGrafter form: the release, one box, the example, and submitting. Little to hold, so
// the draft is plain state. The client checks run first; the API's errors then land on the same
// box.
export function TreegrafterForm() {
  // From "Edit and resubmit", the earlier job's input, which the hook reads once, on mount. The
  // page remounts the form when it's opened again, so a new visit starts from its own state.
  const edited = useEditedInput('treegrafter')
  const [sequence, setSequence] = useState(edited?.sequence ?? '')
  // The release picked, or the earlier job's. The release sent is derived from the versions
  // report: the picked one if the service lists it, otherwise its default, or none while the
  // report is unknown, so the form works without it.
  const releases = useServiceReleases('treegrafter')
  const [picked, setPicked] = useState(edited?.panther ?? '')
  const release = sentRelease(releases, picked)
  const [filledFromJob, setFilledFromJob] = useState(edited !== undefined)
  const [errors, setErrors] = useState<Errors>(NO_ERRORS)
  const { submit, isSubmitting, failure, clearFailure } = useSubmitTreegrafter(
    ({ sequence, other }: Rejection) => setErrors({ sequence, form: other })
  )

  // Whatever was said about the last input, the API's alert included, no longer applies.
  function edit(text: string) {
    setSequence(text)
    setErrors(NO_ERRORS)
    clearFailure()
  }

  // A message about the last release, the API's alert included, no longer applies.
  function chooseRelease(next: string) {
    setPicked(next)
    setErrors(({ sequence }) => ({ sequence, form: [] }))
    clearFailure()
  }

  function fillWithExample() {
    edit(APOE_SEQUENCE)
    setFilledFromJob(false)
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const found = checkTreegrafter({ sequence })
    setErrors({ sequence: found, form: [] })
    // Nothing is sent when a check fails, so an earlier answer from the API mustn't stay beside
    // its message.
    clearFailure()
    if (found.length === 0) void submit({ sequence, panther: release })
  }

  return (
    <form noValidate onSubmit={onSubmit} className="flex flex-col gap-4">
      {filledFromJob && <FilledFromJob />}
      <div>
        <Button variant="subtle" onClick={fillWithExample} disabled={isSubmitting}>
          Use an example
        </Button>
      </div>
      {releases && (
        <ReleaseField
          releases={releases.releases}
          defaultRelease={releases.default}
          value={release}
          onChange={chooseRelease}
          disabled={isSubmitting}
        />
      )}
      <Textarea
        label="Protein sequence"
        description="Plain residues, or FASTA with one header line. One protein."
        rows={8}
        resize="vertical"
        spellCheck={false}
        classNames={{ input: 'font-mono' }}
        value={sequence}
        // Read-only while a request is in flight, so its answer is about what the box holds: a 422
        // on an edited sequence would be about text no longer there.
        readOnly={isSubmitting}
        onChange={event => edit(event.currentTarget.value)}
        error={errors.sequence.length > 0 ? errors.sequence.join(' ') : undefined}
      />
      {errors.form.length > 0 && (
        <Alert title="Some of the input wasn’t accepted">
          <ul className="flex flex-col gap-1">
            {errors.form.map(message => (
              <li key={message}>{message}</li>
            ))}
          </ul>
        </Alert>
      )}
      <SubmitAlert failure={failure} title={service('treegrafter').title} />
      <div>
        <Button type="submit" loading={isSubmitting} disabled={isSubmitting}>
          Graft sequence
        </Button>
      </div>
    </form>
  )
}
