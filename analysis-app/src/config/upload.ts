/** Each accepted extension with the MIME types browsers report for it. PDF only, matching the backend. */
export const ACCEPTED_FILE_TYPES: { extension: string; mimeTypes: string[] }[] = [
  { extension: '.pdf', mimeTypes: ['application/pdf'] },
]

/** Per-file limit. The single place to change it on the frontend; keep it equal to the backend's MAX_UPLOAD_MB. */
export const MAX_FILE_SIZE_MB = 50
export const MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024
