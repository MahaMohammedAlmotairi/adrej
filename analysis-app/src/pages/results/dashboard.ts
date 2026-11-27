/**
 * Ordering helpers of the gaps list, computed from the analysis data: the requirement severities and the backend's
 * group weights. Nothing is hardcoded.
 */
import type { RequirementResult, ScoreGroup, ScoreGroupId, Severity } from '../../types/analysis'
import { getLanguage, type Language } from '../../i18n/language'

export const SEVERITIES: Severity[] = ['high', 'medium', 'low']

/** Heavier axes first; equal weights keep the backend's order. */
export function axisOrder(groups: ScoreGroup[]): ScoreGroupId[] {
  return groups
    .map((g, index) => ({ id: g.id, weight: g.weight, index }))
    .sort((a, b) => b.weight - a.weight || a.index - b.index)
    .map((g) => g.id)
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
