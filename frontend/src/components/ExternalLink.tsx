import { IconExternalLink } from '@tabler/icons-react'
import type { ReactNode } from 'react'

type Props = {
  href: string
  /** Where it leads, such as "PTHR10000 on pantherdb.org"; the name adds that it opens a tab. */
  name: string
  children: ReactNode
}

// A link out of the app, from app/links.ts: in a new tab, with no reference back to this page,
// and an accessible name that says it opens a new tab.
export function ExternalLink({ href, name, children }: Props) {
  return (
    <a
      className="inline-flex items-center gap-1 font-mono text-primary-700 underline hover:no-underline"
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      aria-label={`${name} (opens in a new tab)`}
    >
      {children}
      <IconExternalLink size={14} aria-hidden="true" />
    </a>
  )
}
