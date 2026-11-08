import type { LucideIcon } from 'lucide-react'
import { Link } from 'react-router-dom'
import { cn } from '../utils/cn'

interface SidebarItemProps {
  to: string
  icon: LucideIcon
  label: string
  active: boolean
  onNavigate?: () => void
}

export function SidebarItem({ to, icon: Icon, label, active, onNavigate }: SidebarItemProps) {
  return (
    <li>
      <Link
        to={to}
        onClick={onNavigate}
        aria-current={active ? 'page' : undefined}
        className={cn(
          'flex h-10 items-center gap-3 rounded-lg px-3 text-sm font-medium transition-colors',
          'focus-visible:outline-2 focus-visible:outline-primary',
          active ? 'bg-primary text-on-primary' : 'text-sidebar-text hover:bg-sidebar-hover hover:text-on-primary',
        )}
      >
        <Icon aria-hidden className="size-5 shrink-0" />
        {label}
      </Link>
    </li>
  )
}
