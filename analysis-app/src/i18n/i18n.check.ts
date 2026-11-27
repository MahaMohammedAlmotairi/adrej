/**
 * Runtime checks of the language switch, run by scripts/check-i18n.mjs (npm run check:i18n) through Vite's SSR
 * loader, so the real modules are tested, not copies. Not imported by the app.
 *
 * It proves that switching the language changes what every kind of reference returns: direct reads, the
 * module-level aliases (const t = strings.questions / strings.policy / strings.analysis.steps), arrays (.map),
 * Object.entries, plural functions (also a function reference kept in a constant), getters, and components that
 * hold a module-level alias (PolicyConsentModal, QuestionsStep), rendered with react-dom/server.
 */
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { AuthContext, type AuthContextValue } from '../auth/AuthContext'
import { PolicyConsentModal } from '../components/PolicyConsentModal'
import { ar, strings, stringsFor } from '../config/strings'
import { en } from '../config/strings.en'
import { analysisSteps, newAnalysisSteps } from '../pages/analysis/steps'
import { QuestionsStep } from '../pages/new-analysis/QuestionsStep'
import { toFormState, validateProfileForm } from '../pages/new-analysis/questionsForm'
import type { CompanyProfile } from '../types/company'
import { formatDate } from '../utils/format'
import { getLanguage, pickText, setLanguage, type Language } from './language'

type Check = { name: string; ok: boolean; detail?: string }

/** Same keys, same kinds (text / function / array of the same length) at every level of the two tables. */
function shapeDiff(a: unknown, b: unknown, path = 'strings'): string[] {
  const kind = (v: unknown) => (Array.isArray(v) ? `array(${v.length})` : typeof v)
  if (kind(a) !== kind(b)) return [`${path}: ${kind(a)} vs ${kind(b)}`]
  if (typeof a !== 'object' || a === null) return []
  const keys = new Set([...Object.keys(a), ...Object.keys(b as object)])
  // documentTypes is a by-code lookup: empty in Arabic on purpose (the API's Arabic names are shown).
  if (path === 'strings.documentTypes') return []
  return [...keys].flatMap((k) =>
    k in a && k in (b as object)
      ? shapeDiff((a as Record<string, unknown>)[k], (b as Record<string, unknown>)[k], `${path}.${k}`)
      : [`${path}.${k}: missing in ${k in a ? 'en' : 'ar'}`],
  )
}

const profile: CompanyProfile = {
  companyId: '1',
  companyName: 'Test',
  legalForm: null,
  market: null,
  expectedMarketValue: null,
  publicOwnershipPercentage: null,
  hasEmployeeSharePlan: null,
  hasMaterialRestructuring: null,
  materialRestructuringCompletedOn: null,
  hasGovernmentApprovals: null,
  profileComplete: false,
  missingFields: [],
}

const auth = { acceptPolicy: async () => {}, signOut: async () => {} } as unknown as AuthContextValue

const renderPolicy = () =>
  renderToStaticMarkup(createElement(AuthContext.Provider, { value: auth }, createElement(PolicyConsentModal)))
const renderQuestions = () => renderToStaticMarkup(createElement(QuestionsStep, { initial: profile, onComplete: () => {} }))

