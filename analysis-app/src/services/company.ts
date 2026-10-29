import type { CompanyProfile } from '../types/company'
import { me } from './auth'

/** The signed-in user's company, from /auth/me. Read-only: the backend has no edit endpoint yet. */
export async function getCompanyProfile(): Promise<CompanyProfile> {
  const { company } = await me()
  return { companyId: company.id, companyName: company.name }
}
