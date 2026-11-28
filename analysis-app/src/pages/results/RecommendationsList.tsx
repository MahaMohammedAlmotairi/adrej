import { Lightbulb } from 'lucide-react'
import { Card } from '../../components/Card'
import { EmptyState } from '../../components/EmptyState'
import { SeverityBadge } from '../../components/SeverityBadge'
import { strings } from '../../config/strings'
import { pickText } from '../../i18n/language'
import type { Recommendation, ScoreGroup } from '../../types/analysis'
import { ResultFilters } from './ResultFilters'
import { useResultFilters } from './useResultFilters'

/**
 * The recommendations of one analysis, with the same filters as the gaps page (ResultFilters). A recommendation has
 * no importance, axis or status of its own: they are those of the requirement it belongs to (services/analyses.ts).
 */
export function RecommendationsList({
  recommendations,
  groups,
}: {
  recommendations: Recommendation[]
  groups: ScoreGroup[]
}) {
  const { shown, bar } = useResultFilters(recommendations, groups, (rec) => rec.priority)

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

  // The number of a recommendation is its place in the full list, so it does not change when filtering (as gaps).
  const numbers = new Map(recommendations.map((rec, index) => [rec.id, index + 1]))

  return (
    <div className="flex flex-col gap-6">
      <ResultFilters
        state={bar}
        legend={strings.recommendationsList.filtersLabel}
        count={strings.recommendationsList.count}
        noMatch={strings.recommendationsList.noMatch}
      />
      {shown.length > 0 && (
        <ol className="flex flex-col gap-3">
          {shown.map((rec) => (
            <li key={rec.id}>
              <Card className="flex gap-4">
                <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-primary-soft text-sm font-semibold text-primary">
                  {numbers.get(rec.id)}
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
      )}
    </div>
  )
}
