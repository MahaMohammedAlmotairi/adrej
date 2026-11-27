/**
 * The numbers the results dashboard shows, computed from the analysis data that produced the score: the requirement
 * statuses and the backend's group scores and weights. Nothing is hardcoded. The backend's PDF
 * (backend/app/services/report_pdf.py, dashboard()) computes the same numbers in the same way.
 */
import {
  SCORED_STATUSES,
  type AnalysisResult,
  type RequirementResult,
  type RequirementStatus,
  type ScoreGroup,
  type ScoreGroupId,
  type ScoredStatus,
  type Severity,
} from '../../types/analysis'
import { getLanguage, type Language } from '../../i18n/language'

export const SEVERITIES: Severity[] = ['high', 'medium', 'low']

const isScored = (status: RequirementStatus): status is ScoredStatus =>
  (SCORED_STATUSES as readonly string[]).includes(status)

/** Heavier axes first; equal weights keep the backend's order. */
export function axisOrder(groups: ScoreGroup[]): ScoreGroupId[] {
  return groups
    .map((g, index) => ({ id: g.id, weight: g.weight, index }))
    .sort((a, b) => b.weight - a.weight || a.index - b.index)
    .map((g) => g.id)
}

export interface StatusCounts {
  /** All evaluated requirements: the scored counts plus the others add up to it. */
  total: number
  scored: Record<ScoredStatus, number>
  /** Not applicable and pending: not scored, listed so the total adds up. */
  others: Partial<Record<RequirementStatus, number>>
}

export function statusCounts(requirements: RequirementResult[]): StatusCounts {
  const scored = Object.fromEntries(SCORED_STATUSES.map((s) => [s, 0])) as Record<ScoredStatus, number>
  const others: Partial<Record<RequirementStatus, number>> = {}
  for (const r of requirements) {
    if (isScored(r.status)) scored[r.status] += 1
    else others[r.status] = (others[r.status] ?? 0) + 1
  }
  return { total: requirements.length, scored, others }
}

/** Rows = axes (heaviest first), columns = the four scored statuses, cell = number of requirements. */
export function heatmap(requirements: RequirementResult[], groups: ScoreGroup[]) {
  return axisOrder(groups).map((group) => ({
    group,
    cells: SCORED_STATUSES.map((status) => ({
      status,
      count: requirements.filter((r) => r.group === group && r.status === status).length,
    })),
  }))
}

export function severityCounts(requirements: RequirementResult[]): Record<Severity, number> {
  return Object.fromEntries(
    SEVERITIES.map((s) => [s, requirements.filter((r) => r.severity === s).length]),
  ) as Record<Severity, number>
}

export interface BreakdownRow {
  group: ScoreGroupId
  score: number
  weight: number
  /** score × weight ÷ (sum of the weights of the scored axes). */
  contribution: number
}

export interface ScoreBreakdown {
  rows: BreakdownRow[]
  /** Axes that do not apply (score null): left out, and the other weights count for more. */
  notScored: ScoreGroupId[]
  weightedSum: number
  totalWeight: number
  /** The formula's result, rounded like the stored score (one decimal). Equal to result.score. */
  score: number | null
}

/**
 * One decimal exactly as Python's round(value, 1), which the backend uses: decided on the exact binary value, and an
 * exact tie goes to the even digit (round(64.25, 1) == 64.2, where Math.round would give 64.3). toFixed(20) gives
 * the decimal digits of the double far enough (scores are 0-100) that 0.15 (really 0.1499…) is not taken for a tie.
 */
export function round1(value: number): number {
  const sign = value < 0 ? -1 : 1
  const [whole, frac] = Math.abs(value).toFixed(20).split('.')
  const kept = Number(`${whole}.${frac[0]}`)
  const rest = frac.slice(1).replace(/0+$/, '')
  const tie = rest === '5'
  const up = tie ? Number(frac[0]) % 2 === 1 : rest > '5' || (rest.startsWith('5') && rest.length > 1)
  return sign * (up ? Math.round((kept + 0.1) * 10) / 10 : kept)
}

/** The score formula of app/services/scoring.py (calculate_score), on the group scores the backend returned. */
export function scoreBreakdown(result: AnalysisResult): ScoreBreakdown {
  const counted = result.groups.filter((g): g is ScoreGroup & { score: number } => g.score !== null)
  const totalWeight = counted.reduce((sum, g) => sum + g.weight, 0)
  const weightedSum = counted.reduce((sum, g) => sum + g.score * g.weight, 0)
  const order = axisOrder(result.groups)
  return {
    rows: counted
      .map((g) => ({ group: g.id, score: g.score, weight: g.weight, contribution: (g.score * g.weight) / totalWeight }))
      .sort((a, b) => order.indexOf(a.group) - order.indexOf(b.group)),
    notScored: result.groups.filter((g) => g.score === null).map((g) => g.id),
    weightedSum,
    totalWeight,
    score: totalWeight ? round1(weightedSum / totalWeight) : null,
  }
}

/** The gaps, most urgent first: severity, then the axis weight, then the checklist order. */
export function sortGaps(requirements: RequirementResult[], groups: ScoreGroup[]): RequirementResult[] {
  const order = axisOrder(groups)
  const rank = (group: ScoreGroupId | null) => (group ? order.indexOf(group) : order.length)
  return requirements
    .map((r, index) => ({ r, index }))
    .filter(({ r }) => r.severity !== null)
    .sort(
      (a, b) =>
        SEVERITIES.indexOf(a.r.severity!) - SEVERITIES.indexOf(b.r.severity!) ||
        rank(a.r.group) - rank(b.r.group) ||
        a.index - b.index,
    )
    .map(({ r }) => r)
}

/** "80" for 80.0, "80.9" otherwise (one decimal, as the score is stored). */
export function formatNumber(value: number, decimals = 1): string {
  const fixed = value.toFixed(decimals)
  return decimals === 1 && fixed.endsWith('.0') ? fixed.slice(0, -2) : fixed
}

/**
 * A requirement's row title in the given language (default: the interface language). The API sends Arabic short
 * titles only (short_title), so the English interface uses the backend's own fallback rule (CLAUDE.md, short
 * titles): the first 8 words of the English regulation text and "…".
 */
export function shortTitleFor(requirement: RequirementResult, language: Language = getLanguage()): string {
  if (language === 'ar') return requirement.shortTitle
  const words = requirement.title.trim().split(/\s+/)
  return words.length > 8 ? `${words.slice(0, 8).join(' ')}…` : words.join(' ')
}
