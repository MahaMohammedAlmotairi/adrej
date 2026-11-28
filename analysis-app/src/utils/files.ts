import { currentLocale } from '../config/locale'
import { ACCEPTED_FILE_TYPES, MAX_FILE_SIZE_BYTES } from '../config/upload'

export type FileValidationError = 'invalid_type' | 'too_large'

/** Value for <input accept>, listing extensions and MIME types. */
export const FILE_ACCEPT_ATTRIBUTE = ACCEPTED_FILE_TYPES.flatMap((t) => [t.extension, ...t.mimeTypes]).join(',')

/** Checks the extension and the MIME type together, then the size. */
export function validateFile(file: File): FileValidationError | null {
  const name = file.name.toLowerCase()
  const match = ACCEPTED_FILE_TYPES.find((t) => name.endsWith(t.extension))
  if (!match || !match.mimeTypes.includes(file.type)) return 'invalid_type'
  if (file.size > MAX_FILE_SIZE_BYTES) return 'too_large'
  return null
}

export function formatFileSize(bytes: number): string {
  const megabytes = bytes / (1024 * 1024)
  const [value, unit] = megabytes >= 1 ? [megabytes, 'megabyte'] : [bytes / 1024, 'kilobyte']
  return new Intl.NumberFormat(currentLocale(), {
    style: 'unit',
    unit,
    unitDisplay: 'short',
    maximumFractionDigits: 1,
  }).format(value)
}
