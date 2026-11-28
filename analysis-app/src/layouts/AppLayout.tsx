import { BarChart3, ClipboardList, FilePlus2, FileText, History, Lightbulb, Menu, User } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { PreferenceToggles } from '../components/PreferenceToggles'
import { Sidebar, SIDEBAR_ID } from '../components/Sidebar'
import { SidebarGroup } from '../components/SidebarGroup'
import { SidebarItem } from '../components/SidebarItem'
import { ROUTES } from '../config/routes'
import { strings } from '../config/strings'
import { cn } from '../utils/cn'

/** Below this width (Tailwind's md) the sidebar is an overlay, closed by default. */
const MOBILE_QUERY = '(max-width: 767px)'
const STORAGE_KEY = 'adrej.sidebarOpen'

// localStorage can be missing or throw (private mode, blocked storage): the sidebar then simply starts open.
function readStoredOpen(): boolean {
  try {
    return window.localStorage.getItem(STORAGE_KEY) !== 'false'
  } catch {
    return true
  }
}

function storeOpen(open: boolean) {
  try {
    window.localStorage.setItem(STORAGE_KEY, String(open))
  } catch {
    // Not remembered; it still works for this visit.
  }
}

/** Whether the screen is below the mobile width; `onChange` runs when it crosses it. */
function useIsMobile(onChange: (isMobile: boolean) => void): boolean {
  const [isMobile, setIsMobile] = useState(() => window.matchMedia(MOBILE_QUERY).matches)
  const onChangeRef = useRef(onChange)
  useEffect(() => {
    onChangeRef.current = onChange
  })
  useEffect(() => {
    const query = window.matchMedia(MOBILE_QUERY)
    const listener = () => {
      setIsMobile(query.matches)
      onChangeRef.current(query.matches)
    }
    query.addEventListener('change', listener)
    return () => query.removeEventListener('change', listener)
  }, [])
  return isMobile
}

export function AppLayout() {
  const { pathname } = useLocation()
  // Desktop: the last state is remembered. Mobile: always starts closed and is never stored.
  const [desktopOpen, setDesktopOpen] = useState(readStoredOpen)
  const [mobileOpen, setMobileOpen] = useState(false)
  // Crossing the mobile width closes the overlay, so it is not open on the next small screen.
  const isMobile = useIsMobile(() => setMobileOpen(false))
  const open = isMobile ? mobileOpen : desktopOpen
  const toggleRef = useRef<HTMLButtonElement>(null)

  const toggle = () => {
    if (isMobile) {
      setMobileOpen((value) => !value)
    } else {
      setDesktopOpen((value) => {
        storeOpen(!value)
        return !value
      })
    }
  }

  const closeMobile = useCallback(() => {
    setMobileOpen(false)
    toggleRef.current?.focus()
  }, [])

  // Esc closes the mobile overlay.
  useEffect(() => {
    if (!isMobile || !mobileOpen) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') closeMobile()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [isMobile, mobileOpen, closeMobile])

  // Choosing a link closes the overlay on mobile; on desktop the sidebar stays as it is.
  const onNavigate = () => {
    if (isMobile) setMobileOpen(false)
  }

  // An analysis run page (/analysis/:id) belongs to "تحليل جديد", not to history.
  const onAnalysisRun = pathname.startsWith('/analysis/')

  const readinessItems = [
    { to: ROUTES.newAnalysis, icon: FilePlus2, label: strings.nav.newAnalysis, active: onAnalysisRun },
    { to: ROUTES.result, icon: BarChart3, label: strings.nav.result, active: pathname === ROUTES.result },
    { to: ROUTES.gaps, icon: ClipboardList, label: strings.nav.gaps, active: pathname === ROUTES.gaps },
    {
      to: ROUTES.recommendations,
      icon: Lightbulb,
      label: strings.nav.recommendations,
      active: pathname === ROUTES.recommendations,
    },
    {
      to: ROUTES.reportView,
      icon: FileText,
      label: strings.nav.report,
      // A report opened from a result or analysis page (/reports/:id) belongs here too.
      active: pathname === ROUTES.reportView || pathname.startsWith('/reports/'),
    },
  ]

  return (
    <div className="min-h-screen bg-page">
      {/* Always visible, at every width and whether the sidebar is open or closed. Not printed. */}
      <header className="sticky top-0 z-50 flex h-14 items-center gap-3 border-b border-header-border bg-header px-4 print:hidden">
        <button
          ref={toggleRef}
          type="button"
          onClick={toggle}
          aria-label={strings.common.toggleMenu}
          aria-expanded={open}
          aria-controls={SIDEBAR_ID}
          className="rounded-lg p-1.5 text-text hover:bg-page focus-visible:outline-2 focus-visible:outline-primary"
        >
          <Menu aria-hidden className="size-5" />
        </button>
        <span className="font-semibold text-heading">{strings.appName}</span>
        <PreferenceToggles className="ms-auto" />
      </header>

      <Sidebar open={open} overlay={isMobile} onClose={closeMobile} homeHref={ROUTES.home} onNavigate={onNavigate}
        footer={
          <SidebarItem
            to={ROUTES.profile}
            icon={User}
            label={strings.nav.profile}
            active={pathname === ROUTES.profile}
            onNavigate={onNavigate}
          />
        }
      >
        <SidebarGroup label={strings.nav.readinessGroup} active={readinessItems.some((item) => item.active)}>
          {readinessItems.map((item) => (
            <SidebarItem key={item.to} {...item} onNavigate={onNavigate} />
          ))}
        </SidebarGroup>
        <SidebarItem
          to={ROUTES.history}
          icon={History}
          label={strings.nav.history}
          active={pathname === ROUTES.history}
          onNavigate={onNavigate}
        />
      </Sidebar>

      {/* The content takes the full width when the sidebar is closed (and always on mobile, where it overlays). */}
      <main
        className={cn(
          'transition-[margin] duration-300 ease-out motion-reduce:transition-none print:ms-0',
          open && !isMobile ? 'ms-64' : 'ms-0',
        )}
      >
        {/* Wider when the sidebar is closed, so the content (and the charts) use the freed space; paragraphs stay
            at most 70ch (results.css). */}
        <div
          className={cn(
            'mx-auto px-4 py-6 transition-[max-width] duration-300 ease-out motion-reduce:transition-none md:px-8 md:py-10',
            open && !isMobile ? 'max-w-5xl' : 'max-w-7xl',
          )}
        >
          <Outlet />
        </div>
      </main>
    </div>
  )
}
