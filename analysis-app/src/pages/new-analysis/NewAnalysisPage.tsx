import { Building2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { Badge } from '../../components/Badge'
import { Button } from '../../components/Button'
import { Card } from '../../components/Card'
import { EmptyState } from '../../components/EmptyState'
import { ErrorState } from '../../components/ErrorState'
import { FileUploadSlot, type UploadSlotState } from '../../components/FileUploadSlot'
import { LoadingState } from '../../components/LoadingState'
import { PageHeader } from '../../components/PageHeader'
import { StepProgress } from '../../components/StepProgress'
import { ROUTES } from '../../config/routes'
import { strings } from '../../config/strings'
import { useAsync } from '../../hooks/useAsync'
import { createAnalysis, getCompanyProfile, getDocumentTypes } from '../../services'
import type { AnalysisUpload } from '../../types/analysis'
import type { CompanyProfile } from '../../types/company'
import type { DocumentType } from '../../types/documentType'
import { errorMessage } from '../../utils/errors'
import { FILE_ACCEPT_ATTRIBUTE, validateFile, type FileValidationError } from '../../utils/files'
import { cn } from '../../utils/cn'
import { isolate } from '../../utils/format'
import { newAnalysisSteps, type FormStep } from '../analysis/steps'
import { QuestionsStep } from './QuestionsStep'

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

/** Critical documents first, then the ones more conditions depend on, then the backend's display order. */
function sortDocumentTypes(types: DocumentType[]): DocumentType[] {
  return [...types].sort(
    (a, b) =>
      Number(b.criticalCount > 0) - Number(a.criticalCount > 0) ||
      b.conditionCount - a.conditionCount ||
      a.displayOrder - b.displayOrder,
  )
}

/**
 * A new analysis in two steps on one page: the readiness questions (pre-filled with the company's
 * saved answers), then the upload. The page needs a company name to show either step.
 */
export function NewAnalysisPage() {
  const navigate = useNavigate()
  const company = useAsync(getCompanyProfile)

  if (company.status === 'success' && company.data.companyName) return <NewAnalysisSteps initial={company.data} />

  return (
    <>
      <PageHeader title={strings.upload.title} />
      {company.status === 'loading' && <LoadingState />}
      {company.status === 'error' && (
        <Card>
          <ErrorState text={strings.upload.companyLoadError} onRetry={company.reload} />
        </Card>
      )}
      {company.status === 'success' && (
        <Card>
          <EmptyState
            icon={Building2}
            title={strings.upload.companyRequiredTitle}
            text={strings.upload.companyRequiredText}
            action={{ label: strings.upload.goToProfile, onClick: () => navigate(ROUTES.profile) }}
          />
        </Card>
      )}
    </>
  )
}

/**
 * The questions step, then the upload step. The upload step opens only after the backend
 * accepted the answers as complete. Both steps stay mounted once shown, so going back to the
 * questions keeps the chosen files, and going forward again keeps the answers as typed.
 */
function NewAnalysisSteps({ initial }: { initial: CompanyProfile }) {
  const [step, setStep] = useState<FormStep>('questions')
  const [uploadOpened, setUploadOpened] = useState(false)

  function goTo(next: FormStep) {
    if (next === 'upload') setUploadOpened(true)
    setStep(next)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  return (
    <>
      <PageHeader
        title={strings.upload.title}
        subtitle={step === 'questions' ? strings.questions.intro : strings.upload.subtitle}
      />
      <Card className="mb-5">
        <StepProgress steps={newAnalysisSteps(step)} orientation="horizontal" />
      </Card>
      <div hidden={step !== 'questions'}>
        <QuestionsStep initial={initial} onComplete={() => goTo('upload')} />
      </div>
      {uploadOpened && (
        <div hidden={step !== 'upload'}>
          <DocumentChecklist onBack={() => goTo('questions')} />
        </div>
      )}
    </>
  )
}

/** Loads the document types, then shows the upload form. */
function DocumentChecklist({ onBack }: { onBack: () => void }) {
  const documentTypes = useAsync(getDocumentTypes)

  if (documentTypes.status === 'loading') return <LoadingState />
  if (documentTypes.status === 'error') {
    return (
      <Card>
        <ErrorState text={strings.upload.documentTypesLoadError} onRetry={documentTypes.reload} />
      </Card>
    )
  }
  return <UploadForm documentTypes={sortDocumentTypes(documentTypes.data)} onBack={onBack} />
}

function UploadForm({ documentTypes, onBack }: { documentTypes: DocumentType[]; onBack: () => void }) {
  const navigate = useNavigate()
  const [slots, setSlots] = useState<Record<string, SlotValue>>({})
  const [submitting, setSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState<string | null>(null)
  // Set on the first submit; afterwards missing required documents are flagged live.
  const [requiredChecked, setRequiredChecked] = useState(false)

  // Enabled once any file is added; missing required documents are reported on click.
  const canSubmit = Object.values(slots).some((slot) => slot.files.length > 0) && !submitting
  const hasFiles = (code: string) => (slots[code]?.files.length ?? 0) > 0
  const missingRequired = documentTypes.filter((type) => type.required && !hasFiles(type.code))
  const showRequiredMissing = requiredChecked && missingRequired.length > 0
  const mainTypes = documentTypes.filter((type) => !type.afterAdvisors)
  const afterAdvisorsTypes = documentTypes.filter((type) => type.afterAdvisors)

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
    setRequiredChecked(true)
    // The answers were accepted as complete before this step opened; the backend checks them again on start.
    if (missingRequired.length > 0) return
    // The slot id is the document type code, so each file is already tagged with its type.
    const uploads: AnalysisUpload[] = documentTypes.flatMap((type) =>
      (slots[type.code]?.files ?? []).map((file) => ({ slotId: type.code, file })),
    )
    setSubmitting(true)
    setSubmitError(null)
    try {
      const analysis = await createAnalysis(uploads)
      navigate(ROUTES.analysis(analysis.id))
    } catch (error) {
      setSubmitError(`${strings.upload.submitError} ${errorMessage(error)}`)
      setSubmitting(false)
    }
  }

  function renderItem(type: DocumentType) {
    const value = slots[type.code] ?? EMPTY_SLOT
    const uploaded = value.files.length > 0
    const flagged = showRequiredMissing && type.required && !uploaded
    return (
      <li
        key={type.code}
        className={cn(
          'grid gap-4 py-5 md:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]',
          flagged && 'rounded-lg bg-danger/5 px-3 outline-2 outline-danger',
        )}
      >
        <div className="flex flex-col gap-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-base font-semibold text-heading">
              {type.nameAr}
              {type.required && (
                <span className="ms-1 text-danger" aria-label={strings.common.required}>
                  *
                </span>
              )}
            </h3>
            <Badge tone={uploaded ? 'success' : 'warning'}>
              {uploaded ? strings.upload.statusUploaded : strings.upload.statusMissing}
            </Badge>
          </div>
          <p className="text-sm leading-relaxed text-muted">{type.descriptionAr}</p>
          <p className={cn('text-xs', type.criticalCount > 0 ? 'font-medium text-danger' : 'text-muted')}>
            {strings.upload.dependsOn(
              strings.upload.conditionCount(type.conditionCount),
              type.criticalCount > 0 ? strings.upload.criticalCount(type.criticalCount) : null,
            )}
          </p>
        </div>
        <FileUploadSlot
          label={type.nameAr}
          hideLabel
          required={type.required}
          helperText={strings.upload.helper}
          accept={FILE_ACCEPT_ATTRIBUTE}
          state={slotState(value)}
          files={value.files.map((file) => ({ key: fileKey(file), name: file.name, size: file.size }))}
          errors={value.errors}
          disabled={submitting}
          onSelect={(files) => selectFiles(type.code, files)}
          onRemove={(key) => removeFile(type.code, key)}
        />
      </li>
    )
  }

  return (
    <form onSubmit={handleSubmit} noValidate>
      <Card>
        <ul aria-label={strings.upload.checklistLabel} className="flex flex-col divide-y divide-border">
          {mainTypes.map(renderItem)}
        </ul>

        {afterAdvisorsTypes.length > 0 && (
          <section className="mt-6 border-t border-border pt-6">
            <h2 className="mb-2 text-base font-semibold text-heading">{strings.upload.afterAdvisorsTitle}</h2>
            <ul aria-label={strings.upload.afterAdvisorsTitle} className="flex flex-col divide-y divide-border">
              {afterAdvisorsTypes.map(renderItem)}
            </ul>
          </section>
        )}

        <div className="mt-8 flex flex-col gap-4 border-t border-border pt-6">
          {showRequiredMissing &&
            missingRequired.map((type) => (
              <p key={type.code} role="alert" className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">
                {strings.upload.requiredDocumentMissing(type.nameAr)}
              </p>
            ))}
          {submitError && (
            <p role="alert" className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">
              {submitError}
            </p>
          )}
          <div className="flex flex-wrap gap-3">
            <Button type="submit" disabled={!canSubmit} loading={submitting}>
              {strings.upload.submit}
            </Button>
            <Button type="button" variant="secondary" onClick={onBack} disabled={submitting}>
              {strings.upload.backToQuestions}
            </Button>
          </div>
        </div>
      </Card>
    </form>
  )
}
