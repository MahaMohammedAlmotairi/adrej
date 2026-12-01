/*
 * All user-facing text, in Arabic (this file) and English (strings.en.ts). Components read `strings` from here and
 * never hardcode text.
 *
 * How the language switch works (option (b) in the i18n plan, chosen to keep the diff small):
 * - `ar` below is the Arabic table; `en` in strings.en.ts must have exactly the same keys (the `Strings` type makes
 *   a missing or extra key a build error).
 * - `strings` (end of this file) is not a table but a lazy Proxy. Reading `strings.home.title` looks the path up in
 *   the table of the CURRENT language (i18n/language.ts) at the moment it is read. A nested object
 *   (`strings.questions`) is itself a lazy Proxy, so a module-level alias such as `const t = strings.questions` still
 *   follows the language; a function (`strings.upload.conditionCount`) is resolved when it is called.
 * - Changing the language re-renders the whole tree WITHOUT remounting it (main.tsx creates <App /> inside a
 *   component that subscribes to the language), so form input and loaded data are kept.
 *
 * Rules (also in CLAUDE.md and analysis-app/README.md):
 * 1. Never copy a string (a primitive) out of `strings` into state, a module constant computed once, or stored data:
 *    it would keep the language it had at that moment. Read it at render time, or use a getter.
 *    scripts/check-i18n.mjs fails on a module-level read that is not an alias of an object.
 * 2. The switch relies on the whole tree re-rendering: adding React.memo or enabling the React Compiler requires
 *    revisiting this approach first.
 */
import { COMPANY_NAME_MAX_LENGTH, PASSWORD_MIN_LENGTH } from './company'
import { MAX_FILE_SIZE_MB } from './upload'
import { en } from './strings.en'
import { getLanguage, type Language } from '../i18n/language'

