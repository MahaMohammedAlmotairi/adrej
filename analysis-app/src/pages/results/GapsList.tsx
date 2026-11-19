import { CheckCircle2 } from 'lucide-react'
import { Card } from '../../components/Card'
import { EmptyState } from '../../components/EmptyState'
import { SeverityBadge } from '../../components/SeverityBadge'
import { strings } from '../../config/strings'
import type { Gap } from '../../types/analysis'

export function GapsList({ gaps }: { gaps: Gap[] }) {
  if (gaps.length === 0) {
    return (
      <Card>
        <EmptyState icon={CheckCircle2} title={strings.analysis.noGapsTitle} text={strings.analysis.noGapsText} />
      </Card>
    )
  }
  return (
    <ul className="flex flex-col gap-3">
      {gaps.map((gap) => (
        <li key={gap.id}>
          <Card>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <h3 className="font-semibold text-text" dir="auto">
                {gap.titleAr ?? gap.title}
              </h3>
              <SeverityBadge severity={gap.severity} />
            </div>
            <p className="mt-2 text-sm leading-relaxed whitespace-pre-line text-text" dir="auto">
              {gap.descriptionAr ?? gap.description}
            </p>
            <p className="mt-3 text-xs text-muted">
              {strings.analysis.reference}: <span dir="auto">{gap.reference}</span>
            </p>
          </Card>
        </li>
      ))}
    </ul>
  )
}
