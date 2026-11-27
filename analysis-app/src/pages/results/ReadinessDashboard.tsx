import { AlertTriangle, ChevronDown } from 'lucide-react'
import { useId, useState } from 'react'
import { strings as currentStrings, stringsFor, type Strings } from '../../config/strings'
import type { Language } from '../../i18n/language'
import { SCORED_STATUSES, type AnalysisResult, type RequirementResult } from '../../types/analysis'
import { cn } from '../../utils/cn'
import { heatmap, scoreBreakdown, severityCounts, SEVERITIES, shortTitleFor, sortGaps, statusCounts } from './dashboard'
import { Num, SeverityPill } from './pills'
import { STATUS_TONE, TONE_FILL } from './tones'
import './results.css'

const START_WITH = 3

/**
 * The results dashboard: the score donut with how it was calculated, the status of every requirement, axes ×
 * statuses, gaps by severity, and the first gaps to handle. Every number comes from the analysis.
 *
 * The charts are plain SVG and CSS widths (no chart library): they follow the container's width by themselves,
 * so they redraw at the new width when the sidebar opens or closes.
 *
 * `language` fixes the language regardless of the interface: the on-screen report passes "ar" so it matches the
 * server PDF. Without it, the interface language is used.
 */
export function ReadinessDashboard({
  result,
  requirements,
  language,
}: {
  result: AnalysisResult
  requirements: RequirementResult[]
  language?: Language
}) {
  const strings = language ? stringsFor(language) : currentStrings
  const counts = statusCounts(requirements)
  const scored = SCORED_STATUSES.reduce((sum, s) => sum + counts.scored[s], 0)
  const gaps = sortGaps(requirements, result.groups)
  const bySeverity = severityCounts(requirements)
  const severityPeak = Math.max(1, ...SEVERITIES.map((s) => bySeverity[s]))
  const rows = heatmap(requirements, result.groups)
  const heatPeak = Math.max(1, ...rows.flatMap((row) => row.cells.map((c) => c.count)))
  const groupName = (id: keyof typeof strings.analysis.groups) => strings.analysis.groups[id]

  return (
    <div className="results-ui flex flex-col gap-10">
      <section aria-labelledby="dash-summary" className="flex flex-col gap-5">
        <h2 id="dash-summary" className="ui-heading">
          {strings.dashboard.executiveSummary}
        </h2>
        <div className="flex flex-wrap items-start gap-x-10 gap-y-6">
          <ScoreDonut score={result.score} level={result.level} strings={strings} />
          <div className="min-w-0 flex-1 basis-80">
            <ScoreFormula result={result} strings={strings} />
            {result.cappedByCriticalItem && (
              <div className="mt-4 flex items-start gap-2 text-danger">
                <AlertTriangle aria-hidden className="mt-1.5 size-4 shrink-0" />
                <div>
                  <p>{strings.analysis.criticalCap}</p>
                  <ul className="list-disc ps-5">
                    {result.criticalItems.map((item) => (
                      <li key={item.checklistId}>
                        {item.reason === 'not_met'
                          ? strings.analysis.criticalNotMet(item.checklistId)
                          : strings.analysis.criticalNoEvidence(item.checklistId)}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            )}
          </div>
        </div>
      </section>

      <section aria-labelledby="dash-status" className="flex flex-col gap-4 border-t border-border pt-8">
        <h2 id="dash-status" className="ui-heading">
          {strings.dashboard.statusTitle}
        </h2>
        <div
          role="img"
          aria-label={SCORED_STATUSES.map((s) => `${strings.requirementStatus[s]} ${counts.scored[s]}`).join(strings.common.listSeparator)}
          className="flex h-4 w-full overflow-hidden rounded"
        >
          {SCORED_STATUSES.filter((s) => counts.scored[s] > 0).map((s) => (
            <div
              key={s}
              className={cn(TONE_FILL[STATUS_TONE[s]], 'h-full transition-[width] duration-300')}
              style={{ width: `${(counts.scored[s] / scored) * 100}%` }}
            />
          ))}
        </div>
        <ul className="flex flex-wrap gap-x-6 gap-y-1">
          {SCORED_STATUSES.map((s) => (
            <li key={s} className="flex items-center gap-2">
              <span aria-hidden className={cn('size-3 rounded-sm', TONE_FILL[STATUS_TONE[s]])} />
              {strings.requirementStatus[s]} <Num value={counts.scored[s]} decimals={0} />
            </li>
          ))}
        </ul>
        <p className="ui-muted">
          {strings.dashboard.statusTotal(counts.total)}
          {Object.keys(counts.others).length > 0 && (
            <>
              {' · '}
              {strings.dashboard.statusOthers}{' '}
              {Object.entries(counts.others)
                .map(([status, n]) => `${strings.requirementStatus[status as keyof typeof strings.requirementStatus]} ${n}`)
                .join(strings.common.listSeparator)}
            </>
          )}
        </p>
      </section>

      <div className="grid gap-10 border-t border-border pt-8 lg:grid-cols-[3fr_2fr]">
        <section aria-labelledby="dash-heatmap" className="min-w-0">
          <h2 id="dash-heatmap" className="ui-heading mb-4">
            {strings.dashboard.heatmapTitle}
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full border-collapse">
              <thead>
                <tr>
                  <th scope="col" className="pb-2 text-start font-normal text-muted">
                    {strings.dashboard.axis}
                  </th>
                  {SCORED_STATUSES.map((s) => (
                    // wrap-normal: a short status name ("Met", "مستوفى") must not break inside the word (results.css
                    // sets overflow-wrap: anywhere for long file names).
                    <th key={s} scope="col" className="px-1 pb-2 text-center font-normal wrap-normal text-muted">
                      {strings.requirementStatus[s]}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.group} className="border-t border-border">
                    <th scope="row" className="py-2 pe-3 text-start font-normal">
                      {groupName(row.group)}
                    </th>
                    {row.cells.map((cell) => {
                      const share = cell.count / heatPeak
                      return (
                        <td
                          key={cell.status}
                          aria-label={strings.dashboard.heatmapCell(
                            groupName(row.group),
                            strings.requirementStatus[cell.status],
                            cell.count,
                          )}
                          className={cn('px-1 py-2 text-center', share > 0.55 ? 'text-heatmap-dense' : 'text-heading')}
                          style={{
                            // Darker = more requirements; empty cells stay blank. --heatmap-scale (tokens.css) is 1 in
                            // the light theme and lower in the dark one, where the cells must stay dark.
                            background: cell.count
                              ? `color-mix(in srgb, var(--color-primary) calc(${Math.round(12 + share * 78)}% * var(--heatmap-scale, 1)), transparent)`
                              : undefined,
                          }}
                        >
                          <Num value={cell.count} decimals={0} />
                        </td>
                      )
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section aria-labelledby="dash-severity" className="min-w-0">
          <h2 id="dash-severity" className="ui-heading mb-4">
            {strings.dashboard.severityTitle}
          </h2>
          <ul className="flex flex-col gap-3">
            {SEVERITIES.map((s) => (
              <li key={s} className="grid grid-cols-[5rem_1fr_2.5rem] items-center gap-3">
                <span>{strings.severity[s]}</span>
                <span className="h-2.5 overflow-hidden rounded bg-border">
                  <span
                    className="block h-full rounded bg-primary transition-[width] duration-300"
                    style={{ width: `${(bySeverity[s] / severityPeak) * 100}%` }}
                  />
                </span>
                <Num value={bySeverity[s]} decimals={0} />
              </li>
            ))}
          </ul>
        </section>
      </div>

      <section aria-labelledby="dash-start" className="flex flex-col gap-3 border-t border-border pt-8">
        <h2 id="dash-start" className="ui-heading">
          {strings.dashboard.startTitle}
        </h2>
        {gaps.length === 0 ? (
          <p className="ui-muted">{strings.dashboard.startEmpty}</p>
        ) : (
          <ol className="flex flex-col divide-y divide-border">
            {gaps.slice(0, START_WITH).map((gap, index) => (
              <li key={gap.id} className="flex flex-wrap items-baseline gap-x-3 gap-y-1 py-2">
                <Num value={index + 1} decimals={0} />
                <span className="ui-title">{shortTitleFor(gap, language)}</span>
                {gap.group && <span className="ui-muted">{groupName(gap.group)}</span>}
                {gap.severity && <SeverityPill severity={gap.severity} language={language} />}
              </li>
            ))}
          </ol>
        )}
      </section>
    </div>
  )
}

function ScoreDonut({ score, level, strings }: { score: number; level: AnalysisResult['level']; strings: Strings }) {
  const radius = 52
  const circumference = 2 * Math.PI * radius
  const filled = (Math.max(0, Math.min(100, score)) / 100) * circumference
  return (
    <div className="flex flex-col items-center gap-2">
      <svg
        viewBox="0 0 140 140"
        className="size-40"
        role="img"
        aria-label={`${strings.analysis.overallScore} ${score}%`}
      >
        <circle cx="70" cy="70" r={radius} fill="none" stroke="var(--color-border)" strokeWidth="14" />
        <circle
          cx="70"
          cy="70"
          r={radius}
          fill="none"
          stroke="var(--color-primary)"
          strokeWidth="14"
          strokeDasharray={`${filled} ${circumference}`}
          transform="rotate(-90 70 70)"
        />
        <text
          x="70"
          y="78"
          textAnchor="middle"
          direction="ltr"
          className="fill-heading font-semibold tabular"
          style={{ fontSize: 26 }}
        >
          {`${score}%`}
        </text>
      </svg>
      <p>
        {strings.analysis.readinessLevel}: <span className="font-semibold">{strings.analysis.levels[level]}</span>
      </p>
    </div>
  )
}

function ScoreFormula({ result, strings }: { result: AnalysisResult; strings: Strings }) {
  const [open, setOpen] = useState(false)
  const panelId = useId()
  const b = scoreBreakdown(result)
  return (
    <div>
      <button
        type="button"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((value) => !value)}
        className="inline-flex items-center gap-1 font-semibold text-primary underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-primary"
      >
        {open ? strings.dashboard.hideCalculation : strings.dashboard.howCalculated}
        <ChevronDown aria-hidden className={cn('size-4 transition-transform', open && 'rotate-180')} />
      </button>
      <div id={panelId} hidden={!open} className="mt-3">
        <table className="w-full border-collapse">
          <thead>
            <tr className="text-muted">
              <th scope="col" className="pb-1 text-start font-normal">{strings.dashboard.axis}</th>
              <th scope="col" className="pb-1 text-start font-normal">{strings.dashboard.axisResult}</th>
              <th scope="col" className="pb-1 text-start font-normal">{strings.dashboard.weight}</th>
              <th scope="col" className="pb-1 text-start font-normal">{strings.dashboard.contribution}</th>
            </tr>
          </thead>
          <tbody>
            {b.rows.map((row) => (
              <tr key={row.group} className="border-t border-border">
                <th scope="row" className="py-1.5 pe-3 text-start font-normal">
                  {strings.analysis.groups[row.group]}
                </th>
                <td className="py-1.5"><Num value={row.score} suffix="%" /></td>
                <td className="py-1.5"><Num value={row.weight} decimals={0} suffix="%" /></td>
                <td className="py-1.5"><Num value={row.contribution} decimals={2} /></td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="mt-3 flex flex-col">
          <p>
            {strings.dashboard.weightedSum} = <Num value={b.weightedSum} />
          </p>
          <p>
            {strings.dashboard.totalWeight} = <Num value={b.totalWeight} decimals={0} />
          </p>
          {b.score !== null && (
            <p className="font-semibold">
              {strings.dashboard.scoreEquals} ={' '}
              <bdi dir="ltr" className="tabular">
                {`${Number(b.weightedSum.toFixed(1))} ÷ ${b.totalWeight} = ${b.score}%`}
              </bdi>
            </p>
          )}
          {b.notScored.length > 0 && (
            <p className="ui-muted">
              {strings.dashboard.notScoredAxes} {b.notScored.map((g) => strings.analysis.groups[g]).join(strings.common.listSeparator)}
            </p>
          )}
          {result.cappedByCriticalItem && <p className="ui-muted">{strings.dashboard.capNote}</p>}
        </div>
      </div>
    </div>
  )
}
