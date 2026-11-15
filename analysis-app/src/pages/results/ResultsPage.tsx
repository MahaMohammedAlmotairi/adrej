
import { AlertTriangle, Clock, SearchX, XCircle, type LucideIcon } from 'lucide-react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { Button } from '../../components/Button'
import { Card } from '../../components/Card'
import { EmptyState } from '../../components/EmptyState'
import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'
import { PageHeader } from '../../components/PageHeader'
import { ROUTES, type ResultView as View } from '../../config/routes'
import { strings } from '../../config/strings'
import { useAsync } from '../../hooks/useAsync'
import { getAnalysis, listAnalyses } from '../../services'
import type { Analysis, AnalysisStatus } from '../../types/analysis'
import { errorMessage, isNotFound } from '../../utils/errors'
import { AnalysisSelector } from './AnalysisSelector'
import { GapsList } from './GapsList'
import { RecommendationsList } from './RecommendationsList'
import { ResultView } from './ResultView'

const notReady: Record<
  Exclude<AnalysisStatus, 'completed'>,
  { icon: LucideIcon; title: string; text: string }
> = {
  in_progress: {
    icon: Clock,
    title: strings.results.inProgressTitle,
    text: strings.results.inProgressText,
  },
  rejected: {
    icon: XCircle,
    title: strings.results.rejectedTitle,
    text: strings.results.rejectedText,
  },
  failed: {
    icon: AlertTriangle,
    title: strings.results.failedTitle,
    text: strings.results.failedText,
  },
}

function ViewContent({
  view,
  analysis,
}: {
  view: View
  analysis: Analysis
}) {
  if (view === 'result') {
    return analysis.result
      ? <ResultView result={analysis.result} />
      : null
  }

  if (view === 'gaps') {
    return <GapsList gaps={analysis.gaps ?? []} />
  }

  return (
    <RecommendationsList
      recommendations={analysis.recommendations ?? []}
    />
  )
}

/**
 * Displays completed analysis results,
 * identified gaps, and recommendations.
 */
export function ResultsPage({ view }: { view: View }) {
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()
  const requestedId = searchParams.get('id')

  const list = useAsync(listAnalyses)

  const completed =
    list.data?.filter((a) => a.status === 'completed') ?? []

  const selectedId =
    requestedId ?? completed[0]?.id ?? null

  const selected = useAsync(
    () =>
      selectedId
        ? getAnalysis(selectedId)
        : Promise.resolve(null),
    selectedId ?? '',
  )

  const header = (
    <PageHeader
      title={strings.nav[view]}
      subtitle={strings.results.subtitle[view]}
    />
  )

  if (list.status === 'loading') {
    return (
      <>
        {header}
        <LoadingState />
      </>
    )
  }

  if (list.status === 'error') {
    return (
      <>
        {header}
        <Card>
          <ErrorState
            text={strings.results.loadError}
            onRetry={list.reload}
          />
        </Card>
      </>
    )
  }

  if (!selectedId) {
    return (
      <>
        {header}
        <Card>
          <EmptyState
            icon={SearchX}
            title={strings.results.emptyTitle}
            text={strings.results.emptyText}
            action={{
              label: strings.home.startAnalysis,
              onClick: () => navigate(ROUTES.newAnalysis),
            }}
          />
        </Card>
      </>
    )
  }

  const analysis = selected.data

  const openAnalysis = {
    label: strings.results.openAnalysis,
    onClick: () => navigate(ROUTES.analysis(selectedId)),
  }

  return (
    <>
      {header}

      <AnalysisSelector
        analyses={completed}
        value={selectedId}
        extra={list.data.find((a) => a.id === selectedId)}
        onChange={(id) => setSearchParams({ id })}
      />

      {selected.status === 'loading' && (
        <LoadingState />
      )}

      {selected.status === 'error' && (
        <Card>
          {isNotFound(selected.error) ? (
            <EmptyState
              icon={SearchX}
              title={strings.analysis.notFoundTitle}
              text={strings.analysis.notFoundText}
            />
          ) : (
            <ErrorState
              text={errorMessage(selected.error)}
              onRetry={selected.reload}
            />
          )}
        </Card>
      )}

      {analysis && analysis.status !== 'completed' && (
        <Card>
          <EmptyState
            {...notReady[analysis.status]}
            tone={
              analysis.status === 'in_progress'
                ? 'default'
                : 'danger'
            }
            action={openAnalysis}
          />
        </Card>
      )}

      {analysis?.status === 'completed' && (
        <div className="flex flex-col gap-4">

          {/* IPO Readiness Report */}
          {analysis.result && (
            <div>
              <Button
                to={ROUTES.report(analysis.id)}
                variant="secondary"
              >
                عرض التقرير / حفظ PDF
              </Button>
            </div>
          )}

          <ViewContent
            view={view}
            analysis={analysis}
          />

        </div>
      )}
    </>
  )
}
