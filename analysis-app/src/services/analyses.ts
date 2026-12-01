import type {
  Analysis,
  AnalysisResult,
  AnalysisStatus,
  AnalysisUpload,
  Article,
  ArticleVerdict,
  Gap,
  ReadinessLevel,
  Recommendation,
  RequirementResult,
  RequirementStatus,
  ScoreGroupId,
  Severity,
} from '../types/analysis'
import { strings } from '../config/strings'
import { getLanguage, type Language } from '../i18n/language'
import { getCurrentAccount } from './accountCache'
import { me } from './auth'
import { ApiError } from './errors'
import { apiDownload, apiRequest } from './http'

/** GET /assessments: one line of the history. */
interface AssessmentSummaryDto {
  id: number
  created_at: string
  status: AnalysisStatus
  overall_score: number | null
  readiness_level: 'High' | 'Medium' | 'Low' | null
}

interface AssessmentElementDto {
  element_id: string
  text: string
  text_ar: string | null
  verdict: string
  document: string | null
  page: number | null
  quote: string | null
  quote_verified: boolean
  note: string | null
  note_ar: string | null
}

interface AssessmentResultDto {
  checklist_id: string
  title: string | null
  reference: string | null
  score_group: ScoreGroupId | null
  status: string | null
  short_title: string
  elements: AssessmentElementDto[]
  severity: Severity | null
  gap: string | null
  recommendation: string | null
  // The same texts in Arabic (ar1.1), next to the English. null on assessments saved before the Arabic output;
  // a text whose translation failed its checks is kept in English inside them.
  title_ar: string | null
  status_ar: string | null
  gap_ar: string | null
  recommendation_ar: string | null
}

/** An Arabic text from the API, or undefined when it is missing or blank (the screens then show the English). */
const arabic = (text: string | null | undefined): string | undefined => (text?.trim() ? text : undefined)

/** GET /assessments/{id} and POST /assessments. */
interface AssessmentDto extends AssessmentSummaryDto {
  summary: string | null
  summary_en?: string | null
  documents: { document_type: string; original_name: string }[]
  // title_ar: read when the backend sends it; next_steps has no Arabic title yet.
  next_steps: { checklist_id: string; title: string | null; title_ar?: string | null; reference: string | null }[]
  capped_by_critical_item: boolean
  critical_items: { checklist_id: string; status: string }[]
  groups: { group: ScoreGroupId; weight: number; score: number | null }[]
  results: AssessmentResultDto[]
}

interface DocumentDto {
  id: number
}

const SEVERITY_ORDER: Record<Severity, number> = { high: 0, medium: 1, low: 2 }

function toLevel(level: AssessmentSummaryDto['readiness_level']): ReadinessLevel | null {
  return level ? (level.toLowerCase() as ReadinessLevel) : null
}

function toSummary(dto: AssessmentSummaryDto): Analysis {
  return {
    id: String(dto.id),
    createdAt: dto.created_at,
    status: dto.status,
    overallScore: dto.overall_score,
    level: toLevel(dto.readiness_level),
  }
}

function toResult(dto: AssessmentDto): AnalysisResult | undefined {
  const level = toLevel(dto.readiness_level)
  if (dto.overall_score === null || !level) return undefined
  return {
    score: dto.overall_score,
    level,
    cappedByCriticalItem: dto.capped_by_critical_item,
    criticalItems: dto.critical_items.map((item) => ({
      checklistId: item.checklist_id,
      reason: item.status === 'Not Met' ? 'not_met' : 'no_evidence',
    })),
    groups: dto.groups.map((g) => ({
      id: g.group,
      // A getter: the name is read when shown, in the current language (config/strings.ts, rule 1).
      get name() {
        return strings.analysis.groups[g.group]
      },
      weight: g.weight,
      score: g.score,
    })),
    summary: dto.summary ?? undefined,
    summaryEn: dto.summary_en ?? undefined,
  }
}

/** A gap for every result with a severity (not met, partly met or without evidence), most severe first. */
function gapResults(dto: AssessmentDto): (AssessmentResultDto & { severity: Severity })[] {
  return dto.results
    .filter((r): r is AssessmentResultDto & { severity: Severity } => r.severity !== null)
    .sort((a, b) => SEVERITY_ORDER[a.severity] - SEVERITY_ORDER[b.severity])
}

function toGaps(dto: AssessmentDto): Gap[] {
  return gapResults(dto).map((r) => ({
    id: r.checklist_id,
    title: r.title ?? r.checklist_id,
    titleAr: arabic(r.title_ar),
    description: r.gap ?? r.status ?? '',
    // Without a gap text the status is shown, as in English.
    descriptionAr: arabic(r.gap_ar) ?? (r.gap ? undefined : arabic(r.status_ar)),
    severity: r.severity,
    reference: r.reference ?? r.checklist_id,
  }))
}

function toRecommendations(dto: AssessmentDto): Recommendation[] {
  return gapResults(dto)
    .filter((r) => r.recommendation || arabic(r.recommendation_ar))
    .map((r) => ({
      id: r.checklist_id,
      title: r.title ?? r.checklist_id,
      titleAr: arabic(r.title_ar),
      description: r.recommendation ?? '',
      descriptionAr: arabic(r.recommendation_ar),
      priority: r.severity,
      // From the result it is built from: a recommendation has no axis or status of its own.
      group: r.score_group,
      status: toStatus(r.status),
    }))
}

