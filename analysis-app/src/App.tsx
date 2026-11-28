
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './auth/AuthProvider'
import { RequireAuth } from './auth/RequireAuth'
import { ROUTES } from './config/routes'
import { AppLayout } from './layouts/AppLayout'
import { AnalysisPage } from './pages/analysis/AnalysisPage'
import { ForgotPasswordPage } from './pages/forgot-password/ForgotPasswordPage'
import { HistoryPage } from './pages/history/HistoryPage'
import { HomePage } from './pages/home/HomePage'
import { LandingPage } from './pages/landing/LandingPage'
import { LoginPage } from './pages/login/LoginPage'
import { NewAnalysisPage } from './pages/new-analysis/NewAnalysisPage'
import { ProfilePage } from './pages/profile/ProfilePage'
import { RegisterPage } from './pages/register/RegisterPage'
import { ResetPasswordPage } from './pages/reset-password/ResetPasswordPage'
import { ReportPage } from './pages/results/ReportPage'
import { ResultsPage } from './pages/results/ResultsPage'
import { VerifyPage } from './pages/verify/VerifyPage'

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path={ROUTES.landing} element={<LandingPage />} />
          <Route path={ROUTES.login} element={<LoginPage />} />
          <Route path={ROUTES.register} element={<RegisterPage />} />
          <Route path={ROUTES.verify} element={<VerifyPage />} />
          <Route path={ROUTES.forgotPassword} element={<ForgotPasswordPage />} />
          <Route path={ROUTES.resetPassword} element={<ResetPasswordPage />} />
          <Route
            element={
              <RequireAuth>
                <AppLayout />
              </RequireAuth>
            }
          >
            <Route path={ROUTES.home} element={<HomePage />} />
            <Route path={ROUTES.newAnalysis} element={<NewAnalysisPage />} />
            <Route path={ROUTES.analysisPattern} element={<AnalysisPage />} />
            <Route path={ROUTES.reportPattern} element={<ReportPage />} />
            <Route path={ROUTES.result} element={<ResultsPage key="result" view="result" />} />
            <Route path={ROUTES.gaps} element={<ResultsPage key="gaps" view="gaps" />} />
            <Route path={ROUTES.recommendations} element={<ResultsPage key="recommendations" view="recommendations" />} />
            <Route path={ROUTES.reportView} element={<ResultsPage key="report" view="report" />} />
            <Route path={ROUTES.history} element={<HistoryPage />} />
            <Route path={ROUTES.profile} element={<ProfilePage />} />
            {/* The settings page was removed: an old link goes to the home page, never to a 404. */}
            <Route path={ROUTES.removedSettings} element={<Navigate to={ROUTES.home} replace />} />
            <Route path="*" element={<Navigate to={ROUTES.home} replace />} />
          </Route>
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  )
}
