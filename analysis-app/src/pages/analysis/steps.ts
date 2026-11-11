import type { Step, StepState } from '../../components/StepProgress'
import { strings } from '../../config/strings'
import type { Analysis } from '../../types/analysis'

/** The two step indicators: the documents are uploaded before the analysis starts, then they are analysed. */
export function analysisSteps({ status }: Analysis): Step[] {
  const analysing: Record<Analysis['status'], StepState> = { in_progress: 'active', completed: 'done', failed: 'failed' }
  return [
    { label: strings.analysis.steps.upload, state: 'done' },
    { label: strings.analysis.steps.fileAnalysis, state: analysing[status] },
  ]
}
