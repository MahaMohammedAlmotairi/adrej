
import { Download } from 'lucide-react'
import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { Button } from '../../components/Button'
import { Card } from '../../components/Card'
import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'
import { LOCALES } from '../../config/locale'
import { ROUTES } from '../../config/routes'
import { strings } from '../../config/strings'
import { directionOf, pickText } from '../../i18n/language'
import { useLanguage } from '../../i18n/useLanguage'
import { useAsync } from '../../hooks/useAsync'
import { getCurrentAccount } from '../../services/accountCache'
import { downloadReportPdf, getAnalysis } from '../../services/analyses'
import type { Analysis, Severity } from '../../types/analysis'
import { errorMessage } from '../../utils/errors'
import { formatPercent } from '../../utils/format'
import './report.css'

const severityLabel: Record<Severity, string> = {
  high: 'مرتفعة',
  medium: 'متوسطة',
  low: 'منخفضة',
}

const levelLabel = {
  high: 'مرتفعة',
  medium: 'متوسطة',
  low: 'منخفضة',
}
const severityLabelEn: Record<Severity, string> = {
  high: 'High',
  medium: 'Medium',
  low: 'Low',
}
const levelLabelEn = {
  high: 'High',
  medium: 'Medium',
  low: 'Low',
}

const clampScore = (value: number) =>
  Math.max(0, Math.min(100, Number.isFinite(value) ? value : 0))

/**
 * Renders only the supplied analysis.
 * Readiness scores and findings come from the backend.
 */
