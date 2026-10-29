import { useId, type ReactNode } from 'react'
import { cn } from '../utils/cn'

interface SidebarGroupProps {
  /** Non-clickable section title. */
  label: string
  /** True when one of the group's items is the current page. */
  active: boolean
  /** SidebarItem elements. */
  children: ReactNode
}

/** An always-expanded group of sidebar items under a small title. */
export function SidebarGroup({ label, active, children }: SidebarGroupProps) {
  const labelId = useId()
  return (
    <li className="flex flex-col gap-1">
      <p
        id={labelId}
        className={cn(
          'rounded-md px-3 py-1 text-xs font-semibold transition-colors',
          active ? 'bg-primary/15 text-on-primary' : 'text-sidebar-muted',
        )}
      >
        {label}
      </p>
      <ul aria-labelledby={labelId} className="ms-3 flex flex-col gap-1 border-s border-sidebar-hover ps-2">
        {children}
      </ul>
    </li>
  )
}
