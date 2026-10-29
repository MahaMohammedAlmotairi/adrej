import { CopyableId } from '../../components/CopyableId'
import { Select, type SelectOption } from '../../components/Select'
import { strings } from '../../config/strings'
import type { Analysis } from '../../types/analysis'
import { formatDate, isolate } from '../../utils/format'

interface AnalysisSelectorProps {
  /** Completed analyses to choose from. */
  analyses: Analysis[]
  /** The selected ID; may point to an analysis that is not in `analyses` (e.g. from ?id=). */
  value: string
  /** The selected analysis when it is not completed, so it can still be labelled. */
  extra?: Analysis
  onChange: (id: string) => void
}

function optionFor(analysis: Analysis): SelectOption {
  // Isolate the ID and date so mixed-direction text keeps its order in RTL.
  const id = isolate(analysis.id)
  const date = isolate(formatDate(analysis.createdAt))
  return {
    value: analysis.id,
    label:
      analysis.status === 'completed'
        ? strings.results.selectorOption(id, date)
        : strings.results.selectorOptionWithStatus(id, date, strings.status[analysis.status]),
  }
}

export function AnalysisSelector({ analyses, value, extra, onChange }: AnalysisSelectorProps) {
  const options = analyses.map(optionFor)
  if (!options.some((o) => o.value === value)) {
    options.unshift(extra ? optionFor(extra) : { value, label: isolate(value) })
  }
  const selectedLabel = options.find((o) => o.value === value)?.label

  return (
    <div className="mb-6 flex flex-wrap items-end gap-x-4 gap-y-2">
      <Select
        label={strings.results.selectorLabel}
        options={options}
        value={value}
        title={selectedLabel}
        onChange={(event) => onChange(event.target.value)}
        className="w-full max-w-md"
      />
      <CopyableId value={value} label={strings.analysis.idLabel} className="h-10" />
    </div>
  )
}
