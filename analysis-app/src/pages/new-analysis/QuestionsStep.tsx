import { CircleAlert, CircleCheck } from 'lucide-react'
import { useState, type FormEvent, type ReactNode } from 'react'
import { Button } from '../../components/Button'
import { Card } from '../../components/Card'
import { Input } from '../../components/Input'
import { Select } from '../../components/Select'
import { YesNoField } from '../../components/YesNoField'
import { strings } from '../../config/strings'
import { ApiError, updateCompanyProfile } from '../../services'
import type { CompanyProfile, LegalForm, Market, ProfileField } from '../../types/company'
import { cn } from '../../utils/cn'
import { errorMessage } from '../../utils/errors'
import {
  questionFieldId,
  toFormState,
  todayInRiyadh,
  validateProfileForm,
  type ProfileFormErrors,
  type ProfileFormState,
} from './questionsForm'

const t = strings.questions

const legalFormOptions = (Object.keys(t.legalForm.options) as LegalForm[]).map((value) => ({
  value,
  label: t.legalForm.options[value],
}))
const marketOptions = (Object.keys(t.market.options) as Market[]).map((value) => ({
  value,
  label: t.market.options[value],
}))

const fieldLabels: Record<ProfileField, string> = {
  name: t.nameField,
  legalForm: t.legalForm.label,
  market: t.market.label,
  expectedMarketValue: t.marketCap.label,
  publicOwnershipPercentage: t.publicFloat.label,
  hasEmployeeSharePlan: t.employeeShares.label,
  hasMaterialRestructuring: t.restructuring.label,
  materialRestructuringCompletedOn: t.restructuringDate.label,
  hasGovernmentApprovals: t.governmentApprovals.label,
}

const optionalLabel = (label: string) => `${label} ${t.optional}`

/**
 * The questions the form marks as required, only to count progress ("أكملت 3 من 4").
 * Whether the profile is complete, and which fields are missing, still come from the
 * backend (profile_complete / missing_fields); this list never decides that.
 */
function requiredQuestions(profile: CompanyProfile): ProfileField[] {
  const fields: ProfileField[] = [
    'legalForm',
    'market',
    'hasEmployeeSharePlan',
    'hasMaterialRestructuring',
    'hasGovernmentApprovals',
  ]
  if (profile.hasMaterialRestructuring) fields.push('materialRestructuringCompletedOn')
  return fields
}

/** True while the form still has no answer for a field, so the "missing" mark clears as soon as it's filled. */
function isUnanswered(form: ProfileFormState, field: ProfileField): boolean {
  switch (field) {
    case 'legalForm':
      return !form.legalForm
    case 'market':
      return !form.market
    case 'hasEmployeeSharePlan':
      return form.hasEmployeeSharePlan === null
    case 'hasMaterialRestructuring':
      return form.hasMaterialRestructuring === null
    case 'materialRestructuringCompletedOn':
      return !form.materialRestructuringCompletedOn
    case 'hasGovernmentApprovals':
      return form.hasGovernmentApprovals === null
    default:
      return true
  }
}

function jumpTo(field: ProfileField) {
  const target = document.getElementById(questionFieldId(field))
  if (!target) return
  target.scrollIntoView({ behavior: 'smooth', block: 'center' })
  const focusable = target.matches('input, select') ? target : target.querySelector<HTMLElement>('input, select')
  focusable?.focus({ preventScroll: true })
}

interface QuestionsStepProps {
  /** The company's saved answers, shown pre-filled. */
  initial: CompanyProfile
  /** Called after a save that the backend reports as complete; the analysis then moves to the upload step. */
  onComplete: (profile: CompanyProfile) => void
}

/**
 * First step of a new analysis: the IPO readiness questions. "Next" saves the answers on the
 * company (PUT /profile, where the rule engine reads them) and moves on only when the backend
 * says the profile is complete (profile_complete); the rule is never repeated here.
 */
