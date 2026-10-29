import { strings } from '../config/strings'
import type { Severity } from '../types/analysis'
import { Badge, type BadgeTone } from './Badge'

const severityTone: Record<Severity, BadgeTone> = {
  high: 'danger',
  medium: 'warning',
  low: 'muted',
}

export function SeverityBadge({ severity }: { severity: Severity }) {
  return <Badge tone={severityTone[severity]}>{strings.severity[severity]}</Badge>
}
