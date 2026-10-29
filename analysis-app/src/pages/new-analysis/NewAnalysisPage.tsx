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

interface SlotValue {
  file?: File
  error?: string
}

const validationMessages: Record<FileValidationError, string> = {
  invalid_type: strings.upload.invalidType,
  too_large: strings.upload.tooLarge,
}

/** Upload screen. Analyses can only start once the company profile has a name. */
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
          <UploadForm />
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

function UploadForm() {
  const navigate = useNavigate()
  const [slots, setSlots] = useState<Record<string, SlotValue>>({})
  const [submitting, setSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [simulateRejection, setSimulateRejection] = useState(false)

  const canSubmit = UPLOAD_SLOTS.every((slot) => !slot.required || slots[slot.id]?.file) && !submitting

  function selectFile(slotId: string, file: File) {
    const error = validateFile(file)
    setSlots((prev) => ({ ...prev, [slotId]: error ? { error: validationMessages[error] } : { file } }))
  }

  function removeFile(slotId: string) {
    setSlots((prev) => ({ ...prev, [slotId]: {} }))
  }

  function slotState(value: SlotValue | undefined): UploadSlotState {
    if (value?.file) return submitting ? 'uploading' : 'uploaded'
    if (value?.error) return 'error'
    return 'empty'
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (!canSubmit) return
    const uploads: AnalysisUpload[] = UPLOAD_SLOTS.flatMap((slot) => {
      const file = slots[slot.id]?.file
      return file ? [{ slotId: slot.id, file }] : []
    })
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
            const value = slots[slot.id]
            return (
              <FileUploadSlot
                key={slot.id}
                label={slot.label}
                required={slot.required}
                helperText={strings.upload.helper}
                accept={FILE_ACCEPT_ATTRIBUTE}
                state={slotState(value)}
                fileName={value?.file?.name}
                fileSize={value?.file?.size}
                error={value?.error}
                disabled={submitting}
                onSelect={(file) => selectFile(slot.id, file)}
                onRemove={() => removeFile(slot.id)}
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
