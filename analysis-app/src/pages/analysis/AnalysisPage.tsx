import { AlertTriangle, ClipboardList, Lightbulb, SearchX, XCircle, type LucideIcon } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Button } from '../../components/Button'
import { Card } from '../../components/Card'
import { CopyableId } from '../../components/CopyableId'
import { EmptyState } from '../../components/EmptyState'
import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'
import { PageHeader } from '../../components/PageHeader'
import { StatusBadge } from '../../components/StatusBadge'
import { StepProgress } from '../../components/StepProgress'
import { ROUTES } from '../../config/routes'
import { strings } from '../../config/strings'
import { getAnalysis } from '../../services'
import type { Analysis } from '../../types/analysis'
import { errorMessage, isNotFound } from '../../utils/errors'
import { formatDate } from '../../utils/format'
import { ResultView } from '../results/ResultView'
import { analysisSteps } from './steps'

const POLL_INTERVAL_MS = 1000

type Loaded = { status: 'error'; error: unknown } | { status: 'ready'; analysis: Analysis }

interface FindingRowProps {
  icon: LucideIcon
  text: string
  action: string
  onClick: () => void
}

function FindingRow({ icon: Icon, text, action, onClick }: FindingRowProps) {
  return (
    <li className="flex flex-wrap items-center justify-between gap-3 py-3">
      <span className="flex items-center gap-3 text-sm font-medium text-text">
        <Icon aria-hidden className="size-5 text-primary" />
        {text}
      </span>
      <Button variant="ghost" size="sm" onClick={onClick}>
        {action}
      </Button>
    </li>
  )
}

/** Runs one analysis: step progress while it works, then the result in place. */
export function AnalysisPage() {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const [attempt, setAttempt] = useState(0)
  const [loaded, setLoaded] = useState<{ requestKey: string; value: Loaded } | null>(null)
  const requestKey = `${id}#${attempt}`

  // Load, then keep polling while the analysis is still running.
  useEffect(() => {
    let cancelled = false
    let timer: ReturnType<typeof setTimeout> | undefined

    async function load() {
      try {
        const analysis = await getAnalysis(id)
        if (cancelled) return
        setLoaded({ requestKey, value: { status: 'ready', analysis } })
        if (analysis.status === 'in_progress') timer = setTimeout(load, POLL_INTERVAL_MS)
      } catch (error) {
        if (!cancelled) setLoaded({ requestKey, value: { status: 'error', error } })
      }
    }

    load()
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [id, requestKey])

  const goHome = () => navigate(ROUTES.home)
  const goUpload = () => navigate(ROUTES.newAnalysis)

  // Anything loaded for a previous id or attempt counts as still loading.
  const state = loaded?.requestKey === requestKey ? loaded.value : null
  if (!state) return <LoadingState />

  if (state.status === 'error') {
    return (
      <Card>
        {isNotFound(state.error) ? (
          <EmptyState
            icon={SearchX}
            title={strings.analysis.notFoundTitle}
            text={strings.analysis.notFoundText}
            action={{ label: strings.common.backHome, onClick: goHome }}
          />
        ) : (
          <ErrorState text={errorMessage(state.error)} onRetry={() => setAttempt((n) => n + 1)} />
        )}
      </Card>
    )
  }

  const { analysis } = state
  const steps = analysisSteps(analysis)

  return (
    <>
      <PageHeader
        title={strings.analysis.title}
        subtitle={`${strings.analysis.createdAt(formatDate(analysis.createdAt))} · ${strings.analysis.filesCount(analysis.files.length)}`}
        meta={<CopyableId value={analysis.id} label={strings.analysis.idLabel} />}
        actions={<StatusBadge status={analysis.status} />}
      />

      {analysis.status === 'in_progress' && (
        <Card title={strings.analysis.inProgressTitle}>
          <p className="mb-6 text-sm text-muted">{strings.analysis.inProgressText}</p>
          <StepProgress steps={steps} />
        </Card>
      )}

      {analysis.status === 'rejected' && (
        <div className="flex flex-col gap-5">
          <Card className="border-danger/40">
            <EmptyState
              icon={XCircle}
              tone="danger"
              title={strings.analysis.rejectedTitle}
              text={strings.analysis.rejectedText}
              action={{ label: strings.analysis.uploadOther, onClick: goUpload }}
              secondaryAction={{ label: strings.common.backHome, onClick: goHome }}
            />
          </Card>
          <Card>
            <StepProgress steps={steps} />
          </Card>
        </div>
      )}

      {analysis.status === 'failed' && (
        <Card>
          <EmptyState
            icon={AlertTriangle}
            tone="danger"
            title={strings.analysis.failedTitle}
            text={strings.analysis.failedText}
            action={{ label: strings.analysis.uploadOther, onClick: goUpload }}
            secondaryAction={{ label: strings.common.backHome, onClick: goHome }}
          />
        </Card>
      )}

      {analysis.status === 'completed' && (
        <div className="flex flex-col gap-5">
          {analysis.result && <ResultView result={analysis.result} />}
          <Card title={strings.analysis.findingsTitle}>
            <ul className="-my-3 divide-y divide-border">
              <FindingRow
                icon={ClipboardList}
                text={strings.analysis.gapsCount(analysis.gaps?.length ?? 0)}
                action={strings.analysis.viewGaps}
                onClick={() => navigate(ROUTES.resultView('gaps', analysis.id))}
              />
              <FindingRow
                icon={Lightbulb}
                text={strings.analysis.recommendationsCount(analysis.recommendations?.length ?? 0)}
                action={strings.analysis.viewRecommendations}
                onClick={() => navigate(ROUTES.resultView('recommendations', analysis.id))}
              />
            </ul>
          </Card>
        </div>
      )}
    </>
  )
}
