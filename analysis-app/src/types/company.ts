export type LegalForm = 'LLC' | 'JSC'
/** Only the Main Market is in scope for now. */
export type Market = 'Main'

/** The IPO readiness questions. null means "not answered yet". */
export interface ProfileAnswers {
  legalForm: LegalForm | null
  market: Market | null
  /** Optional. Whole riyals. */
  expectedMarketValue: number | null
  /** Optional. 0 to 100, up to two decimals. */
  publicOwnershipPercentage: number | null
  hasEmployeeSharePlan: boolean | null
  hasMaterialRestructuring: boolean | null
  /** ISO date (YYYY-MM-DD); only set when hasMaterialRestructuring is true. */
  materialRestructuringCompletedOn: string | null
  hasGovernmentApprovals: boolean | null
}

/** Profile fields the backend can report as missing. */
export type ProfileField = 'name' | keyof ProfileAnswers

/** Completeness is computed by the backend only; screens never re-derive it. */
export interface ProfileStatus {
  profileComplete: boolean
  /** camelCase field names, e.g. "legalForm". */
  missingFields: ProfileField[]
}

export interface CompanyProfile extends ProfileAnswers, ProfileStatus {
  /** Opaque identifier assigned by the backend. */
  companyId: string
  companyName: string
}
