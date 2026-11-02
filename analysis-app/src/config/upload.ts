export interface UploadSlotConfig {
  id: string
  label: string
  required: boolean
}

/** Rename slots here; the upload screen renders them in this order. */
export const UPLOAD_SLOTS: UploadSlotConfig[] = [
  { id: 'file-1', label: 'الملف 1', required: true },
  { id: 'file-2', label: 'الملف 2', required: false },
  { id: 'file-3', label: 'الملف 3', required: false },
  { id: 'file-4', label: 'الملف 4', required: false },
  { id: 'file-5', label: 'الملف 5', required: false },
  { id: 'file-6', label: 'الملف 6', required: false },
]

/** Each accepted extension with the MIME types browsers report for it. */
export const ACCEPTED_FILE_TYPES: { extension: string; mimeTypes: string[] }[] = [
  { extension: '.pdf', mimeTypes: ['application/pdf'] },
  { extension: '.doc', mimeTypes: ['application/msword'] },
  {
    extension: '.docx',
    mimeTypes: ['application/vnd.openxmlformats-officedocument.wordprocessingml.document'],
  },
]

/** Per-file limit. The single place to change it on the frontend; keep it equal to the backend's MAX_UPLOAD_MB. */
export const MAX_FILE_SIZE_MB = 50
export const MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024
