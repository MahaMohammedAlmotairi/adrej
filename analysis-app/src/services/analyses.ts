import type { Analysis, AnalysisFile, AnalysisUpload, CreateAnalysisOptions } from '../types/analysis'
import { ApiError } from './errors'
import { getCurrentAccount } from './accountCache'
import { mockGaps, mockRecommendations, mockResult } from './mock/fixtures'
import { networkDelay } from './mock/latency'
import { readJson, writeJson } from './mock/storage'

const STORAGE_KEY = 'adrej.mock.analyses.v2'
const SEQUENCE_KEY = 'adrej.mock.analysisSequence'
const STEP_1_MS = 3000
const STEP_2_MS = 5000

/** What the mock persists. Status is derived from elapsed time on every read. */
interface StoredAnalysis {
  id: string
  companyId: string
  createdAt: string
  files: AnalysisFile[]
  rejectAtStep1: boolean
}

let records: StoredAnalysis[] = readJson<StoredAnalysis[]>(STORAGE_KEY, [])

function persist() {
  writeJson(STORAGE_KEY, records)
}

/** Short readable IDs: AN-0001, AN-0002, … */
function nextId(): string {
  const sequence = readJson<number>(SEQUENCE_KEY, 0) + 1
  writeJson(SEQUENCE_KEY, sequence)
  return `AN-${String(sequence).padStart(4, '0')}`
}

function toAnalysis(record: StoredAnalysis, now = Date.now()): Analysis {
  const elapsed = now - Date.parse(record.createdAt)
  const base = { id: record.id, companyId: record.companyId, createdAt: record.createdAt, files: record.files }

  if (elapsed < STEP_1_MS) return { ...base, status: 'in_progress', currentStep: 1 }
  if (record.rejectAtStep1) {
    return { ...base, status: 'rejected', currentStep: 1, rejectionReason: 'not_joint_stock_company' }
  }
  if (elapsed < STEP_1_MS + STEP_2_MS) return { ...base, status: 'in_progress', currentStep: 2 }
  return {
    ...base,
    status: 'completed',
    currentStep: 2,
    result: mockResult,
    gaps: mockGaps,
    recommendations: mockRecommendations,
  }
}

/** The real signed-in company (from /auth). The mock scopes analyses to it. */
function currentCompany() {
  const account = getCurrentAccount()
  if (!account) throw new ApiError('unauthorized')
  return { companyId: account.company.id, profileComplete: account.company.profileComplete }
}

/** The signed-in company's analyses, newest first. */
function companyRecords(): StoredAnalysis[] {
  const { companyId } = currentCompany()
  return records
    .filter((r) => r.companyId === companyId)
    .sort((a, b) => Date.parse(b.createdAt) - Date.parse(a.createdAt))
}

/** The analysis is attached to the signed-in user's company, whose profile must be complete. */
export async function createAnalysis(files: AnalysisUpload[], options: CreateAnalysisOptions = {}): Promise<Analysis> {
  await networkDelay()
  const company = currentCompany()
  if (!company.profileComplete) throw new ApiError('company_incomplete')
  const record: StoredAnalysis = {
    id: nextId(),
    companyId: company.companyId,
    createdAt: new Date().toISOString(),
    files: files.map(({ slotId, file }) => ({ slotId, name: file.name, size: file.size, type: file.type })),
    rejectAtStep1: Boolean(options.simulateRejection),
  }
  records = [record, ...records]
  persist()
  return toAnalysis(record)
}

export async function getAnalysis(id: string): Promise<Analysis> {
  await networkDelay()
  const record = companyRecords().find((r) => r.id === id)
  if (!record) throw new ApiError('not_found')
  return toAnalysis(record)
}

export async function listAnalyses(): Promise<Analysis[]> {
  await networkDelay()
  const now = Date.now()
  return companyRecords().map((r) => toAnalysis(r, now))
}

export async function getLatestAnalysis(): Promise<Analysis | null> {
  await networkDelay()
  const [latest] = companyRecords()
  return latest ? toAnalysis(latest) : null
}
