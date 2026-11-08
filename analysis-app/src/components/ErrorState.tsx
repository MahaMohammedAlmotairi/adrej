import { AlertTriangle } from 'lucide-react'
import { strings } from '../config/strings'
import { EmptyState } from './EmptyState'

interface ErrorStateProps {
  title?: string
  text?: string
  onRetry?: () => void
}

export function ErrorState({ title = strings.common.genericError, text, onRetry }: ErrorStateProps) {
  return (
    <EmptyState
      icon={AlertTriangle}
      tone="danger"
      title={title}
      text={text}
      action={onRetry ? { label: strings.common.retry, onClick: onRetry, variant: 'secondary' } : undefined}
    />
  )
}
