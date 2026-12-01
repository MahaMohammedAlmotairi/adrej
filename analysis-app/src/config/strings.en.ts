import { COMPANY_NAME_MAX_LENGTH, PASSWORD_MIN_LENGTH } from './company'
import type { Strings } from './strings'
import { MAX_FILE_SIZE_MB } from './upload'

/*
 * The English table. Same keys as `ar` in strings.ts (the `Strings` type makes a missing or extra key a build
 * error); read through `strings`, never imported by components directly.
 *
 * Regulatory terms use the official English of the Capital Market Authority as recorded in
 * backend/data/arabic_glossary.json (Glossary of Defined Terms 2026, ROSCO, Corporate Governance Regulations,
 * Listing Rules): issuer, Main Market, joint stock company, bylaws, substantial shareholders, employee share scheme,
 * closed period, working capital, financial advisor, legal advisor, representatives of the issuer, Companies Law...
 * Terms that are not in the glossary are listed for review in the i18n commit message and analysis-app/README.md.
 */
export const en: Strings = {
  appName: 'Adrej',
  appTagline: 'IPO Readiness Assessment',

  common: {
    loading: 'Loading…',
    retry: 'Try again',
    backHome: 'Back to home',
    genericError: 'Something went wrong. Please try again.',
    required: 'Required',
    openMenu: 'Open menu',
    closeMenu: 'Close menu',
    toggleMenu: 'Show/hide menu',
    copy: 'Copy',
    copied: 'Copied',
    copyFailed: 'Could not copy',
    yes: 'Yes',
    no: 'No',
    listSeparator: ', ',
    fileError: 'File “{file}”: {message}',
  },

  preferences: {
    switchLanguage: 'عربي',
    switchLanguageLabel: 'Switch to Arabic',
    darkMode: 'Switch to dark mode',
    lightMode: 'Switch to light mode',
  },

  nav: {
    readinessGroup: 'Readiness assessment',
    newAnalysis: 'New analysis',
    result: 'Result',
    gaps: 'Gaps',
    recommendations: 'Recommendations',
    report: 'Report',
    history: 'History',
    profile: 'Profile',
  },

  login: {
    title: 'Sign in',
    subtitle: 'Enter your details to continue',
    email: 'Email',
    password: 'Password',
    submit: 'Sign in',
    emailRequired: 'Enter your email',
    passwordRequired: 'Enter your password',
    showPassword: 'Show password',
    hidePassword: 'Hide password',
    invalidCredentials: 'Incorrect email or password',
    noAccount: "Don't have an account?",
    createAccount: 'Create account',
    forgotPassword: 'Forgot your password?',
  },

  forgotPassword: {
    title: 'Forgot password',
    subtitle: 'Enter your email and we will send you a code to reset your password.',
    email: 'Email',
    submit: 'Send code',
    sentNotice: 'If this email is registered with us, you will receive a code within minutes.',
    backToLogin: 'Back to sign in',
  },

  resetPassword: {
    title: 'New password',
    subtitle: 'Choose a new password for your account. You will be signed out of your other devices.',
    newPassword: 'New password',
    confirmPassword: 'Confirm password',
    submit: 'Save password',
    success: 'Your password has been changed',
    invalidToken: 'This request has expired. Please start again.',
    startOver: 'Reset password',
  },

  register: {
    title: 'Create account',
    subtitle: 'Register your company to start assessing its IPO readiness.',
    email: 'Email',
    companyName: 'Company name',
    companyNamePlaceholder: 'e.g. Al-Ufuq Technology Company',
    password: 'Password',
    passwordRules: `At least ${PASSWORD_MIN_LENGTH} characters`,
    confirmPassword: 'Confirm password',
    submit: 'Create account',
    emailRequired: 'Enter your email',
    emailInvalid: 'Invalid email format',
    companyNameRequired: 'Enter the company name',
    companyNameTooLong: `The company name must not exceed ${COMPANY_NAME_MAX_LENGTH} characters`,
    passwordTooShort: `The password must be at least ${PASSWORD_MIN_LENGTH} characters`,
    passwordTooLong: 'The password is too long',
    passwordsDontMatch: 'The passwords do not match',
    emailTaken: 'This email is already registered',
    goToLogin: 'Sign in',
    haveAccount: 'Already have an account?',
  },

  verify: {
    title: 'Verify your email',
    sentRegister: (email: string) => `We sent an account activation code to ${email}`,
    sentLogin: (email: string) => `We sent a sign-in code to ${email}`,
    sentReset: (email: string) => `We sent a password reset code to ${email}`,
    codeLabel: 'Verification code',
    codeHint: 'Enter the 6-digit code',
    submit: 'Verify',
    resend: 'Resend code',
    resendIn: (seconds: number) => `Resend in ${seconds}s`,
    resent: 'We sent a new code.',
    codeIncomplete: 'Enter the full code (6 digits)',
    invalidCode: (remaining: number) =>
      remaining === 1 ? 'Incorrect code. 1 attempt left.' : `Incorrect code. ${remaining} attempts left.`,
    expired: 'The code has expired. Request a new one.',
    resendTooSoon: 'Please wait a moment before requesting a new code.',
    tooManyAttempts: 'Too many attempts. Please sign in again.',
    invalidChallenge: 'This verification request has ended. Please sign in again.',
    resendLimitReached: 'You have reached the resend limit. Please sign in again.',
    resetTooManyAttempts: 'Too many attempts. Please start again.',
    resetInvalidChallenge: 'This verification request has ended. Please start again.',
    resetResendLimitReached: 'You have reached the resend limit. Please start again.',
    emailSendFailed: 'Could not send the email. Please try again.',
    backToLogin: 'Back to sign in',
    changeEmail: 'Change email',
    validFor: (minutes: number) =>
      minutes === 1 ? 'The code is valid for about 1 minute.' : `The code is valid for ${minutes} minutes.`,
  },

  validation: {
    default: 'Invalid value',
    missing: 'This field is required',
    string_too_short: 'The value is too short',
    string_too_long: 'The value is too long',
    string_pattern_mismatch: 'Invalid format',
    value_error: 'Invalid format',
    enum: 'Choose one of the available options',
    literal_error: 'Choose one of the available options',
    int_parsing: 'Enter a whole number without decimals',
    int_from_float: 'Enter a whole number without decimals',
    greater_than_equal: 'The value is below the allowed minimum',
    less_than_equal: 'The value is above the allowed maximum',
    decimal_max_places: 'At most two decimal places are allowed',
    decimal_max_digits: 'The value is above the allowed maximum',
    date_from_datetime_parsing: 'Invalid date',
    restructuring_date_required: 'Enter the date the material structural changes were completed',
    date_in_future: 'The date cannot be in the future',
  },

  landing: {
    navLabel: 'Main menu',
    nav: {
      home: 'Home',
      services: 'Services',
      about: 'About',
    },
    getStarted: 'Get started',
    heroTitle: 'Find out whether your company is ready for an IPO',
    heroText: "Adrej uses AI to assess your company's readiness for an initial public offering and shows you what to fix before listing.",
    servicesTitle: 'Services',
    services: [
      {
        title: 'Readiness assessment',
        text: "Upload your company's documents and AI assesses them against the Capital Market Authority's requirements, with a score for each area.",
      },
      {
        title: 'Gap analysis',
        text: 'See the requirements that are not met, with the evidence from your documents and the page number.',
      },
      {
        title: 'Action plan',
        text: 'A clear recommendation for each gap before you engage advisors.',
      },
    ],
    aboutTitle: 'About',
    aboutText:
      'Adrej is a graduation project (CPIT 499) that helps companies see where they stand before an initial public offering, turning a long list of listing requirements into a clear score and a practical plan.',
    footerBrand: 'Adrej',
    footerCopyright: (year: number, brand: string) => `© ${year} ${brand}`,
    footerCredits: 'Graduation Project 2027 · Maha - Raghad - Duha - Rifal',
  },

  home: {
    welcome: (companyName: string) => `Welcome, ${companyName}`,
    intro: "Upload your company's files and get an assessment of its IPO readiness against the Capital Market Authority's requirements.",
    startAnalysis: 'Start a new analysis',
    recentTitle: 'Recent analyses',
    viewAll: 'View history',
    emptyTitle: 'Start your first analysis',
    emptyText: "You haven't run an analysis yet. Upload your company's files to get your first assessment.",
    loadError: 'Could not load recent analyses.',
  },

  upload: {
    title: 'New analysis',
    subtitle:
      "Upload the company's documents. Each document supports a number of conditions, and missing documents are shown in the report. The files uploaded here replace the documents of the previous analysis.",
    checklistLabel: 'Company documents',
    requiredDocumentMissing: (name: string) => `Upload ${name} before starting`,
    documentTypesLoadError: 'Could not load the list of documents.',
    statusUploaded: 'Uploaded',
    statusMissing: 'Missing',
    conditionCount: (count: number) => (count === 1 ? '1 condition' : `${count} conditions`),
    criticalCount: (count: number) => `${count} critical`,
    dependsOn: (conditions: string, critical: string | null) =>
      critical ? `Supports ${conditions} (${critical})` : `Supports ${conditions}`,
    helper: `PDF only, up to ${MAX_FILE_SIZE_MB}MB`,
    dropPrompt: 'Drag files here or',
    browse: 'choose files',
    addMore: 'Add files',
    remove: 'Remove',
    removeFile: (name: string) => `Remove ${name}`,
    uploading: 'Uploading…',
    invalidType: (name: string) => `${name}: file type not supported. Only PDF is allowed.`,
    tooLarge: (name: string) => `${name}: the file is larger than ${MAX_FILE_SIZE_MB}MB, so it was not added.`,
    submit: 'Start analysis',
    submitError: 'Could not start the analysis. Please try again.',
    companyRequiredTitle: 'Complete the company details before starting an analysis',
    companyRequiredText: 'Your account has no company name. Check your profile.',
    goToProfile: 'Go to profile',
    companyLoadError: 'Could not load the company details.',
    backToQuestions: 'Back to the questions',
  },

  // GET /document-types sends Arabic names only; the codes are the backend's evidence_document values.
  documentTypes: {
    financial_statements: {
      name: 'Financial statements',
      description:
        "Audited financial statements for the last 3 years + the auditor's reports + the interim financial statements + the working capital statement",
    },
    governance_documents: {
      name: 'Governance documents',
      description: 'Corporate governance manual, committee charters, and the conflict of interest and remuneration policies',
    },
    disclosure_and_insider_policies: {
      name: 'Disclosure and trading policies',
      description: 'Disclosure policy and closed period policy',
    },
    board_information: {
      name: 'Board and senior executives information',
      description: 'CVs, list of board members, and declarations',
    },
    corporate_approvals: {
      name: 'Resolutions and approvals',
      description: 'Board and general assembly resolutions, government approvals, and authorisation of the representatives',
    },
    filing_documents: {
      name: 'Application documents',
      description: "Presentation of the company's structure and its subsidiaries, and the application file documents",
    },
    articles_of_association: {
      name: 'Bylaws',
      description: 'The bylaws and their amendments',
    },
    commercial_registration: {
      name: 'Commercial registration',
      description: 'Commercial registration certificate',
    },
    ownership_records: {
      name: 'Shareholders register',
      description: 'Shareholders register and ownership structure',
    },
  },

  analysis: {
    title: 'Readiness analysis',
    idLabel: 'Analysis ID',
    createdAt: (date: string) => `Started on ${date}`,
    inProgressTitle: 'Analysing the files',
    inProgressText: 'The analysis may take several minutes. You can leave this page; the analysis will continue and appear in the history.',
    steps: {
      questions: 'Readiness questions',
      upload: 'Upload documents',
      fileAnalysis: 'Document analysis',
    },
    stepState: {
      pending: 'Not started',
      current: 'Current step',
      active: 'In progress',
      done: 'Completed',
      failed: 'Failed',
    },
    uploadOther: 'Upload other files',
    failedTitle: 'The analysis could not be completed',
    failedText: 'A technical error occurred during the analysis. You can upload the files again.',
    notFoundTitle: 'Analysis not found',
    notFoundText: 'This analysis may have been deleted, or the link is incorrect.',
    overallScore: 'Readiness score',
    readinessLevel: 'Readiness level',
    levels: {
      high: 'High',
      medium: 'Medium',
      low: 'Low',
    },
    criticalCap: 'The level is capped at "Low" because a mandatory requirement is not met.',
    criticalNotMet: (id: string) => `${id}: not met.`,
    criticalNoEvidence: (id: string) => `${id}: no evidence found. Check that the right document was uploaded.`,
    groupsTitle: 'Score by group',
    groupWeight: 'Weight',
    groupNotScored: 'Not applicable',
    // Adrej's own score groups (CLAUDE.md, "Score groups and weights"), not CMA terms.
    groups: {
      ELIGIBILITY: 'Eligibility',
      DOCS_GOVERNANCE: 'Constitutional Documents and Governance',
      POST_LISTING: 'Post-Listing Readiness',
      SUBMISSION: 'Readiness to Engage Advisors',
    },
    findingsTitle: 'Gaps and recommendations',
    gapsCount: (count: number) => (count === 0 ? 'No gaps' : count === 1 ? '1 gap' : `${count} gaps`),
    recommendationsCount: (count: number) =>
      count === 0 ? 'No recommendations' : count === 1 ? '1 recommendation' : `${count} recommendations`,
    viewGaps: 'View gaps',
    viewRecommendations: 'View recommendations',
    reference: 'Reference',
    noGapsTitle: 'No gaps',
    noGapsText: 'No gaps were found in the uploaded files.',
    noRecommendationsTitle: 'No recommendations',
    noRecommendationsText: 'There are no recommendations for this analysis.',
  },

  report: {
    nextStepsTitle: 'Next steps after appointing the advisors',
    nextStepsNote:
      'Requirements for the stage after appointing the financial advisor and the legal advisor. Shown for planning only: they were not assessed and are not part of the readiness score.',
    notScored: 'Not assessed',
    referenceLabel: 'Reference:',
    title: 'Readiness report',
    unavailable: 'A report cannot be issued before the analysis is completed and has a result.',
    open: 'View report',
    download: 'Download report (PDF)',
    pdfAlwaysLight: 'The downloaded PDF is always in light colors.',
    downloading: 'Preparing the report…',
    downloadError: 'Could not download the report. Please try again.',
  },

  // The backend's status names (CLAUDE.md, Scoring).
  requirementStatus: {
    met: 'Met',
    partially_met: 'Partially Met',
    not_met: 'Not Met',
    insufficient: 'Insufficient Evidence',
    not_applicable: 'Not Applicable',
    pending: 'Pending evaluation',
  },

  verdicts: {
    covered: 'Met',
    partly: 'Partially met',
    violated: 'Not met',
    missing: 'Not mentioned in the document',
    not_shown: 'Not shown in the uploaded pages',
    not_applicable: 'Not applicable',
  },

  gapsList: {
    filtersLabel: 'Filter gaps',
    severity: 'Severity',
    axis: 'Axis',
    status: 'Status',
    all: 'All',
    count: (shown: number, total: number) => {
      const noun = total === 1 ? 'gap' : 'gaps'
      return shown === total ? `${total} ${noun}` : `${shown} of ${total} ${noun}`
    },
    noMatch: 'No gaps match the filters.',
    clearFilters: 'Clear filters',
    evidence: "From the company's documents",
    page: (page: number) => `Page ${page}`,
    regulationText: 'Requirement text',
  },

  recommendationsList: {
    filtersLabel: 'Filter recommendations',
    count: (shown: number, total: number) => {
      const noun = total === 1 ? 'recommendation' : 'recommendations'
      return shown === total ? `${total} ${noun}` : `${shown} of ${total} ${noun}`
    },
    noMatch: 'No recommendations match the filters.',
  },

  results: {
    subtitle: {
      result: 'The readiness score and its breakdown by group.',
      gaps: 'Compliance gaps found in the files, ordered by severity.',
      recommendations: 'Suggested steps to close the gaps.',
      report: 'The readiness report of the selected analysis, to view or download as a PDF.',
    },
    selectorLabel: 'Analysis',
    selectorOption: (id: string, date: string) => `${id} — ${date}`,
    selectorOptionWithStatus: (id: string, date: string, status: string) => `${id} — ${date} (${status})`,
    emptyTitle: 'No completed analyses yet',
    emptyText: 'Results will appear here once the first analysis is completed.',
    inProgressTitle: 'This analysis is still in progress',
    inProgressText: 'The results will appear here when it is completed. You can follow its progress on the analysis page.',
    failedTitle: 'This analysis was not completed',
    failedText: 'A technical error occurred during the analysis, so there are no results.',
    openAnalysis: 'Open the analysis page',
    loadError: 'Could not load the analyses.',
  },

  history: {
    title: 'History',
    subtitle: 'All the analyses your company has run.',
    emptyTitle: 'No analyses',
    emptyText: 'Analyses will appear here after you start your first one.',
    loadError: 'Could not load the history.',
  },

  profile: {
    title: 'Profile',
    subtitle: 'Company and account details. The readiness questions are asked in the first step of each new analysis.',
    companyTitle: 'Company details',
    companyName: 'Company name',
    companyId: 'Company ID',
    loadError: 'Could not load the company details.',
    accountTitle: 'Account',
    email: 'Email',
    logout: 'Sign out',
    policyAcceptedAt: 'Accepted on',
    policyVersion: 'Version',
    policyLanguage: 'Language of acceptance',
    policyLanguages: { ar: 'Arabic', en: 'English' },
    policyLanguageUnknown: 'Not recorded',
    viewPolicy: 'View policy',
  },

  questions: {
    title: 'IPO readiness questions',
    intro:
      'Answer the following questions before uploading the documents. The answers decide which conditions apply to your company, and they are saved for your company so they appear pre-filled in your next analysis.',
    optional: '(optional)',
    choose: 'Choose',
    next: 'Next: upload documents',
    saveError: 'Could not save the answers.',
    fixErrors: 'Correct the highlighted fields and try again.',
    answerRequired: 'Answer the required questions to continue to the document upload.',

    progressLabel: 'Answers completed',
    progress: (done: number, total: number) => `${done} of ${total} completed`,
    complete: 'The required answers are complete.',
    missingTitle: 'Questions that need an answer:',
    missingField: 'Required to continue',

    sections: {
      company: {
        title: 'Company and market',
        description: "The company's legal form and the market targeted for the offering.",
      },
      offering: {
        title: 'Expected offering details',
        description: 'Initial estimates; they can be changed later.',
      },
      events: {
        title: 'Schemes and significant events',
        description: 'Answers that decide the additional conditions that apply to the company.',
      },
    },

    legalForm: {
      label: 'Legal form',
      description: 'The type of company under the Companies Law.',
      options: { LLC: 'Limited Liability Company (LLC)', JSC: 'Joint Stock Company (JSC)' },
    },
    market: {
      label: 'Market',
      description: "The market in which the company intends to offer its shares.",
      options: { Main: 'Main Market' },
    },
    marketCap: {
      label: 'Expected market capitalization (SAR)',
      description:
        "The total value of all the company's shares on the listing day, based on the valuation the company prepares with the financial advisor. Example: 450000000 (SAR 450 million).",
      invalid: 'Enter a positive whole number without decimals',
      tooLarge: 'The number is above the allowed limit',
    },
    publicFloat: {
      label: 'Public float (%)',
      description:
        "The percentage of the company's shares that will be owned by the public after the offering, excluding the holdings of substantial shareholders. Example: 35 (35%).",
      invalid: 'Enter a number from 0 to 100',
      tooPrecise: 'At most two decimal places are allowed',
    },
    employeeShares: {
      label: 'Does the offering include an employee share scheme?',
      description: 'The company allocates part of its shares to its employees.',
    },
    restructuring: {
      label: 'Has the company undergone material structural changes?',
      description: 'Under the regulations, structural changes are material if any of the following applies:',
      cases: [
        "Sale of an asset that accounts for 30% or more of the company's revenue or net income",
        "Purchase of assets worth more than 30% of the company's net assets",
        "Acquisition of a company whose equity is 30% or more of the company's equity",
      ],
    },
    governmentApprovals: {
      label: "Does the company's activity require government licences or approvals?",
      description:
        "Such as approval from the Saudi Central Bank, the Communications, Space and Technology Commission, or another authority responsible for the company's activity.",
    },
    restructuringDate: {
      label: 'Completion date of the material structural changes',
      description: 'The date on which the material structural changes were completed.',
      required: 'Enter the date the material structural changes were completed',
      future: 'The date cannot be in the future',
    },
    nameField: 'Company name',
  },

  // The English policy text. ANY change to it, as to the Arabic in strings.ts, needs a new CURRENT_POLICY_VERSION in
  // backend/app/policy.py, and both languages must always say the same thing (one version covers both).
  // See the comment on `policy` in strings.ts.
  policy: {
    title: 'Terms of Use and Privacy Policy',
    intro: [
      'This policy (the "Policy") is an agreement between you (the "User" or "you") and the Adrej platform (the "Platform" or "we"), and governs your use of the Platform and its services (the "Services").',
      'We respect your privacy and are committed to protecting it under this Policy, which sets out the types of data we collect from you or that you provide on the Platform, why we collect it, how we use, store and protect it, who it may be shared with, and the choices available to you.',
    ],
    sections: [
      {
        title: '1. Purpose of collecting data',
        paragraphs: [
          "Data is collected only for the purpose the Platform was built for: providing a preliminary assessment of a company's readiness for an initial public offering in the Saudi capital market. We collect only the data needed for this purpose, by clear and direct means, free of deception or misleading practices.",
        ],
        items: [],
      },
      {
        title: '2. Data we collect',
        paragraphs: [],
        items: [
          'Account data: your email address, company name and password. The password is not stored as it is, but as a one-way hash from which it cannot be recovered.',
          'Company data: your answers to the readiness questions, such as the legal form, the target market and the expected market value.',
          'Documents: the PDF files you upload and the text extracted from each of their pages.',
          'Assessment results: the status of each requirement, the gaps and recommendations, the reports, and the names of the documents each assessment was based on.',
          'Consent data: the version of the Policy you accepted, and the date and language of your acceptance.',
        ],
      },
      {
        title: '3. Data processing',
        paragraphs: [],
        items: [
          "The system reads the documents you upload, extracts their text and compares it with the Capital Market Authority's requirements.",
          'For the analysis, the text extracted from the documents, not the files themselves, is sent to an external AI model through the OpenAI API.',
          "Requests are sent with the no-storage option (store=false) so that they are not stored in the Platform's account at OpenAI. The data is processed under OpenAI's API data usage policy, and OpenAI may keep some data for a limited period under that policy.",
          'Your email address is used only to send verification codes when you register, sign in or reset your password.',
        ],
      },
      {
        title: '4. Data sharing',
        paragraphs: [
          'We do not sell your data, and we share it only with the parties needed to provide the Service: OpenAI, to the extent needed to analyse the documents, as described in section 3, and the email service provider, which receives your email address and the verification code in order to send it to you.',
        ],
        items: [],
      },
      {
        title: '5. Data protection',
        paragraphs: [],
        items: [
          "The PDF files, the text extracted from them, and the texts written by the AI model in the analysis results, such as the evidence, gaps and recommendations, are stored encrypted on the Platform's server.",
          "No other user of the Platform can view your company's data.",
          'Signing in to your account requires your password and a verification code sent to your email.',
        ],
      },
      {
        title: '6. Your rights and choices',
        paragraphs: [],
        items: [
          "You can view your company's data, your assessment results and their reports at any time from your account.",
          'You can change your answers to the readiness questions before each new analysis.',
          "You can delete any document you uploaded. When a new analysis starts, the documents of the previous analysis are deleted, and its results remain in your account's history.",
        ],
      },
      {
        title: '7. Nature of the result',
        paragraphs: [
          "The Platform's result is a preliminary, indicative assessment. It is not an official approval of the offering or listing, it is not issued by the Capital Market Authority, and it does not replace a review by licensed advisors and qualified specialists.",
        ],
        items: [],
      },
      {
        title: '8. User obligations',
        paragraphs: [
          'By accepting this Policy, you confirm that you are authorised by the company to upload its documents and share them for this purpose, and that the data you provide is accurate.',
        ],
        items: [],
      },
      {
        title: '9. Changes to the Policy',
        paragraphs: [
          'We may change this Policy. If we do, we will show you the new version and ask for your acceptance before you continue using the Platform.',
        ],
        items: [],
      },
      {
        title: '10. Acceptance of the Policy',
        paragraphs: [
          'You confirm that you have read this Policy and agree to all its terms and conditions. If you do not agree to it, you cannot use the Platform or any of its services.',
        ],
        items: [],
      },
    ],
    openAiPolicyUrl: 'https://platform.openai.com/docs/guides/your-data',
    openAiPolicyLink: "OpenAI's API data usage policy",
    accept: 'I agree',
    decline: 'I do not agree',
    acceptError: 'Could not save your agreement.',
    declineError: 'Could not sign out on the server; the session on this device has ended.',
    close: 'Close',
  },

  status: {
    in_progress: 'Analysing',
    completed: 'Completed',
    failed: 'Failed',
  },

  severity: {
    high: 'High',
    medium: 'Medium',
    low: 'Low',
  },

  errors: {
    invalid_credentials: 'Incorrect email or password',
    email_taken: 'This email is already registered',
    invalid_code: 'Incorrect code.',
    expired: 'The code has expired. Request a new one.',
    too_many_attempts: 'Too many attempts. Please sign in again.',
    invalid_challenge: 'This verification request has ended. Please sign in again.',
    resend_too_soon: 'Please wait a moment before requesting a new code.',
    resend_limit_reached: 'You have reached the resend limit. Please sign in again.',
    email_send_failed: 'Could not send the email. Please try again.',
    invalid_reset_token: 'This request has expired. Please start again.',
    unauthorized: 'Your session has ended. Please sign in again.',
    policy_not_accepted: 'You must first agree to the terms of use and privacy policy.',
    policy_version_mismatch: 'The terms of use and privacy policy have changed. Read the current version, then agree to it.',
    validation_error: 'The data entered is not valid.',
    network: 'Could not connect to the server',
    not_found: 'The requested item was not found.',
    company_incomplete: 'Answer all the required readiness questions before starting the analysis.',
    assessment_in_progress: 'An analysis is in progress. Wait until it is completed, then start a new one.',
    report_not_ready: 'The report cannot be issued before the analysis is completed.',
    report_engine_unavailable: 'Could not create the PDF on the server. Contact the support team.',
    decryption_failed: 'Could not read the saved data. Contact the support team.',
    internal_error: 'Something went wrong on the server. Please try again, and if the error persists, contact the support team.',
    document_type_not_allowed: 'This document type cannot be uploaded.',
    too_many_files: 'At most {maxFiles} files can be uploaded at once.',
    file_too_large: 'The file exceeds the size limit ({maxMb} MB).',
    empty_file: 'The file is empty.',
    unsupported_file_type: 'The file is not a PDF.',
    password_protected_file: 'The file is password-protected. Upload a copy without a password.',
    corrupted_file: 'The file could not be read. It may be damaged.',
    document_not_found: 'The document was not found.',
    document_storage_failed: 'The document could not be saved. Please try again later.',
    unexpected_response: 'The server returned an unexpected response (code {status}). Please try again, and if the error persists, contact the support team.',
    unknown: 'Something went wrong. Please try again.',
  },
}