export function run(): Check[] {
  const checks: Check[] = []
  const check = (name: string, ok: boolean, detail?: string) => checks.push({ name, ok, detail })

  const diff = shapeDiff(ar, en)
  check('ar and en have the same keys and kinds', diff.length === 0, diff.slice(0, 10).join('; '))

  // References taken ONCE, before any switch, the way module code takes them.
  const questions = strings.questions
  const steps = strings.analysis.steps
  const services = strings.landing
  const conditionCount = strings.upload.conditionCount

  const snapshot = (language: Language) => {
    setLanguage(language)
    const form = toFormState(profile)
    return {
      language: getLanguage(),
      direct: strings.login.title,
      aliasQuestions: questions.title,
      aliasSteps: steps.upload,
      // steps.ts and questionsForm.ts hold module-level aliases; their exports must follow the language.
      stepsModule: newAnalysisSteps('questions')[1].label,
      stepsModule2: analysisSteps({ status: 'failed' } as never)[0].label,
      formModule: validateProfileForm({ ...form, marketCap: 'abc' }).errors.expectedMarketValue,
      mapped: services.services.map((s) => s.title).join('|'),
      entries: Object.entries(strings.questions.legalForm.options).map(([k, v]) => `${k}=${v}`).join('|'),
      keys: Object.keys(strings.status).join('|'),
      plural1: strings.upload.conditionCount(1),
      plural2: strings.upload.conditionCount(2),
      plural11: strings.upload.conditionCount(11),
      keptFunction: conditionCount(3),
      isArray: Array.isArray(strings.questions.restructuring.cases),
      missing: (strings.errors as Record<string, string | undefined>).no_such_code,
      has: 'policy' in strings && !('nope' in strings),
      policy: renderPolicy(),
      questionsUi: renderQuestions(),
      date: formatDate('2026-11-27T10:00:00Z'),
      picked: pickText('عربي', 'English'),
    }
  }

  const a = snapshot('ar')
  const e = snapshot('en')
  const back = snapshot('ar')

  check('setLanguage changes the language', a.language === 'ar' && e.language === 'en')
  check('direct read', a.direct === ar.login.title && e.direct === en.login.title, `${a.direct} / ${e.direct}`)
  check('module-level alias (const t = strings.questions)', a.aliasQuestions === ar.questions.title && e.aliasQuestions === en.questions.title)
  check('module-level alias (strings.analysis.steps)', a.aliasSteps === ar.analysis.steps.upload && e.aliasSteps === en.analysis.steps.upload)
  check('steps.ts (module-level alias) follows', a.stepsModule === ar.analysis.steps.upload && e.stepsModule === en.analysis.steps.upload && e.stepsModule2 === en.analysis.steps.questions)
  check('questionsForm.ts (module-level alias) follows', a.formModule === ar.questions.marketCap.invalid && e.formModule === en.questions.marketCap.invalid, `${a.formModule} / ${e.formModule}`)
  check('array .map', a.mapped === ar.landing.services.map((s) => s.title).join('|') && e.mapped === en.landing.services.map((s) => s.title).join('|'))
  check('Object.entries', a.entries.includes('LLC=ذات') && e.entries.includes('LLC=Limited Liability Company'), `${a.entries} / ${e.entries}`)
  check('Object.keys', a.keys === 'in_progress|completed|failed' && e.keys === a.keys)
  check('Arabic plural forms', a.plural1 === 'شرط واحد' && a.plural2 === 'شرطان' && a.plural11 === '11 شرطًا', `${a.plural1}, ${a.plural2}, ${a.plural11}`)
  check('English plural forms', e.plural1 === '1 condition' && e.plural2 === '2 conditions', `${e.plural1}, ${e.plural2}`)
  check('function reference kept in a constant', a.keptFunction === '3 شروط' && e.keptFunction === '3 conditions', `${a.keptFunction} / ${e.keptFunction}`)
  check('arrays are real arrays', a.isArray && e.isArray)
  check('missing key gives undefined (fallbacks keep working)', a.missing === undefined && e.missing === undefined)
  check('"in" operator', a.has && e.has)
  check('PolicyConsentModal (module-level alias) renders the current language', a.policy.includes(ar.policy.title) && e.policy.includes(en.policy.title) && !e.policy.includes(ar.policy.title))
  check('QuestionsStep (module-level alias) renders the current language', a.questionsUi.includes(ar.questions.legalForm.label) && e.questionsUi.includes(en.questions.legalForm.label) && !e.questionsUi.includes(ar.questions.legalForm.label))
  check('dates follow the language', /Nov/.test(e.date) && !/Nov/.test(a.date), `${a.date} / ${e.date}`)
  check('pickText', a.picked === 'عربي' && e.picked === 'English')
  check('switching back restores Arabic', back.direct === a.direct && back.policy === a.policy && back.mapped === a.mapped)
  check('stringsFor ignores the interface language', (setLanguage('en'), stringsFor('ar').login.title === ar.login.title))
  setLanguage('ar')
  return checks
}
