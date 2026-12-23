import { Link } from 'react-router-dom';
import {
  AlertCircle,
  ArrowUpRight,
  CheckCircle2,
  Clock,
  Download,
  FileAudio,
  FileText,
  Image as ImageIcon,
  Mic,
  RefreshCw,
  Settings,
  Sparkles,
  Upload,
} from 'lucide-react';
import {
  Alert,
  Button,
  Card,
  CardHeader,
  EmptyState,
  Skeleton,
  StatusBadge,
} from '../components/index.js';
import { useAuth } from '../hooks/useAuth.js';
import { usePodcasts } from '../hooks/usePodcasts.js';

const QUICK_LINKS = [
  {
    to: '/upload',
    icon: Upload,
    title: 'Upload Audio',
    description: 'MP3, WAV, or M4A episode upload',
  },
  {
    to: '/transcript',
    icon: FileText,
    title: 'Transcripts',
    description: 'Timestamped text & speaker views',
  },
  {
    to: '/visual-studio',
    icon: ImageIcon,
    title: 'Visual Studio',
    description: 'Highlight cards & podcast posters',
  },
  {
    to: '/exports',
    icon: Download,
    title: 'Export Center',
    description: 'Download PPTX, PDF & media assets',
  },
  {
    to: '/settings',
    icon: Settings,
    title: 'Account Settings',
    description: 'Manage profile & preferences',
  },
];

