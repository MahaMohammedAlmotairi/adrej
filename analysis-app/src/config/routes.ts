
/** The three standalone pages that show one part of a completed analysis. */
export type ResultView = 'result' | 'gaps' | 'recommendations'

export const ROUTES = {
  login: '/login',
  register: '/register',
  verify: '/verify',
  forgotPassword: '/forgot-password',
  resetPassword: '/reset-password',

  /** Public landing page. */
  landing: '/',

  /** Signed-in home (dashboard). */
  home: '/dashboard',

  newAnalysis: '/analysis/new',
  analysisPattern: '/analysis/:id',
  analysis: (id: string) => `/analysis/${encodeURIComponent(id)}`,

  /** IPO Readiness Report */
  reportPattern: '/reports/:id',
  report: (id: string) => `/reports/${encodeURIComponent(id)}`,

  result: '/result',
  gaps: '/gaps',
  recommendations: '/recommendations',

  /** A result page, optionally pinned to one analysis with ?id=. */
  resultView: (view: ResultView, id?: string) =>
    id ? `/${view}?id=${encodeURIComponent(id)}` : `/${view}`,

  history: '/history',
  profile: '/profile',
  settings: '/settings',
} as const
