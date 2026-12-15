import { SegmentedControl } from '@mantine/core'
import { useId } from 'react'

type Props = {
  /** The service's releases, newest first, as the versions report lists them. */
  releases: readonly string[]
  /** The one a request that names none reads, marked as the default. */
  defaultRelease: string
  /** The release the form uses. */
  value: string
  onChange: (release: string) => void
  disabled?: boolean
}

// The choice of PANTHER release on the refmap, HMM scoring and TreeGrafter forms: a radio group,
// labelled, newest first, and usable from the keyboard. Nothing is shown for one release, since
// there's nothing to choose (openspec add-panther-20, scoring-ui).
export function ReleaseField({ releases, defaultRelease, value, onChange, disabled }: Props) {
  const labelId = useId()
  if (releases.length < 2) return null
  return (
    <div className="flex flex-col items-start gap-1">
      <span id={labelId} className="text-sm font-medium">
        PANTHER release
      </span>
      <SegmentedControl
        aria-labelledby={labelId}
        data={releases.map(release => ({
          value: release,
          label: release === defaultRelease ? `PANTHER ${release} (default)` : `PANTHER ${release}`,
        }))}
        value={value}
        onChange={onChange}
        disabled={disabled}
      />
    </div>
  )
}
