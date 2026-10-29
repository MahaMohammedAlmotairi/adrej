import type { CompanyProfile } from '../../types/company'
import { requireUserEmail } from './session'
import { readJson, writeJson } from './storage'

const COMPANIES_KEY = 'adrej.mock.companies'

/** One company per signed-in user, keyed by email. */
let companies = readJson<Record<string, CompanyProfile>>(COMPANIES_KEY, {})

/** The signed-in user's company, created with an empty name on first access. */
export function currentCompany(): CompanyProfile {
  const email = requireUserEmail()
  if (!companies[email]) {
    const sequence = Object.keys(companies).length + 1
    companies = { ...companies, [email]: { companyId: `CO-${String(sequence).padStart(4, '0')}`, companyName: '' } }
    writeJson(COMPANIES_KEY, companies)
  }
  return companies[email]
}

export function saveCompanyName(companyName: string): CompanyProfile {
  const email = requireUserEmail()
  const updated = { ...currentCompany(), companyName }
  companies = { ...companies, [email]: updated }
  writeJson(COMPANIES_KEY, companies)
  return updated
}
