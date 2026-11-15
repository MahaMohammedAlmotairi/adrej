import { ChevronLeft, FileText } from 'lucide-react'
import { Link } from 'react-router-dom'
import { ROUTES } from '../config/routes'
import { strings } from '../config/strings'
import type { Analysis } from '../types/analysis'
import { formatDate } from '../utils/format'
import { CopyableId } from './CopyableId'
import { Percent } from './Percent'
import { StatusBadge } from './StatusBadge'

export function AnalysisListItem({ analysis }: { analysis: Analysis }) {
  return (
    // The link is stretched over the whole row; the copy button sits above it so it stays clickable.
    <li className="relative flex items-center gap-4 rounded-lg px-3 py-3 transition-colors focus-within:bg-page hover:bg-page">
      <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-primary-soft text-primary">
        <FileText aria-hidden className="size-5" />
      </span>
      <div className="min-w-0 flex-1">
        <Link
          to={ROUTES.analysis(analysis.id)}
          className="text-sm font-medium text-text after:absolute after:inset-0 after:rounded-lg focus-visible:outline-none"
        >
          {formatDate(analysis.createdAt)}
        </Link>
        <div className="flex flex-wrap items-center gap-x-3 text-xs text-muted">
          {analysis.overallScore !== null && analysis.level && (
            <span>
              <Percent value={analysis.overallScore} /> · {strings.analysis.levels[analysis.level]}
            </span>
          )}
          <CopyableId value={analysis.id} label={strings.analysis.idLabel} className="relative z-10" />
        </div>
      </div>
      <StatusBadge status={analysis.status} />
      {/* Points toward the reading direction's "forward". */}
      <ChevronLeft aria-hidden className="size-4 shrink-0 text-muted ltr:rotate-180" />
    </li>
  )
}
