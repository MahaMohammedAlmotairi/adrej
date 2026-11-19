import { BarChart3, ClipboardList, FilePlus2, FileText, History, Lightbulb, Menu, Settings, User } from 'lucide-react'
import { useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { Sidebar } from '../components/Sidebar'
import { SidebarGroup } from '../components/SidebarGroup'
import { SidebarItem } from '../components/SidebarItem'
import { ROUTES } from '../config/routes'
import { strings } from '../config/strings'

export function AppLayout() {
  const [menuOpen, setMenuOpen] = useState(false)
  const { pathname } = useLocation()
  const closeMenu = () => setMenuOpen(false)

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

  const bottomItems = [
    { to: ROUTES.profile, icon: User, label: strings.nav.profile, active: pathname === ROUTES.profile },
    { to: ROUTES.settings, icon: Settings, label: strings.nav.settings, active: pathname === ROUTES.settings },
  ]

  return (
    <div className="min-h-screen bg-page">
      <Sidebar
        open={menuOpen}
        onClose={closeMenu}
        homeHref={ROUTES.home}
        footer={bottomItems.map((item) => (
          <SidebarItem key={item.to} {...item} onNavigate={closeMenu} />
        ))}
      >
        <SidebarGroup label={strings.nav.readinessGroup} active={readinessItems.some((item) => item.active)}>
          {readinessItems.map((item) => (
            <SidebarItem key={item.to} {...item} onNavigate={closeMenu} />
          ))}
        </SidebarGroup>
        <SidebarItem
          to={ROUTES.history}
          icon={History}
          label={strings.nav.history}
          active={pathname === ROUTES.history}
          onNavigate={closeMenu}
        />
      </Sidebar>

      <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-border bg-surface px-4 md:hidden">
        <button
          type="button"
          onClick={() => setMenuOpen(true)}
          aria-label={strings.common.openMenu}
          className="rounded-lg p-1.5 text-text hover:bg-page"
        >
          <Menu className="size-5" />
        </button>
        <span className="font-bold text-text">{strings.appName}</span>
      </header>

      <main className="md:ms-64">
        <div className="mx-auto max-w-5xl px-4 py-6 md:px-8 md:py-10">
          <Outlet />
        </div>
      </main>
    </div>
  )
}
