export type AnalysisStatus = 'in_progress' | 'completed' | 'rejected' | 'failed'

/** 1 = company type check, 2 = file analysis. */
export type AnalysisStep = 1 | 2

export type Severity = 'high' | 'medium' | 'low'

export type ReadinessLevel = 'high' | 'medium' | 'low'

export interface AnalysisFile {
  slotId: string
  name: string
  size: number
  type: string
}

export interface ScoreGroup {
  id: string
  name: string
  /** Weight in the overall score, as a percentage. */
  weight: number
  /** 0–100. */
  score: number
}

export interface AnalysisResult {
  /** 0–100. */
  score: number
  level: ReadinessLevel
  /** True when a critical item is not met and the level is capped at low. */
  cappedByCriticalItem: boolean
  summary: string
  groups: ScoreGroup[]
}

export interface Gap {
  id: string
  title: string
  description: string
  severity: Severity
  reference: string
}

export interface Recommendation {
  id: string
  title: string
  description: string
  priority: Severity
}

export interface Analysis {
  /** Opaque identifier from the backend. Display it as-is; never parse it. */
  id: string
  companyId: string
  /** ISO 8601 timestamp. */
  createdAt: string
  status: AnalysisStatus
  files: AnalysisFile[]
  currentStep: AnalysisStep
  result?: AnalysisResult
  gaps?: Gap[]
  recommendations?: Recommendation[]
  rejectionReason?: string
}

/** One file chosen on the upload screen, tagged with its slot. */
export interface AnalysisUpload {
  /** The document type code (evidence_document), e.g. "financial_statements". */
  slotId: string
  file: File
}

export interface CreateAnalysisOptions {
  /** Development only: make the company type check fail. */
  simulateRejection?: boolean
}
