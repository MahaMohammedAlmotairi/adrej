import type { Step, StepState } from '../../components/StepProgress'
import { strings } from '../../config/strings'
import type { Analysis } from '../../types/analysis'

/** The step being filled in on the new-analysis page, before the analysis exists. */
export type FormStep = 'questions' | 'upload'

/** The three steps of an analysis: the readiness questions, the upload, then the analysis itself. */
const labels = strings.analysis.steps

/** Step indicators on the new-analysis page: the questions, then the upload; the analysis has not started. */
export function newAnalysisSteps(current: FormStep): Step[] {
  return [
    { label: labels.questions, state: current === 'questions' ? 'current' : 'done' },
    { label: labels.upload, state: current === 'upload' ? 'current' : 'pending' },
    { label: labels.fileAnalysis, state: 'pending' },
  ]
}

/** Step indicators of a started analysis: the questions were answered and the documents uploaded before it started. */
export function analysisSteps({ status }: Analysis): Step[] {
  const analysing: Record<Analysis['status'], StepState> = { in_progress: 'active', completed: 'done', failed: 'failed' }
  return [
    { label: labels.questions, state: 'done' },
    { label: labels.upload, state: 'done' },
    { label: labels.fileAnalysis, state: analysing[status] },
  ]
}
