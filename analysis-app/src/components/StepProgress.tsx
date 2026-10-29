import { Check, X } from 'lucide-react'
import { strings } from '../config/strings'
import { cn } from '../utils/cn'
import { Spinner } from './Spinner'

export type StepState = 'pending' | 'active' | 'done' | 'failed'

export interface Step {
  label: string
  state: StepState
}

const markerClasses: Record<StepState, string> = {
  pending: 'border-border bg-surface text-muted',
  active: 'border-primary bg-primary-soft text-primary',
  done: 'border-success bg-success text-on-primary',
  failed: 'border-danger bg-danger text-on-primary',
}

const stateTextClasses: Record<StepState, string> = {
  pending: 'text-muted',
  active: 'text-primary',
  done: 'text-success',
  failed: 'text-danger',
}

function Marker({ state, number }: { state: StepState; number: number }) {
  return (
    <span
      className={cn(
        'flex size-9 shrink-0 items-center justify-center rounded-full border-2 text-sm font-semibold',
        markerClasses[state],
      )}
    >
      {state === 'done' && <Check aria-hidden className="size-4" />}
      {state === 'failed' && <X aria-hidden className="size-4" />}
      {state === 'active' && <Spinner />}
      {state === 'pending' && number}
    </span>
  )
}

export function StepProgress({ steps }: { steps: Step[] }) {
  return (
    <ol className="flex flex-col">
      {steps.map((step, index) => {
        const last = index === steps.length - 1
        return (
          <li
            key={step.label}
            aria-current={step.state === 'active' ? 'step' : undefined}
            className="relative flex gap-4 pb-8 last:pb-0"
          >
            {!last && (
              <span
                aria-hidden
                className={cn(
                  'absolute top-10 bottom-1 start-[17px] w-0.5 rounded-full',
                  step.state === 'done' ? 'bg-success' : 'bg-border',
                )}
              />
            )}
            <Marker state={step.state} number={index + 1} />
            <div className="pt-1.5">
              <p className={cn('font-medium', step.state === 'pending' ? 'text-muted' : 'text-text')}>
                {step.label}
              </p>
              <p className={cn('mt-0.5 text-sm', stateTextClasses[step.state])}>
                {strings.analysis.stepState[step.state]}
              </p>
            </div>
          </li>
        )
      })}
    </ol>
  )
}
