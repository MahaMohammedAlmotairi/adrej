import { Check, X } from 'lucide-react'
import { strings } from '../config/strings'
import { cn } from '../utils/cn'
import { Spinner } from './Spinner'

/** 'current' is a step the user is on (a form); 'active' is work in progress (shows a spinner). */
export type StepState = 'pending' | 'current' | 'active' | 'done' | 'failed'

export interface Step {
  label: string
  state: StepState
}

const markerClasses: Record<StepState, string> = {
  pending: 'border-border bg-surface text-muted',
  current: 'border-primary bg-primary text-on-primary',
  active: 'border-primary bg-primary-soft text-primary',
  done: 'border-success bg-success text-on-primary',
  failed: 'border-danger bg-danger text-on-primary',
}

const stateTextClasses: Record<StepState, string> = {
  pending: 'text-muted',
  current: 'text-primary',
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
      {(state === 'pending' || state === 'current') && number}
    </span>
  )
}

/** The steps of an analysis. Vertical while it runs; horizontal (compact) above the new-analysis form. */
export function StepProgress({ steps, orientation = 'vertical' }: { steps: Step[]; orientation?: 'vertical' | 'horizontal' }) {
  if (orientation === 'horizontal') return <HorizontalSteps steps={steps} />
  return (
    <ol className="flex flex-col">
      {steps.map((step, index) => {
        const last = index === steps.length - 1
        return (
          <li
            key={step.label}
            aria-current={step.state === 'active' || step.state === 'current' ? 'step' : undefined}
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

function HorizontalSteps({ steps }: { steps: Step[] }) {
  return (
    <ol className="flex items-center gap-2 sm:gap-3">
      {steps.map((step, index) => {
        const last = index === steps.length - 1
        return (
          <li
            key={step.label}
            aria-current={step.state === 'active' || step.state === 'current' ? 'step' : undefined}
            className={cn('flex items-center gap-2 sm:gap-3', !last && 'flex-1')}
          >
            <Marker state={step.state} number={index + 1} />
            <span
              className={cn(
                'text-sm font-medium whitespace-nowrap',
                step.state === 'pending' ? 'text-muted' : stateTextClasses[step.state],
              )}
            >
              {step.label}
              <span className="sr-only"> ({strings.analysis.stepState[step.state]})</span>
            </span>
            {!last && (
              <span
                aria-hidden
                className={cn('h-0.5 min-w-4 flex-1 rounded-full', step.state === 'done' ? 'bg-success' : 'bg-border')}
              />
            )}
          </li>
        )
      })}
    </ol>
  )
}
