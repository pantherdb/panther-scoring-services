import { Alert, Button, Loader } from '@mantine/core'
import { Link, useParams } from 'react-router'

import { isUnreachable } from '@/app/api/errors'

import { JobDetails } from './JobDetails'
import { isNotFound, useJob } from './useJob'

// /jobs/:id. A new id remounts the page, so nothing of the previous job, its result or the page's
// own state, shows under the next job's address.
export function JobRoute() {
  const { id = '' } = useParams()
  return <JobPage key={id} id={id} />
}

type PageProps = {
  id: string
}

// One job's page. Shows one state: not found, unavailable, loading, can't be shown, or the job.
function JobPage({ id }: PageProps) {
  const { data: job, error, isError, refetch } = useJob(id)

  if (isError && isNotFound(error)) return <JobNotFound />
  // Fixed text only: the error's status and body could carry build details.
  if (isError) {
    return <JobUnavailable unreachable={isUnreachable(error)} onRetry={() => void refetch()} />
  }
  // Not isLoading: it's false while "Try again" refetches after an error.
  if (job === undefined) return <JobLoading />
  if (job === null) return <JobCantBeShown />
  return <JobDetails job={job} />
}

// A job whose service or status this build doesn't know. Fixed text: the unknown value is the
// API's, and stays off the screen.
function JobCantBeShown() {
  return (
    <section className="flex flex-col items-start gap-4">
      <h2 className="text-lg font-semibold">This job can’t be shown</h2>
      <p className="text-ink-muted">
        It may come from a newer version of the scoring service than this page. Reload the page to
        get the latest version of the site.
      </p>
      <Button onClick={() => window.location.reload()}>Reload the page</Button>
    </section>
  )
}

function JobNotFound() {
  return (
    <section className="flex flex-col items-start gap-4">
      <h2 className="text-lg font-semibold">Job not found</h2>
      <p className="text-ink-muted">
        There is no job at this address. The link may be wrong, or the job has expired: finished
        jobs are kept for a limited time.
      </p>
      <Button component={Link} to="/">
        Back to home
      </Button>
    </section>
  )
}

type UnavailableProps = {
  /** No answer from the API at all, as opposed to an error from it. */
  unreachable: boolean
  onRetry: () => void
}

function JobUnavailable({ unreachable, onRetry }: UnavailableProps) {
  return (
    <section className="flex flex-col items-start gap-4">
      <h2 className="text-lg font-semibold">Job unavailable</h2>
      {unreachable ? (
        <Alert title="The scoring service can’t be reached" className="w-full">
          Check your connection, then try again in a moment.
        </Alert>
      ) : (
        <Alert title="The job couldn’t be loaded" className="w-full">
          Try again in a moment.
        </Alert>
      )}
      <Button onClick={onRetry}>Try again</Button>
    </section>
  )
}

function JobLoading() {
  return (
    <div className="flex items-center gap-2 text-ink-muted">
      <Loader size="sm" />
      <p>Loading the job…</p>
    </div>
  )
}
