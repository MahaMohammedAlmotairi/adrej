import { Printer } from 'lucide-react'
import { useParams } from 'react-router-dom'
import { Button } from '../../components/Button'
import { Card } from '../../components/Card'
import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'
import { ROUTES } from '../../config/routes'
import { strings } from '../../config/strings'
import { useAsync } from '../../hooks/useAsync'
import { getCurrentAccount } from '../../services/accountCache'
import { getAnalysis } from '../../services/analyses'
import type { Analysis, Severity } from '../../types/analysis'
import { errorMessage } from '../../utils/errors'
import './report.css'

const severityLabel: Record<Severity, string> = { high: 'مرتفعة', medium: 'متوسطة', low: 'منخفضة' }
const levelLabel = { high: 'مرتفعة', medium: 'متوسطة', low: 'منخفضة' }
const clampScore = (value: number) => Math.max(0, Math.min(100, Number.isFinite(value) ? value : 0))

/** Renders only the supplied analysis; it does not compute readiness or generate findings. */
export function ReportDocument({ analysis, previewCompanyName }: { analysis: Analysis; previewCompanyName?: string }) {
  if (!analysis.result) return null
  const result = analysis.result
  const companyName = previewCompanyName ?? getCurrentAccount()?.company.name ?? 'الشركة'
  const generatedOn = new Intl.DateTimeFormat('ar-SA', { dateStyle: 'long' }).format(new Date())
  const createdOn = new Intl.DateTimeFormat('ar-SA', { dateStyle: 'long' }).format(new Date(analysis.createdAt))
  const gaps = analysis.gaps ?? []
  const recommendations = analysis.recommendations ?? []
  const highGaps = gaps.filter((gap) => gap.severity === 'high').length
  const score = clampScore(result.score)

  return (
    <article id="adrej-report" dir="rtl" lang="ar" className="adrej-report">
      <div className="report-topline" />
      <header className="report-hero report-unit">
        <div className="report-brand"><span className="report-monogram">أ</span><span><strong>أدرج</strong><small>ADREJ · IPO READINESS</small></span></div>
        <span className="report-document-type">تقرير تقييم أولي · IPO READINESS REPORT</span>
        <h1>تقرير تقييم الجاهزية للإدراج</h1>
        <p className="report-lead">نظرة تنفيذية على مستوى جاهزية الشركة، والفجوات المحددة، وأولويات المعالجة.</p>
      </header>

      <section className="report-meta report-unit" aria-label="بيانات التقرير">
        <div><span>اسم الشركة</span><strong dir="auto">{companyName}</strong></div>
        <div><span>رقم التحليل</span><strong dir="ltr" className="report-ltr">{analysis.id}</strong></div>
        <div><span>تاريخ التحليل</span><strong>{createdOn}</strong></div>
        <div><span>تاريخ إصدار التقرير</span><strong>{generatedOn}</strong></div>
      </section>

      <section className="report-overview report-unit" aria-labelledby="report-overview-title">
        <div className="report-heading"><span className="report-heading-mark"/><h2 id="report-overview-title">الملخص التنفيذي</h2></div>
        <div className="report-overview-grid">
          <div className="report-gauge-card">
            <div className="report-gauge" style={{ '--report-score': `${score}%` } as React.CSSProperties} aria-label={`درجة الجاهزية ${score} بالمئة`}>
              <div className="report-gauge-inner"><b dir="ltr">{score}%</b><span>درجة الجاهزية</span></div>
            </div>
            <span className={`report-level report-level-${result.level}`}>الجاهزية {levelLabel[result.level]}</span>
          </div>
          <div className="report-summary-card">
            {result.summary && <p>{result.summary}</p>}
            {result.cappedByCriticalItem && <p className="report-caution">تنبيه: تم تقييد مستوى الجاهزية بسبب متطلب حرج غير مستوفى.</p>}
            <div className="report-kpis">
              <div><b>{result.groups.length}</b><span>محاور التقييم</span></div>
              <div><b>{gaps.length}</b><span>فجوات محددة</span></div>
              <div><b>{highGaps}</b><span>فجوات عالية الأهمية</span></div>
              <div><b>{recommendations.length}</b><span>توصيات</span></div>
            </div>
          </div>
        </div>
      </section>

      <section className="report-unit report-section" aria-labelledby="report-groups-title">
        <div className="report-heading"><span className="report-heading-mark"/><h2 id="report-groups-title">تقييم محاور الجاهزية</h2></div>
        <p className="report-section-note">تعرض الأشرطة نتيجة كل محور، ويشير الوزن إلى مساهمته النسبية في التقييم.</p>
        <div className="report-bars">
          {result.groups.map((group) => (
            <div className="report-bar-row" key={group.id}>
              <div className="report-bar-title"><strong>{group.name}</strong><span>الوزن {group.weight}%</span></div>
              <div className="report-bar-track" role="img" aria-label={group.score === null ? `${group.name}: لا ينطبق` : `${group.name}: ${group.score} بالمئة`}><div className="report-bar-fill" style={{ width: `${clampScore(group.score ?? 0)}%` }} /></div>
              <strong dir="ltr" className="report-bar-value">{group.score === null ? '—' : `${group.score}%`}</strong>
            </div>
          ))}
        </div>
      </section>

      <section className="report-section" aria-labelledby="report-gaps-title">
        <div className="report-heading"><span className="report-heading-mark"/><h2 id="report-gaps-title">الفجوات المحددة <span className="report-count">{gaps.length}</span></h2></div>
        {gaps.length ? <div className="report-findings">{gaps.map((gap, index) => (
          <article className="report-finding" key={gap.id}>
            <div className="report-finding-head"><span className="report-finding-number">{String(index + 1).padStart(2, '0')}</span><h3 dir="auto">{gap.titleAr ?? gap.title}</h3><span className={`report-severity report-severity-${gap.severity}`}>{severityLabel[gap.severity]}</span></div>
            <p dir="auto">{gap.descriptionAr ?? gap.description}</p><div className="report-reference">المرجع: <span dir="auto">{gap.reference}</span></div>
          </article>
        ))}</div> : <p className="report-empty">لا توجد فجوات مسجلة لهذه النتيجة.</p>}
      </section>

      <section className="report-section" aria-labelledby="report-recs-title">
        <div className="report-heading"><span className="report-heading-mark"/><h2 id="report-recs-title">التوصيات وخطوات المعالجة <span className="report-count">{recommendations.length}</span></h2></div>
        {recommendations.length ? <div className="report-findings">{recommendations.map((rec, index) => (
          <article className="report-finding report-recommendation" key={rec.id}>
            <div className="report-finding-head"><span className="report-finding-number">{String(index + 1).padStart(2, '0')}</span><h3 dir="auto">{rec.titleAr ?? rec.title}</h3><span className={`report-severity report-severity-${rec.priority}`}>أولوية {severityLabel[rec.priority]}</span></div>
            <p dir="auto">{rec.descriptionAr ?? rec.description}</p>
          </article>
        ))}</div> : <p className="report-empty">لا توجد توصيات مسجلة لهذه النتيجة.</p>}
      </section>

      {analysis.nextSteps && analysis.nextSteps.length > 0 && (
        <section className="report-section" aria-labelledby="report-next-title">
          <div className="report-heading"><span className="report-heading-mark"/><h2 id="report-next-title">{strings.report.nextStepsTitle} <span className="report-count">{analysis.nextSteps.length}</span></h2></div>
          <p className="report-section-note">{strings.report.nextStepsNote}</p>
          <div className="report-findings">{analysis.nextSteps.map((step, index) => (
            <article className="report-finding report-next-step" key={step.id}>
              <div className="report-finding-head"><span className="report-finding-number">{String(index + 1).padStart(2, '0')}</span><h3 dir="auto">{step.titleAr ?? step.title}</h3><span className="report-not-scored">{strings.report.notScored}</span></div>
              <div className="report-reference">{strings.report.referenceLabel} <span dir="auto">{step.reference}</span></div>
            </article>
          ))}</div>
        </section>
      )}

      {analysis.files && (
        <section className="report-section report-unit" aria-labelledby="report-files-title">
          <div className="report-heading"><span className="report-heading-mark"/><h2 id="report-files-title">المستندات المسجلة <span className="report-count">{analysis.files.length}</span></h2></div>
          {analysis.files.length ? <ul className="report-documents">{analysis.files.map((file, i) => <li key={`${file.slotId}-${i}`}><span className="report-file-icon">PDF</span><span dir="auto">{file.name}</span></li>)}</ul> : <p className="report-empty">لا توجد ملفات مسجلة.</p>}
        </section>
      )}

      <footer className="report-footer report-unit">
        <strong>تنويه مهم</strong>
        <p>هذا التقرير أداة تقييم أولي مساعدة، ولا يمثل موافقة أو شهادة امتثال صادرة عن هيئة السوق المالية. تُراجع النتائج والمراجع من قبل مختصين قبل اتخاذ أي قرار بالإدراج.</p>
        <div className="report-footer-brand">ADREJ | أدرج <span>IPO Readiness Assessment</span></div>
      </footer>
    </article>
  )
}

