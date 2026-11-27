import { CheckCircle2, ChevronDown } from 'lucide-react'
import { useId, useState } from 'react'
import { EmptyState } from '../../components/EmptyState'
import { strings } from '../../config/strings'
import { pickText } from '../../i18n/language'
import type { Article, RequirementResult, RequirementStatus, ScoreGroup, ScoreGroupId, Severity } from '../../types/analysis'
import { cn } from '../../utils/cn'
import { axisOrder, SEVERITIES, shortTitleFor, sortGaps } from './dashboard'
import { Num, SeverityPill, StatusPill, VerdictPill } from './pills'
import './results.css'

const ALL = ''

/**
 * The gaps of one analysis as rows under axis headings, most urgent first. A row opens (accordion button with
 * aria-expanded) to the articles behind it: their verdict, the regulation text and the evidence found in the
 * company's documents. Filters: severity, axis, status.
 */
export function GapsList({ requirements, groups }: { requirements: RequirementResult[]; groups: ScoreGroup[] }) {
  const [severity, setSeverity] = useState<Severity | typeof ALL>(ALL)
  const [axis, setAxis] = useState<ScoreGroupId | typeof ALL>(ALL)
  const [status, setStatus] = useState<RequirementStatus | typeof ALL>(ALL)
  const [openIds, setOpenIds] = useState<Set<string>>(() => new Set())

  const gaps = sortGaps(requirements, groups)
  if (gaps.length === 0) {
    return <EmptyState icon={CheckCircle2} title={strings.analysis.noGapsTitle} text={strings.analysis.noGapsText} />
  }

  // The number of a gap is its place in the full list, so it does not change when filtering.
  const numbers = new Map(gaps.map((gap, index) => [gap.id, index + 1]))
  const shown = gaps.filter(
    (gap) =>
      (severity === ALL || gap.severity === severity) &&
      (axis === ALL || gap.group === axis) &&
      (status === ALL || gap.status === status),
  )
  const statuses = [...new Set(gaps.map((gap) => gap.status))]
  const axes = axisOrder(groups).filter((g) => gaps.some((gap) => gap.group === g))
  const severities = SEVERITIES.filter((s) => gaps.some((gap) => gap.severity === s))
  const filtered = severity !== ALL || axis !== ALL || status !== ALL

  const toggle = (id: string) =>
    setOpenIds((current) => {
      const next = new Set(current)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })

  return (
    <div className="results-ui flex flex-col gap-6">
      <fieldset className="flex flex-wrap items-end gap-x-6 gap-y-3 border-b border-border pb-5">
        <legend className="sr-only">{strings.gapsList.filtersLabel}</legend>
        <Filter
          label={strings.gapsList.severity}
          value={severity}
          onChange={(v) => setSeverity(v as Severity | typeof ALL)}
          options={severities.map((s) => ({ value: s, label: strings.severity[s] }))}
        />
        <Filter
          label={strings.gapsList.axis}
          value={axis}
          onChange={(v) => setAxis(v as ScoreGroupId | typeof ALL)}
          options={axes.map((g) => ({ value: g, label: strings.analysis.groups[g] }))}
        />
        <Filter
          label={strings.gapsList.status}
          value={status}
          onChange={(v) => setStatus(v as RequirementStatus | typeof ALL)}
          options={statuses.map((s) => ({ value: s, label: strings.requirementStatus[s] }))}
        />
        <p className="ui-muted" aria-live="polite">
          {strings.gapsList.count(shown.length, gaps.length)}
        </p>
        {filtered && (
          <button
            type="button"
            onClick={() => {
              setSeverity(ALL)
              setAxis(ALL)
              setStatus(ALL)
            }}
            className="font-semibold text-primary underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-primary"
          >
            {strings.gapsList.clearFilters}
          </button>
        )}
      </fieldset>

      {shown.length === 0 && <p className="ui-muted">{strings.gapsList.noMatch}</p>}

      {[...axes, null].map((group) => {
        const rows = shown.filter((gap) => gap.group === group)
        if (rows.length === 0) return null
        return (
          <section key={group ?? 'other'} aria-label={group ? strings.analysis.groups[group] : undefined}>
            {group && <h2 className="ui-heading border-b border-border pb-2">{strings.analysis.groups[group]}</h2>}
            <ul className="divide-y divide-border">
              {rows.map((gap) => (
                <GapRow
                  key={gap.id}
                  gap={gap}
                  number={numbers.get(gap.id)!}
                  open={openIds.has(gap.id)}
                  onToggle={() => toggle(gap.id)}
                />
              ))}
            </ul>
          </section>
        )
      })}
    </div>
  )
}

