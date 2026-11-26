import type { ArticleVerdict, RequirementStatus, Severity } from '../../types/analysis'

export type Tone = 'met' | 'partial' | 'notmet' | 'insufficient' | 'neutral'

/** One colour per status (tokens.css). Insufficient evidence is grey, not red. */
export const STATUS_TONE: Record<RequirementStatus, Tone> = {
  met: 'met',
  partially_met: 'partial',
  not_met: 'notmet',
  insufficient: 'insufficient',
  not_applicable: 'neutral',
  pending: 'neutral',
}

export const VERDICT_TONE: Record<ArticleVerdict, Tone> = {
  covered: 'met',
  partly: 'partial',
  violated: 'notmet',
  missing: 'notmet',
  not_shown: 'insufficient',
  not_applicable: 'neutral',
}

export const SEVERITY_TONE: Record<Severity, Tone> = { high: 'notmet', medium: 'partial', low: 'neutral' }

/** Solid fill, for chart segments and legend swatches. */
export const TONE_FILL: Record<Tone, string> = {
  met: 'bg-status-met',
  partial: 'bg-status-partial',
  notmet: 'bg-status-notmet',
  insufficient: 'bg-status-insufficient',
  neutral: 'bg-status-neutral',
}
