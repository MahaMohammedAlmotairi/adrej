import type { Analysis } from '../../types/analysis'
import { ReadinessDashboard } from './ReadinessDashboard'

/** The result page (النتيجة): the readiness dashboard of one completed analysis. */
export function ResultView({ analysis }: { analysis: Analysis }) {
  if (!analysis.result) return null
  return <ReadinessDashboard result={analysis.result} requirements={analysis.requirements ?? []} />
}