/** The Arabic table: the default language. */
export const ar = {
  appName: 'أدرِج',
  appTagline: 'تقييم الجاهزية للطرح العام',

  common: {
    loading: 'جارٍ التحميل…',
    retry: 'إعادة المحاولة',
    backHome: 'العودة للرئيسية',
    genericError: 'حدث خطأ غير متوقع. حاول مرة أخرى.',
    // {file} is the user's file name, {message} the error (utils/errors.ts).
    fileError: 'الملف «{file}»: {message}',
    required: 'مطلوب',
    openMenu: 'فتح القائمة',
    closeMenu: 'إغلاق القائمة',
    toggleMenu: 'إظهار/إخفاء القائمة',
    copy: 'نسخ',
    copied: 'تم النسخ',
    copyFailed: 'تعذّر النسخ',
    yes: 'نعم',
    no: 'لا',
    // Joins the items of a list in running text.
    listSeparator: '، ',
  },

  /** The language and theme switches (app header, auth pages, landing page). */
  preferences: {
    // The button shows the language it switches TO, written in that language.
    switchLanguage: 'English',
    switchLanguageLabel: 'التبديل إلى الإنجليزية',
    darkMode: 'تفعيل الوضع الداكن',
    lightMode: 'تفعيل الوضع الفاتح',
  },

  nav: {
    readinessGroup: 'تقييم الجاهزية',
    newAnalysis: 'تحليل جديد',
    result: 'النتيجة',
    gaps: 'الفجوات',
    recommendations: 'التوصيات',
    report: 'التقرير',
    history: 'السجل',
    profile: 'الملف الشخصي',
  },

  login: {
    title: 'تسجيل الدخول',
    subtitle: 'أدخل بياناتك للمتابعة',
    email: 'البريد الإلكتروني',
    password: 'كلمة المرور',
    submit: 'دخول',
    emailRequired: 'أدخل البريد الإلكتروني',
    passwordRequired: 'أدخل كلمة المرور',
    showPassword: 'إظهار كلمة المرور',
    hidePassword: 'إخفاء كلمة المرور',
    invalidCredentials: 'البريد أو كلمة المرور غير صحيحة',
    noAccount: 'ليس لديك حساب؟',
    createAccount: 'إنشاء حساب',
    forgotPassword: 'نسيت كلمة المرور؟',
  },

  forgotPassword: {
    title: 'نسيت كلمة المرور',
    subtitle: 'أدخل بريدك الإلكتروني وسنرسل لك رمزًا لإعادة تعيين كلمة المرور.',
    email: 'البريد الإلكتروني',
    submit: 'إرسال الرمز',
    sentNotice: 'إذا كان البريد مسجّلاً لدينا، سيصلك رمز خلال دقائق.',
    backToLogin: 'العودة لتسجيل الدخول',
  },

  resetPassword: {
    title: 'كلمة مرور جديدة',
    subtitle: 'اختر كلمة مرور جديدة لحسابك. سيتم تسجيل خروجك من الأجهزة الأخرى.',
    newPassword: 'كلمة المرور الجديدة',
    confirmPassword: 'تأكيد كلمة المرور',
    submit: 'حفظ كلمة المرور',
    success: 'تم تغيير كلمة المرور بنجاح',
    invalidToken: 'انتهت صلاحية الطلب، ابدأ من جديد',
    startOver: 'إعادة تعيين كلمة المرور',
  },

  register: {
    title: 'إنشاء حساب',
    subtitle: 'سجّل شركتك لتبدأ تقييم جاهزيتها للطرح.',
    email: 'البريد الإلكتروني',
    companyName: 'اسم الشركة',
    companyNamePlaceholder: 'مثال: شركة الأفق للتقنية',
    password: 'كلمة المرور',
    passwordRules: `${PASSWORD_MIN_LENGTH} أحرف على الأقل`,
    confirmPassword: 'تأكيد كلمة المرور',
    submit: 'إنشاء الحساب',
    emailRequired: 'أدخل البريد الإلكتروني',
    emailInvalid: 'صيغة البريد الإلكتروني غير صحيحة',
    companyNameRequired: 'أدخل اسم الشركة',
    companyNameTooLong: `يجب ألا يتجاوز اسم الشركة ${COMPANY_NAME_MAX_LENGTH} حرفًا`,
    passwordTooShort: `يجب أن تكون كلمة المرور ${PASSWORD_MIN_LENGTH} أحرف على الأقل`,
    passwordTooLong: 'كلمة المرور طويلة جدًا',
    passwordsDontMatch: 'كلمتا المرور غير متطابقتين',
    emailTaken: 'هذا البريد مسجّل مسبقاً',
    goToLogin: 'تسجيل الدخول',
    haveAccount: 'لديك حساب؟',
  },

  verify: {
    title: 'التحقق من البريد',
    sentRegister: (email: string) => `أرسلنا رمز تفعيل الحساب إلى ${email}`,
    sentLogin: (email: string) => `أرسلنا رمز تسجيل الدخول إلى ${email}`,
    sentReset: (email: string) => `أرسلنا رمز إعادة تعيين كلمة المرور إلى ${email}`,
    codeLabel: 'رمز التحقق',
    codeHint: 'أدخل الرمز المكوّن من 6 أرقام',
    submit: 'تحقق',
    resend: 'إعادة إرسال الرمز',
    resendIn: (seconds: number) => `إعادة الإرسال بعد ${seconds} ث`,
    resent: 'أرسلنا رمزًا جديدًا.',
    codeIncomplete: 'أدخل الرمز كاملًا (6 أرقام)',
    invalidCode: (remaining: number) =>
      remaining === 1 ? 'الرمز غير صحيح. بقيت محاولة واحدة.' : `الرمز غير صحيح. بقيت ${remaining} محاولات.`,
    expired: 'انتهت صلاحية الرمز. اطلب رمزًا جديدًا.',
    resendTooSoon: 'انتظر قليلًا قبل طلب رمز جديد.',
    tooManyAttempts: 'تجاوزت عدد المحاولات المسموح. سجّل الدخول مرة أخرى.',
    invalidChallenge: 'انتهى طلب التحقق. سجّل الدخول مرة أخرى.',
    resendLimitReached: 'تجاوزت عدد مرات إعادة الإرسال. سجّل الدخول مرة أخرى.',
    // Password reset challenges send the user back to /forgot-password, not /login.
    resetTooManyAttempts: 'تجاوزت عدد المحاولات المسموح. ابدأ من جديد.',
    resetInvalidChallenge: 'انتهى طلب التحقق. ابدأ من جديد.',
    resetResendLimitReached: 'تجاوزت عدد مرات إعادة الإرسال. ابدأ من جديد.',
    emailSendFailed: 'تعذر إرسال البريد، حاول مرة أخرى',
    backToLogin: 'العودة لتسجيل الدخول',
    changeEmail: 'تغيير البريد الإلكتروني',
    // Minutes left before the code expires, rounded up. Arabic number agreement for 1, 2, 3-10, 11+.
    validFor: (minutes: number) =>
      minutes === 1
        ? 'الرمز صالح لمدة دقيقة واحدة تقريبًا.'
        : minutes === 2
          ? 'الرمز صالح لمدة دقيقتين.'
          : minutes <= 10
            ? `الرمز صالح لمدة ${minutes} دقائق.`
            : `الرمز صالح لمدة ${minutes} دقيقة.`,
  },

  validation: {
    default: 'قيمة غير صالحة',
    missing: 'هذا الحقل مطلوب',
    string_too_short: 'القيمة قصيرة جدًا',
    string_too_long: 'القيمة طويلة جدًا',
    string_pattern_mismatch: 'الصيغة غير صحيحة',
    value_error: 'الصيغة غير صحيحة',
    // Backend error types for the profile questions (PUT /profile).
    enum: 'اختر أحد الخيارات المتاحة',
    literal_error: 'اختر أحد الخيارات المتاحة',
    int_parsing: 'أدخل رقمًا صحيحًا بدون كسور',
    int_from_float: 'أدخل رقمًا صحيحًا بدون كسور',
    greater_than_equal: 'القيمة أقل من المسموح',
    less_than_equal: 'القيمة أكبر من المسموح',
    decimal_max_places: 'يُسمح بخانتين عشريتين كحد أقصى',
    decimal_max_digits: 'القيمة أكبر من المسموح',
    date_from_datetime_parsing: 'التاريخ غير صحيح',
    restructuring_date_required: 'حدّد تاريخ اكتمال إعادة الهيكلة',
    date_in_future: 'لا يمكن أن يكون التاريخ في المستقبل',
  },

  landing: {
    navLabel: 'القائمة الرئيسية',
    nav: {
      home: 'الرئيسية',
      services: 'خدماتنا',
      about: 'من نحن',
    },
    getStarted: 'ابدأ الآن',
    heroTitle: 'اعرف إن كانت شركتك جاهزة للطرح العام',
    heroText: 'يقيّم أدرِج جاهزية شركتك للطرح العام بالذكاء الاصطناعي، ويوضح لك ما يجب إصلاحه قبل الإدراج.',
    servicesTitle: 'خدماتنا',
    services: [
      {
        title: 'تقييم الجاهزية',
        text: 'ارفع مستندات شركتك ويقيّمها الذكاء الاصطناعي على متطلبات هيئة السوق المالية، مع درجة لكل مجال.',
      },
      {
        title: 'تحليل الفجوات',
        text: 'اعرف المتطلبات غير المستوفاة مع الدليل من مستنداتك ورقم الصفحة.',
      },
      {
        title: 'خطة عمل',
        text: 'توصية واضحة لكل فجوة قبل التواصل مع المستشارين.',
      },
    ],
    aboutTitle: 'من نحن',
    aboutText:
      'أدرِج مشروع تخرج (CPIT 499) يساعد الشركات على معرفة موقعها قبل الطرح العام الأولي، فيحوّل قائمة طويلة من متطلبات الإدراج إلى درجة واضحة وخطة عملية.',
    // The footer stays in English, so it has its own brand name instead of appName.
    footerBrand: 'Adrej',
    footerCopyright: (year: number, brand: string) => `© ${year} ${brand}`,
    footerCredits: 'Graduation Project 2027 · Maha - Raghad - Duha - Rifal',
  },

  home: {
    welcome: (companyName: string) => `مرحبًا، ${companyName}`,
    intro: 'ارفع ملفات شركتك واحصل على تقييم لجاهزيتها للطرح وفق متطلبات هيئة السوق المالية.',
    startAnalysis: 'ابدأ تحليلًا جديدًا',
    recentTitle: 'آخر التحليلات',
    viewAll: 'عرض السجل',
    emptyTitle: 'ابدأ أول تحليل',
    emptyText: 'لم تُجرِ أي تحليل بعد. ارفع ملفات شركتك لتحصل على أول تقييم.',
    loadError: 'تعذّر تحميل آخر التحليلات.',
  },

  upload: {
    title: 'تحليل جديد',
    subtitle:
      'ارفع مستندات الشركة. كل مستند يعتمد عليه عدد من الشروط، والمستندات الناقصة تظهر في التقرير. الملفات المرفوعة هنا تحل محل مستندات التحليل السابق.',
    checklistLabel: 'مستندات الشركة',
    // `name` is the document type's name in the current language, e.g. "القوائم المالية".
    requiredDocumentMissing: (name: string) => `يجب رفع ${name} قبل البدء`,
    documentTypesLoadError: 'تعذّر تحميل قائمة المستندات.',
    statusUploaded: 'مرفوع',
    statusMissing: 'ناقص',
    // Arabic number agreement: 1 and 2 have their own forms, 3-10 take a plural, 11+ a singular accusative.
    conditionCount: (count: number) =>
      count === 1 ? 'شرط واحد' : count === 2 ? 'شرطان' : count <= 10 ? `${count} شروط` : `${count} شرطًا`,
    criticalCount: (count: number) =>
      count === 1 ? 'منها واحد حرج' : count === 2 ? 'منها اثنان حرجان' : count <= 10 ? `منها ${count} حرجة` : `منها ${count} حرجًا`,
    dependsOn: (conditions: string, critical: string | null) =>
      critical ? `يعتمد عليه ${conditions} (${critical})` : `يعتمد عليه ${conditions}`,
    helper: `PDF فقط، حتى ${MAX_FILE_SIZE_MB}MB`,
    dropPrompt: 'اسحب الملفات هنا أو',
    browse: 'اختر ملفات',
    addMore: 'إضافة ملفات',
    remove: 'إزالة',
    removeFile: (name: string) => `إزالة ${name}`,
    uploading: 'جارٍ الرفع…',
    // `name` is the rejected file's name; only that file is skipped, the others are kept.
    invalidType: (name: string) => `${name}: نوع الملف غير مدعوم. المسموح: PDF فقط.`,
    tooLarge: (name: string) => `${name}: حجم الملف يتجاوز ${MAX_FILE_SIZE_MB}MB، لذلك لم يُضف.`,
    submit: 'ابدأ التحليل',
    submitError: 'تعذّر بدء التحليل. حاول مرة أخرى.',
    companyRequiredTitle: 'يجب إكمال بيانات الشركة قبل بدء التحليل',
    companyRequiredText: 'لا يوجد اسم لشركتك في بيانات الحساب. راجع الملف الشخصي.',
    goToProfile: 'الانتقال إلى الملف الشخصي',
    companyLoadError: 'تعذّر تحميل بيانات الشركة.',
    backToQuestions: 'رجوع إلى الأسئلة',
  },

  /**
   * Document type names by code, for languages the API does not send (GET /document-types has name_ar and
   * description_ar only). Empty in Arabic: the API's Arabic names are shown. A code missing here shows the Arabic.
   */
  documentTypes: {} as Readonly<Record<string, { readonly name: string; readonly description: string }>>,

  analysis: {
    title: 'تحليل الجاهزية',
    idLabel: 'رقم التحليل',
    createdAt: (date: string) => `بدأ في ${date}`,
    inProgressTitle: 'جارٍ تحليل الملفات',
    inProgressText: 'قد يستغرق التحليل عدة دقائق. يمكنك مغادرة هذه الصفحة؛ سيستمر التحليل ويظهر في السجل.',
    steps: {
      questions: 'أسئلة الجاهزية',
      upload: 'رفع المستندات',
      fileAnalysis: 'تحليل المستندات',
    },
    stepState: {
      pending: 'بانتظار البدء',
      current: 'الخطوة الحالية',
      active: 'قيد التنفيذ',
      done: 'مكتمل',
      failed: 'فشل',
    },
    uploadOther: 'رفع ملفات أخرى',
    failedTitle: 'تعذّر إكمال التحليل',
    failedText: 'حدث خطأ تقني أثناء التحليل. يمكنك رفع الملفات مرة أخرى.',
    notFoundTitle: 'التحليل غير موجود',
    notFoundText: 'ربما حُذف هذا التحليل أو أن الرابط غير صحيح.',
    overallScore: 'درجة الجاهزية',
    readinessLevel: 'مستوى الجاهزية',
    levels: {
      high: 'مرتفع',
      medium: 'متوسط',
      low: 'منخفض',
    },
    criticalCap: 'المستوى محدود بـ «منخفض» لعدم استيفاء متطلب أساسي.',
    // Why a critical requirement caps the level; `id` is its checklist id, e.g. CHK-048.
    criticalNotMet: (id: string) => `${id}: غير مستوفى.`,
    criticalNoEvidence: (id: string) => `${id}: لم يُعثر على دليل. تأكد من رفع المستند الصحيح.`,
    groupsTitle: 'الدرجة حسب المجموعة',
    groupWeight: 'الوزن',
    groupNotScored: 'لا ينطبق',
    groups: {
      ELIGIBILITY: 'الأهلية',
      DOCS_GOVERNANCE: 'المستندات النظامية والحوكمة',
      POST_LISTING: 'الجاهزية لما بعد الإدراج',
      SUBMISSION: 'الجاهزية للتعاقد مع المستشارين',
    },
    findingsTitle: 'الفجوات والتوصيات',
    gapsCount: (count: number) => (count === 0 ? 'لا توجد فجوات' : count === 1 ? 'فجوة واحدة' : `${count} فجوات`),
    recommendationsCount: (count: number) =>
      count === 0 ? 'لا توجد توصيات' : count === 1 ? 'توصية واحدة' : `${count} توصيات`,
    viewGaps: 'عرض الفجوات',
    viewRecommendations: 'عرض التوصيات',
    reference: 'المرجع',
    noGapsTitle: 'لا توجد فجوات',
    noGapsText: 'لم يُعثر على فجوات في الملفات المرفوعة.',
    noRecommendationsTitle: 'لا توجد توصيات',
    noRecommendationsText: 'لا توجد توصيات لهذا التحليل.',
  },

  /** The readiness report (ReportPage), also printed / saved as PDF. */
  report: {
    nextStepsTitle: 'الخطوات التالية بعد تعيين المستشارين',
    nextStepsNote:
      'متطلبات مرحلة ما بعد تعيين المستشار المالي والمستشار القانوني. تُعرض للتخطيط فقط: لم تُقيَّم، ولا تدخل في درجة الجاهزية.',
    notScored: 'غير مُقيَّم',
    referenceLabel: 'المرجع:',
    // The button under the results and on a completed analysis page; the PDF download is on the report page.
    open: 'عرض التقرير',
    // The frame around the on-screen report (the report itself and the PDF stay Arabic).
    title: 'تقرير الجاهزية',
    unavailable: 'لا يمكن إصدار تقرير قبل اكتمال التحليل ووجود نتيجة.',
    download: 'تنزيل التقرير (PDF)',
    // Under the download button: the on-screen report follows the theme, the PDF does not.
    pdfAlwaysLight: 'ملف PDF المنزّل يكون دائمًا بالألوان الفاتحة.',
    downloading: 'جارٍ تجهيز التقرير…',
    downloadError: 'تعذّر تنزيل التقرير. حاول مرة أخرى.',
  },

  /** Labels for a requirement's status, the same in the gaps list and the PDF. */
  requirementStatus: {
    met: 'مستوفى',
    partially_met: 'مستوفى جزئيًا',
    not_met: 'غير مستوفى',
    insufficient: 'معلومات غير كافية',
    not_applicable: 'لا ينطبق',
    pending: 'بانتظار التقييم',
  },

  /** The verdict on one article (regulation paragraph) of a requirement. */
  verdicts: {
    covered: 'مستوفاة',
    partly: 'مستوفاة جزئيًا',
    violated: 'غير مستوفاة',
    missing: 'غير مذكورة في المستند',
    not_shown: 'لم تظهر في الصفحات المرفوعة',
    not_applicable: 'لا تنطبق',
  },

  gapsList: {
    filtersLabel: 'تصفية الفجوات',
    severity: 'الأهمية',
    axis: 'المحور',
    status: 'الحالة',
    all: 'الكل',
    count: (shown: number, total: number) => (shown === total ? `${total} فجوة` : `${shown} من ${total} فجوة`),
    noMatch: 'لا توجد فجوات تطابق التصفية.',
    clearFilters: 'إلغاء التصفية',
    evidence: 'من مستندات الشركة',
    page: (page: number) => `صفحة ${page}`,
    regulationText: 'نص المتطلب',
  },

  /** The recommendations page: its own texts; the filter labels are those of gapsList. */
  recommendationsList: {
    filtersLabel: 'تصفية التوصيات',
    count: (shown: number, total: number) => (shown === total ? `${total} توصية` : `${shown} من ${total} توصية`),
    noMatch: 'لا توجد توصيات تطابق التصفية.',
  },

  results: {
    subtitle: {
      result: 'درجة الجاهزية وتفصيلها حسب المجموعة.',
      gaps: 'فجوات الامتثال التي ظهرت في الملفات، مرتبة حسب الأهمية.',
      recommendations: 'الخطوات المقترحة لسد الفجوات.',
      report: 'تقرير الجاهزية للتحليل المختار، للعرض أو للتنزيل بصيغة PDF.',
    },
    selectorLabel: 'التحليل',
    selectorOption: (id: string, date: string) => `${id} — ${date}`,
    selectorOptionWithStatus: (id: string, date: string, status: string) => `${id} — ${date} (${status})`,
    emptyTitle: 'لا توجد تحليلات مكتملة بعد',
    emptyText: 'ستظهر النتائج هنا بعد اكتمال أول تحليل.',
    inProgressTitle: 'هذا التحليل ما زال قيد التنفيذ',
    inProgressText: 'ستظهر النتائج هنا عند اكتماله. يمكنك متابعة تقدّمه من صفحة التحليل.',
    failedTitle: 'هذا التحليل لم يكتمل',
    failedText: 'حدث خطأ تقني أثناء التحليل، لذلك لا توجد نتائج.',
    openAnalysis: 'فتح صفحة التحليل',
    loadError: 'تعذّر تحميل التحليلات.',
  },

  history: {
    title: 'السجل',
    subtitle: 'كل التحليلات التي أجرتها شركتك.',
    emptyTitle: 'لا توجد تحليلات',
    emptyText: 'ستظهر هنا التحليلات بعد أن تبدأ أول تحليل.',
    loadError: 'تعذّر تحميل السجل.',
  },

  profile: {
    title: 'الملف الشخصي',
    subtitle: 'بيانات الشركة والحساب. أسئلة الجاهزية تُطرح في أول خطوة من كل تحليل جديد.',
    companyTitle: 'بيانات الشركة',
    companyName: 'اسم الشركة',
    companyId: 'رقم الشركة',
    loadError: 'تعذّر تحميل بيانات الشركة.',
    accountTitle: 'الحساب',
    email: 'البريد الإلكتروني',
    logout: 'تسجيل الخروج',
    // The policy card: its title is strings.policy.title.
    policyAcceptedAt: 'تاريخ الموافقة',
    policyVersion: 'النسخة',
    policyLanguage: 'لغة الموافقة',
    policyLanguages: { ar: 'العربية', en: 'الإنجليزية' },
    policyLanguageUnknown: 'غير مسجّلة',
    viewPolicy: 'عرض السياسة',
  },

  /** The IPO readiness questions: the first step of a new analysis, before the upload. */
  questions: {
    title: 'أسئلة الجاهزية للطرح',
    intro: 'أجب عن الأسئلة التالية قبل رفع المستندات. تحدد الإجابات الشروط التي تنطبق على شركتك، وتُحفظ لشركتك فتظهر معبأة في التحليل القادم.',
    optional: '(اختياري)',
    choose: 'اختر',
    next: 'التالي: رفع المستندات',
    saveError: 'تعذّر حفظ الإجابات.',
    fixErrors: 'صحّح الحقول المظللة ثم حاول مرة أخرى.',
    answerRequired: 'أجب عن الأسئلة المطلوبة للمتابعة إلى رفع المستندات.',

    progressLabel: 'اكتمال الإجابات',
    progress: (done: number, total: number) => `أكملت ${done} من ${total}`,
    complete: 'اكتملت الإجابات المطلوبة.',
    missingTitle: 'أسئلة تحتاج إلى إجابة:',
    // Shown on a field the backend reports as missing (from the last save).
    missingField: 'مطلوب للمتابعة',

    sections: {
      company: {
        title: 'الشركة والسوق',
        description: 'الشكل القانوني للشركة والسوق المستهدف للطرح.',
      },
      offering: {
        title: 'تفاصيل الطرح المتوقع',
        description: 'تقديرات أولية، ويمكن تعديلها لاحقًا.',
      },
      events: {
        title: 'برامج وأحداث مؤثرة',
        description: 'إجابات تحدد الشروط الإضافية التي تنطبق على الشركة.',
      },
    },

    legalForm: {
      label: 'الشكل القانوني',
      description: 'نوع الشركة وفق نظام الشركات.',
      options: { LLC: 'ذات مسؤولية محدودة (LLC)', JSC: 'مساهمة (JSC)' },
    },
    market: {
      label: 'السوق',
      description: 'السوق الذي تعتزم الشركة طرح أسهمها فيه.',
      options: { Main: 'السوق الرئيسية (Main)' },
    },
    marketCap: {
      label: 'القيمة السوقية المتوقعة (بالريال)',
      description:
        'القيمة الإجمالية لجميع أسهم الشركة يوم الإدراج، وفق التقييم الذي تُعدّه الشركة مع المستشار المالي. مثال: 450000000 (أي 450 مليون ريال).',
      invalid: 'أدخل رقمًا صحيحًا موجبًا دون كسور عشرية',
      tooLarge: 'الرقم أكبر من الحد المسموح',
    },
    publicFloat: {
      label: 'نسبة الأسهم المطروحة للجمهور (%)',
      description:
        'النسبة المئوية من أسهم الشركة التي ستصبح مملوكة للجمهور بعد الطرح، ولا تشمل حصص كبار الملاك. مثال: 35 (أي 35%).',
      invalid: 'أدخل رقمًا من 0 إلى 100',
      tooPrecise: 'يُسمح بخانتين عشريتين كحد أقصى',
    },
    employeeShares: {
      label: 'هل يتضمن الطرح برنامج أسهم للموظفين؟',
      description: 'تخصّص الشركة جزءًا من أسهمها لموظفيها.',
    },
    restructuring: {
      label: 'هل مرّت الشركة بإعادة هيكلة جوهرية؟',
      description: 'وفق النظام، تُعدّ إعادة الهيكلة جوهرية إذا تحقّق أيٌّ مما يلي:',
      cases: [
        'بيع أصل يُسهم بنسبة 30% أو أكثر من إيرادات الشركة أو صافي دخلها',
        'شراء أصول تتجاوز قيمتها 30% من صافي أصول الشركة',
        'الاستحواذ على شركة تبلغ حقوق ملكيتها 30% أو أكثر من حقوق ملكية الشركة',
      ],
    },
    governmentApprovals: {
      label: 'هل يحتاج نشاط الشركة إلى تراخيص أو موافقات حكومية؟',
      description: 'مثل موافقة البنك المركزي أو هيئة الاتصالات أو غيرها من الجهات المختصة بنشاط الشركة.',
    },
    restructuringDate: {
      label: 'تاريخ اكتمال إعادة الهيكلة',
      description: 'التاريخ الذي اكتملت فيه إعادة الهيكلة الجوهرية.',
      required: 'حدّد تاريخ اكتمال إعادة الهيكلة',
      future: 'لا يمكن أن يكون التاريخ في المستقبل',
    },
    nameField: 'اسم الشركة',
  },

  /**
   * Terms of use and privacy policy, shown after login until accepted, and read-only from the profile page.
   *
   * The text exists in two languages: here (Arabic) and in strings.en.ts (English). ANY change to the policy text in
   * EITHER language needs a new CURRENT_POLICY_VERSION in backend/app/policy.py, and both languages must always say
   * the same thing (one version number covers both). The backend decides which version is current, and every user
   * must accept the new one. The frontend never keeps its own version number; it sends back the one /auth/me
   * returned, with the language the text was shown in (recorded in policy_acceptances.language).
   *
   * Numbered items are stored without their numbers: PolicyContent renders them as a real ordered list.
   * The OpenAI link is shown at the end of section 3 (PolicyContent, OPENAI_SECTION).
   *
   * Open TODOs, for the team to decide, not to be filled in with guesses:
   * - TODO(retention): how long documents, extracted text, results and accounts are kept. The code sets no limit.
   * - TODO(deletion): how a user deletes their account and all their data. No feature exists yet.
   * - TODO(hosting): where the production server and database are hosted.
   * - TODO(contact): who to contact about privacy questions.
   * - TODO(openai-link): confirm openAiPolicyUrl is OpenAI's current API data usage page.
   */
  policy: {
    title: 'شروط الاستخدام وسياسة الخصوصية',
    intro: [
      'تُعدّ هذه السياسة ("السياسة") اتفاقية بينك ("المستخدم" أو "أنت") وبين منصة أدرِج ("المنصة" أو "نحن")، وتحكم استخدامك للمنصة وخدماتها ("الخدمات").',
      'نحن نحترم خصوصيتك ونلتزم بحمايتها وفق هذه السياسة، التي تبيّن أنواع البيانات التي نجمعها منك أو التي تقدّمها أنت على المنصة، والغرض من جمعها، وكيفية استخدامها وحفظها وحمايتها، والجهات التي قد تُشارَك معها، والخيارات المتاحة لك بشأنها.',
    ],
    sections: [
      {
        title: 'أولًا: الغرض من جمع البيانات',
        paragraphs: [
          'يرتبط جمع البيانات ارتباطًا مباشرًا بالغرض الذي أُنشئت المنصة من أجله، وهو تقديم تقييم مبدئي لجاهزية الشركة للطرح العام في السوق المالية السعودية. ولا نجمع من البيانات إلا ما يلزم لتحقيق هذا الغرض، وبوسائل واضحة ومباشرة، خالية من الخداع أو التضليل.',
        ],
        items: [],
      },
      {
        title: 'ثانيًا: البيانات التي نجمعها',
        paragraphs: [],
        items: [
          'بيانات الحساب: البريد الإلكتروني، واسم الشركة، وكلمة المرور. ولا تُحفظ كلمة المرور كما هي، بل بصيغة مُجزّأة (hash) باتجاه واحد لا يمكن استرجاعها منها.',
          'بيانات الشركة: إجابات أسئلة الجاهزية، مثل الشكل القانوني والسوق المستهدف والقيمة السوقية المتوقعة.',
          'المستندات: ملفات PDF التي ترفعها، والنص المستخرج من كل صفحة فيها.',
          'نتائج التقييم: حالة كل متطلب، والفجوات والتوصيات، والتقارير، وأسماء المستندات التي بُني عليها كل تقييم.',
          'بيانات الموافقة: نسخة السياسة التي وافقت عليها، وتاريخ الموافقة ولغتها.',
        ],
      },
      {
        title: 'ثالثًا: معالجة البيانات',
        paragraphs: [],
        items: [
          'يقرأ النظام المستندات التي ترفعها، ويستخرج النص منها، ويقارنه بمتطلبات هيئة السوق المالية.',
          'لإجراء التحليل، يُرسَل النص المستخرج من المستندات، دون الملفات نفسها، إلى نموذج ذكاء اصطناعي خارجي عبر واجهة OpenAI البرمجية (OpenAI API).',
          'تُرسَل الطلبات مع خيار عدم الحفظ (store=false) حتى لا تُحفظ في حساب المنصة لدى OpenAI، وتُعالَج البيانات وفق سياسة OpenAI لاستخدام بيانات الواجهة البرمجية، وقد تحتفظ OpenAI ببعض البيانات لفترة محدودة وفق تلك السياسة.',
          'يُستخدم بريدك الإلكتروني لإرسال رمز التحقق عند التسجيل وتسجيل الدخول واستعادة كلمة المرور فقط.',
        ],
      },
      {
        title: 'رابعًا: مشاركة البيانات',
        paragraphs: [
          'لا نبيع بياناتك، ولا نشاركها إلا مع الجهات اللازمة لتقديم الخدمة: OpenAI بالقدر اللازم لتحليل المستندات، كما هو موضّح في البند ثالثًا، ومزوّد خدمة البريد الإلكتروني الذي يستقبل بريدك الإلكتروني ورمز التحقق لإرساله إليك.',
        ],
        items: [],
      },
      {
        title: 'خامسًا: حماية البيانات',
        paragraphs: [],
        items: [
          'تُحفظ ملفات PDF والنص المستخرج منها، والنصوص التي يكتبها نموذج الذكاء الاصطناعي في نتائج التحليل، مثل الأدلة والفجوات والتوصيات، مشفّرة على خادم المنصة.',
          'لا يستطيع أي مستخدم آخر في المنصة الاطلاع على بيانات شركتك.',
          'يتطلب الدخول إلى الحساب كلمة المرور ورمز تحقق يُرسَل إلى بريدك الإلكتروني.',
        ],
      },
      {
        title: 'سادسًا: حقوقك وخياراتك',
        paragraphs: [],
        items: [
          'يمكنك الاطلاع على بيانات شركتك ونتائج تقييماتك وتقاريرها في أي وقت من حسابك.',
          'يمكنك تعديل إجابات أسئلة الجاهزية قبل كل تحليل جديد.',
          'يمكنك حذف أي مستند رفعته، وعند بدء تحليل جديد تُحذف مستندات التحليل السابق، وتبقى نتائجه في سجل حسابك.',
        ],
        // TODO(retention), TODO(deletion), TODO(hosting): add once the team decides; see the comment above.
      },
      {
        title: 'سابعًا: طبيعة النتيجة',
        paragraphs: [
          'نتيجة المنصة تقييم مبدئي استرشادي، وليست موافقة رسمية على الطرح أو الإدراج، ولا تصدر عن هيئة السوق المالية، ولا تغني عن مراجعة المستشارين المرخّصين والمختصين.',
        ],
        items: [],
      },
      {
        title: 'ثامنًا: التزامات المستخدم',
        paragraphs: [
          'بموافقتك على هذه السياسة، تقرّ بأنك مخوّل من الشركة برفع مستنداتها ومشاركتها لهذا الغرض، وبأن البيانات التي تقدّمها صحيحة.',
        ],
        items: [],
      },
      {
        title: 'تاسعًا: تعديل السياسة',
        paragraphs: [
          'يحق لنا تعديل هذه السياسة. وفي حال تعديلها، نعرض عليك النسخة الجديدة ونطلب موافقتك عليها قبل متابعة استخدام المنصة.',
        ],
        items: [],
      },
      {
        title: 'عاشرًا: الموافقة على السياسة',
        paragraphs: [
          'تقرّ بأنك قرأت هذه السياسة وتوافق على جميع شروطها وأحكامها. وإذا كنت لا توافق عليها، فلا يمكنك استخدام المنصة أو أي من خدماتها.',
        ],
        items: [],
      },
    ],
    // TODO(openai-link): confirm before release. This is the "Your data" page cited in CLAUDE.md (Security measures).
    openAiPolicyUrl: 'https://platform.openai.com/docs/guides/your-data',
    openAiPolicyLink: 'سياسة OpenAI لاستخدام بيانات الواجهة البرمجية',
    // TODO(contact): privacy contact, once decided.
    accept: 'أوافق',
    decline: 'لا أوافق',
    acceptError: 'تعذّر حفظ موافقتك.',
    declineError: 'تعذّر تسجيل الخروج من الخادم، وأُنهيت الجلسة على هذا الجهاز.',
    close: 'إغلاق',
  },

  status: {
    in_progress: 'قيد التحليل',
    completed: 'مكتمل',
    failed: 'فشل',
  },

  severity: {
    high: 'عالية',
    medium: 'متوسطة',
    low: 'منخفضة',
  },

  errors: {
    invalid_credentials: 'البريد أو كلمة المرور غير صحيحة',
    email_taken: 'هذا البريد مسجّل مسبقاً',
    invalid_code: 'الرمز غير صحيح.',
    expired: 'انتهت صلاحية الرمز. اطلب رمزًا جديدًا.',
    too_many_attempts: 'تجاوزت عدد المحاولات المسموح. سجّل الدخول مرة أخرى.',
    invalid_challenge: 'انتهى طلب التحقق. سجّل الدخول مرة أخرى.',
    resend_too_soon: 'انتظر قليلًا قبل طلب رمز جديد.',
    resend_limit_reached: 'تجاوزت عدد مرات إعادة الإرسال. سجّل الدخول مرة أخرى.',
    email_send_failed: 'تعذر إرسال البريد، حاول مرة أخرى',
    invalid_reset_token: 'انتهت صلاحية الطلب، ابدأ من جديد',
    unauthorized: 'انتهت الجلسة. سجّل الدخول مرة أخرى.',
    policy_not_accepted: 'يجب الموافقة على شروط الاستخدام وسياسة الخصوصية أولًا.',
    policy_version_mismatch: 'تغيّرت شروط الاستخدام وسياسة الخصوصية. اقرأ النسخة الحالية ثم وافق عليها.',
    validation_error: 'البيانات المدخلة غير صالحة.',
    network: 'تعذر الاتصال بالخادم',
    not_found: 'العنصر المطلوب غير موجود.',
    company_incomplete: 'أجب عن جميع أسئلة الجاهزية المطلوبة قبل بدء التحليل.',
    assessment_in_progress: 'يوجد تحليل قيد التنفيذ. انتظر حتى يكتمل ثم ابدأ تحليلًا جديدًا.',
    report_not_ready: 'لا يمكن إصدار التقرير قبل اكتمال التحليل.',
    report_engine_unavailable: 'تعذّر إنشاء ملف PDF على الخادم. تواصل مع فريق الدعم.',
    decryption_failed: 'تعذّر قراءة البيانات المحفوظة. تواصل مع فريق الدعم.',
    internal_error: 'حدث خطأ في الخادم. حاول مرة أخرى، وإن تكرر الخطأ فتواصل مع فريق الدعم.',
    // Document upload; {maxMb} and {maxFiles} come from the backend (utils/errors.ts).
    document_type_not_allowed: 'لا يمكن رفع هذا النوع من المستندات.',
    too_many_files: 'يمكن رفع {maxFiles} ملفًا على الأكثر في المرة الواحدة.',
    file_too_large: 'حجم الملف يتجاوز الحد المسموح ({maxMb} ميجابايت).',
    empty_file: 'الملف فارغ.',
    unsupported_file_type: 'الملف ليس بصيغة PDF.',
    password_protected_file: 'الملف محمي بكلمة مرور. ارفع نسخة بدون كلمة مرور.',
    corrupted_file: 'تعذّرت قراءة الملف، وقد يكون تالفًا.',
    document_not_found: 'المستند غير موجود.',
    document_storage_failed: 'تعذّر حفظ المستند. حاول مرة أخرى لاحقًا.',
    // {status} is replaced with the HTTP status code (utils/errors.ts).
    unexpected_response: 'أعاد الخادم استجابة غير متوقعة (رمز {status}). حاول مرة أخرى، وإن تكرر الخطأ فتواصل مع فريق الدعم.',
    unknown: 'حدث خطأ غير متوقع. حاول مرة أخرى.',
  },
} as const

