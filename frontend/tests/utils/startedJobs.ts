import { act } from '@testing-library/react'

import { api } from '@/app/api/api'
import type { AppStore } from '@/app/store'

/**
 * Waits until every job being started has been answered and the page has acted on the answer,
 * and gives the started jobs' ids. Call it while a start is in flight, after its request has
 * gone out. A test can then check that nothing happened, such as no job page opening, without
 * a fixed wait that a slow run could outlast.
 */
export async function startedJobs(store: AppStore): Promise<string[]> {
  const running = store.dispatch(api.util.getRunningMutationsThunk())
  if (running.length === 0) throw new Error('no job is being started')
  const results = await Promise.all(running)
  // A macrotask, so the submit handler's continuation, and any navigation, run before it ends.
  await act(() => new Promise(resolve => setTimeout(resolve, 0)))
  return results.flatMap(result =>
    'data' in result && typeof result.data === 'string' ? [result.data] : []
  )
}
