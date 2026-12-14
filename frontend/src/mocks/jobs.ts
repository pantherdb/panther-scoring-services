import type { JobService as Service, JobStatus, WireJob } from '@/app/api/wire'
import { csnpJob, hmmscoreJob, refmapJob, toolsJob, treegrafterJob } from '@/mocks/data/jobs'

/**
 * What a job was submitted with, and when: a refmap job maps `ids` against `organism`, and an
 * hmmscore job says it was created `createdAt`; other services ignore them. A refmap, hmmscore or
 * treegrafter job names the release `panther`, or its service's default when it's undefined.
 */
type Submitted = {
  ids: readonly string[]
  organism: string
  createdAt: string
  panther: string | undefined
}

// Each service's job body. A refmap job maps the IDs it was submitted with, against its organism.
// An hmmscore job gives the time it was created, since the job page checks it less often once
// it's 30 seconds old; the others keep the fixed times of src/mocks/data/jobs.ts. The jobs of the
// services with a release choice name the release they were sent.
const JOB_BODIES: Record<Service, (id: string, status: JobStatus, request: Submitted) => WireJob> =
  {
    tools: toolsJob,
    csnp: csnpJob,
    refmap: (id, status, { ids, organism, panther }) =>
      refmapJob(id, status, ids, organism, panther),
    hmmscore: (id, status, { createdAt, panther }) => hmmscoreJob(id, status, createdAt, panther),
    treegrafter: (id, status, { panther }) => treegrafterJob(id, status, panther),
  }

// The mocked API's jobs, by id, with their service, what a refmap job was submitted with, and
// how many times each has been polled. A job moves forward one status per poll: queued, then
// running, then succeeded.
const jobs = new Map<string, { service: Service; request: Submitted; polls: number }>()

const STATUS_BY_POLL = ['queued', 'running', 'succeeded'] as const

/**
 * A new queued job. `ids` and `organism` are what a refmap job maps, against ENDPU unless
 * given; other services ignore them. `panther` is the release the job was sent, if any.
 */
export function createJob(
  service: Service = 'tools',
  ids: readonly string[] = [],
  organism = 'ENDPU',
  { panther }: { panther?: string } = {}
): WireJob {
  const id = crypto.randomUUID()
  const request = { ids, organism, createdAt: new Date().toISOString(), panther }
  jobs.set(id, { service, request, polls: 0 })
  return JOB_BODIES[service](id, 'queued', request)
}

/** The job's next state, or undefined for an id no mocked job has. */
export function pollJob(id: string): WireJob | undefined {
  const job = jobs.get(id)
  if (job === undefined) return undefined
  const { service, request, polls } = job
  jobs.set(id, { service, request, polls: polls + 1 })
  return JOB_BODIES[service](
    id,
    STATUS_BY_POLL[Math.min(polls, STATUS_BY_POLL.length - 1)],
    request
  )
}

/** Forgets every mocked job. Vitest calls it after each test. */
export function resetJobs() {
  jobs.clear()
}