function Filter({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: string
  options: { value: string; label: string }[]
  onChange: (value: string) => void
}) {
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

function GapRow({
  gap,
  number,
  open,
  onToggle,
}: {
  gap: RequirementResult
  number: number
  open: boolean
  onToggle: () => void
}) {
  const id = useId()
  const buttonId = `${id}-button`
  const panelId = `${id}-panel`
  return (
    <li>
      <h3>
        <button
          id={buttonId}
          type="button"
          aria-expanded={open}
          aria-controls={panelId}
          onClick={onToggle}
          className="flex w-full items-center gap-3 py-3 text-start hover:bg-page/60 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-primary"
        >
          <span className="ui-muted w-7 shrink-0">
            <Num value={number} decimals={0} />
          </span>
          <span className="ui-title min-w-0 flex-1">{shortTitleFor(gap)}</span>
          {gap.severity && <SeverityPill severity={gap.severity} />}
          <StatusPill status={gap.status} />
          <ChevronDown aria-hidden className={cn('size-4 shrink-0 text-muted transition-transform', open && 'rotate-180')} />
        </button>
      </h3>
      <div id={panelId} role="region" aria-labelledby={buttonId} hidden={!open} className="pb-5 ps-10">
        {gap.articles.length > 0 ? (
          <ul className="flex flex-col divide-y divide-dashed divide-border">
            {gap.articles.map((article) => (
              <ArticleDetails key={article.id} article={article} />
            ))}
          </ul>
        ) : (
          // Checked by code (an uploaded document or a profile answer): the requirement and why it is a gap.
          <div className="flex flex-col gap-2 py-2">
            <blockquote className="border-s-4 border-border ps-3 text-text" dir="auto">
              {pickText(gap.titleAr, gap.title)}
            </blockquote>
            {pickText(gap.explanationAr, gap.explanation) && <p dir="auto">{pickText(gap.explanationAr, gap.explanation)}</p>}
          </div>
        )}
        <p className="ui-muted mt-2">
          <bdi dir="ltr">{gap.id}</bdi> · <span dir="auto">{gap.reference}</span>
        </p>
      </div>
    </li>
  )
}

function ArticleDetails({ article }: { article: Article }) {
  return (
    <li className="flex flex-col gap-2 py-3">
      <p className="flex flex-wrap items-baseline gap-x-2">
        <VerdictPill verdict={article.verdict} />
        <bdi dir="ltr" className="ui-muted">
          {article.id}
        </bdi>
      </p>
      {/* Its own line and direction: an English note (not every note is translated) would be reordered. */}
      {pickText(article.noteAr, article.note) && (
        <p dir="auto" className="[unicode-bidi:plaintext]">
          {pickText(article.noteAr, article.note)}
        </p>
      )}
      <blockquote className="border-s-4 border-border ps-3 text-text" dir="auto">
        {pickText(article.textAr, article.text)}
      </blockquote>
      {article.quote && (
        <div>
          <p className="ui-muted">
            {strings.gapsList.evidence}
            {(article.document || article.page) && (
              <>
                {' ('}
                {article.document && <bdi dir="auto">{article.document}</bdi>}
                {article.document && article.page ? strings.common.listSeparator : ''}
                {article.page ? strings.gapsList.page(article.page) : ''}
                {')'}
              </>
            )}
            :
          </p>
          {/* Its own line and direction: an English quote inside the Arabic label line would be reordered. */}
          <p dir="auto" className="[unicode-bidi:plaintext]">
            “{article.quote}”
          </p>
        </div>
      )}
    </li>
  )
}
