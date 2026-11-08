import { strings } from '../config/strings'
import { Spinner } from './Spinner'

export function LoadingState({ text = strings.common.loading }: { text?: string }) {
  return (
    <div role="status" className="flex items-center justify-center gap-2 py-12 text-sm text-muted">
      <Spinner className="size-5 text-primary" />
      {text}
    </div>
  )
}
