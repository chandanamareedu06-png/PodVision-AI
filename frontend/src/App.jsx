import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import {
  ProtectedRoute,
  PublicOnlyRoute,
  ToastContainer,
  WorkspacePlaceholder,
} from './components/index.js';
import { AuthProvider, ToastProvider } from './hooks/index.js';
import { AppLayout, AuthLayout, PublicLayout } from './layouts/index.js';
import { Dashboard, Landing, Login, Register } from './pages/index.js';

/**
 * Application router.
 *
 * Member 1 owns: /, /login, /register, /dashboard
 * Member 4 owns the workspace routes reserved below (using WorkspacePlaceholder
 * until the real page components are created and merged).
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

              {/* Reserved Member 4 Workspace Routes */}
              <Route
                path="/upload"
                element={
                  <WorkspacePlaceholder
                    title="Upload Podcast"
                    routePath="/upload"
                    expectedFile="src/pages/Upload.jsx"
                  />
                }
              />
              <Route
                path="/podcasts/:podcastId/processing"
                element={
                  <WorkspacePlaceholder
                    title="Processing Status"
                    routePath="/podcasts/:podcastId/processing"
                    expectedFile="src/pages/Processing.jsx"
                  />
                }
              />
              <Route
                path="/podcasts/:podcastId/transcript"
                element={
                  <WorkspacePlaceholder
                    title="Podcast Transcript"
                    routePath="/podcasts/:podcastId/transcript"
                    expectedFile="src/pages/Transcript.jsx"
                  />
                }
              />
              <Route
                path="/transcript"
                element={
                  <WorkspacePlaceholder
                    title="Transcripts"
                    routePath="/transcript"
                    expectedFile="src/pages/Transcript.jsx"
                  />
                }
              />
              <Route
                path="/summary"
                element={
                  <WorkspacePlaceholder
                    title="Summary"
                    routePath="/summary"
                    expectedFile="src/pages/Summary.jsx"
                  />
                }
              />
              <Route
                path="/insights"
                element={
                  <WorkspacePlaceholder
                    title="Insights & Sentiment"
                    routePath="/insights"
                    expectedFile="src/pages/Insights.jsx"
                  />
                }
              />
              <Route
                path="/visual-studio"
                element={
                  <WorkspacePlaceholder
                    title="Visual Studio"
                    routePath="/visual-studio"
                    expectedFile="src/pages/VisualStudio.jsx"
                  />
                }
              />
              <Route
                path="/social-media"
                element={
                  <WorkspacePlaceholder
                    title="Social Media Captions"
                    routePath="/social-media"
                    expectedFile="src/pages/SocialMedia.jsx"
                  />
                }
              />
              <Route
                path="/presentation"
                element={
                  <WorkspacePlaceholder
                    title="Presentation Generator"
                    routePath="/presentation"
                    expectedFile="src/pages/Presentation.jsx"
                  />
                }
              />
              <Route
                path="/quiz"
                element={
                  <WorkspacePlaceholder
                    title="Quiz Generator"
                    routePath="/quiz"
                    expectedFile="src/pages/Quiz.jsx"
                  />
                }
              />
              <Route
                path="/exports"
                element={
                  <WorkspacePlaceholder
                    title="Export Center"
                    routePath="/exports"
                    expectedFile="src/pages/ExportCenter.jsx"
                  />
                }
              />
              <Route
                path="/settings"
                element={
                  <WorkspacePlaceholder
                    title="Account Settings"
                    routePath="/settings"
                    expectedFile="src/pages/Settings.jsx"
                  />
                }
              />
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
