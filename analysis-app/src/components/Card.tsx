import type { HTMLAttributes, ReactNode } from 'react'
import { cn } from '../utils/cn'

interface CardProps extends Omit<HTMLAttributes<HTMLDivElement>, 'title'> {
  title?: ReactNode
  actions?: ReactNode
}

export function Card({ title, actions, className, children, ...rest }: CardProps) {
  return (
    <div className={cn('rounded-xl border border-border bg-surface p-5', className)} {...rest}>
      {(title || actions) && (
        <div className="mb-4 flex items-center justify-between gap-3">
          {title && <h2 className="text-base font-semibold text-text">{title}</h2>}
          {actions}
        </div>
      )}
      {children}
    </div>
  )
}
