import { Eye, EyeOff } from 'lucide-react'
import { useId, useState, type ComponentProps, type ReactNode } from 'react'
import { strings } from '../config/strings'
import { cn } from '../utils/cn'

interface InputProps extends ComponentProps<'input'> {
  label: string
  error?: string
  /** Guidance shown under the field while there is no error. */
  hint?: string
  /** Explanation shown under the label at all times, even when there is an error. */
  description?: ReactNode
}

export function Input({ label, error, hint, description, type = 'text', id, dir, className, ...rest }: InputProps) {
  const generatedId = useId()
  const inputId = id ?? generatedId
  const errorId = `${inputId}-error`
  const hintId = `${inputId}-hint`
  const descriptionId = `${inputId}-description`
  const describedBy =
    [description && descriptionId, error ? errorId : hint && hintId].filter(Boolean).join(' ') || undefined
  const isPassword = type === 'password'
  const [visible, setVisible] = useState(false)

  return (
    <div className={cn('flex flex-col gap-1.5', className)}>
      <label htmlFor={inputId} className="text-sm font-medium text-text">
        {label}
      </label>
      {description && (
        <div id={descriptionId} className="text-xs leading-relaxed text-muted">
          {description}
        </div>
      )}
      {/* Same direction as the input, so the show/hide button sits on the side its padding reserves. */}
      <div className="relative" dir={dir}>
        <input
          id={inputId}
          dir={dir}
          type={isPassword && visible ? 'text' : type}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          className={cn(
            'h-10 w-full rounded-lg border bg-surface px-3 text-sm text-text transition-colors',
            'placeholder:text-muted focus:outline-2 focus:-outline-offset-1',
            'disabled:cursor-not-allowed disabled:bg-page disabled:text-muted',
            error ? 'border-danger focus:outline-danger' : 'border-border focus:outline-primary',
            isPassword && 'pe-10',
          )}
          {...rest}
        />
        {isPassword && (
          <button
            type="button"
            onClick={() => setVisible((v) => !v)}
            aria-label={visible ? strings.login.hidePassword : strings.login.showPassword}
            className="absolute inset-y-0 end-0 flex w-10 items-center justify-center text-muted hover:text-text"
          >
            {visible ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
          </button>
        )}
      </div>
      {error ? (
        <p id={errorId} className="text-sm text-danger">
          {error}
        </p>
      ) : (
        hint && (
          <p id={hintId} className="text-xs text-muted">
            {hint}
          </p>
        )
      )}
    </div>
  )
}
