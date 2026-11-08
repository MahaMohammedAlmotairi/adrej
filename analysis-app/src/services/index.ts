/**
 * The only module screens import for data. Auth and the company profile use
 * the real backend; analyses (analyses.ts) and document types (documentTypes.ts)
 * are still mocks with the same signatures the real API will have.
 */
export { createAnalysis, getAnalysis, getLatestAnalysis, listAnalyses } from './analyses'
export {
  forgotPassword,
  hasStoredSession,
  login,
  logout,
  me,
  register,
  resendOtp,
  resetPassword,
  verifyOtp,
  verifyResetCode,
} from './auth'
export { getCompanyProfile, updateCompanyProfile } from './company'
export { getDocumentTypes } from './documentTypes'
export { ApiError, type ApiErrorCode, type ApiErrorExtra } from './errors'
export { onUnauthorized } from './http'