export function ReportDocument({
  analysis,
  previewCompanyName,
}: {
  analysis: Analysis
  previewCompanyName?: string
}) {
  // The report follows the interface language (2026-12-01): Arabic texts and the Arabic of the results in Arabic,
  // English texts and the results' own English in English. The downloaded PDF follows it too (?lang=).
  const [language] = useLanguage()
  const en = language === 'en'
  const t = (arabic: string, english: string) => (en ? english : arabic)

  if (!analysis.result) return null

  const result = analysis.result
  const companyName =
    previewCompanyName ??
    getCurrentAccount()?.company.name ??
    t('الشركة', 'The company')
  const severity = (value: Severity) => (en ? severityLabelEn : severityLabel)[value]
  const groupName = (id: keyof typeof strings.analysis.groups) => strings.analysis.groups[id]

  // The locale of the report's language (config/locale.ts): Arabic in Gregorian with Latin digits, as in the analysis
  // selector above the report (plain 'ar-SA' gave Arabic-Indic digits, and the Hijri calendar on older browsers);
  // English as en-GB.
  const reportDate = new Intl.DateTimeFormat(LOCALES[language], { dateStyle: 'long' })
  const generatedOn = reportDate.format(new Date())
  const createdOn = reportDate.format(new Date(analysis.createdAt))

  const gaps = analysis.gaps ?? []
  const recommendations = analysis.recommendations ?? []
  const nextSteps = analysis.nextSteps ?? []

  const highGaps = gaps.filter(
    (gap) => gap.severity === 'high',
  ).length

  const score = clampScore(result.score)

  // Match recommendations to existing regulatory references.
  const gapReferences = new Map(
    gaps.map((gap) => [gap.id, gap.reference]),
  )

  return (
    <article
      id="adrej-report"
      dir={directionOf(language)}
      lang={language}
      className="adrej-report"
      // The report follows the interface language, like the server PDF. Its colours follow the theme (report.css);
      // the PDF is always light.
    >
      <div className="report-topline" />

      {/* Report Header */}
      <header className="report-hero report-unit">
        <div className="report-brand">
          <span className="report-monogram">{t('أ', 'A')}</span>
          <span>
            <strong>{t('أدرج', 'Adrej')}</strong>
            <small>ADREJ · IPO READINESS</small>
          </span>
        </div>

        <span className="report-document-type">
          {t('تقرير تقييم أولي · IPO READINESS REPORT', 'PRELIMINARY ASSESSMENT · IPO READINESS REPORT')}
        </span>

        <h1>{t('تقرير تقييم الجاهزية للإدراج', 'Listing Readiness Assessment Report')}</h1>

        <p className="report-lead">
          {t(
            'نظرة تنفيذية على مستوى جاهزية الشركة، والفجوات المحددة، وأولويات المعالجة.',
            "An executive view of the company's readiness level, the gaps found, and the priorities for addressing them.",
          )}
        </p>
      </header>

      {/* Company and Assessment Information */}
      <section
        className="report-meta report-unit"
        aria-label={t('بيانات التقرير', 'Report details')}
      >
        <div>
          <span>{t('اسم الشركة', 'Company name')}</span>
          <strong dir="auto">{companyName}</strong>
        </div>

        <div>
          <span>{t('رقم التحليل', 'Analysis number')}</span>
          <strong dir="ltr" className="report-ltr">
            {analysis.id}
          </strong>
        </div>

        <div>
          <span>{t('تاريخ التحليل', 'Analysis date')}</span>
          <strong>{createdOn}</strong>
        </div>

        <div>
          <span>{t('تاريخ إصدار التقرير', 'Report issued on')}</span>
          <strong>{generatedOn}</strong>
        </div>
      </section>

      {/* Executive Summary */}
      <section
        className="report-overview report-unit"
        aria-labelledby="report-overview-title"
      >
        <div className="report-heading">
          <span className="report-heading-mark" />
          <h2 id="report-overview-title">
            {t('الملخص التنفيذي', 'Executive summary')}
          </h2>
        </div>

        <div className="report-overview-grid">
          <div className="report-gauge-card">
            <div
              className="report-gauge"
              style={
                {
                  '--report-score': `${score}%`,
                } as React.CSSProperties
              }
              aria-label={t(`درجة الجاهزية ${score} بالمئة`, `Readiness score ${score} percent`)}
            >
              <div className="report-gauge-inner">
                <b dir="ltr">{formatPercent(score)}</b>
                <span>{t('درجة الجاهزية', 'Readiness score')}</span>
              </div>
            </div>

            <span
              className={`report-level report-level-${result.level}`}
            >
              {en ? `${levelLabelEn[result.level]} readiness` : `الجاهزية ${levelLabel[result.level]}`}
            </span>
          </div>

          <div className="report-summary-card">
            {(en ? result.summaryEn : result.summary) && (
              <p>{en ? result.summaryEn : result.summary}</p>
            )}

            {result.cappedByCriticalItem && (
              <p className="report-caution">
                {t(
                  'تنبيه: تم تقييد مستوى الجاهزية بسبب متطلب حرج غير مستوفى.',
                  'Note: the readiness level is capped because a critical requirement is not met.',
                )}
              </p>
            )}

            <div className="report-kpis">
              <div>
                <b>{result.groups.length}</b>
                <span>{t('محاور التقييم', 'Assessment axes')}</span>
              </div>

              <div>
                <b>{gaps.length}</b>
                <span>{t('فجوات محددة', 'Gaps found')}</span>
              </div>

              <div>
                <b>{highGaps}</b>
                <span>{t('فجوات عالية الأهمية', 'High-priority gaps')}</span>
              </div>

              <div>
                <b>{recommendations.length}</b>
                <span>{t('توصيات', 'Recommendations')}</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Readiness Assessment Groups */}
      <section
        className="report-unit report-section"
        aria-labelledby="report-groups-title"
      >
        <div className="report-heading">
          <span className="report-heading-mark" />
          <h2 id="report-groups-title">
            {t('تقييم محاور الجاهزية', 'Readiness by axis')}
          </h2>
        </div>

        <p className="report-section-note">
          {t(
            'تعرض الأشرطة نتيجة كل محور، ويشير الوزن إلى مساهمته النسبية في التقييم. المحاور غير المحتسبة لا تدخل في الدرجة الإجمالية.',
            "The bars show each axis's result, and the weight shows its share of the assessment. Axes that are not counted are not part of the overall score.",
          )}
        </p>

        <div className="report-bars">
          {result.groups.map((group) => (
            <div
              className="report-bar-row"
              key={group.id}
            >
              <div className="report-bar-title">
                <strong>{groupName(group.id)}</strong>
                <span>
                  {t('الوزن', 'Weight')} <bdi dir="ltr">{group.weight}%</bdi>
                </span>
              </div>

              <div
                className="report-bar-track"
                role="img"
                aria-label={
                  group.score === null
                    ? `${groupName(group.id)}: ${t('غير محتسب', 'not counted')}`
                    : `${groupName(group.id)}: ${group.score} ${t('بالمئة', 'percent')}`
                }
              >
                <div
                  className="report-bar-fill"
                  style={{
                    width: `${clampScore(group.score ?? 0)}%`,
                  }}
                />
              </div>

              <strong className="report-bar-value">
                {group.score === null
                  ? t('غير محتسب', 'Not counted')
                  : <bdi dir="ltr">{formatPercent(group.score)}</bdi>}
              </strong>
            </div>
          ))}
        </div>
      </section>

      {/* Regulatory Gaps */}
      <section
        className="report-section"
        aria-labelledby="report-gaps-title"
      >
        <div className="report-heading">
          <span className="report-heading-mark" />
          <h2 id="report-gaps-title">
            {t('الفجوات المحددة', 'Gaps found')}
            <span className="report-count">
              {gaps.length}
            </span>
          </h2>
        </div>

        {gaps.length ? (
          <div className="report-findings">
            {gaps.map((gap, index) => (
              <article
                className="report-finding"
                key={gap.id}
              >
                <div className="report-finding-head">
                  <span className="report-finding-number">
                    {String(index + 1).padStart(2, '0')}
                  </span>

                  <h3 dir="auto">
                    {pickText(gap.titleAr, gap.title, language)}
                  </h3>

                  <span
                    className={`report-severity report-severity-${gap.severity}`}
                  >
                    {severity(gap.severity)}
                  </span>
                </div>

                <p dir="auto">
                  {pickText(gap.descriptionAr, gap.description, language)}
                </p>

                {/* Regulatory Traceability */}
                <div className="report-reference">
                  {t('معرّف المتطلب:', 'Requirement ID:')}{' '}
                  <strong dir="ltr">{gap.id}</strong>
                </div>

                <div className="report-reference">
                  {t('المرجع التنظيمي:', 'Regulatory reference:')}{' '}
                  <span dir="auto">{gap.reference}</span>
                </div>
              </article>
            ))}
          </div>
        ) : (
          <p className="report-empty">
            {t('لا توجد فجوات مسجلة لهذه النتيجة.', 'No gaps are recorded for this result.')}
          </p>
        )}
      </section>

      {/* Recommendations */}
      <section
        className="report-section"
        aria-labelledby="report-recs-title"
      >
        <div className="report-heading">
          <span className="report-heading-mark" />
          <h2 id="report-recs-title">
            {t('التوصيات وخطوات المعالجة', 'Recommendations and remediation steps')}
            <span className="report-count">
              {recommendations.length}
            </span>
          </h2>
        </div>

        {recommendations.length ? (
          <div className="report-findings">
            {recommendations.map((rec, index) => {
              const regulatoryReference =
                gapReferences.get(rec.id)

              return (
                <article
                  className="report-finding report-recommendation"
                  key={rec.id}
                >
                  <div className="report-finding-head">
                    <span className="report-finding-number">
                      {String(index + 1).padStart(2, '0')}
                    </span>

                    <h3 dir="auto">
                      {pickText(rec.titleAr, rec.title, language)}
                    </h3>

                    <span
                      className={`report-severity report-severity-${rec.priority}`}
                    >
                      {en ? `${severity(rec.priority)} priority` : `أولوية ${severity(rec.priority)}`}
                    </span>
                  </div>

                  <p dir="auto">
                    {pickText(rec.descriptionAr, rec.description, language)}
                  </p>

                  {/* Requirement ID */}
                  <div className="report-reference">
                    {t('معرّف المتطلب:', 'Requirement ID:')}{' '}
                    <strong dir="ltr">{rec.id}</strong>
                  </div>

                  {/* Only show verified linked reference */}
                  {regulatoryReference && (
                    <div className="report-reference">
                      {t('المرجع التنظيمي:', 'Regulatory reference:')}{' '}
                      <span dir="auto">
                        {regulatoryReference}
                      </span>
                    </div>
                  )}
                </article>
              )
            })}
          </div>
        ) : (
          <p className="report-empty">
            {t('لا توجد توصيات مسجلة لهذه النتيجة.', 'No recommendations are recorded for this result.')}
          </p>
        )}
      </section>

      {/* Next Steps After Hiring Advisors */}
      {nextSteps.length > 0 && (
        <section
          className="report-section"
          aria-labelledby="report-next-title"
        >
          <div className="report-heading">
            <span className="report-heading-mark" />
            <h2 id="report-next-title">
              {strings.report.nextStepsTitle}
              <span className="report-count">
                {nextSteps.length}
              </span>
            </h2>
          </div>

          <p className="report-section-note">
            {strings.report.nextStepsNote}
          </p>

          <p className="report-section-note">
            {t(
              'هذه المتطلبات تخص المرحلة التالية بعد تعيين المستشارين، وتُعرض لأغراض التخطيط. لا تدخل في احتساب درجة الجاهزية الحالية، ولا تُصنَّف كفجوات ضمن هذا التقييم.',
              'These requirements belong to the next stage, after appointing the advisors, and are shown for planning. They are not part of the current readiness score and are not counted as gaps in this assessment.',
            )}
          </p>

          <div className="report-findings">
            {nextSteps.map((step, index) => (
              <article
                className="report-finding report-next-step"
                key={step.id}
              >
                <div className="report-finding-head">
                  <span className="report-finding-number">
                    {String(index + 1).padStart(2, '0')}
                  </span>

                  <h3 dir="auto">
                    {pickText(step.titleAr, step.title, language)}
                  </h3>

                  <span className="report-not-scored">
                    {strings.report.notScored}
                  </span>
                </div>

                {/* Next Step Requirement ID */}
                <div className="report-reference">
                  {t('معرّف المتطلب:', 'Requirement ID:')}{' '}
                  <strong dir="ltr">{step.id}</strong>
                </div>

                <div className="report-reference">
                  {strings.report.referenceLabel}{' '}
                  <span dir="auto">
                    {step.reference}
                  </span>
                </div>
              </article>
            ))}
          </div>
        </section>
      )}

      {/* Submitted Documents */}
      {analysis.files && (
        <section
          className="report-section report-unit"
          aria-labelledby="report-files-title"
        >
          <div className="report-heading">
            <span className="report-heading-mark" />
            <h2 id="report-files-title">
              {t('المستندات المسجلة', 'Submitted documents')}
              <span className="report-count">
                {analysis.files.length}
              </span>
            </h2>
          </div>

          {analysis.files.length ? (
            <ul className="report-documents">
              {analysis.files.map((file, index) => (
                <li key={`${file.slotId}-${index}`}>
                  <span className="report-file-icon">
                    PDF
                  </span>

                  <span dir="auto">{file.name}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="report-empty">
              {t('لا توجد ملفات مسجلة.', 'No files are recorded.')}
            </p>
          )}
        </section>
      )}

      {/* Disclaimer */}
      <footer className="report-footer report-unit">
        <strong>{t('تنويه مهم', 'Important notice')}</strong>

        <p>
          
          {t(
            'هذا التقرير أداة تقييم أولي مساعدة، ولا يمثل موافقة أو شهادة امتثال صادرة عن هيئة السوق المالية. تُراجع النتائج والمراجع من قبل مختصين قبل اتخاذ أي قرار بالإدراج.',
            'This report is a preliminary assessment aid. It is not an approval or a certificate of compliance issued by the Capital Market Authority. The results and references should be reviewed by specialists before any listing decision.',
          )}
        </p>

        <div className="report-footer-brand">
          {t('ADREJ | أدرج', 'ADREJ')}
          <span>IPO Readiness Assessment</span>
        </div>
      </footer>
    </article>
  )
}

/** Displayed when no completed assessment is available. */
export function ReportUnavailable() {
  return (
    <Card>
      <p>{strings.report.unavailable}</p>

      <Button
        to={ROUTES.home}
        variant="secondary"
        className="mt-4"
      >
        {strings.common.backHome}
      </Button>
    </Card>
  )
}

/**
 * The report on screen, with the button that downloads it as a PDF made on the server
 * (GET /assessments/{id}/report.pdf). There is no print option.
 */
export function ReportWithDownload({
  analysis,
  title,
}: {
  analysis: Analysis
  title?: string
}) {
  if (
    analysis.status !== 'completed' ||
    !analysis.result
  ) {
    return <ReportUnavailable />
  }

  return (
    <div className="report-page">
      <div className="report-actions">
        {/* Part of the page frame, not of the report: it follows the theme (report.css gives it a fixed dark colour,
            and an unlayered rule beats a Tailwind class, hence the inline style). */}
        <div>{title && <h1 style={{ color: 'var(--color-heading)' }}>{title}</h1>}</div>

        <DownloadReportButton analysisId={analysis.id} />
      </div>

      <ReportDocument analysis={analysis} />
    </div>
  )
}

/** Loads a saved assessment for the report page. */
export function ReportPage() {
  const { id = '' } = useParams()

  const state = useAsync(
    () => getAnalysis(id),
    id,
  )

  if (state.status === 'loading') {
    return <LoadingState />
  }

  if (state.status === 'error') {
    return (
      <Card>
        <ErrorState
          text={errorMessage(state.error)}
          onRetry={state.reload}
        />
      </Card>
    )
  }

  if (!state.data) {
    return <ReportUnavailable />
  }

  return (
    <ReportWithDownload
      analysis={state.data}
      title={strings.report.title}
    />
  )
}

/** Downloads the report PDF directly (no print dialog). Shows an error under the button when it fails. */
function DownloadReportButton({ analysisId }: { analysisId: string }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const download = async () => {
    setBusy(true)
    setError(null)
    try {
      await downloadReportPdf(analysisId)
    } catch (err) {
      setError(errorMessage(err) || strings.report.downloadError)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex flex-col items-end gap-1">
      <Button
        onClick={download}
        loading={busy}
        icon={<Download aria-hidden className="size-4" />}
      >
        {busy ? strings.report.downloading : strings.report.download}
      </Button>
      <p className="text-xs text-muted">{strings.report.pdfAlwaysLight}</p>
      {error && (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}
    </div>
  )
}
