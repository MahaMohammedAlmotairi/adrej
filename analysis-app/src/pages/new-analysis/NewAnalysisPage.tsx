import { Building2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { Button } from '../../components/Button'
import { Card } from '../../components/Card'
import { EmptyState } from '../../components/EmptyState'
import { ErrorState } from '../../components/ErrorState'
import { FileUploadSlot, type UploadSlotState } from '../../components/FileUploadSlot'
import { LoadingState } from '../../components/LoadingState'
import { PageHeader } from '../../components/PageHeader'
import { ROUTES } from '../../config/routes'
import { strings } from '../../config/strings'
import { UPLOAD_SLOTS } from '../../config/upload'
import { useAsync } from '../../hooks/useAsync'
import { createAnalysis, getCompanyProfile } from '../../services'
import type { AnalysisUpload } from '../../types/analysis'
import { errorMessage } from '../../utils/errors'
import { FILE_ACCEPT_ATTRIBUTE, validateFile, type FileValidationError } from '../../utils/files'
import { isolate } from '../../utils/format'

interface SlotValue {
  files: File[]
  /** Messages for files rejected in the last selection. */
  errors: string[]
}

const EMPTY_SLOT: SlotValue = { files: [], errors: [] }

const validationMessages: Record<FileValidationError, (name: string) => string> = {
  invalid_type: strings.upload.invalidType,
  too_large: strings.upload.tooLarge,
}

/** Two picks of the same file in one slot count as duplicates. */
function fileKey(file: File): string {
  return `${file.name}:${file.size}`
}

/**
 * Adds valid, non-duplicate files to a slot. Each file is checked on its own:
 * a rejected file gets an error naming it, and the rest are still added.
 */
function addFiles(slot: SlotValue, incoming: File[]): SlotValue {
  const files = [...slot.files]
  const keys = new Set(files.map(fileKey))
  const errors: string[] = []
  for (const file of incoming) {
    const error = validateFile(file)
    if (error) {
      // Isolated so a Latin file name keeps its order inside the Arabic message.
      errors.push(validationMessages[error](isolate(file.name)))
      continue
    }
    const key = fileKey(file)
    if (keys.has(key)) continue
    keys.add(key)
    files.push(file)
  }
  return { files, errors }
}

/**
 * Upload screen. The page needs a company name to show the form at all; starting
 * the analysis also needs a complete profile (checked when the user submits).
 */
export function NewAnalysisPage() {
  const navigate = useNavigate()
  const company = useAsync(getCompanyProfile)

  return (
    <>
      <PageHeader title={strings.upload.title} subtitle={strings.upload.subtitle} />
      {company.status === 'loading' && <LoadingState />}
      {company.status === 'error' && (
        <Card>
          <ErrorState text={strings.upload.companyLoadError} onRetry={company.reload} />
        </Card>
      )}
      {company.status === 'success' &&
        (company.data.companyName ? (
          <UploadForm profileComplete={company.data.profileComplete} />
        ) : (
          <Card>
            <EmptyState
              icon={Building2}
              title={strings.upload.companyRequiredTitle}
              text={strings.upload.companyRequiredText}
              action={{ label: strings.upload.goToProfile, onClick: () => navigate(ROUTES.profile) }}
            />
          </Card>
        ))}
    </>
  )
}

function UploadForm({ profileComplete }: { profileComplete: boolean }) {
  const navigate = useNavigate()
  const [slots, setSlots] = useState<Record<string, SlotValue>>({})
  const [submitting, setSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [showProfileRequired, setShowProfileRequired] = useState(false)
  const [simulateRejection, setSimulateRejection] = useState(false)

  const canSubmit =
    UPLOAD_SLOTS.every((slot) => !slot.required || (slots[slot.id]?.files.length ?? 0) > 0) && !submitting

  function selectFiles(slotId: string, incoming: File[]) {
    setSlots((prev) => ({ ...prev, [slotId]: addFiles(prev[slotId] ?? EMPTY_SLOT, incoming) }))
  }

  function removeFile(slotId: string, key: string) {
    setSlots((prev) => {
      const slot = prev[slotId] ?? EMPTY_SLOT
      return { ...prev, [slotId]: { ...slot, files: slot.files.filter((file) => fileKey(file) !== key) } }
    })
  }

  function slotState(value: SlotValue): UploadSlotState {
    if (value.files.length > 0) return submitting ? 'uploading' : 'uploaded'
    if (value.errors.length > 0) return 'error'
    return 'empty'
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (!canSubmit) return
    // profile_complete comes from the backend; the rule itself is not repeated here.
    if (!profileComplete) {
      setShowProfileRequired(true)
      return
    }
    const uploads: AnalysisUpload[] = UPLOAD_SLOTS.flatMap((slot) =>
      (slots[slot.id]?.files ?? []).map((file) => ({ slotId: slot.id, file })),
    )
    setSubmitting(true)
    setSubmitError(null)
    try {
      const analysis = await createAnalysis(uploads, { simulateRejection })
      navigate(ROUTES.analysis(analysis.id))
    } catch (error) {
      setSubmitError(`${strings.upload.submitError} ${errorMessage(error)}`)
      setSubmitting(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} noValidate>
      <Card>
        <div className="grid gap-6 md:grid-cols-2">
          {UPLOAD_SLOTS.map((slot) => {
            const value = slots[slot.id] ?? EMPTY_SLOT
            return (
              <FileUploadSlot
                key={slot.id}
                label={slot.label}
                required={slot.required}
                helperText={strings.upload.helper}
                accept={FILE_ACCEPT_ATTRIBUTE}
                state={slotState(value)}
                files={value.files.map((file) => ({ key: fileKey(file), name: file.name, size: file.size }))}
                errors={value.errors}
                disabled={submitting}
                onSelect={(files) => selectFiles(slot.id, files)}
                onRemove={(key) => removeFile(slot.id, key)}
              />
            )
          })}
        </div>

        <div className="mt-8 flex flex-col gap-4 border-t border-border pt-6">
          {import.meta.env.DEV && (
            <label className="flex w-fit cursor-pointer items-center gap-2 text-sm text-muted">
              <input
                type="checkbox"
                checked={simulateRejection}
                onChange={(e) => setSimulateRejection(e.target.checked)}
                disabled={submitting}
                className="size-4 accent-primary"
              />
              {strings.upload.simulateRejection}
            </label>
          )}
          {showProfileRequired && (
            <div
              role="alert"
              className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger"
            >
              <span>{strings.upload.profileIncomplete}</span>
              <Button variant="secondary" size="sm" to={ROUTES.profile}>
                {strings.upload.goToProfile}
              </Button>
            </div>
          )}
          {submitError && (
            <p role="alert" className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">
              {submitError}
            </p>
          )}
          <div>
            <Button type="submit" disabled={!canSubmit} loading={submitting}>
              {strings.upload.submit}
            </Button>
          </div>
        </div>
      </Card>
    </form>
  )
}
