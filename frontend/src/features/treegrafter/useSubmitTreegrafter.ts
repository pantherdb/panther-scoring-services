import { useState } from 'react'

import { TREEGRAFTER_FIELDS } from '@/app/formFields'
import { type TreegrafterInput, inputErrors, withRelease } from '@/app/api/wire'
import { type NotStarted, submitFailure } from '@/components/submitProblem'
import { keepInput, useOpenStartedJob, useStartJobMutation } from '@/features/jobs'

import type { TreegrafterValues } from './checks'

/** A 422's messages: those on the sequence, and the rest, the release's included. */
export type Rejection = { sequence: string[]; other: string[] }

/**
 * Starts a treegrafter job from the box as typed; the API normalises it. A 202 keeps the input,
 * for "Edit and resubmit", and opens the job's page if the user is still on the form; a 422's messages go to `onRejected`; any
 * other failure is the returned `failure`.
 */
export function useSubmitTreegrafter(onRejected: (rejection: Rejection) => void) {
  const [startJob, { isLoading }] = useStartJobMutation()
  const [failure, setFailure] = useState<NotStarted | null>(null)
  const startedHere = useOpenStartedJob()

  async function submit(values: TreegrafterValues) {
    setFailure(null)
    const open = startedHere()
    try {
      const id = await startJob({
        service: 'treegrafter',
        input: withRelease<TreegrafterInput>({ sequence: values.sequence }, values.panther),
      }).unwrap()
      keepInput(id, 'treegrafter', values)
      await open(id)
    } catch (error) {
      const failure = submitFailure('treegrafter', error)
      if (failure.problem === 'rejected') {
        const { fields, other } = inputErrors(failure.validation, 'treegrafter', TREEGRAFTER_FIELDS)
        // The release has no box of its own to show a message on, so its go with the rest.
        onRejected({
          sequence: (fields.sequence ?? []).map(({ msg }) => msg),
          other: [...(fields.panther ?? []).map(({ msg }) => msg), ...other],
        })
        return
      }
      setFailure(failure)
    }
  }

  /** Hides the last failure, once what it was about has changed or another check has failed. */
  function clearFailure() {
    setFailure(null)
  }

  return { submit, isSubmitting: isLoading, failure, clearFailure }
}
