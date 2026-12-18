import { lazy, Suspense } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider } from './hooks/useAuth';
import { ThemeProvider } from './hooks/useTheme';
import { ErrorBoundary } from './components/ErrorBoundary';
import { AdminRoute, ProtectedRoute } from './components/RouteGuards';
import { FullPageLoader } from './components/ui';
import { AppLayout } from './layouts/AppLayout';

const LandingPage = lazy(() =>
  import('./pages/LandingPage').then((m) => ({ default: m.LandingPage }))
);
const LoginPage = lazy(() =>
  import('./pages/LoginPage').then((m) => ({ default: m.LoginPage }))
);
const RegisterPage = lazy(() =>
  import('./pages/RegisterPage').then((m) => ({ default: m.RegisterPage }))
);
const DashboardPage = lazy(() =>
  import('./pages/DashboardPage').then((m) => ({ default: m.DashboardPage }))
);
const ResumesPage = lazy(() =>
  import('./pages/ResumesPage').then((m) => ({ default: m.ResumesPage }))
);
const QuickScanPage = lazy(() =>
  import('./pages/QuickScanPage').then((m) => ({ default: m.QuickScanPage }))
);
const DeepScanPage = lazy(() =>
  import('./pages/DeepScanPage').then((m) => ({ default: m.DeepScanPage }))
);
const AnalysisResultPage = lazy(() =>
  import('./pages/AnalysisResultPage').then((m) => ({ default: m.AnalysisResultPage }))
);
const HistoryPage = lazy(() =>
  import('./pages/HistoryPage').then((m) => ({ default: m.HistoryPage }))
);
const SettingsPage = lazy(() =>
  import('./pages/SettingsPage').then((m) => ({ default: m.SettingsPage }))
);
const AdminDashboardPage = lazy(() =>
  import('./pages/AdminDashboardPage').then((m) => ({ default: m.AdminDashboardPage }))
);
const AdminUsersPage = lazy(() =>
  import('./pages/AdminUsersPage').then((m) => ({ default: m.AdminUsersPage }))
);
const AdminScoringProfilesPage = lazy(() =>
  import('./pages/AdminScoringProfilesPage').then((m) => ({ default: m.AdminScoringProfilesPage }))
);
const AdminDataSourcesPage = lazy(() =>
  import('./pages/AdminDataSourcesPage').then((m) => ({ default: m.AdminDataSourcesPage }))
);
const AdminHealthPage = lazy(() =>
  import('./pages/AdminHealthPage').then((m) => ({ default: m.AdminHealthPage }))
);

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export function App() {
  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <AuthProvider>
            <BrowserRouter>
              <Suspense fallback={<FullPageLoader label="Loading Resuvo..." />}>
                <Routes>
                  {/* Public Routes */}
                  <Route path="/" element={<LandingPage />} />
                  <Route path="/login" element={<LoginPage />} />
                  <Route path="/register" element={<RegisterPage />} />

                  {/* Authenticated Candidate & Shared Workspace Routes */}
                  <Route element={<ProtectedRoute />}>
                    <Route element={<AppLayout />}>
                      <Route path="/dashboard" element={<DashboardPage />} />
                      <Route path="/resumes" element={<ResumesPage />} />
                      <Route path="/scan/quick" element={<QuickScanPage />} />
                      <Route path="/scan/deep" element={<DeepScanPage />} />
                      <Route path="/analysis/:id" element={<AnalysisResultPage />} />
                      <Route path="/history" element={<HistoryPage />} />
                      <Route path="/settings" element={<SettingsPage />} />

                      {/* Admin-Only Routes */}
                      <Route element={<AdminRoute />}>
                        <Route path="/admin" element={<AdminDashboardPage />} />
                        <Route path="/admin/users" element={<AdminUsersPage />} />
                        <Route path="/admin/scoring-profiles" element={<AdminScoringProfilesPage />} />
                        <Route path="/admin/data-sources" element={<AdminDataSourcesPage />} />
                        <Route path="/admin/health" element={<AdminHealthPage />} />
                      </Route>
                    </Route>
                  </Route>

                  {/* Fallback */}
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
              </Suspense>
            </BrowserRouter>
          </AuthProvider>
        </ThemeProvider>
      </QueryClientProvider>
    </ErrorBoundary>
  );
}

export default App;
