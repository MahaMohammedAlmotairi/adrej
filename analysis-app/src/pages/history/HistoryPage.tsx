import { History } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { AnalysisListItem } from '../../components/AnalysisListItem'
import { Card } from '../../components/Card'
import { EmptyState } from '../../components/EmptyState'
import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'
import { PageHeader } from '../../components/PageHeader'
import { ROUTES } from '../../config/routes'
import { strings } from '../../config/strings'
import { useAsync } from '../../hooks/useAsync'
import { listAnalyses } from '../../services'

export function HistoryPage() {
  const navigate = useNavigate()
  const analyses = useAsync(listAnalyses)

  return (
    <>
      <PageHeader title={strings.history.title} subtitle={strings.history.subtitle} />
      <Card>
        {analyses.status === 'loading' && <LoadingState />}
        {analyses.status === 'error' && <ErrorState text={strings.history.loadError} onRetry={analyses.reload} />}
        {analyses.status === 'success' &&
          (analyses.data.length === 0 ? (
            <EmptyState
              icon={History}
              title={strings.history.emptyTitle}
              text={strings.history.emptyText}
              action={{ label: strings.home.startAnalysis, onClick: () => navigate(ROUTES.newAnalysis) }}
            />
          ) : (
            <ul className="-mx-3 -my-2 flex flex-col divide-y divide-border">
              {analyses.data.map((analysis) => (
                <AnalysisListItem key={analysis.id} analysis={analysis} />
              ))}
            </ul>
          ))}
      </Card>
    </>
  )
}
