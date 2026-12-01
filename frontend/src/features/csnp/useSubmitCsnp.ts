import { type Dispatch, useState } from 'react'

import { inputErrors } from '@/app/api/wire'
import { type NotStarted, submitFailure } from '@/components/submitProblem'
import { keepInput, useOpenStartedJob, useStartJobMutation } from '@/features/jobs'

import { CSNP_FIELDS, type CsnpValues, type DraftAction, draftInput } from './draft'

/**
 * Starts a csnp job from the draft. A 202 keeps the input as typed, for "Edit and
 * resubmit", and opens the job's page if the user is still on the form; a 422's errors go to the
 * draft, on their fields; any other failure is the returned `failure`, which the form shows
 * with `SubmitAlert`'s `limited` set.
 */
export function useSubmitCsnp(dispatch: Dispatch<DraftAction>) {
  const [startJob, { isLoading }] = useStartJobMutation()
  const [failure, setFailure] = useState<NotStarted | null>(null)
  const startedHere = useOpenStartedJob()

  async function submit(values: CsnpValues) {
    setFailure(null)
    const open = startedHere()
    const input = draftInput(values)
    try {
      const id = await startJob({ service: 'csnp', input }).unwrap()
      keepInput(id, 'csnp', values)
      await open(id)
    } catch (error) {
      const failure = submitFailure('csnp', error)
      if (failure.problem === 'rejected') {
        dispatch({
          type: 'rejected',
          ...inputErrors(failure.validation, 'csnp', CSNP_FIELDS),
          sent: input.substitutions,
        })
        return
      }
      setFailure(failure)
    }
  }

  return { submit, isSubmitting: isLoading, failure }
}
