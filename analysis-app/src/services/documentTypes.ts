import { strings } from '../config/strings'
import type { DocumentType } from '../types/documentType'
import { apiRequest } from './http'

/** GET /document-types (snake_case). */
interface DocumentTypeDto {
  code: string
  name_ar: string
  description_ar: string
  icon: string
  display_order: number
  condition_count: number
  critical_count: number
  required: boolean
  allow_multiple: boolean
}

/**
 * The documents the company can upload, with the checklist conditions that depend on each. Only the
 * pre-advisor documents: the stage after the advisors is shown as next steps in the report, not uploaded.
 */
export async function getDocumentTypes(): Promise<DocumentType[]> {
  const types = await apiRequest<DocumentTypeDto[]>('/document-types')
  return types.map((t) => ({
    code: t.code,
    nameAr: t.name_ar,
    descriptionAr: t.description_ar,
    icon: t.icon,
    conditionCount: t.condition_count,
    criticalCount: t.critical_count,
    displayOrder: t.display_order,
    allowMultiple: t.allow_multiple,
    required: t.required,
  }))
}

/**
 * A document type's name and description in the interface language. The API sends Arabic only, so the other
 * languages read them from strings.documentTypes by code; a code missing there shows the Arabic.
 */
export function documentTypeText(type: DocumentType): { name: string; description: string } {
  const translated = strings.documentTypes[type.code]
  return { name: translated?.name ?? type.nameAr, description: translated?.description ?? type.descriptionAr }
}