export function QuestionsStep({ initial, onComplete }: QuestionsStepProps) {
  const [profile, setProfile] = useState(initial)
  const [form, setForm] = useState<ProfileFormState>(() => toFormState(initial))
  const [errors, setErrors] = useState<ProfileFormErrors>({})
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState<string | null>(null)

  const isMissing = (field: ProfileField) => profile.missingFields.includes(field) && isUnanswered(form, field)

  function update<K extends keyof ProfileFormState>(key: K, value: ProfileFormState[K]) {
    setForm((prev) => ({ ...prev, [key]: value }))
    setMessage(null)
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const { answers, errors: found } = validateProfileForm(form)
    setErrors(found)
    if (!answers) {
      setMessage(t.fixErrors)
      return
    }
    setSaving(true)
    setMessage(null)
    try {
      const saved = await updateCompanyProfile(answers)
      setProfile(saved)
      setForm(toFormState(saved))
      setSaving(false)
      if (saved.profileComplete) onComplete(saved)
      else setMessage(t.answerRequired)
    } catch (error) {
      const fieldErrors = error instanceof ApiError ? error.extra.fieldErrors : undefined
      if (fieldErrors) setErrors(fieldErrors as ProfileFormErrors)
      setMessage(fieldErrors ? t.fixErrors : `${t.saveError} ${errorMessage(error)}`)
      setSaving(false)
    }
  }

  return (
    <Card title={t.title}>
      <ProfileProgress profile={profile} />
      <form onSubmit={handleSubmit} noValidate className="mt-6 flex flex-col gap-8">
        <Section title={t.sections.company.title} description={t.sections.company.description}>
          <FieldFrame field="legalForm" missing={isMissing('legalForm')}>
            <Select
              label={t.legalForm.label}
              description={t.legalForm.description}
              placeholder={t.choose}
              options={legalFormOptions}
              value={form.legalForm}
              onChange={(e) => update('legalForm', e.target.value as LegalForm | '')}
              error={errors.legalForm}
              disabled={saving}
            />
          </FieldFrame>
          <FieldFrame field="market" missing={isMissing('market')}>
            <Select
              label={t.market.label}
              description={t.market.description}
              placeholder={t.choose}
              options={marketOptions}
              value={form.market}
              onChange={(e) => update('market', e.target.value as Market | '')}
              error={errors.market}
              disabled={saving}
            />
          </FieldFrame>
        </Section>

        <Section title={t.sections.offering.title} description={t.sections.offering.description}>
          <FieldFrame field="expectedMarketValue" missing={false}>
            <Input
              label={optionalLabel(t.marketCap.label)}
              description={t.marketCap.description}
              inputMode="numeric"
              dir="ltr"
              value={form.marketCap}
              onChange={(e) => update('marketCap', e.target.value)}
              error={errors.expectedMarketValue}
              disabled={saving}
            />
          </FieldFrame>
          <FieldFrame field="publicOwnershipPercentage" missing={false}>
            <Input
              label={optionalLabel(t.publicFloat.label)}
              description={t.publicFloat.description}
              inputMode="decimal"
              dir="ltr"
              value={form.publicFloat}
              onChange={(e) => update('publicFloat', e.target.value)}
              error={errors.publicOwnershipPercentage}
              disabled={saving}
            />
          </FieldFrame>
        </Section>

        <Section title={t.sections.events.title} description={t.sections.events.description}>
          <FieldFrame field="hasEmployeeSharePlan" missing={isMissing('hasEmployeeSharePlan')}>
            <YesNoField
              label={t.employeeShares.label}
              description={t.employeeShares.description}
              value={form.hasEmployeeSharePlan}
              onChange={(value) => update('hasEmployeeSharePlan', value)}
              error={errors.hasEmployeeSharePlan}
              disabled={saving}
            />
          </FieldFrame>
          <FieldFrame field="hasMaterialRestructuring" missing={isMissing('hasMaterialRestructuring')}>
            <YesNoField
              label={t.restructuring.label}
              description={
                <>
                  <p>{t.restructuring.description}</p>
                  <ul className="mt-1 list-disc ps-5">
                    {t.restructuring.cases.map((text) => (
                      <li key={text}>{text}</li>
                    ))}
                  </ul>
                </>
              }
              value={form.hasMaterialRestructuring}
              onChange={(value) => update('hasMaterialRestructuring', value)}
              error={errors.hasMaterialRestructuring}
              disabled={saving}
            />
          </FieldFrame>
          {form.hasMaterialRestructuring === true && (
            <FieldFrame field="materialRestructuringCompletedOn" missing={isMissing('materialRestructuringCompletedOn')}>
              <Input
                label={t.restructuringDate.label}
                description={t.restructuringDate.description}
                type="date"
                required
                max={todayInRiyadh()}
                value={form.materialRestructuringCompletedOn}
                onChange={(e) => update('materialRestructuringCompletedOn', e.target.value)}
                error={errors.materialRestructuringCompletedOn}
                disabled={saving}
              />
            </FieldFrame>
          )}
          <FieldFrame field="hasGovernmentApprovals" missing={isMissing('hasGovernmentApprovals')}>
            <YesNoField
              label={t.governmentApprovals.label}
              description={t.governmentApprovals.description}
              value={form.hasGovernmentApprovals}
              onChange={(value) => update('hasGovernmentApprovals', value)}
              error={errors.hasGovernmentApprovals}
              disabled={saving}
            />
          </FieldFrame>
        </Section>

        <div className="flex flex-col gap-3 border-t border-border pt-5">
          {message && (
            <p role="alert" className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">
              {message}
            </p>
          )}
          <div>
            <Button type="submit" loading={saving}>
              {t.next}
            </Button>
          </div>
        </div>
      </form>
    </Card>
  )
}

