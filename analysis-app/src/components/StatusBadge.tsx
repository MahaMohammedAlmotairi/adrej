import { strings } from '../config/strings'
import type { AnalysisStatus } from '../types/analysis'
import { Badge, type BadgeTone } from './Badge'

const statusTone: Record<AnalysisStatus, BadgeTone> = {
  in_progress: 'primary',
  completed: 'success',
  rejected: 'danger',
  failed: 'warning',
}

export function StatusBadge({ status }: { status: AnalysisStatus }) {
  return <Badge tone={statusTone[status]}>{strings.status[status]}</Badge>
}
