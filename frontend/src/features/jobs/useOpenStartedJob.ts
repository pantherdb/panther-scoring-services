import { useEffect, useRef } from 'react'
import { useLocation, useNavigate } from 'react-router'

/**
 * Opens a started job's page, but only from where it was started. Call the returned function when
 * the submit starts; it gives `open(id)` for when the API has accepted the job, which navigates to
 * `/jobs/<id>` only if the user is still at the location the submit started from. A user who has
 * gone elsewhere meanwhile stays there; the job still runs.
 *
 * The location's key is kept in a ref while the page is mounted, and cleared when it unmounts:
 * leaving a page unmounts it without rendering it again with the new location, so the key alone
 * would still name the old one. Under StrictMode the effect runs, cleans up and runs again, and
 * ends with the key set. Following the page's own link changes the key, and counts as leaving.
 */
export function useOpenStartedJob() {
  const { key } = useLocation()
  const navigate = useNavigate()
  const here = useRef<string | null>(null)

  useEffect(() => {
    here.current = key
    return () => {
      here.current = null
    }
  }, [key])

  return function startedHere() {
    const from = here.current
    return async function open(id: string) {
      if (from !== null && here.current === from) await navigate(`/jobs/${id}`)
    }
  }
}
