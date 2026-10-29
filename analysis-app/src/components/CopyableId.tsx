import { cn } from '../utils/cn'
import { CopyButton } from './CopyButton'

interface CopyableIdProps {
  /** Opaque ID; shown as-is, truncated visually with the full value in the tooltip. */
  value: string
  label?: string
  className?: string
}

export function CopyableId({ value, label, className }: CopyableIdProps) {
  return (
    <span className={cn('inline-flex min-w-0 items-center gap-1 text-xs text-muted', className)}>
      {label && <span className="shrink-0">{label}:</span>}
      <bdi dir="ltr" title={value} className="max-w-[16ch] truncate font-mono font-medium text-text">
        {value}
      </bdi>
      <CopyButton value={value} label={label} />
    </span>
  )
}