/** Shown instead of the report when the analysis is not completed or has no result. */
export function ReportUnavailable() {
  return <Card><p>لا يمكن إصدار تقرير قبل اكتمال التحليل ووجود نتيجة.</p><Button to={ROUTES.home} variant="secondary" className="mt-4">العودة للرئيسية</Button></Card>
}

/**
 * The report with its print bar, used by /reports/:id and by the sidebar's report view (/report). In print only the
 * report itself is visible (report.css): the bar, the page header, the analysis selector and the sidebar are hidden.
 */
export function PrintableReport({ analysis, title }: { analysis: Analysis; title?: string }) {
  if (analysis.status !== 'completed' || !analysis.result) return <ReportUnavailable />
  return (
    <div className="report-page">
      <div className="report-actions">
        <div>{title && <h1>{title}</h1>}<p>لحفظ نسخة PDF: اختاري «Save as PDF» وألغِي خيار «Headers and footers» من إعدادات الطباعة.</p></div>
        <Button onClick={() => window.print()} icon={<Printer className="size-4" />}>طباعة / حفظ PDF</Button>
      </div>
      <ReportDocument analysis={analysis} />
    </div>
  )
}

export function ReportPage() {
  const { id = '' } = useParams()
  const state = useAsync(() => getAnalysis(id), id)

  if (state.status === 'loading') return <LoadingState />
  if (state.status === 'error') return <Card><ErrorState text={errorMessage(state.error)} onRetry={state.reload} /></Card>
  if (!state.data) return <ReportUnavailable />
  return <PrintableReport analysis={state.data} title="تقرير الجاهزية" />
}
