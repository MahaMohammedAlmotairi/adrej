
import { Download } from 'lucide-react'
import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { Button } from '../../components/Button'
import { Card } from '../../components/Card'
import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'
import { LOCALES } from '../../config/locale'
import { ROUTES } from '../../config/routes'
import { ar, strings } from '../../config/strings'
import { useAsync } from '../../hooks/useAsync'
import { getCurrentAccount } from '../../services/accountCache'
import { downloadReportPdf, getAnalysis } from '../../services/analyses'
import type { Analysis, Severity } from '../../types/analysis'
import { errorMessage } from '../../utils/errors'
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
  if (!analysis.result) return null

  const result = analysis.result
  const companyName =
    previewCompanyName ??
    getCurrentAccount()?.company.name ??
    'الشركة'

  // The app's Arabic locale (config/locale.ts: Gregorian, Latin digits), as in the analysis selector above the
  // report; plain 'ar-SA' gave Arabic-Indic digits, and the Hijri calendar on older browsers.
  const reportDate = new Intl.DateTimeFormat(LOCALES.ar, { dateStyle: 'long' })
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
      dir="rtl"
      lang="ar"
      className="adrej-report"
      // The report stays Arabic in every interface language, like the server PDF (texts written here or read from
      // the Arabic table `ar`). Its colours follow the theme (report.css); the PDF is always light.
    >
      <div className="report-topline" />

      {/* Report Header */}
      <header className="report-hero report-unit">
        <div className="report-brand">
          <span className="report-monogram">أ</span>
          <span>
            <strong>أدرج</strong>
            <small>ADREJ · IPO READINESS</small>
          </span>
        </div>

        <span className="report-document-type">
          تقرير تقييم أولي · IPO READINESS REPORT
        </span>

        <h1>تقرير تقييم الجاهزية للإدراج</h1>

        <p className="report-lead">
          نظرة تنفيذية على مستوى جاهزية الشركة،
          والفجوات المحددة، وأولويات المعالجة.
        </p>
      </header>

      {/* Company and Assessment Information */}
      <section
        className="report-meta report-unit"
        aria-label="بيانات التقرير"
      >
        <div>
          <span>اسم الشركة</span>
          <strong dir="auto">{companyName}</strong>
        </div>

        <div>
          <span>رقم التحليل</span>
          <strong dir="ltr" className="report-ltr">
            {analysis.id}
          </strong>
        </div>

        <div>
          <span>تاريخ التحليل</span>
          <strong>{createdOn}</strong>
        </div>

        <div>
          <span>تاريخ إصدار التقرير</span>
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
            الملخص التنفيذي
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
              aria-label={`درجة الجاهزية ${score} بالمئة`}
            >
              <div className="report-gauge-inner">
                <b dir="ltr">{score}%</b>
                <span>درجة الجاهزية</span>
              </div>
            </div>

            <span
              className={`report-level report-level-${result.level}`}
            >
              الجاهزية {levelLabel[result.level]}
            </span>
          </div>

          <div className="report-summary-card">
            {result.summary && (
              <p>{result.summary}</p>
            )}

            {result.cappedByCriticalItem && (
              <p className="report-caution">
                تنبيه: تم تقييد مستوى الجاهزية بسبب
                متطلب حرج غير مستوفى.
              </p>
            )}

            <div className="report-kpis">
              <div>
                <b>{result.groups.length}</b>
                <span>محاور التقييم</span>
              </div>

              <div>
                <b>{gaps.length}</b>
                <span>فجوات محددة</span>
              </div>

              <div>
                <b>{highGaps}</b>
                <span>فجوات عالية الأهمية</span>
              </div>

              <div>
                <b>{recommendations.length}</b>
                <span>توصيات</span>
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
            تقييم محاور الجاهزية
          </h2>
        </div>

        <p className="report-section-note">
          تعرض الأشرطة نتيجة كل محور، ويشير الوزن
          إلى مساهمته النسبية في التقييم.
          المحاور غير المحتسبة لا تدخل في الدرجة الإجمالية.
        </p>

        <div className="report-bars">
          {result.groups.map((group) => (
            <div
              className="report-bar-row"
              key={group.id}
            >
              <div className="report-bar-title">
                <strong>{ar.analysis.groups[group.id]}</strong>
                <span>
                  الوزن <bdi dir="ltr">{group.weight}%</bdi>
                </span>
              </div>

              <div
                className="report-bar-track"
                role="img"
                aria-label={
                  group.score === null
                    ? `${ar.analysis.groups[group.id]}: غير محتسب`
                    : `${ar.analysis.groups[group.id]}: ${group.score} بالمئة`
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
                  ? 'غير محتسب'
                  : <bdi dir="ltr">{group.score}%</bdi>}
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
            الفجوات المحددة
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
                    {gap.titleAr ?? gap.title}
                  </h3>

                  <span
                    className={`report-severity report-severity-${gap.severity}`}
                  >
                    {severityLabel[gap.severity]}
                  </span>
                </div>

                <p dir="auto">
                  {gap.descriptionAr ?? gap.description}
                </p>

                {/* Regulatory Traceability */}
                <div className="report-reference">
                  معرّف المتطلب:{' '}
                  <strong dir="ltr">{gap.id}</strong>
                </div>

                <div className="report-reference">
                  المرجع التنظيمي:{' '}
                  <span dir="auto">{gap.reference}</span>
                </div>
              </article>
            ))}
          </div>
        ) : (
          <p className="report-empty">
            لا توجد فجوات مسجلة لهذه النتيجة.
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
            التوصيات وخطوات المعالجة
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
                      {rec.titleAr ?? rec.title}
                    </h3>

                    <span
                      className={`report-severity report-severity-${rec.priority}`}
                    >
                      أولوية {severityLabel[rec.priority]}
                    </span>
                  </div>

                  <p dir="auto">
                    {rec.descriptionAr ?? rec.description}
                  </p>

                  {/* Requirement ID */}
                  <div className="report-reference">
                    معرّف المتطلب:{' '}
                    <strong dir="ltr">{rec.id}</strong>
                  </div>

                  {/* Only show verified linked reference */}
                  {regulatoryReference && (
                    <div className="report-reference">
                      المرجع التنظيمي:{' '}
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
            لا توجد توصيات مسجلة لهذه النتيجة.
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
              {ar.report.nextStepsTitle}
              <span className="report-count">
                {nextSteps.length}
              </span>
            </h2>
          </div>

          <p className="report-section-note">
            {ar.report.nextStepsNote}
          </p>

          <p className="report-section-note">
            هذه المتطلبات تخص المرحلة التالية بعد
            تعيين المستشارين، وتُعرض لأغراض التخطيط.
            لا تدخل في احتساب درجة الجاهزية الحالية،
            ولا تُصنَّف كفجوات ضمن هذا التقييم.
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
                    {step.titleAr ?? step.title}
                  </h3>

                  <span className="report-not-scored">
                    {ar.report.notScored}
                  </span>
                </div>

                {/* Next Step Requirement ID */}
                <div className="report-reference">
                  معرّف المتطلب:{' '}
                  <strong dir="ltr">{step.id}</strong>
                </div>

                <div className="report-reference">
                  {ar.report.referenceLabel}{' '}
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
              المستندات المسجلة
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
              لا توجد ملفات مسجلة.
            </p>
          )}
        </section>
      )}

      {/* Disclaimer */}
      <footer className="report-footer report-unit">
        <strong>تنويه مهم</strong>

        <p>
          هذا التقرير أداة تقييم أولي مساعدة،
          ولا يمثل موافقة أو شهادة امتثال صادرة
          عن هيئة السوق المالية. تُراجع النتائج
          والمراجع من قبل مختصين قبل اتخاذ أي قرار بالإدراج.
        </p>

        <div className="report-footer-brand">
          ADREJ | أدرج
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
