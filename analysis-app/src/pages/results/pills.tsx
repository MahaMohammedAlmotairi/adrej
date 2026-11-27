import type { ReactNode } from 'react'
import { strings, stringsFor } from '../../config/strings'
import type { Language } from '../../i18n/language'
import type { ArticleVerdict, RequirementStatus, Severity } from '../../types/analysis'
import { cn } from '../../utils/cn'
import { formatNumber } from './dashboard'
import { SEVERITY_TONE, STATUS_TONE, VERDICT_TONE, type Tone } from './tones'

const TONE_PILL: Record<Tone, string> = {
  // Text tokens per theme (tokens.css): mixing with black, as before, made the text unreadable in the dark theme.
  met: 'bg-status-met/10 text-status-met-text',
  partial: 'bg-status-partial/15 text-status-partial-text',
  notmet: 'bg-status-notmet/10 text-status-notmet-text',
  insufficient: 'bg-status-insufficient/15 text-status-insufficient-text',
  neutral: 'bg-status-neutral/40 text-muted',
}

function Pill({ tone, children }: { tone: Tone; children: ReactNode }) {
  return (
    <span className={cn('inline-flex shrink-0 items-center rounded-full px-2.5 font-semibold whitespace-nowrap', TONE_PILL[tone])}>
      {children}
    </span>
  )
}

export function StatusPill({ status }: { status: RequirementStatus }) {
  return <Pill tone={STATUS_TONE[status]}>{strings.requirementStatus[status]}</Pill>
}

export function VerdictPill({ verdict }: { verdict: ArticleVerdict }) {
  return <Pill tone={VERDICT_TONE[verdict]}>{strings.verdicts[verdict]}</Pill>
}

/** `language`: as in ReadinessDashboard (the on-screen report passes "ar"). */
export function SeverityPill({ severity, language }: { severity: Severity; language?: Language }) {
  return <Pill tone={SEVERITY_TONE[severity]}>{(language ? stringsFor(language) : strings).severity[severity]}</Pill>
}

/** A number isolated left-to-right, so "35%" never shows as "%35" in Arabic text. */
export function Num({ value, decimals = 1, suffix = '' }: { value: number; decimals?: number; suffix?: string }) {
  return (
    <bdi dir="ltr" className="tabular">
      {formatNumber(value, decimals)}
      {suffix}
    </bdi>
  )
}
