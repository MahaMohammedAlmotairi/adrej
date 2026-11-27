import { Lightbulb } from 'lucide-react'
import { Card } from '../../components/Card'
import { EmptyState } from '../../components/EmptyState'
import { SeverityBadge } from '../../components/SeverityBadge'
import { strings } from '../../config/strings'
import { pickText } from '../../i18n/language'
import type { Recommendation } from '../../types/analysis'

export function RecommendationsList({ recommendations }: { recommendations: Recommendation[] }) {
  if (recommendations.length === 0) {
    return (
      <Card>
        <EmptyState
          icon={Lightbulb}
          title={strings.analysis.noRecommendationsTitle}
          text={strings.analysis.noRecommendationsText}
        />
      </Card>
    )
  }
  return (
    <ol className="flex flex-col gap-3">
      {recommendations.map((rec, index) => (
        <li key={rec.id}>
          <Card className="flex gap-4">
            <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-primary-soft text-sm font-semibold text-primary">
              {index + 1}
            </span>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <h3 className="font-semibold text-text" dir="auto">
                  {pickText(rec.titleAr, rec.title)}
                </h3>
                <SeverityBadge severity={rec.priority} />
              </div>
              <p className="mt-2 text-sm leading-relaxed whitespace-pre-line text-text" dir="auto">
                {pickText(rec.descriptionAr, rec.description)}
              </p>
            </div>
          </Card>
        </li>
      ))}
    </ol>
  )
}
