import { AlertTriangle } from 'lucide-react'
import { Badge, type BadgeTone } from '../../components/Badge'
import { Card } from '../../components/Card'
import { Percent } from '../../components/Percent'
import { strings } from '../../config/strings'
import type { AnalysisResult, ReadinessLevel } from '../../types/analysis'

const levelTone: Record<ReadinessLevel, BadgeTone> = {
  high: 'success',
  medium: 'warning',
  low: 'danger',
}

export function ResultView({ result }: { result: AnalysisResult }) {
  return (
    <div className="grid gap-5 lg:grid-cols-3">
      <Card className="flex flex-col items-center justify-center text-center">
        <p className="text-sm text-muted">{strings.analysis.overallScore}</p>
        <p className="my-3 text-5xl font-bold text-text">
          <Percent value={result.score} />
        </p>
        <div className="flex items-center gap-2 text-sm text-muted">
          {strings.analysis.readinessLevel}
          <Badge tone={levelTone[result.level]}>{strings.analysis.levels[result.level]}</Badge>
        </div>
        {result.cappedByCriticalItem && (
          <p className="mt-4 flex items-start gap-2 text-start text-sm text-danger">
            <AlertTriangle aria-hidden className="mt-0.5 size-4 shrink-0" />
            {strings.analysis.criticalCap}
          </p>
        )}
      </Card>

      <Card title={strings.analysis.groupsTitle} className="lg:col-span-2">
        <ul className="flex flex-col gap-4">
          {result.groups.map((group) => (
            <li key={group.id}>
              <div className="mb-1.5 flex items-baseline justify-between gap-3 text-sm">
                <span className="font-medium text-text">{group.name}</span>
                <span className="shrink-0 text-muted">
                  <Percent value={group.score} /> · {strings.analysis.groupWeight} <Percent value={group.weight} />
                </span>
              </div>
              <div
                role="progressbar"
                aria-label={group.name}
                aria-valuenow={group.score}
                aria-valuemin={0}
                aria-valuemax={100}
                className="h-2 overflow-hidden rounded-full bg-border"
              >
                <div className="h-full rounded-full bg-primary" style={{ width: `${group.score}%` }} />
              </div>
            </li>
          ))}
        </ul>
      </Card>

      <Card title={strings.analysis.summaryTitle} className="lg:col-span-3">
        <p className="text-sm leading-relaxed text-text">{result.summary}</p>
      </Card>
    </div>
  )
}
