import type { Step, StepState } from '../../components/StepProgress'
import { strings } from '../../config/strings'
import type { Analysis } from '../../types/analysis'

/** Maps an analysis' status and current step to the two step indicators. */
export function analysisSteps({ status, currentStep }: Analysis): Step[] {
  const stateOf = (step: 1 | 2): StepState => {
    if (status === 'completed') return 'done'
    if (step < currentStep) return 'done'
    if (step > currentStep) return 'pending'
    if (status === 'in_progress') return 'active'
    return 'failed'
  }
  return [
    { label: strings.analysis.steps.companyType, state: stateOf(1) },
    { label: strings.analysis.steps.fileAnalysis, state: stateOf(2) },
  ]
}
