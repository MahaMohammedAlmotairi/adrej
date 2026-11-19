import { strings } from '../../config/strings'
import type { CompanyProfile, LegalForm, Market, ProfileAnswers, ProfileField } from '../../types/company'

/** What the inputs hold while editing. Numbers stay as typed text until saved. */
export interface ProfileFormState {
  legalForm: LegalForm | ''
  market: Market | ''
  marketCap: string
  publicFloat: string
  hasEmployeeSharePlan: boolean | null
  hasMaterialRestructuring: boolean | null
  materialRestructuringCompletedOn: string
  hasGovernmentApprovals: boolean | null
}

/** Error messages keyed like the backend's field errors (camelCase ProfileAnswers keys). */
export type ProfileFormErrors = Partial<Record<keyof ProfileAnswers, string>>

const t = strings.questions

export function toFormState(profile: CompanyProfile): ProfileFormState {
  return {
    legalForm: profile.legalForm ?? '',
    market: profile.market ?? '',
    marketCap: profile.expectedMarketValue?.toString() ?? '',
    publicFloat: profile.publicOwnershipPercentage?.toString() ?? '',
    hasEmployeeSharePlan: profile.hasEmployeeSharePlan,
    hasMaterialRestructuring: profile.hasMaterialRestructuring,
    materialRestructuringCompletedOn: profile.materialRestructuringCompletedOn ?? '',
    hasGovernmentApprovals: profile.hasGovernmentApprovals,
  }
}

/** Today's date in Saudi Arabia (UTC+3, no daylight saving), as YYYY-MM-DD; matches the backend. */
export function todayInRiyadh(): string {
  return new Date(Date.now() + 3 * 60 * 60 * 1000).toISOString().slice(0, 10)
}

/** Arabic-Indic / Persian digits → 0-9, Arabic decimal separator → ".", thousands separators removed. */
function normalizeNumber(text: string): string {
  return text
    .trim()
    .replace(/[٠-٩]/g, (d) => String(d.charCodeAt(0) - 0x0660))
    .replace(/[۰-۹]/g, (d) => String(d.charCodeAt(0) - 0x06f0))
    .replace(/٫/g, '.')
    .replace(/[,٬\s]/g, '')
}

/**
 * Checks the form and builds the PUT /profile body. Unanswered required questions are
 * allowed here (a partial profile can be saved); the backend reports what is still missing.
 */
export function validateProfileForm(form: ProfileFormState): { answers?: ProfileAnswers; errors: ProfileFormErrors } {
  const errors: ProfileFormErrors = {}

  let expectedMarketValue: number | null = null
  const marketCap = normalizeNumber(form.marketCap)
  if (marketCap) {
    if (!/^\d+$/.test(marketCap)) errors.expectedMarketValue = t.marketCap.invalid
    // Above this, JavaScript numbers lose precision.
    else if (!Number.isSafeInteger(Number(marketCap))) errors.expectedMarketValue = t.marketCap.tooLarge
    else expectedMarketValue = Number(marketCap)
  }

  let publicOwnershipPercentage: number | null = null
  const publicFloat = normalizeNumber(form.publicFloat)
  if (publicFloat) {
    const match = /^\d+(?:\.(\d+))?$/.exec(publicFloat)
    if (!match || Number(publicFloat) > 100) errors.publicOwnershipPercentage = t.publicFloat.invalid
    else if ((match[1]?.length ?? 0) > 2) errors.publicOwnershipPercentage = t.publicFloat.tooPrecise
    else publicOwnershipPercentage = Number(publicFloat)
  }

  const restructured = form.hasMaterialRestructuring === true
  if (restructured) {
    if (!form.materialRestructuringCompletedOn) errors.materialRestructuringCompletedOn = t.restructuringDate.required
    // ISO dates compare correctly as strings.
    else if (form.materialRestructuringCompletedOn > todayInRiyadh()) errors.materialRestructuringCompletedOn = t.restructuringDate.future
  }

  if (Object.keys(errors).length > 0) return { errors }
  return {
    errors,
    answers: {
      legalForm: form.legalForm || null,
      market: form.market || null,
      expectedMarketValue,
      publicOwnershipPercentage,
      hasEmployeeSharePlan: form.hasEmployeeSharePlan,
      hasMaterialRestructuring: form.hasMaterialRestructuring,
      // Cleared unless the answer is yes, as the backend does.
      materialRestructuringCompletedOn: restructured ? form.materialRestructuringCompletedOn : null,
      hasGovernmentApprovals: form.hasGovernmentApprovals,
    },
  }
}

/** DOM id of a field's wrapper, used by the "jump to" links in the progress panel. */
export const questionFieldId = (field: ProfileField) => `question-field-${field}`