/** A table's shape with every text widened to `string`, so the English table can (and must) have the same keys. */
type Widen<T> = T extends string
  ? string
  : T extends (...args: infer A) => infer R
    ? (...args: A) => Widen<R>
    : T extends object
      ? { readonly [K in keyof T]: Widen<T[K]> }
      : T

export type Strings = Widen<typeof ar>

const TABLES: Record<Language, Strings> = { ar, en }

/** The table of one language, regardless of the interface language (the on-screen report is always Arabic). */
export function stringsFor(language: Language): Strings {
  return TABLES[language]
}

type Path = readonly string[]
type Node = Record<PropertyKey, unknown> | undefined

const lookup = (path: Path): Node =>
  path.reduce<Node>((node, key) => node?.[key] as Node, TABLES[getLanguage()] as unknown as Node)

const proxies = new Map<string, unknown>()

/** One cached value per path, so `strings.a.b` returns the same object or function each time. */
function cached<T>(kind: string, path: Path, make: () => T): T {
  const id = `${kind}:${path.join('.')}`
  if (!proxies.has(id)) proxies.set(id, make())
  return proxies.get(id) as T
}

/** A function from the table, looked up in the current language when it is called (not when it is read). */
const lazyFunction = (path: Path) =>
  cached('fn', path, () => (...args: unknown[]) => (lookup(path) as unknown as (...a: unknown[]) => unknown)(...args))

