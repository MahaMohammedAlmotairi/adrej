import { useState } from 'react'
import { strings } from '../../config/strings'
import type { RequirementStatus, ScoreGroup, ScoreGroupId, Severity } from '../../types/analysis'
import { axisOrder, SEVERITIES } from './dashboard'

/** The value of "الكل" in every filter. */
export const ALL = ''

/** What the filters read from an item: a gap (RequirementResult) or a recommendation; the severity by `severityOf`. */
export interface Filterable {
  group: ScoreGroupId | null
  status: RequirementStatus
}

export interface Option {
  value: string
  label: string
}

/**
 * The severity, axis and status filters of the gaps and recommendations pages. Each list offers only the values its
 * items have, axes in the backend's weight order. The state lives in the page, so it starts over when the page is
 * mounted again (ResultsPage keys it by the analysis ID).
 */
export function useResultFilters<T extends Filterable>(
  items: T[],
  groups: ScoreGroup[],
  severityOf: (item: T) => Severity | null,
) {
  const [severity, setSeverity] = useState<Severity | typeof ALL>(ALL)
  const [axis, setAxis] = useState<ScoreGroupId | typeof ALL>(ALL)
  const [status, setStatus] = useState<RequirementStatus | typeof ALL>(ALL)

  const shown = items.filter(
    (item) =>
      (severity === ALL || severityOf(item) === severity) &&
      (axis === ALL || item.group === axis) &&
      (status === ALL || item.status === status),
  )
  const axes = axisOrder(groups).filter((g) => items.some((item) => item.group === g))

  const bar: FilterBarState = {
    total: items.length,
    shown: shown.length,
    filtered: severity !== ALL || axis !== ALL || status !== ALL,
    severity: {
      value: severity,
      onChange: (v) => setSeverity(v as Severity | typeof ALL),
      options: SEVERITIES.filter((s) => items.some((item) => severityOf(item) === s)).map((s) => ({
        value: s,
        label: strings.severity[s],
      })),
    },
    axis: {
      value: axis,
      onChange: (v) => setAxis(v as ScoreGroupId | typeof ALL),
      options: axes.map((g) => ({ value: g, label: strings.analysis.groups[g] })),
    },
    status: {
      value: status,
      onChange: (v) => setStatus(v as RequirementStatus | typeof ALL),
      options: [...new Set(items.map((item) => item.status))].map((s) => ({
        value: s,
        label: strings.requirementStatus[s],
      })),
    },
    clear: () => {
      setSeverity(ALL)
      setAxis(ALL)
      setStatus(ALL)
    },
  }
  return { shown, axes, bar }
}

export interface FilterState {
  value: string
  onChange: (value: string) => void
  options: Option[]
}

export interface FilterBarState {
  total: number
  shown: number
  filtered: boolean
  severity: FilterState
  axis: FilterState
  status: FilterState
  clear: () => void
}

