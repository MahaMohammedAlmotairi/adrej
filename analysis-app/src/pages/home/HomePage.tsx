import { CheckCircle2, FilePlus2, Rocket } from 'lucide-react'
import { useLocation, useNavigate } from 'react-router-dom'
import { readAuthState } from '../../auth/redirect'
import { useAuth } from '../../auth/useAuth'
import { AnalysisListItem } from '../../components/AnalysisListItem'
import { Button } from '../../components/Button'
import { Card } from '../../components/Card'
import { EmptyState } from '../../components/EmptyState'
import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'
import { PageHeader } from '../../components/PageHeader'
import { ROUTES } from '../../config/routes'
import { strings } from '../../config/strings'
import { useAsync } from '../../hooks/useAsync'
import { listAnalyses } from '../../services'

const RECENT_COUNT = 3

export function HomePage() {
  const { account } = useAuth()
  const navigate = useNavigate()
  // One-time message passed in router state, e.g. after a password reset.
  const { notice } = readAuthState(useLocation().state)
  const recent = useAsync(listAnalyses)
  const startNew = () => navigate(ROUTES.newAnalysis)

  return (
    <>
      {notice && (
        <p role="status" className="mb-6 flex items-center gap-2 rounded-lg bg-success/10 px-4 py-3 text-sm text-success">
          <CheckCircle2 aria-hidden className="size-4 shrink-0" />
          {notice}
        </p>
      )}
      <PageHeader
        title={strings.home.welcome(account?.company.name ?? '')}
        subtitle={strings.home.intro}
        actions={
          <Button icon={<FilePlus2 aria-hidden className="size-4" />} onClick={startNew}>
            {strings.home.startAnalysis}
          </Button>
        }
      />

      <Card
        title={strings.home.recentTitle}
        actions={
          recent.status === 'success' &&
          recent.data.length > 0 && (
            <Button variant="ghost" size="sm" onClick={() => navigate(ROUTES.history)}>
              {strings.home.viewAll}
            </Button>
          )
        }
      >
        {recent.status === 'loading' && <LoadingState />}
        {recent.status === 'error' && <ErrorState text={strings.home.loadError} onRetry={recent.reload} />}
        {recent.status === 'success' &&
          (recent.data.length === 0 ? (
            <EmptyState
              icon={Rocket}
              title={strings.home.emptyTitle}
              text={strings.home.emptyText}
              action={{ label: strings.home.startAnalysis, onClick: startNew }}
            />
          ) : (
            <ul className="-mx-3 flex flex-col">
              {recent.data.slice(0, RECENT_COUNT).map((analysis) => (
                <AnalysisListItem key={analysis.id} analysis={analysis} />
              ))}
            </ul>
          ))}
      </Card>
    </>
  )
}