/** The value at `path` + `key`: a string or array as it is now, a nested object or a function as a lazy reference. */
function resolve(path: Path, key: PropertyKey): unknown {
  const value = lookup(path)?.[key]
  if (typeof key === 'symbol') return value
  if (typeof value === 'function') return lazyFunction([...path, String(key)])
  if (value !== null && typeof value === 'object' && !Array.isArray(value)) return lazyObject([...path, String(key)])
  // Strings, numbers and arrays are read now: never keep them in a module constant (rule 1 above).
  return value
}

/** A nested object of the table that follows the current language, also through a module-level alias. */
function lazyObject(path: Path): unknown {
  return cached('obj', path, () =>
    new Proxy(
      {},
      {
        get: (_target, key) => resolve(path, key),
        has: (_target, key) => key in (lookup(path) ?? {}),
        // Object.keys / Object.entries / spread: the keys of the current language's object.
        ownKeys: () => Reflect.ownKeys(lookup(path) ?? {}),
        getOwnPropertyDescriptor: (_target, key) =>
          Object.prototype.hasOwnProperty.call(lookup(path) ?? {}, key)
            ? { configurable: true, enumerable: true, writable: false, value: resolve(path, key) }
            : undefined,
      },
    ),
  )
}

/** All user-facing text, in the current language. See the comment at the top of this file. */
export const strings = lazyObject([]) as Strings
