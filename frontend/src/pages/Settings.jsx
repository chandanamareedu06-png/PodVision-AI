import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Activity, Cpu, LogOut, RefreshCw, Server, User } from 'lucide-react';
import { Alert, Badge, Button, Card, CardHeader } from '../components/index.js';
import { useAuth } from '../hooks/useAuth.js';
import { useToast } from '../hooks/useToast.js';
import { API_BASE_URL, checkApiHealth, fetchProviderStatus } from '../services/index.js';
import { WorkspaceHeader } from './workspace/WorkspaceHeader.jsx';
import { getErrorPresentation } from './workspace/workspaceUtils.js';

export function Settings() {
  const { user, logout } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();

  const [health, setHealth] = useState(null);
  const [healthError, setHealthError] = useState(null);
  const [providers, setProviders] = useState(null);
  const [providersError, setProvidersError] = useState(null);
  const [isChecking, setIsChecking] = useState(false);
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  const runHealthCheck = useCallback(async ({ signal } = {}) => {
    setIsChecking(true);
    setHealthError(null);
    setProvidersError(null);

    const [healthRes, provRes] = await Promise.allSettled([
      checkApiHealth({ signal }),
      fetchProviderStatus({ signal }),
    ]);

    if (healthRes.status === 'fulfilled') {
      setHealth(healthRes.value);
    } else if (healthRes.reason?.name !== 'AbortError') {
      setHealth(null);
      setHealthError(getErrorPresentation(healthRes.reason, 'Backend health check failed.'));
    }

    if (provRes.status === 'fulfilled') {
      setProviders(provRes.value.data);
    } else if (provRes.reason?.name !== 'AbortError') {
      setProviders(null);
      setProvidersError(getErrorPresentation(provRes.reason, 'Provider status endpoint is unavailable.'));
    }

    setIsChecking(false);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    runHealthCheck({ signal: controller.signal });
    return () => controller.abort();
  }, [runHealthCheck]);

  async function handleLogout() {
    setIsLoggingOut(true);
    try {
      await logout();
      toast.success('Signed out', 'You have been logged out securely.');
      navigate('/login', { replace: true });
    } finally {
      setIsLoggingOut(false);
    }
  }

  const healthData = health?.data ?? {};
  const providerEntries =
    providers && typeof providers === 'object'
      ? Object.entries(providers)
      : [];

  return (
    <div className="pv-ws">
      <WorkspaceHeader
        title="Account & Integration Settings"
        subtitle="Inspect your authenticated profile, live Flask/MongoDB health, and AI/storage provider configuration."
      />

      <div className="pv-ws-grid-2">
        <Card>
          <CardHeader
            title="Profile"
            subtitle="Loaded from GET /api/auth/me"
            action={<User size={18} color="var(--color-primary-600)" aria-hidden="true" />}
          />
          <div className="pv-kv-list">
            <div className="pv-kv-row">
              <span className="pv-kv-row__key">Name</span>
              <span className="pv-kv-row__value">{user?.name || user?.full_name || '—'}</span>
            </div>
            <div className="pv-kv-row">
              <span className="pv-kv-row__key">Email</span>
              <span className="pv-kv-row__value">{user?.email || '—'}</span>
            </div>
            <div className="pv-kv-row">
              <span className="pv-kv-row__key">User ID</span>
              <span className="pv-kv-row__value font-mono text-xs">{user?.id || user?._id || '—'}</span>
            </div>
          </div>

          <div style={{ marginTop: 'var(--space-5)' }}>
            <Button
              variant="danger"
              size="sm"
              icon={LogOut}
              loading={isLoggingOut}
              onClick={handleLogout}
            >
              Sign out
            </Button>
          </div>
        </Card>

        <Card>
          <CardHeader
            title="Backend Connectivity"
            subtitle="Live probe against GET /api/health"
            action={<Server size={18} color="var(--color-primary-600)" aria-hidden="true" />}
          />
          <div className="pv-kv-list" style={{ marginBottom: 'var(--space-4)' }}>
            <div className="pv-kv-row">
              <span className="pv-kv-row__key">API Base URL</span>
              <span className="pv-kv-row__value font-mono text-xs">{API_BASE_URL}</span>
            </div>
            <div className="pv-kv-row">
              <span className="pv-kv-row__key">Health Status</span>
              <span>
                {isChecking ? (
                  <Badge variant="info">Checking...</Badge>
                ) : health ? (
                  <Badge variant="success" dot>Reachable</Badge>
                ) : (
                  <Badge variant="error" dot>Unreachable</Badge>
                )}
              </span>
            </div>
            {healthData.database && (
              <div className="pv-kv-row">
                <span className="pv-kv-row__key">MongoDB Atlas</span>
                <span className="pv-kv-row__value text-xs">
                  {healthData.database}
                  {healthData.database_name ? ` (${healthData.database_name})` : ''}
                </span>
              </div>
            )}
            {healthData.api_version && (
              <div className="pv-kv-row">
                <span className="pv-kv-row__key">API Version</span>
                <span className="pv-kv-row__value font-mono text-xs">
                  v{healthData.api_version}
                  {healthData.environment ? ` · ${healthData.environment}` : ''}
                </span>
              </div>
            )}
          </div>

          {healthError && (
            <Alert variant={healthError.variant} title={healthError.title}>
              {healthError.message}
            </Alert>
          )}

          {health && (
            <Alert variant="success" title={health.message || 'Backend API is healthy'}>
              <span className="text-xs">
                {healthData.database_message || 'Connected to backend API.'}
              </span>
            </Alert>
          )}

          <div style={{ marginTop: 'var(--space-4)' }}>
            <Button
              variant="secondary"
              size="sm"
              icon={healthError ? RefreshCw : Activity}
              loading={isChecking}
              onClick={() => runHealthCheck()}
            >
              Re-check Health & Providers
            </Button>
          </div>
        </Card>
      </div>

      <Card>
        <CardHeader
          title="AI & Storage Provider Status"
          subtitle="Non-secret readiness report from GET /api/audio/providers"
          action={<Cpu size={18} color="var(--color-primary-600)" aria-hidden="true" />}
        />

        {providersError ? (
          <Alert variant={providersError.variant} title="Provider status unavailable">
            {providersError.message}
          </Alert>
        ) : providerEntries.length === 0 ? (
          <p className="text-sm text-muted">
            {isChecking ? 'Checking provider configuration...' : 'No provider status returned.'}
          </p>
        ) : (
          <div className="pv-kv-list">
            {providerEntries.map(([name, info]) => {
              const configured =
                typeof info === 'boolean'
                  ? info
                  : typeof info?.configured === 'boolean'
                    ? info.configured
                    : null;
              const detail =
                typeof info === 'object' && info !== null
                  ? [info.provider, info.model, info.reason].filter(Boolean).join(' · ')
                  : String(info);

              return (
                <div key={name} className="pv-kv-row">
                  <span className="pv-kv-row__key" style={{ textTransform: 'capitalize' }}>
                    {name.replace(/_/g, ' ')}
                  </span>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)', flexWrap: 'wrap' }}>
                    {detail && <span className="text-xs text-muted font-mono">{detail}</span>}
                    {configured !== null && (
                      <Badge variant={configured ? 'success' : 'warning'} dot>
                        {configured ? 'Configured' : 'Not Configured'}
                      </Badge>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </Card>
    </div>
  );
}
