import { useId, type ReactNode } from 'react'
import { strings } from '../config/strings'
import { cn } from '../utils/cn'

interface YesNoFieldProps {
  /** Id for the fieldset, e.g. to scroll to it. */
  id?: string
  label: string
  /** null = not answered; neither option is selected. */
  value: boolean | null
  onChange: (value: boolean) => void
  description?: ReactNode
  error?: string
  disabled?: boolean
}

/** A yes/no question as two radio buttons, with no default selection. */
export function YesNoField({ id: fieldsetId, label, value, onChange, description, error, disabled }: YesNoFieldProps) {
  const id = useId()
  const descriptionId = `${id}-description`
  const errorId = `${id}-error`
  const describedBy = [description && descriptionId, error && errorId].filter(Boolean).join(' ') || undefined
  const options = [
    { value: true, label: strings.common.yes },
    { value: false, label: strings.common.no },
  ]

  return (
    <fieldset id={fieldsetId} className="flex min-w-0 flex-col gap-1.5" aria-describedby={describedBy} aria-invalid={error ? true : undefined}>
      <legend className="mb-1.5 text-sm font-medium text-text">{label}</legend>
      {description && (
        <div id={descriptionId} className="text-xs leading-relaxed text-muted">
          {description}
        </div>
      )}
      <div className="flex gap-3">
        {options.map((option) => (
          <label
            key={String(option.value)}
            className={cn(
              'flex h-10 min-w-24 cursor-pointer items-center gap-2 rounded-lg border bg-surface px-3 text-sm text-text',
              value === option.value ? 'border-primary bg-primary-soft' : error ? 'border-danger' : 'border-border',
              disabled && 'cursor-not-allowed opacity-60',
            )}
          >
            <input
              type="radio"
              name={id}
              checked={value === option.value}
              onChange={() => onChange(option.value)}
              disabled={disabled}
              className="size-4 accent-primary"
            />
            {option.label}
          </label>
        ))}
      </div>
      {error && (
        <p id={errorId} className="text-sm text-danger">
          {error}
        </p>
      )}
    </fieldset>
  )
}
