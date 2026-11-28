import { AlertTriangle, Clock, SearchX, type LucideIcon } from 'lucide-react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { Card } from '../../components/Card'
import { EmptyState } from '../../components/EmptyState'
import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'
import { PageHeader } from '../../components/PageHeader'
import { ReportButton } from '../../components/ReportButton'
import { ROUTES, type ResultView as View } from '../../config/routes'
import { strings } from '../../config/strings'
import { useAsync } from '../../hooks/useAsync'
import { getAnalysis, listAnalyses } from '../../services'
import type { Analysis, AnalysisStatus } from '../../types/analysis'
import { errorMessage, isNotFound } from '../../utils/errors'
import { AnalysisSelector } from './AnalysisSelector'
import { GapsList } from './GapsList'
import { RecommendationsList } from './RecommendationsList'
import { ReportWithDownload } from './ReportPage'
import { ResultView } from './ResultView'

const notReady: Record<
  Exclude<AnalysisStatus, 'completed'>,
  { icon: LucideIcon; title: string; text: string }
> = {
  // Getters: the texts are read when rendered, in the current language (config/strings.ts, rule 1).
  in_progress: {
    icon: Clock,
    get title() { return strings.results.inProgressTitle },
    get text() { return strings.results.inProgressText },
  },
  failed: {
    icon: AlertTriangle,
    get title() { return strings.results.failedTitle },
    get text() { return strings.results.failedText },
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
    return (
      <GapsList
        requirements={analysis.requirements ?? []}
        groups={analysis.result?.groups ?? []}
      />
    )
  }

  if (view === 'report') {
    return <ReportWithDownload analysis={analysis} />
  }

  return (
    <RecommendationsList
      recommendations={analysis.recommendations ?? []}
      groups={analysis.result?.groups ?? []}
    />
  )
}

/**
 * Displays one part of a completed analysis: the result, the gaps, the recommendations or the report.
 * Defaults to the latest completed analysis; ?id= and the selector pick another.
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
        <div className="flex flex-col gap-6">
          {/* Keyed by the analysis: another analysis starts with every filter at "الكل" and every gap closed. */}
          <ViewContent
            key={analysis.id}
            view={view}
            analysis={analysis}
          />

          {/* At the end of the results; the report view is the report itself. */}
          {analysis.result && view !== 'report' && (
            <ReportButton analysisId={analysis.id} />
          )}
        </div>
      )}
    </>
  )
}
