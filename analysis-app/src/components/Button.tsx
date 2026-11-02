import type { ButtonHTMLAttributes, ReactNode } from 'react'
import { Link, type LinkProps } from 'react-router-dom'
import { cn } from '../utils/cn'
import { Spinner } from './Spinner'

type Variant = 'primary' | 'secondary' | 'ghost'
type Size = 'sm' | 'md' | 'lg'

const variantClasses: Record<Variant, string> = {
  primary: 'bg-primary text-on-primary hover:bg-primary-hover',
  secondary: 'border border-border bg-surface text-text hover:bg-page',
  ghost: 'text-primary hover:bg-primary-soft',
}

const sizeClasses: Record<Size, string> = {
  sm: 'h-8 px-3 text-sm',
  md: 'h-10 px-4 text-sm',
  lg: 'h-12 px-7 text-base',
}

interface CommonProps {
  variant?: Variant
  size?: Size
  icon?: ReactNode
  className?: string
  children?: ReactNode
}

/** A <button>. */
type ButtonElementProps = CommonProps &
  Omit<ButtonHTMLAttributes<HTMLButtonElement>, keyof CommonProps> & {
    loading?: boolean
    to?: undefined
  }

/** A router link styled as a button, for navigation. Gets every Link prop (aria-label, onClick, state, …). */
type ButtonLinkProps = CommonProps & Omit<LinkProps, keyof CommonProps>

export type ButtonProps = ButtonElementProps | ButtonLinkProps

function buttonClasses(variant: Variant = 'primary', size: Size = 'md', className?: string) {
  return cn(
    'inline-flex shrink-0 items-center justify-center gap-2 rounded-lg font-medium transition-colors',
    'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary',
    'disabled:cursor-not-allowed disabled:opacity-50',
    variantClasses[variant],
    sizeClasses[size],
    className,
  )
}

export function Button(props: ButtonProps) {
  if (props.to !== undefined) {
    const { variant, size, icon, className, children, ...linkProps } = props
    return (
      <Link {...linkProps} className={buttonClasses(variant, size, className)}>
        {icon}
        {children}
      </Link>
    )
  }

  const { variant, size, icon, className, children, loading = false, disabled, type = 'button', ...rest } = props
  // `to` is always undefined here; keep it off the <button>.
  delete rest.to
  return (
    <button
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={buttonClasses(variant, size, className)}
      {...rest}
    >
      {loading ? <Spinner /> : icon}
      {children}
    </button>
  )
}
