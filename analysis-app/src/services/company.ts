import type { Company } from '../types/auth'
import type { CompanyProfile, ProfileAnswers } from '../types/company'
import { getCurrentAccount, setCurrentAccount } from './accountCache'
import { me } from './auth'
import { toCompany, toProfileUpdateDto, type CompanyDto } from './companyDto'
import { apiRequest } from './http'

const toProfile = ({ id, name, createdAt: _createdAt, ...rest }: Company): CompanyProfile => ({
  companyId: id,
  companyName: name,
  ...rest,
})

/** The signed-in user's company, from /auth/me (which also refreshes the cached account). */
export async function getCompanyProfile(): Promise<CompanyProfile> {
  const { company } = await me()
  return toProfile(company)
}

/** Saves the readiness answers (PUT /profile replaces all of them). The name is not editable. */
export async function updateCompanyProfile(answers: ProfileAnswers): Promise<CompanyProfile> {
  const dto = await apiRequest<CompanyDto>('/profile', { method: 'PUT', body: toProfileUpdateDto(answers), auth: true })
  const company = toCompany(dto)
  const account = getCurrentAccount()
  if (account) setCurrentAccount({ ...account, company })
  return toProfile(company)
}
