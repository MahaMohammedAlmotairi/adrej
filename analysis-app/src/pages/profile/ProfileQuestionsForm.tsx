import { CircleAlert, CircleCheck } from 'lucide-react'
import { useState, type FormEvent } from 'react'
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
  toFormState,
  todayInRiyadh,
  validateProfileForm,
  type ProfileFormErrors,
  type ProfileFormState,
} from './profileForm'

const t = strings.profile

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
}

const optionalLabel = (label: string) => `${label} ${t.optional}`

/** The IPO readiness questions. Completeness comes from the backend after each save. */
export function ProfileQuestionsForm({ initial }: { initial: CompanyProfile }) {
  const [profile, setProfile] = useState(initial)
  const [form, setForm] = useState<ProfileFormState>(() => toFormState(initial))
  const [errors, setErrors] = useState<ProfileFormErrors>({})
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState<{ tone: 'success' | 'danger'; text: string } | null>(null)

  function update<K extends keyof ProfileFormState>(key: K, value: ProfileFormState[K]) {
    setForm((prev) => ({ ...prev, [key]: value }))
    setMessage(null)
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const { answers, errors: found } = validateProfileForm(form)
    setErrors(found)
    if (!answers) {
      setMessage({ tone: 'danger', text: t.fixErrors })
      return
    }
    setSaving(true)
    setMessage(null)
    try {
      const saved = await updateCompanyProfile(answers)
      setProfile(saved)
      setForm(toFormState(saved))
      setMessage({ tone: 'success', text: t.saved })
    } catch (error) {
      const fieldErrors = error instanceof ApiError ? error.extra.fieldErrors : undefined
      if (fieldErrors) setErrors(fieldErrors as ProfileFormErrors)
      setMessage({ tone: 'danger', text: fieldErrors ? t.fixErrors : `${t.saveError} ${errorMessage(error)}` })
    } finally {
      setSaving(false)
    }
  }

  return (
    <Card title={t.questionsTitle}>
      <ProfileStatusBanner profile={profile} />
      <form onSubmit={handleSubmit} noValidate className="mt-5 flex flex-col gap-5">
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
        <YesNoField
          label={t.employeeShares.label}
          description={t.employeeShares.description}
          value={form.hasEmployeeSharePlan}
          onChange={(value) => update('hasEmployeeSharePlan', value)}
          error={errors.hasEmployeeSharePlan}
          disabled={saving}
        />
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
        {form.hasMaterialRestructuring === true && (
          <Input
            label={t.restructuringDate.label}
            type="date"
            required
            max={todayInRiyadh()}
            value={form.materialRestructuringCompletedOn}
            onChange={(e) => update('materialRestructuringCompletedOn', e.target.value)}
            error={errors.materialRestructuringCompletedOn}
            disabled={saving}
          />
        )}

        {message && (
          <p
            role={message.tone === 'danger' ? 'alert' : 'status'}
            className={cn(
              'rounded-lg px-3 py-2 text-sm',
              message.tone === 'danger' ? 'bg-danger/10 text-danger' : 'bg-success/10 text-success',
            )}
          >
            {message.text}
          </p>
        )}
        <div>
          <Button type="submit" loading={saving}>
            {t.save}
          </Button>
        </div>
      </form>
    </Card>
  )
}

function ProfileStatusBanner({ profile }: { profile: CompanyProfile }) {
  if (profile.profileComplete) {
    return (
      <p className="flex items-center gap-2 rounded-lg bg-success/10 px-3 py-2 text-sm text-success">
        <CircleCheck aria-hidden className="size-4 shrink-0" />
        {t.complete}
      </p>
    )
  }
  const missing = profile.missingFields.map((field) => fieldLabels[field] ?? field).join(t.fieldSeparator)
  return (
    <p className="flex items-start gap-2 rounded-lg bg-warning/10 px-3 py-2 text-sm text-warning">
      <CircleAlert aria-hidden className="mt-0.5 size-4 shrink-0" />
      {t.incomplete(missing)}
    </p>
  )
}
