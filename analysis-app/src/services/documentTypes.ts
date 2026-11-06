import type { DocumentType } from '../types/documentType'
import { mockDocumentTypes } from './mock/documentTypes'
import { networkDelay } from './mock/latency'

/**
 * The documents the company can upload. Mock for now, with the signature the real
 * GET /document-types call will have; switching to the backend only changes this file.
 */
export async function getDocumentTypes(): Promise<DocumentType[]> {
  await networkDelay()
  return mockDocumentTypes.map((type) => ({ ...type }))
}