const STATUS: Record<string, RequirementStatus> = {
  Met: 'met',
  'Partially Met': 'partially_met',
  'Not Met': 'not_met',
  'Insufficient Evidence': 'insufficient',
  'Not Applicable': 'not_applicable',
}
/** Pending AI Review, or anything new, is shown as pending: never counted as met or not met. */
function toStatus(status: string | null): RequirementStatus {
  return (status && STATUS[status]) || 'pending'
}

const VERDICTS: ArticleVerdict[] = ['covered', 'partly', 'violated', 'missing', 'not_shown', 'not_applicable']

function toArticle(e: AssessmentElementDto): Article {
  const verified = e.quote_verified && Boolean(e.quote?.trim())
  return {
    id: e.element_id,
    verdict: VERDICTS.includes(e.verdict as ArticleVerdict) ? (e.verdict as ArticleVerdict) : 'not_shown',
    text: e.text,
    textAr: arabic(e.text_ar),
    note: e.note?.trim() ? e.note : undefined,
    noteAr: arabic(e.note_ar),
    // Only a quote the backend found on that page is evidence; its file and page come with it.
    quote: verified ? (e.quote ?? undefined) : undefined,
    document: verified ? (e.document ?? undefined) : undefined,
    page: verified ? (e.page ?? undefined) : undefined,
  }
}

function toRequirements(dto: AssessmentDto): RequirementResult[] {
  return dto.results.map((r) => ({
    id: r.checklist_id,
    group: r.score_group,
    status: toStatus(r.status),
    severity: r.severity,
    shortTitle: r.short_title,
    title: r.title ?? r.checklist_id,
    titleAr: arabic(r.title_ar),
    reference: r.reference ?? r.checklist_id,
    explanation: r.gap?.trim() ? r.gap : undefined,
    explanationAr: arabic(r.gap_ar),
    articles: r.elements.map(toArticle),
  }))
}

function toAnalysis(dto: AssessmentDto): Analysis {
  const analysis = toSummary(dto)
  if (dto.status !== 'completed') return analysis
  return {
    ...analysis,
    result: toResult(dto),
    gaps: toGaps(dto),
    recommendations: toRecommendations(dto),
    requirements: toRequirements(dto),
    // Analyses saved before the document list was kept have none: the report then hides the section.
    files: dto.documents.length
      ? dto.documents.map((d) => ({ slotId: d.document_type, name: d.original_name }))
      : undefined,
    nextSteps: dto.next_steps.map((s) => ({
      id: s.checklist_id,
      title: s.title ?? s.checklist_id,
      titleAr: arabic(s.title_ar),
      reference: s.reference ?? s.checklist_id,
    })),
  }
}

async function currentCompanyId(): Promise<string> {
  const account = getCurrentAccount() ?? (await me())
  return account.company.id
}

/**
 * Replaces the company's documents with the chosen files, then starts an assessment.
 * The assessment runs in the background: the result starts in_progress; poll getAnalysis.
 * Documents from earlier analyses are removed first, so the result reflects exactly the
 * files on the screen (past results keep their own evidence text).
 */
export async function createAnalysis(files: AnalysisUpload[]): Promise<Analysis> {
  const [latest] = await apiRequest<AssessmentSummaryDto[]>('/assessments', { auth: true })
  // Removing documents while an assessment reads them would change its result.
  if (latest?.status === 'in_progress') throw new ApiError('assessment_in_progress', { assessmentId: String(latest.id) })

  const base = `/companies/${encodeURIComponent(await currentCompanyId())}/documents`
  const existing = await apiRequest<DocumentDto[]>(base, { auth: true })
  for (const document of existing) {
    await apiRequest<void>(`${base}/${document.id}`, { method: 'DELETE', auth: true })
  }

  // One request per document type; several files of a type go together.
  const byType = new Map<string, File[]>()
  for (const { slotId, file } of files) byType.set(slotId, [...(byType.get(slotId) ?? []), file])
  for (const [documentType, typeFiles] of byType) {
    const form = new FormData()
    form.append('document_type', documentType)
    for (const file of typeFiles) form.append('file', file)
    await apiRequest<unknown>(base, { method: 'POST', body: form, auth: true })
  }

  return toAnalysis(await apiRequest<AssessmentDto>('/assessments', { method: 'POST', auth: true }))
}

export async function getAnalysis(id: string): Promise<Analysis> {
  return toAnalysis(await apiRequest<AssessmentDto>(`/assessments/${encodeURIComponent(id)}`, { auth: true }))
}

/** The company's analyses, newest first (summaries: no result, gaps or recommendations). */
export async function listAnalyses(): Promise<Analysis[]> {
  return (await apiRequest<AssessmentSummaryDto[]>('/assessments', { auth: true })).map(toSummary)
}

/**
 * Downloads the readiness report PDF, made on the server for one of the company's completed analyses, and saves
 * it with the server's file name (company name and analysis date). Nothing is kept after the save.
 */
/** Downloads the report PDF in the given language (default: the interface language). */
export async function downloadReportPdf(id: string, language: Language = getLanguage()): Promise<void> {
  const { blob, filename } = await apiDownload(`/assessments/${encodeURIComponent(id)}/report.pdf?lang=${language}`)
  const url = URL.createObjectURL(blob)
  try {
    const link = document.createElement('a')
    link.href = url
    link.download = filename ?? `adrej-report-${id}.pdf`
    document.body.append(link)
    link.click()
    link.remove()
  } finally {
    // Give the browser a moment to start the save before the in-memory copy is released.
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
}

export async function getLatestAnalysis(): Promise<Analysis | null> {
  const [latest] = await listAnalyses()
  return latest ?? null
}
