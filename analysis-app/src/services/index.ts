/**
 * The only module screens import for data. Everything behind it is a mock
 * today; to use the real backend, replace the implementations in auth.ts,
 * company.ts and analyses.ts and keep these signatures.
 */
export { createAnalysis, getAnalysis, getLatestAnalysis, listAnalyses } from './analyses'
export { getCurrentUser, login, logout } from './auth'
export { getCompanyProfile, updateCompanyName } from './company'
export { ApiError, type ApiErrorCode } from './errors'
