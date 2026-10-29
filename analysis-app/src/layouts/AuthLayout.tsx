import type { ReactNode } from 'react'
import { Card } from '../components/Card'
import { DevBanner } from '../components/DevBanner'
import { strings } from '../config/strings'

interface AuthLayoutProps {
  title: string
  subtitle?: ReactNode
  children: ReactNode
  /** Links under the card, e.g. "ليس لديك حساب؟". */
  footer?: ReactNode
}

/** Centered card used by /login, /register and /verify. */
export function AuthLayout({ title, subtitle, children, footer }: AuthLayoutProps) {
  return (
    <div className="flex min-h-screen flex-col bg-page">
      <DevBanner />
      <div className="flex flex-1 items-center justify-center px-4 py-10">
        <div className="w-full max-w-sm">
          <div className="mb-6 text-center">
            <p className="text-3xl font-bold text-primary">{strings.appName}</p>
            <p className="mt-1 text-sm text-muted">{strings.appTagline}</p>
          </div>
          <Card>
            <h1 className="text-xl font-bold text-text">{title}</h1>
            {subtitle && <p className="mt-1 text-sm text-muted">{subtitle}</p>}
            <div className="mt-6">{children}</div>
          </Card>
          {footer && <p className="mt-4 text-center text-sm text-muted">{footer}</p>}
        </div>
      </div>
    </div>
  )
}
