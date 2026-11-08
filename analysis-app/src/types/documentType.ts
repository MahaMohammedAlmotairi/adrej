/** A document the company can upload, as GET /document-types will return it (camelCase). */
export interface DocumentType {
  /** The backend's evidence_document value, e.g. "financial_statements". Used as the upload slot id. */
  code: string
  nameAr: string
  descriptionAr: string
  /** Emoji from the API. Not shown: titles are plain text. */
  icon: string
  /** Checklist conditions that depend on this document. */
  conditionCount: number
  /** How many of those conditions are critical (a Not Met caps the readiness level at Low). */
  criticalCount: number
  displayOrder: number
  allowMultiple: boolean
  /** An analysis cannot start without at least one file of this type. */
  required: boolean
  /** For the stage after the company hires its advisors; no condition is scored on it yet. */
  afterAdvisors: boolean
}
