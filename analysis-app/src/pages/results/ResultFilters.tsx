import { useId } from 'react'
import { strings } from '../../config/strings'
import './results.css'
import { ALL, type FilterBarState, type FilterState } from './useResultFilters'

/**
 * The filter bar, the count and, when nothing matches, the message in place of the list. `legend` names the bar for
 * screen readers, `count` and `noMatch` are the page's own texts (gaps or recommendations).
 */
export function ResultFilters({
  state,
  legend,
  count,
  noMatch,
}: {
  state: FilterBarState
  legend: string
  count: (shown: number, total: number) => string
  noMatch: string
}) {
  return (
    <div className="results-ui flex flex-col gap-6">
      <fieldset className="flex flex-wrap items-end gap-x-6 gap-y-3 border-b border-border pb-5">
        <legend className="sr-only">{legend}</legend>
        <Filter label={strings.gapsList.severity} {...state.severity} />
        <Filter label={strings.gapsList.axis} {...state.axis} />
        <Filter label={strings.gapsList.status} {...state.status} />
        <p className="ui-muted" aria-live="polite">
          {count(state.shown, state.total)}
        </p>
        {state.filtered && (
          <button
            type="button"
            onClick={state.clear}
            className="font-semibold text-primary underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-primary"
          >
            {strings.gapsList.clearFilters}
          </button>
        )}
      </fieldset>
      {state.shown === 0 && <p className="ui-muted">{noMatch}</p>}
    </div>
  )
}

function Filter({ label, value, options, onChange }: { label: string } & FilterState) {
  const id = useId()
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="ui-muted">
        {label}
      </label>
      <select
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="h-10 min-w-40 cursor-pointer rounded-lg border border-border bg-surface px-3 text-text focus:outline-2 focus:-outline-offset-1 focus:outline-primary"
      >
        <option value={ALL}>{strings.gapsList.all}</option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </div>
  )
}
