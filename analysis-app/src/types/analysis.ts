export type AnalysisStatus = 'in_progress' | 'completed' | 'failed'

export type Severity = 'high' | 'medium' | 'low'

export type ReadinessLevel = 'high' | 'medium' | 'low'

/** The backend's score group codes. */
export type ScoreGroupId = 'ELIGIBILITY' | 'DOCS_GOVERNANCE' | 'POST_LISTING' | 'SUBMISSION'

export interface ScoreGroup {
  id: ScoreGroupId
  name: string
  /** Weight in the overall score, as a percentage. */
  weight: number
  /** 0–100, or null when nothing in the group could be scored (it does not count in the overall score). */
  score: number | null
}

/** A critical requirement that caps the level at low, and why. */
export interface CriticalItem {
  checklistId: string
  /** not_met: the requirement is not met. no_evidence: nothing in the uploaded documents shows it. */
  reason: 'not_met' | 'no_evidence'
}

export interface AnalysisResult {
  /** 0–100. */
  score: number
  level: ReadinessLevel
  /** True when a critical item is not met (or has no evidence) and the level is capped at low. */
  cappedByCriticalItem: boolean
  criticalItems: CriticalItem[]
  groups: ScoreGroup[]
  /** A short written summary for the report, written by the backend from the results (Arabic). */
  summary?: string
  /** The same summary in English, for the report in the English interface. */
  summaryEn?: string
}

/**
 * Results keep the English from the API and the Arabic next to it. Screens pick one with pickText()
 * (i18n/language.ts): the Arabic in the Arabic interface (the English when the Arabic is missing, as on older
 * assessments), the English in the English interface.
 */
export interface Gap {
  id: string
  title: string
  titleAr?: string
  description: string
  descriptionAr?: string
  severity: Severity
  reference: string
}

/**
 * A requirement's status. not_met and insufficient stay separate: missing evidence is not proof of non-compliance.
 * not_applicable and pending are not scored.
 */
export type RequirementStatus = 'met' | 'partially_met' | 'not_met' | 'insufficient' | 'not_applicable' | 'pending'

/** The evaluator's verdict on one article (regulation paragraph) of a requirement. */
export type ArticleVerdict = 'covered' | 'partly' | 'violated' | 'missing' | 'not_shown' | 'not_applicable'

export interface Article {
  /** The article reference, e.g. "16(2)". */
  id: string
  verdict: ArticleVerdict
  /** The regulation text of the article (English); textAr is the official Arabic when there is one. */
  text: string
  textAr?: string
  /** Why the verdict was given (English); noteAr is its Arabic translation when there is one. */
  note?: string
  noteAr?: string
  /** The words quoted from the company's document, only when the quote was found on that page. */
  quote?: string
  document?: string
  page?: number
}

/** One evaluated requirement (every scored row of the assessment, not only the gaps). */
export interface RequirementResult {
  id: string
  group: ScoreGroupId | null
  status: RequirementStatus
  /** high or medium for a gap; null when it is not a gap. */
  severity: Severity | null
  /**
   * At most 8 words (or the beginning of the regulation text and "…"): the row title in the gaps list. Arabic only
   * (the API's short_title); the English interface uses shortTitleFor() in pages/results/dashboard.ts.
   */
  shortTitle: string
  /** The full regulation text (English); titleAr is the official Arabic when available. */
  title: string
  titleAr?: string
  reference: string
  /** The gap explanation, for requirements checked by code (no articles), in English and Arabic. */
  explanation?: string
  explanationAr?: string
  articles: Article[]
}

export interface Recommendation {
  id: string
  title: string
  titleAr?: string
  description: string
  descriptionAr?: string
  priority: Severity
  /** The axis and status of the requirement the recommendation belongs to (same checklist_id), for the filters. */
  group: ScoreGroupId | null
  status: RequirementStatus
}

/** A requirement for the stage after the company hires its advisors (WITH_ADVISORS): listed, never scored. */
export interface NextStep {
  id: string
  /** The requirement as stored in the checklist (English). */
  title: string
  /** The official Arabic title, when the backend sends one; the report shows `title` otherwise. */
  titleAr?: string
  reference: string
}

export interface Analysis {
  /** Opaque identifier from the backend. Display it as-is; never parse it. */
  id: string
  /** ISO 8601 timestamp. */
  createdAt: string
  status: AnalysisStatus
  /** Set once completed (also in the history list). */
  overallScore: number | null
  level: ReadinessLevel | null
  /** Only from getAnalysis, once completed. */
  result?: AnalysisResult
  /** The documents the analysis was run on, for the report (absent for analyses saved before this was kept). */
  files?: { slotId: string; name: string }[]
  /** Requirements for the stage after the company hires its advisors: listed in the report, never scored. */
  nextSteps?: NextStep[]
  gaps?: Gap[]
  recommendations?: Recommendation[]
  /** Every evaluated requirement, for the gaps list. Only from getAnalysis, once completed. */
  requirements?: RequirementResult[]
}

/** One file chosen on the upload screen, tagged with its slot. */
export interface AnalysisUpload {
  /** The document type code (evidence_document), e.g. "financial_statements". */
  slotId: string
  file: File
}
