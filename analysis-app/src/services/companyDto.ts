/** The backend's company shape (snake_case) and its mapping to the camelCase Company type. */

import type { Company } from '../types/auth'
import type { LegalForm, Market, ProfileAnswers, ProfileField } from '../types/company'

export interface CompanyDto {
  id: number | string
  name: string
  legal_form: LegalForm | null
  market: Market | null
  expected_market_value: number | null
  public_ownership_percentage: number | null
  has_employee_share_plan: boolean | null
  has_material_restructuring: boolean | null
  material_restructuring_completed_on: string | null
  has_government_approvals: boolean | null
  created_at: string
  profile_complete: boolean
  missing_fields: string[]
}

const snakeToCamel = (name: string) => name.replace(/_([a-z])/g, (_, c: string) => c.toUpperCase())

export const toCompany = (dto: CompanyDto): Company => ({
  id: String(dto.id),
  name: dto.name,
  createdAt: dto.created_at,
  legalForm: dto.legal_form,
  market: dto.market,
  expectedMarketValue: dto.expected_market_value,
  publicOwnershipPercentage: dto.public_ownership_percentage,
  hasEmployeeSharePlan: dto.has_employee_share_plan,
  hasMaterialRestructuring: dto.has_material_restructuring,
  materialRestructuringCompletedOn: dto.material_restructuring_completed_on,
  hasGovernmentApprovals: dto.has_government_approvals,
  profileComplete: dto.profile_complete,
  missingFields: dto.missing_fields.map(snakeToCamel) as ProfileField[],
})

/** Request body for PUT /profile. */
export const toProfileUpdateDto = (answers: ProfileAnswers) => ({
  legal_form: answers.legalForm,
  market: answers.market,
  expected_market_value: answers.expectedMarketValue,
  public_ownership_percentage: answers.publicOwnershipPercentage,
  has_employee_share_plan: answers.hasEmployeeSharePlan,
  has_material_restructuring: answers.hasMaterialRestructuring,
  material_restructuring_completed_on: answers.materialRestructuringCompletedOn,
  has_government_approvals: answers.hasGovernmentApprovals,
})
