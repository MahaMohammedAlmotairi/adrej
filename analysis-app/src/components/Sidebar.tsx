import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { strings } from '../config/strings'
import { cn } from '../utils/cn'

/** The sidebar's id, for the toggle button's aria-controls. */
export const SIDEBAR_ID = 'app-sidebar'

interface SidebarProps {
  /** Main navigation items (SidebarItem elements). */
  children: ReactNode
  /** Items pinned to the bottom (SidebarItem elements). */
  footer?: ReactNode
  open: boolean
  /** Mobile: the sidebar overlays the content with a dimmed backdrop. Desktop: it sits beside the content. */
  overlay: boolean
  /** Closes the overlay (backdrop click). */
  onClose: () => void
  /** Called when a link is chosen (the layout closes the overlay on mobile). */
  onNavigate: () => void
  /** Where the app name links to. */
  homeHref: string
}

/**
 * The navigation sidebar under the top header. When closed it slides out completely; `inert` then keeps its links
 * out of the keyboard order. Never printed.
 */
export function Sidebar({ children, footer, open, overlay, onClose, onNavigate, homeHref }: SidebarProps) {
  return (
    <>
      {overlay && open && (
        <div aria-hidden onClick={onClose} className="fixed inset-x-0 top-14 bottom-0 z-30 bg-overlay/50 print:hidden" />
      )}
      <aside
        id={SIDEBAR_ID}
        aria-label={strings.nav.readinessGroup}
        inert={!open}
        className={cn(
          'fixed start-0 top-14 bottom-0 z-40 flex w-64 flex-col overflow-y-auto bg-sidebar px-3 py-5',
          // The inner edge (next to the content) as a 1px inset shadow, not a border: a border would take 1px of the
          // fixed width and move the contents. Invisible in light (sidebar-edge = sidebar), visible in dark.
          'ltr:shadow-[inset_-1px_0_0_var(--color-sidebar-edge)] rtl:shadow-[inset_1px_0_0_var(--color-sidebar-edge)]',
          'transition-transform duration-300 ease-out motion-reduce:transition-none print:hidden',
          // Slides out past the start edge (right in RTL).
          !open && 'ltr:-translate-x-full rtl:translate-x-full',
        )}
      >
        <div className="mb-8 px-3">
          <Link
            to={homeHref}
            onClick={onNavigate}
            className="rounded-lg focus-visible:outline-2 focus-visible:outline-primary"
          >
            <p className="text-xl font-bold text-on-dark">{strings.appName}</p>
            <p className="text-xs text-sidebar-text">{strings.appTagline}</p>
          </Link>
        </div>
        <nav className="flex flex-1 flex-col justify-between gap-4">
          <ul className="flex flex-col gap-3">{children}</ul>
          {footer && <ul className="flex flex-col gap-1 border-t border-sidebar-hover pt-4">{footer}</ul>}
        </nav>
      </aside>
    </>
  )
}
