import '../../styles/workspace.css';
import { useEffect, useMemo } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Download,
  FileAudio,
  FileText,
  HelpCircle,
  Image as ImageIcon,
  Presentation,
  RefreshCw,
  Share2,
  Sparkles,
  Upload,
} from 'lucide-react';
import { Alert, Button, Card, EmptyState, StatusBadge } from '../../components/index.js';
import { usePodcasts } from '../../hooks/usePodcasts.js';

const MODULE_TABS = [
  { key: 'processing', label: 'Status', icon: Activity, path: (id) => `/podcasts/${id}/processing` },
  { key: 'transcript', label: 'Transcript', icon: FileText, path: (id) => `/podcasts/${id}/transcript` },
  { key: 'summary', label: 'Summary', icon: Sparkles, path: (id) => `/summary?podcastId=${encodeURIComponent(id)}` },
  { key: 'insights', label: 'Insights', icon: BarChart3, path: (id) => `/insights?podcastId=${encodeURIComponent(id)}` },
  { key: 'visual-studio', label: 'Visuals', icon: ImageIcon, path: (id) => `/visual-studio?podcastId=${encodeURIComponent(id)}` },
  { key: 'social-media', label: 'Social', icon: Share2, path: (id) => `/social-media?podcastId=${encodeURIComponent(id)}` },
  { key: 'presentation', label: 'Slides', icon: Presentation, path: (id) => `/presentation?podcastId=${encodeURIComponent(id)}` },
  { key: 'quiz', label: 'Quiz', icon: HelpCircle, path: (id) => `/quiz?podcastId=${encodeURIComponent(id)}` },
  { key: 'exports', label: 'Exports', icon: Download, path: (id) => `/exports?podcastId=${encodeURIComponent(id)}` },
];

/**
 * Shared hook to resolve the active podcastId from either :podcastId route param
 * or ?podcastId= query string, along with the user's real podcast list.
 */
export function useActivePodcast() {
  const params = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const podcastsState = usePodcasts();

  const urlPodcastId = params.podcastId || searchParams.get('podcastId') || '';

  const activePodcast = useMemo(() => {
    if (!urlPodcastId) return null;
    return podcastsState.podcasts.find((p) => p.id === urlPodcastId) || null;
  }, [podcastsState.podcasts, urlPodcastId]);

  useEffect(() => {
    if (
      !urlPodcastId &&
      !podcastsState.isLoading &&
      !podcastsState.error &&
      podcastsState.podcasts.length > 0
    ) {
      const completed = podcastsState.podcasts.find((p) => p.status === 'completed');
      const fallback = completed || podcastsState.podcasts[0];
      if (fallback?.id) {
        const next = new URLSearchParams(searchParams);
        next.set('podcastId', fallback.id);
        setSearchParams(next, { replace: true });
      }
    }
  }, [podcastsState.error, podcastsState.isLoading, podcastsState.podcasts, searchParams, setSearchParams, urlPodcastId]);

  function selectPodcast(newId, routeBuilder) {
    if (!newId) return;
    if (routeBuilder) {
      navigate(routeBuilder(newId));
      return;
    }
    const next = new URLSearchParams(searchParams);
    next.set('podcastId', newId);
    setSearchParams(next);
  }

  return {
    podcastId: urlPodcastId,
    activePodcast,
    selectPodcast,
    ...podcastsState,
  };
}

export function WorkspaceHeader({
  title,
  subtitle,
  actions,
  activeModule,
  podcastState,
  showEpisodeSelector = false,
  showModuleNav = false,
  onSelectRouteBuilder,
}) {
  const podcastId = podcastState?.podcastId || '';
  const podcasts = podcastState?.podcasts || [];
  const activePodcast = podcastState?.activePodcast || null;

  return (
    <>
      <header className="pv-ws-header">
        <div>
          <h2 className="pv-ws-header__title">{title}</h2>
          {subtitle && <p className="pv-ws-header__subtitle">{subtitle}</p>}
        </div>
        {actions && <div className="pv-ws-header__actions">{actions}</div>}
      </header>

      {showEpisodeSelector && (
        <Card padding="compact">
          <div className="pv-ws-toolbar">
            <div className="pv-ws-selector">
              <label htmlFor="pv-episode-select" className="pv-ws-selector__label">
                Episode
              </label>
              <select
                id="pv-episode-select"
                className="pv-ws-select"
                value={podcastId}
                onChange={(e) => podcastState?.selectPodcast(e.target.value, onSelectRouteBuilder)}
                disabled={podcastState?.isLoading || podcasts.length === 0}
              >
                {podcasts.length === 0 ? (
                  <option value="">
                    {podcastState?.isLoading ? 'Loading episodes...' : 'No episodes available'}
                  </option>
                ) : (
                  <>
                    {!podcasts.some((p) => p.id === podcastId) && podcastId && (
                      <option value={podcastId}>Episode {podcastId}</option>
                    )}
                    {podcasts.map((podcast) => (
                      <option key={podcast.id} value={podcast.id}>
                        {podcast.title} ({podcast.status})
                      </option>
                    ))}
                  </>
                )}
              </select>
              {activePodcast && <StatusBadge status={activePodcast.status} />}
            </div>

            <Button
              variant="ghost"
              size="sm"
              icon={RefreshCw}
              onClick={podcastState?.refresh}
              loading={podcastState?.isLoading}
            >
              Refresh list
            </Button>
          </div>
        </Card>
      )}

      {showModuleNav && podcastId && (
        <nav className="pv-ws-tabs" aria-label="Podcast workspace sections">
          {MODULE_TABS.map(({ key, label, icon: Icon, path }) => (
            <Link
              key={key}
              to={path(podcastId)}
              className={`pv-ws-tab ${activeModule === key ? 'pv-ws-tab--active' : ''}`.trim()}
            >
              <Icon size={14} aria-hidden="true" />
              <span>{label}</span>
            </Link>
          ))}
        </nav>
      )}
    </>
  );
}

export function EpisodeSelectionEmptyState({ podcastState }) {
  if (podcastState?.error) {
    return (
      <Alert variant="error" title="Could not load podcast episodes">
        <p style={{ marginBottom: 'var(--space-3)' }}>{podcastState.error.message}</p>
        <Button variant="secondary" size="sm" icon={RefreshCw} onClick={podcastState.refresh}>
          Retry
        </Button>
      </Alert>
    );
  }

  return (
    <Card>
      <EmptyState
        icon={FileAudio}
        title="No podcast selected"
        description="Upload an MP3, WAV, or M4A recording first, or select an episode from the dropdown above once your backend returns podcast history."
        actions={
          <Link to="/upload">
            <Button variant="primary" icon={Upload}>
              Upload Podcast
            </Button>
          </Link>
        }
      />
    </Card>
  );
}
