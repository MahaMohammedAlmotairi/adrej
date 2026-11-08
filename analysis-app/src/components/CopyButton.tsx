import { Check, Copy } from 'lucide-react'
import { useEffect, useState } from 'react'
import { strings } from '../config/strings'
import { cn } from '../utils/cn'

const FEEDBACK_MS = 2000

/** Copies `value` to the clipboard and briefly confirms. */
export function CopyButton({ value, label }: { value: string; label?: string }) {
  const [status, setStatus] = useState<'idle' | 'copied' | 'failed'>('idle')

  useEffect(() => {
    if (status === 'idle') return
    const timer = setTimeout(() => setStatus('idle'), FEEDBACK_MS)
    return () => clearTimeout(timer)
  }, [status])

  async function copy() {
    try {
      await navigator.clipboard.writeText(value)
      setStatus('copied')
    } catch {
      setStatus('failed')
    }
  }

  const actionLabel = label ? `${strings.common.copy} ${label}` : strings.common.copy

  return (
    <span className="inline-flex shrink-0 items-center gap-1">
      <button
        type="button"
        onClick={copy}
        aria-label={actionLabel}
        title={actionLabel}
        className="rounded-md p-1 text-muted transition-colors hover:bg-primary-soft hover:text-primary focus-visible:outline-2 focus-visible:outline-primary"
      >
        {status === 'copied' ? (
          <Check aria-hidden className="size-3.5 text-success" />
        ) : (
          <Copy aria-hidden className="size-3.5" />
        )}
      </button>
      <span role="status" className={cn('text-xs', status === 'failed' ? 'text-danger' : 'text-success')}>
        {status === 'copied' && strings.common.copied}
        {status === 'failed' && strings.common.copyFailed}
      </span>
    </span>
  )
}
