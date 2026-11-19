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
  /** A short written summary for the report, written by the backend from the results. */
  summary?: string
}

/**
 * Results keep the English from the API and the Arabic next to it. Screens show the Arabic (titleAr,
 * descriptionAr) and fall back to the English only when the Arabic is missing (older assessments).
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

export interface Recommendation {
  id: string
  title: string
  titleAr?: string
  description: string
  descriptionAr?: string
  priority: Severity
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
}

/** One file chosen on the upload screen, tagged with its slot. */
export interface AnalysisUpload {
  /** The document type code (evidence_document), e.g. "financial_statements". */
  slotId: string
  file: File
}
