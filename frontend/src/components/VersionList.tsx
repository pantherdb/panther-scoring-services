import type { components } from '@/app/api/schema'

type Versions = components['schemas']['Versions']

type Props = {
  versions: Versions
}

type DataVersion = components['schemas']['DataVersion']

/**
 * Each service's data as one entry, in the order the API reports them: its releases, such as
 * "PANTHER 19, PANTHER 20 (default)". The default is marked only beside another release.
 */
function dataEntries(data: readonly DataVersion[]) {
  const byService = new Map<string, DataVersion[]>()
  for (const entry of data)
    byService.set(entry.service, [...(byService.get(entry.service) ?? []), entry])
  return [...byService].map(([service, releases]) => ({
    label: `${service} data`,
    version: releases
      .map(({ panther, default: isDefault }) =>
        isDefault && releases.length > 1 ? `PANTHER ${panther} (default)` : `PANTHER ${panther}`
      )
      .join(', '),
  }))
}

// The API, the engine, each tool, then each service's data, in the order the API reports
// them. Shared by the footer (what the service runs now) and the job page (what a job ran
// with). A data version is the PANTHER release the API names, never one written here.
// The schema requires `tools` and `data`, but an older API, such as one mid-rollout, may
// leave either out; show what there is rather than fail the whole page.
export function VersionList({ versions }: Props) {
  const entries = [
    { label: 'API', version: versions.api },
    { label: 'Engine', version: versions.engine },
    ...(versions.tools ?? []).map(tool => ({ label: tool.name, version: tool.version })),
    ...dataEntries(versions.data ?? []),
  ]

  return (
    <dl className="flex flex-wrap gap-x-4 gap-y-1">
      {entries.map(({ label, version }) => (
        <div key={label} className="flex gap-1">
          <dt className="font-medium">{label}</dt>
          <dd className={version === null ? 'italic' : undefined}>{version ?? 'not available'}</dd>
        </div>
      ))}
    </dl>
  )
}
