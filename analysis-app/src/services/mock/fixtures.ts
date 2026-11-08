import type { AnalysisResult, Gap, Recommendation, ScoreGroup } from '../../types/analysis'

/** Sample output returned for every completed mock analysis. */

const groups: ScoreGroup[] = [
  { id: 'eligibility', name: 'الأهلية', weight: 35, score: 72 },
  { id: 'corporate', name: 'المستندات النظامية والحوكمة', weight: 25, score: 80 },
  { id: 'post_listing', name: 'الجاهزية لما بعد الإدراج', weight: 20, score: 45 },
  { id: 'filing', name: 'التحضير لملف الطلب', weight: 20, score: 60 },
]

const overall = Math.round(groups.reduce((sum, g) => sum + (g.score * g.weight) / 100, 0))

export const mockResult: AnalysisResult = {
  score: overall,
  level: overall >= 80 ? 'high' : overall >= 50 ? 'medium' : 'low',
  cappedByCriticalItem: false,
  summary:
    'تستوفي الشركة معظم متطلبات الأهلية والحوكمة، لكن سياسات الالتزامات المستمرة غير مكتملة، وبعض مستندات ملف الطلب تحتاج إلى استكمال قبل التقديم إلى هيئة السوق المالية.',
  groups,
}

export const mockGaps: Gap[] = [
  {
    id: 'gap-1',
    title: 'لا توجد سياسة إفصاح معتمدة',
    description: 'لم يُعثر على سياسة مكتوبة تحدد إجراءات الإفصاح عن التطورات الجوهرية والمسؤولين عنها.',
    severity: 'high',
    reference: 'الباب السابع – الالتزامات المستمرة',
  },
  {
    id: 'gap-2',
    title: 'سياسة فترات الحظر لتداولات المطلعين غير مكتملة',
    description: 'السياسة المرفوعة لا تحدد فترات الحظر قبل إعلان النتائج المالية.',
    severity: 'high',
    reference: 'الباب السابع – الالتزامات المستمرة',
  },
  {
    id: 'gap-3',
    title: 'إقرار كفاية رأس المال العامل غير موثّق',
    description: 'لا يوجد ما يثبت كفاية رأس المال العامل لمدة اثني عشر شهرًا بعد الطرح.',
    severity: 'medium',
    reference: 'الباب الرابع – شروط التسجيل',
  },
  {
    id: 'gap-4',
    title: 'نقص في السير الذاتية لكبار التنفيذيين',
    description: 'السير الذاتية لا توضح الخبرات ذات الصلة لجميع أعضاء الإدارة العليا.',
    severity: 'medium',
    reference: 'الباب الرابع – شروط التسجيل',
  },
  {
    id: 'gap-5',
    title: 'عدم تحديث بيانات سجل المساهمين',
    description: 'سجل المساهمين المرفوع لا يعكس آخر تعديل في هيكل الملكية.',
    severity: 'low',
    reference: 'الباب السابع – الالتزامات المستمرة',
  },
]

export const mockRecommendations: Recommendation[] = [
  {
    id: 'rec-1',
    title: 'إعداد سياسة إفصاح واعتمادها من مجلس الإدارة',
    description: 'حدّد الأحداث الجوهرية الواجب الإفصاح عنها، والمسؤول عن الإفصاح، والمدد الزمنية المطلوبة.',
    priority: 'high',
  },
  {
    id: 'rec-2',
    title: 'تحديث سياسة تداولات المطلعين',
    description: 'أضف فترات الحظر قبل إعلان النتائج المالية وآلية الإبلاغ عن صفقات المطلعين.',
    priority: 'high',
  },
  {
    id: 'rec-3',
    title: 'الحصول على إقرار رأس المال العامل',
    description: 'اطلب من المستشار المالي إعداد دراسة لكفاية رأس المال العامل لمدة اثني عشر شهرًا.',
    priority: 'medium',
  },
  {
    id: 'rec-4',
    title: 'استكمال السير الذاتية للإدارة العليا',
    description: 'أرفق سيرة ذاتية محدثة لكل عضو في الإدارة العليا توضح خبراته العملية ذات الصلة.',
    priority: 'low',
  },
]