function Section({ title, description, children }: { title: string; description: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-4">
      <div>
        <h3 className="text-base font-semibold text-heading">{title}</h3>
        <p className="mt-0.5 text-sm text-muted">{description}</p>
      </div>
      <div className="grid gap-5 md:grid-cols-2">{children}</div>
    </section>
  )
}

/** Wraps one field: gives it the id the progress links jump to, and an amber mark while it's missing. */
function FieldFrame({ field, missing, children }: { field: ProfileField; missing: boolean; children: ReactNode }) {
  return (
    <div
      id={questionFieldId(field)}
      className={cn(
        'min-w-0 scroll-mt-24 rounded-lg',
        missing && 'border-s-4 border-warning bg-warning/5 p-3',
      )}
    >
      {missing && (
        <p className="mb-2 flex items-center gap-1.5 text-xs font-medium text-warning">
          <CircleAlert aria-hidden className="size-3.5" />
          {t.missingField}
        </p>
      )}
      {children}
    </div>
  )
}

/** "أكملت X من Y" with a bar, and a link to each missing field. */
function ProfileProgress({ profile }: { profile: CompanyProfile }) {
  const required = requiredQuestions(profile)
  // Anything else the backend reports (e.g. the name) still counts.
  const extra = profile.missingFields.filter((field) => !required.includes(field))
  const total = required.length + extra.length
  const done = total - profile.missingFields.length
  const percent = total === 0 ? 100 : Math.round((done / total) * 100)

  return (
    <div
      className={cn(
        'rounded-lg border p-4',
        profile.profileComplete ? 'border-success/30 bg-success/5' : 'border-warning/30 bg-warning/5',
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p
          className={cn(
            'flex items-center gap-2 text-sm font-medium',
            profile.profileComplete ? 'text-success' : 'text-warning',
          )}
        >
          {profile.profileComplete ? (
            <CircleCheck aria-hidden className="size-4 shrink-0" />
          ) : (
            <CircleAlert aria-hidden className="size-4 shrink-0" />
          )}
          {profile.profileComplete ? t.complete : t.progressLabel}
        </p>
        <span className="text-sm font-semibold text-heading">{t.progress(done, total)}</span>
      </div>
      <div
        role="progressbar"
        aria-label={t.progressLabel}
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={done}
        aria-valuetext={t.progress(done, total)}
        className="mt-3 h-2 overflow-hidden rounded-full bg-primary-soft"
      >
        <div
          className={cn('h-full rounded-full', profile.profileComplete ? 'bg-success' : 'bg-primary')}
          style={{ width: `${percent}%` }}
        />
      </div>
      {!profile.profileComplete && profile.missingFields.length > 0 && (
        <div className="mt-3">
          <p className="text-xs text-muted">{t.missingTitle}</p>
          <ul className="mt-2 flex flex-wrap gap-2">
            {profile.missingFields.map((field) => (
              <li key={field}>
                <button
                  type="button"
                  onClick={() => jumpTo(field)}
                  className="rounded-full border border-warning/40 bg-surface px-3 py-1 text-xs font-medium text-warning hover:bg-warning/10 focus-visible:outline-2 focus-visible:outline-primary"
                >
                  {fieldLabels[field] ?? field}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
