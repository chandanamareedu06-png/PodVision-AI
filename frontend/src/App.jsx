import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import {
  ProtectedRoute,
  PublicOnlyRoute,
  ToastContainer,
} from './components/index.js';
import { AuthProvider, ToastProvider } from './hooks/index.js';
import { AppLayout, AuthLayout, PublicLayout } from './layouts/index.js';
import {
  Dashboard,
  ExportCenter,
  Insights,
  Landing,
  Login,
  MyPodcasts,
  Presentation,
  Processing,
  Quiz,
  Register,
  Settings,
  SocialMedia,
  Summary,
  Transcript,
  Upload,
  VisualStudio,
} from './pages/index.js';

/**
 * Application router.
 *
 * Member 1 owns: /, /login, /register, /dashboard
 * Member 4 owns: podcast workspace, results, studio, exports, and settings routes.
 */
export function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <BrowserRouter>
          <ToastContainer />
          <Routes>
            {/* Public Marketing Site */}
            <Route element={<PublicLayout />}>
              <Route path="/" element={<Landing />} />
            </Route>

            {/* Auth Pages (redirect away if already authenticated) */}
            <Route
              element={
                <PublicOnlyRoute>
                  <AuthLayout />
                </PublicOnlyRoute>
              }
            >
              <Route path="/login" element={<Login />} />
              <Route path="/register" element={<Register />} />
            </Route>

            {/* Protected Application Shell */}
            <Route
              element={
                <ProtectedRoute>
                  <AppLayout />
                </ProtectedRoute>
              }
            >
              <Route path="/dashboard" element={<Dashboard />} />

              {/* Member 4 Workspace Routes */}
              <Route path="/my-podcasts" element={<MyPodcasts />} />
              <Route path="/upload" element={<Upload />} />
              <Route path="/podcasts/:podcastId/processing" element={<Processing />} />
              <Route path="/podcasts/:podcastId/transcript" element={<Transcript />} />
              <Route path="/transcript" element={<Transcript />} />
              <Route path="/summary" element={<Summary />} />
              <Route path="/insights" element={<Insights />} />
              <Route path="/visual-studio" element={<VisualStudio />} />
              <Route path="/social-media" element={<SocialMedia />} />
              <Route path="/presentation" element={<Presentation />} />
              <Route path="/quiz" element={<Quiz />} />
              <Route path="/exports" element={<ExportCenter />} />
              <Route path="/settings" element={<Settings />} />
            </Route>

            {/* Fallback */}
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ToastProvider>
  );
}

export default App;
