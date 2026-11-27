import type { ReactNode } from 'react'
import authBackground from '../assets/images/photo1.jpg'
import { PreferenceToggles } from '../components/PreferenceToggles'
import { strings } from '../config/strings'

interface AuthLayoutProps {
  title: string
  subtitle?: ReactNode
  children: ReactNode
  /** Links under the form, e.g. "ليس لديك حساب؟". */
  footer?: ReactNode
}

/**
 * Shared wrapper for every auth page (/login, /register, /verify, /forgot-password,
 * /reset-password): a blurred full-screen photo with a navy wash, and a frosted card.
 * The app's dev banner is deliberately not shown here.
 */
export function AuthLayout({ title, subtitle, children, footer }: AuthLayoutProps) {
  return (
    <div className="relative isolate flex min-h-dvh items-center justify-center bg-primary px-4 py-10">
      {/* Fixed so it always covers the screen; -inset-5 pushes the blurred edges off-screen. */}
      <div
        aria-hidden
        className="fixed -inset-5 -z-20 bg-cover bg-center blur-[8px]"
        style={{ backgroundImage: `url(${authBackground})` }}
      />
      <div aria-hidden className="fixed inset-0 -z-10 bg-auth-overlay" />
      <PreferenceToggles onDark className="absolute end-4 top-4" />

      <div className="w-full max-w-sm rounded-2xl border border-surface/60 bg-surface/88 p-6 shadow-frosted backdrop-blur-[6px] sm:p-8">
        <div className="mb-6 text-center">
          <p className="text-3xl font-bold text-primary">{strings.appName}</p>
          <p className="mt-1 text-sm text-muted">{strings.appTagline}</p>
        </div>
        <h1 className="text-xl font-bold text-heading">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-muted">{subtitle}</p>}
        <div className="mt-6">{children}</div>
        {footer && <p className="mt-6 border-t border-border pt-4 text-center text-sm text-muted">{footer}</p>}
      </div>
    </div>
  )
}
