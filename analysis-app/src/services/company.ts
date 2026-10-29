import { COMPANY_NAME_MAX_LENGTH } from '../config/company'
import type { CompanyProfile } from '../types/company'
import { ApiError } from './errors'
import { currentCompany, saveCompanyName } from './mock/companyStore'
import { networkDelay } from './mock/latency'

export async function getCompanyProfile(): Promise<CompanyProfile> {
  await networkDelay()
  return currentCompany()
}

/** Saves the trimmed name. Rejects empty or overlong names with `validation_error`. */
export async function updateCompanyName(name: string): Promise<CompanyProfile> {
  await networkDelay()
  const trimmed = name.trim()
  if (!trimmed || trimmed.length > COMPANY_NAME_MAX_LENGTH) throw new ApiError('validation_error')
  return saveCompanyName(trimmed)
}