function formatDuration(value) {
  if (value === null || value === undefined || value === '') return '—';
  if (typeof value === 'string' && value.includes(':')) return value;
  const totalSeconds = Number(value);
  if (!Number.isFinite(totalSeconds) || totalSeconds < 0) return '—';

  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = Math.floor(totalSeconds % 60);

  if (hours > 0) {
    return `${hours}:${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
  }
  return `${minutes}:${String(seconds).padStart(2, '0')}`;
}

function formatDate(value) {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

function getPodcastLink(podcast) {
  if (!podcast.id) return '/upload';
  if (podcast.status === 'completed') {
    return `/podcasts/${podcast.id}/transcript`;
  }
  return `/podcasts/${podcast.id}/processing`;
}

export function Dashboard() {
  const { user } = useAuth();
  const { podcasts, stats, isLoading, error, refresh } = usePodcasts();

  const firstName =
    (user?.name || user?.full_name || user?.email?.split('@')[0] || 'Creator').split(/\s+/)[0];

  const statValue = (count) => (isLoading || error ? '—' : count);

  return (
    <div className="pv-dashboard">
      {/* Greeting Header */}
      <section className="pv-dashboard__hero">
        <div>
          <h2 className="pv-dashboard__greeting">Welcome back, {firstName}</h2>
          <p className="pv-dashboard__subtitle">
            Monitor your uploaded podcasts, processing status, and generated content workspace.
          </p>
        </div>
        <div className="pv-dashboard__actions">
          <Button
            variant="secondary"
            icon={RefreshCw}
            onClick={refresh}
            loading={isLoading}
            disabled={isLoading}
          >
            Refresh
          </Button>
          <Link to="/upload">
            <Button variant="primary" icon={Upload}>
              Upload Podcast
            </Button>
          </Link>
        </div>
      </section>

      {/* Stats Row (real counts only) */}
      <section className="pv-stats-grid" aria-label="Podcast summary metrics">
        <Card className="pv-stat-card" padding="none">
          <div>
            <div className="pv-stat-card__label">Total Podcasts</div>
            <div className="pv-stat-card__value">{statValue(stats.total)}</div>
          </div>
          <div className="pv-stat-card__icon pv-stat-card__icon--brand" aria-hidden="true">
            <Mic size={20} />
          </div>
        </Card>

        <Card className="pv-stat-card" padding="none">
          <div>
            <div className="pv-stat-card__label">Completed</div>
            <div className="pv-stat-card__value">{statValue(stats.completed)}</div>
          </div>
          <div className="pv-stat-card__icon pv-stat-card__icon--success" aria-hidden="true">
            <CheckCircle2 size={20} />
          </div>
        </Card>

        <Card className="pv-stat-card" padding="none">
          <div>
            <div className="pv-stat-card__label">In Progress</div>
            <div className="pv-stat-card__value">{statValue(stats.processing)}</div>
          </div>
          <div className="pv-stat-card__icon pv-stat-card__icon--warning" aria-hidden="true">
            <Clock size={20} />
          </div>
        </Card>

        <Card className="pv-stat-card" padding="none">
          <div>
            <div className="pv-stat-card__label">Failed</div>
            <div className="pv-stat-card__value">{statValue(stats.failed)}</div>
          </div>
          <div className="pv-stat-card__icon pv-stat-card__icon--error" aria-hidden="true">
            <AlertCircle size={20} />
          </div>
        </Card>
      </section>

      {/* Main Grid */}
      <div className="pv-dashboard__grid">
        <Card padding="none">
          <div style={{ padding: 'var(--space-6) var(--space-6) 0' }}>
            <CardHeader
              title="Recent Podcasts"
              subtitle="Live episode history loaded from GET /api/audio/history"
              action={
                podcasts.length > 0 && (
                  <span className="text-xs text-muted">
                    {podcasts.length} {podcasts.length === 1 ? 'episode' : 'episodes'}
                  </span>
                )
              }
            />
          </div>

          {isLoading ? (
            <div className="pv-skeleton-list" aria-label="Loading podcasts">
              {[0, 1, 2, 3].map((row) => (
                <div key={row} className="pv-skeleton-row">
                  <Skeleton width="36px" height="36px" />
                  <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: 6 }}>
                    <Skeleton width="55%" height="14px" />
                    <Skeleton width="30%" height="11px" />
                  </div>
                  <Skeleton width="84px" height="24px" />
                </div>
              ))}
            </div>
          ) : error ? (
            <div style={{ padding: '0 var(--space-6) var(--space-6)' }}>
              <Alert variant="error" title="Could not load podcast history">
                <p style={{ marginBottom: 'var(--space-3)' }}>{error.message}</p>
                <Button variant="secondary" size="sm" icon={RefreshCw} onClick={refresh}>
                  Retry
                </Button>
              </Alert>
            </div>
          ) : podcasts.length === 0 ? (
            <EmptyState
              icon={FileAudio}
              title="No podcasts yet"
              description="Upload your first MP3, WAV, or M4A recording to generate transcripts, summaries, insights, and visual assets."
              actions={
                <Link to="/upload">
                  <Button variant="primary" icon={Upload}>
                    Upload your first podcast
                  </Button>
                </Link>
              }
            />
          ) : (
            <>
              {/* Desktop Table */}
              <div className="pv-table-wrap">
                <table className="pv-table">
                  <thead>
                    <tr>
                      <th>Episode</th>
                      <th>Status</th>
                      <th>Duration</th>
                      <th>Uploaded</th>
                      <th aria-label="Action" />
                    </tr>
                  </thead>
                  <tbody>
                    {podcasts.map((podcast) => (
                      <tr key={podcast.id || `${podcast.title}-${podcast.createdAt}`}>
                        <td>
                          <div className="pv-podcast-title">
                            <span className="pv-podcast-title__icon" aria-hidden="true">
                              <FileAudio size={17} />
                            </span>
                            <div style={{ minWidth: 0 }}>
                              <span className="pv-podcast-title__name" title={podcast.title}>
                                {podcast.title}
                              </span>
                              {podcast.filename && podcast.filename !== podcast.title && (
                                <span className="pv-podcast-title__sub">{podcast.filename}</span>
                              )}
                            </div>
                          </div>
                        </td>
                        <td>
                          <StatusBadge status={podcast.status} />
                        </td>
                        <td className="font-mono text-xs text-muted">
                          {formatDuration(podcast.duration)}
                        </td>
                        <td className="text-xs text-muted">{formatDate(podcast.createdAt)}</td>
                        <td style={{ textAlign: 'right' }}>
                          <Link to={getPodcastLink(podcast)}>
                            <Button variant="ghost" size="sm" iconRight={ArrowUpRight}>
                              {podcast.status === 'completed' ? 'Open' : 'Status'}
                            </Button>
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Mobile Card List */}
              <div className="pv-podcast-mobile-list">
                {podcasts.map((podcast) => (
                  <div
                    key={podcast.id || `${podcast.title}-${podcast.createdAt}`}
                    className="pv-podcast-mobile-item"
                  >
                    <div className="pv-podcast-mobile-item__top">
                      <div className="pv-podcast-title">
                        <span className="pv-podcast-title__icon" aria-hidden="true">
                          <FileAudio size={17} />
                        </span>
                        <div style={{ minWidth: 0 }}>
                          <span className="pv-podcast-title__name">{podcast.title}</span>
                          <span className="pv-podcast-title__sub">{formatDate(podcast.createdAt)}</span>
                        </div>
                      </div>
                      <StatusBadge status={podcast.status} />
                    </div>
                    <div className="pv-podcast-mobile-item__meta">
                      <span className="font-mono">Duration: {formatDuration(podcast.duration)}</span>
                      <Link to={getPodcastLink(podcast)}>
                        <Button variant="secondary" size="sm" iconRight={ArrowUpRight}>
                          {podcast.status === 'completed' ? 'Open workspace' : 'View status'}
                        </Button>
                      </Link>
                    </div>
                  </div>
                ))}
              </div>
            </>
          )}
        </Card>

        {/* Studio Quick Access */}
        <Card>
          <CardHeader
            title="Studio Shortcuts"
            subtitle="Jump to podcast workspace modules"
          />
          <div className="pv-quick-list">
            {QUICK_LINKS.map(({ to, icon: Icon, title, description }) => (
              <Link key={to} to={to} className="pv-quick-item">
                <span className="pv-quick-item__icon" aria-hidden="true">
                  <Icon size={17} />
                </span>
                <div className="pv-quick-item__body">
                  <div className="pv-quick-item__title">{title}</div>
                  <div className="pv-quick-item__desc">{description}</div>
                </div>
                <ArrowUpRight size={15} className="text-muted" aria-hidden="true" />
              </Link>
            ))}
          </div>

          <div style={{ marginTop: 'var(--space-5)' }}>
            <Alert variant="info" title="No mock AI data">
              <span className="text-xs">
                <Sparkles size={12} style={{ display: 'inline', verticalAlign: '-2px', marginRight: 4 }} />
                Metrics and episode rows above reflect only real responses from your backend API.
              </span>
            </Alert>
          </div>
        </Card>
      </div>
    </div>
  );
}
