import { ChevronDown } from 'lucide-react'
import { useId, type ReactNode, type SelectHTMLAttributes } from 'react'
import { cn } from '../utils/cn'

export interface SelectOption {
  value: string
  label: string
}

interface SelectProps extends Omit<SelectHTMLAttributes<HTMLSelectElement>, 'children'> {
  label: string
  options: SelectOption[]
  /** Explanation shown under the label at all times. */
  description?: ReactNode
  error?: string
  /** Adds a first, empty option with this text, for "not chosen yet". */
  placeholder?: string
}

export function Select({ label, options, description, error, placeholder, id, className, ...rest }: SelectProps) {
  const generatedId = useId()
  const selectId = id ?? generatedId
  const descriptionId = `${selectId}-description`
  const errorId = `${selectId}-error`
  const describedBy = [description && descriptionId, error && errorId].filter(Boolean).join(' ') || undefined

  return (
    <div className={cn('flex flex-col gap-1.5', className)}>
      <label htmlFor={selectId} className="text-sm font-medium text-text">
        {label}
      </label>
      {description && (
        <div id={descriptionId} className="text-xs leading-relaxed text-muted">
          {description}
        </div>
      )}
      <div className="relative">
        <select
          id={selectId}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          className={cn(
            'h-10 w-full cursor-pointer appearance-none truncate rounded-lg border bg-surface ps-3 pe-9 text-sm text-text',
            'focus:outline-2 focus:-outline-offset-1 disabled:cursor-not-allowed disabled:bg-page',
            error ? 'border-danger focus:outline-danger' : 'border-border focus:outline-primary',
          )}
          {...rest}
        >
          {placeholder !== undefined && <option value="">{placeholder}</option>}
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <ChevronDown
          aria-hidden
          className="pointer-events-none absolute inset-y-0 end-3 my-auto size-4 text-muted"
        />
      </div>
      {error && (
        <p id={errorId} className="text-sm text-danger">
          {error}
        </p>
      )}
    </div>
  )
}
