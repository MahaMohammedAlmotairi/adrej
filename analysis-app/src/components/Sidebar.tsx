import { X } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { strings } from '../config/strings'
import { cn } from '../utils/cn'

interface SidebarProps {
  /** Main navigation items (SidebarItem elements). */
  children: ReactNode
  /** Items pinned to the bottom (SidebarItem elements). */
  footer?: ReactNode
  /** Mobile only: whether the drawer is open. */
  open: boolean
  onClose: () => void
  /** Where the app name links to. */
  homeHref: string
}

export function Sidebar({ children, footer, open, onClose, homeHref }: SidebarProps) {
  return (
    <>
      {open && (
        <div aria-hidden onClick={onClose} className="fixed inset-0 z-30 bg-overlay/50 md:hidden" />
      )}
      <aside
        className={cn(
          'fixed inset-y-0 start-0 z-40 flex w-64 flex-col bg-sidebar px-3 py-5 transition-transform',
          // Off-canvas on mobile: slide out past the start edge (right in RTL).
          !open && 'max-md:ltr:-translate-x-full max-md:rtl:translate-x-full',
        )}
      >
        <div className="mb-8 flex items-center justify-between px-3">
          <Link to={homeHref} onClick={onClose} className="rounded-lg focus-visible:outline-2 focus-visible:outline-primary">
            <p className="text-xl font-bold text-on-primary">{strings.appName}</p>
            <p className="text-xs text-sidebar-text">{strings.appTagline}</p>
          </Link>
          <button
            type="button"
            onClick={onClose}
            aria-label={strings.common.closeMenu}
            className="rounded-lg p-1 text-sidebar-text hover:text-on-primary md:hidden"
          >
            <X className="size-5" />
          </button>
        </div>
        <nav className="flex flex-1 flex-col justify-between gap-4">
          <ul className="flex flex-col gap-3">{children}</ul>
          {footer && <ul className="flex flex-col gap-1 border-t border-sidebar-hover pt-4">{footer}</ul>}
        </nav>
      </aside>
    </>
  )
}
