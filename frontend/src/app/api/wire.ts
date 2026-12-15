import type { components, paths } from '@/app/api/schema'

// The one module that knows the API's field names. Everything else in the app
// reads the shapes below; if the API renames a field, only this file changes.

type Schemas = components['schemas']

/**
 * A job as the API sends it: one member per service, tagged by `service`. Taken from GET
 * /jobs/{job_id}'s answer, so a service the API adds joins it when the types are regenerated, and
 * `fromWireJob` then fails `type-check` until it has a case for it.
 */
export type WireJob =
  paths['/api/v1/jobs/{job_id}']['get']['responses'][200]['content']['application/json']

/** The body of POST /jobs, one member per service. Nothing in it needs renaming. */
export type JobRequest = paths['/api/v1/jobs']['post']['requestBody']['content']['application/json']

export type JobStatus = Schemas['JobStatus']
export type JobService = WireJob['service']
export type ToolsResult = Schemas['ToolsResult']
export type CsnpInput = Schemas['CsnpInput']
export type CsnpResult = Schemas['CsnpResult']
/** A species cSNP scores against, as GET /csnp/species lists it. Nothing in it needs renaming. */
export type CsnpSpecies = Schemas['CsnpSpecies']
export type RefmapInput = Schemas['RefmapInput']
/** The organism mapped against, by its code, and one mapping per submitted ID, in order. */
export type RefmapResult = Schemas['RefmapResult']
/**
 * An organism refmap maps for, as GET /refmap/organisms lists it: its code, name and gene
 * counts. The form and the job page read only `code` and `name`, so nothing needs renaming.
 */
export type RefmapOrganism = Schemas['RefmapOrganism']
/** One submitted ID and its PANTHER ID; `panther_id` is null where the legacy said NOHIT. */
export type IdMapping = Schemas['IdMapping']
export type HmmscoreInput = Schemas['HmmscoreInput']
/** The best-scoring PANTHER HMM, or a null `hit`. Nothing in it needs renaming. */
export type HmmscoreResult = Schemas['HmmscoreResult']
/** A hit's PANTHER ID, name, E-value and bit score as `hmmscan` printed them, and its alignment. */
export type HmmHit = Schemas['HmmHit']
export type TreegrafterInput = Schemas['TreegrafterInput']
/** The best family's graft, or a null `hit`, and the annotation release's date. */
export type TreegrafterResult = Schemas['TreegrafterResult']
/** A graft: its family or subfamily, node, public ID, PAINT annotations, scores and coordinates. */
export type TreegrafterHit = Schemas['TreegrafterHit']
export type Problem = Schemas['Problem']
export type ValidationProblem = Schemas['ValidationProblem']
export type Versions = Schemas['Versions']

/** What every job has, whatever its service. Times are epoch milliseconds, null until reached. */
type JobBase = {
  id: string
  status: JobStatus
  createdAt: number
  startedAt: number | null
  finishedAt: number | null
  error: Problem | null
  versions: Versions
}

/** A job as the app uses it. Narrow by `service` to read its result. */
export type Job =
  | (JobBase & { service: 'tools'; result: ToolsResult | null })
  | (JobBase & { service: 'csnp'; result: CsnpResult | null })
  | (JobBase & { service: 'refmap'; result: RefmapResult | null })
  | (JobBase & { service: 'hmmscore'; result: HmmscoreResult | null })
  | (JobBase & { service: 'treegrafter'; result: TreegrafterResult | null })

// Epoch milliseconds rather than a Date: the store keeps only serializable values.
function toMillis(timestamp: string): number
function toMillis(timestamp: string | null): number | null
function toMillis(timestamp: string | null): number | null {
  return timestamp === null ? null : Date.parse(timestamp)
}

function fromWireBase(wire: WireJob): JobBase {
  return {
    id: wire.id,
    status: wire.status,
    createdAt: toMillis(wire.created_at),
    startedAt: toMillis(wire.started_at),
    finishedAt: toMillis(wire.finished_at),
    error: wire.error,
    versions: wire.versions,
  }
}

/**
 * The statuses this build knows. A `Record`, so a status added to the schema fails `type-check`
 * here until it's listed.
 */
const KNOWN_STATUSES: Record<JobStatus, true> = {
  queued: true,
  running: true,
  succeeded: true,
  failed: true,
}

function isKnownStatus(status: string): boolean {
  return Object.hasOwn(KNOWN_STATUSES, status)
}

/**
 * The job as the app uses it, or null for a job this build can't show: a `service` or `status`
 * it doesn't know, as an API newer than the site can send.
 */
export function fromWireJob(wire: WireJob): Job | null {
  if (!isKnownStatus(wire.status)) return null
  // One case per service, so each keeps its own result type.
  switch (wire.service) {
    case 'tools':
      return { ...fromWireBase(wire), service: wire.service, result: wire.result }
    case 'csnp':
      return { ...fromWireBase(wire), service: wire.service, result: wire.result }
    case 'refmap':
      return { ...fromWireBase(wire), service: wire.service, result: wire.result }
    case 'hmmscore':
      return { ...fromWireBase(wire), service: wire.service, result: wire.result }
    case 'treegrafter':
      return { ...fromWireBase(wire), service: wire.service, result: wire.result }
    default:
      return unknownService(wire)
  }
}

/**
 * Unreachable by type: a service added to WireJob makes `wire` not `never`, so `type-check` fails
 * at the call until `fromWireJob` has a case for it. Reachable at runtime, from an API newer than
 * this build.
 */
function unknownService(_wire: never): null {
  return null
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

/** Whether a response body is the API's 422 validation problem. */
export function isValidationProblem(value: unknown): value is ValidationProblem {
  return (
    isRecord(value) &&
    typeof value.status === 'number' &&
    Array.isArray(value.errors) &&
    value.errors.every(
      error => isRecord(error) && Array.isArray(error.loc) && typeof error.msg === 'string'
    )
  )
}

/**
 * A form's input with the PANTHER release it uses as `panther`, or without `panther` when the
 * form knows no release, so the job reads its service's default. The release comes from the
 * versions report, so it's one the API serves. The schema types `panther` as the releases this
 * build was generated with, which a release read at runtime can't be checked against, hence the
 * assertion.
 */
export function withRelease<Input extends { panther?: string }>(
  input: Omit<Input, 'panther'>,
  release: string
): Input {
  return (release === '' ? input : { ...input, panther: release }) as Input
}

/** One of the API's messages about an input field; `item` is the list index it names, if any. */
export type InputError = { msg: string; item: number | null }

/**
 * A 422's errors, by the input field each names. The API's `loc` for an input field is
 * `["body", <service>, "input", <field>, ...]`, with a list item's index after the field.
 * An error on anything else, such as a field not in `fields`, goes in `other`.
 */
export function inputErrors<Field extends string>(
  problem: ValidationProblem,
  service: JobService,
  fields: readonly Field[]
): { fields: Partial<Record<Field, InputError[]>>; other: string[] } {
  const byField: Partial<Record<Field, InputError[]>> = {}
  const other: string[] = []
  for (const { loc, msg } of problem.errors) {
    const [body, tag, input, field, item] = loc
    const known = fields.find(name => name === field)
    if (body !== 'body' || tag !== service || input !== 'input' || known === undefined) {
      other.push(msg)
      continue
    }
    const error = { msg, item: typeof item === 'number' ? item : null }
    byField[known] = [...(byField[known] ?? []), error]
  }
  return { fields: byField, other }
}
