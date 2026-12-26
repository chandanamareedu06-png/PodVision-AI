import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  BarChart3,
  Download,
  FileAudio,
  FileText,
  RefreshCw,
  RotateCw,
  Search,
  Sparkles,
  Upload,
} from 'lucide-react';
import {
  Alert,
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  FormField,
  Loader,
  StatusBadge,
} from '../components/index.js';
import { useToast } from '../hooks/useToast.js';
import {
  TRANSCRIPTION_LANGUAGES,
  fetchAudioStatus,
  fetchPodcastHistory,
  reprocessAudio,
} from '../services/index.js';
import { WorkspaceHeader } from './workspace/WorkspaceHeader.jsx';
import {
  formatDateTime,
  formatDuration,
  formatFileSize,
  getErrorPresentation,
} from './workspace/workspaceUtils.js';

const ACTIVE_STATUSES = new Set(['queued', 'pending', 'processing']);
const POLL_INTERVAL_MS = 4000;

const STATUS_FILTERS = [
  { key: 'all', label: 'All' },
  { key: 'completed', label: 'Completed' },
  { key: 'active', label: 'Processing' },
  { key: 'failed', label: 'Failed' },
  { key: 'uploaded', label: 'Uploaded' },
];

function isActiveStatus(status) {
  return ACTIVE_STATUSES.has(String(status || '').toLowerCase());
}

function getStorageLabel(provider) {
  if (!provider) return 'Unknown storage';
  const normalized = String(provider).toLowerCase();
  if (normalized === 'local') return 'Local (Dev)';
  if (normalized === 'r2') return 'Cloudflare R2';
  if (normalized === 's3') return 'AWS S3';
  if (normalized === 'gcs') return 'Google Cloud';
  if (normalized === 'cloudinary') return 'Cloudinary';
  return normalized.toUpperCase();
}

export function MyPodcasts() {
  const toast = useToast();

  const [podcasts, setPodcasts] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);
  const [actionError, setActionError] = useState(null);
  const [query, setQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [reprocessLanguage, setReprocessLanguage] = useState('');
  const [reprocessingIds, setReprocessingIds] = useState({});

  const loadPodcasts = useCallback(async ({ signal, silent = false } = {}) => {
    if (!silent) setIsLoading(true);
    setError(null);
    try {
      const result = await fetchPodcastHistory({ signal });
      setPodcasts(result.podcasts);
    } catch (err) {
      if (err?.name === 'AbortError') return;
      setError(getErrorPresentation(err, 'Unable to load your uploaded podcasts.'));
    } finally {
      if (!silent) setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    loadPodcasts({ signal: controller.signal });
    return () => controller.abort();
  }, [loadPodcasts]);

  const activeIds = useMemo(
    () => podcasts.filter((p) => isActiveStatus(p.status)).map((p) => p.id).filter(Boolean),
    [podcasts]
  );

  // Poll live status for every queued/processing podcast so progress updates automatically
  // even after refreshing the page or restarting the backend.
  useEffect(() => {
    if (activeIds.length === 0) return undefined;

    const timer = window.setInterval(async () => {
      const results = await Promise.allSettled(
        activeIds.map((id) => fetchAudioStatus(id))
      );

      setPodcasts((prev) =>
        prev.map((item) => {
          const idx = activeIds.indexOf(item.id);
          if (idx === -1) return item;
          const res = results[idx];
          if (res.status !== 'fulfilled') return item;
          const live = res.value;
          const nextStatus = live.status;

          if (isActiveStatus(item.status) && nextStatus === 'completed') {
            toast.success(
              'Processing completed',
              `"${item.title}" finished processing with fresh results.`
            );
          } else if (isActiveStatus(item.status) && nextStatus === 'failed') {
            toast.error(
              'Processing failed',
              live.error || `"${item.title}" failed during processing.`
            );
          }

          return {
            ...item,
            status: nextStatus,
            stage: live.stage || item.stage,
            progress: typeof live.progress === 'number' ? live.progress : item.progress,
            duration: live.duration ?? item.duration,
            language: live.language || item.language,
            transcriptQuality: live.transcriptQuality || item.transcriptQuality,
            storageProvider: live.storageProvider || item.storageProvider,
            hasStoredAudio:
              typeof live.hasStoredAudio === 'boolean'
                ? live.hasStoredAudio
                : item.hasStoredAudio,
            reprocessCount:
              typeof live.reprocessCount === 'number'
                ? live.reprocessCount
                : item.reprocessCount,
            availableContent: live.availableContent || item.availableContent,
            aiWarnings: live.aiWarnings || item.aiWarnings,
            errorMessage: live.error || null,
            errorCode: live.errorCode || null,
            completedAt: live.completedAt || item.completedAt,
            updatedAt: live.updatedAt || item.updatedAt,
          };
        })
      );
    }, POLL_INTERVAL_MS);

    return () => window.clearInterval(timer);
  }, [activeIds, toast]);

  async function handleReprocess(podcast) {
    if (!podcast?.id) return;
    setActionError(null);
    setReprocessingIds((prev) => ({ ...prev, [podcast.id]: true }));

    try {
      const result = await reprocessAudio({
        podcastId: podcast.id,
        options: reprocessLanguage ? { language: reprocessLanguage } : {},
      });

      setPodcasts((prev) =>
        prev.map((item) =>
          item.id === podcast.id
            ? {
                ...item,
                status: result.status || 'queued',
                stage: result.stage || 'queued',
                progress: typeof result.progress === 'number' ? result.progress : 0,
                reprocessCount: result.reprocessCount || item.reprocessCount + 1,
                errorMessage: null,
                errorCode: null,
                aiWarnings: [],
              }
            : item
        )
      );

      toast.info(
        'Reprocessing started',
        result.message || `Re-running AI pipeline for "${podcast.title}" using saved audio.`
      );
    } catch (err) {
      const info = getErrorPresentation(err, 'Unable to reprocess this podcast.');
      setActionError({ podcastTitle: podcast.title, ...info });
      toast.error(info.title, info.message);
    } finally {
      setReprocessingIds((prev) => ({ ...prev, [podcast.id]: false }));
    }
  }

  const filteredPodcasts = useMemo(() => {
    const term = query.trim().toLowerCase();
    return podcasts.filter((podcast) => {
      if (statusFilter === 'active' && !isActiveStatus(podcast.status)) return false;
      if (statusFilter === 'completed' && podcast.status !== 'completed') return false;
      if (statusFilter === 'failed' && podcast.status !== 'failed') return false;
      if (statusFilter === 'uploaded' && podcast.status !== 'uploaded') return false;

      if (!term) return true;
      return (
        podcast.title.toLowerCase().includes(term) ||
        podcast.filename.toLowerCase().includes(term) ||
        String(podcast.language || '').toLowerCase().includes(term)
      );
    });
  }, [podcasts, query, statusFilter]);

  const hasLocalDevAudio = useMemo(
    () => podcasts.some((p) => String(p.storageProvider || '').toLowerCase() === 'local'),
    [podcasts]
  );

  return (
    <div className="pv-ws">
      <WorkspaceHeader
        title="My Podcasts"
        subtitle="Browse all previously uploaded recordings, inspect past results, or reprocess any episode directly from persistent storage without re-uploading."
        actions={
          <>
            <Button
              variant="secondary"
              size="sm"
              icon={RefreshCw}
              onClick={() => loadPodcasts()}
              loading={isLoading}
            >
              Refresh
            </Button>
            <Link to="/upload">
              <Button variant="primary" size="sm" icon={Upload}>
                Upload Podcast
              </Button>
            </Link>
          </>
        }
      />

      {hasLocalDevAudio && (
        <Alert variant="info" title="Local development storage detected">
          <span className="text-xs">
            One or more recordings were saved with <code>STORAGE_PROVIDER=local</code>. This works across local restarts, while production deployments enforce persistent cloud storage (Cloudinary, Cloudflare R2, AWS S3, or GCS).
          </span>
        </Alert>
      )}

      {actionError && (
        <Alert
          variant={actionError.variant}
          title={
            actionError.errorCode
              ? `${actionError.podcastTitle} (${actionError.errorCode})`
              : actionError.podcastTitle
          }
          onDismiss={() => setActionError(null)}
        >
          <p>{actionError.message}</p>
        </Alert>
      )}

      {/* Search, Status Filter & Reprocess Language Controls */}
      <Card padding="compact">
        <div className="pv-ws-toolbar">
          <div style={{ flex: 1, minWidth: 220 }}>
            <FormField
              id="pv-my-podcasts-search"
              icon={Search}
              placeholder="Search by episode title, filename, or language..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>

          <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 'var(--space-3)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)' }}>
              <label htmlFor="pv-reprocess-lang" className="pv-ws-selector__label">
                Reprocess Language
              </label>
              <select
                id="pv-reprocess-lang"
                className="pv-ws-select"
                style={{ minWidth: 165, maxWidth: 200, minHeight: 38 }}
                value={reprocessLanguage}
                onChange={(e) => setReprocessLanguage(e.target.value)}
              >
                {TRANSCRIPTION_LANGUAGES.map((item) => (
                  <option key={item.code || 'auto'} value={item.code}>
                    {item.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>

        <div style={{ marginTop: 'var(--space-3)', display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: 'var(--space-3)' }}>
          <div className="pv-segmented" role="tablist" aria-label="Filter podcasts by status">
            {STATUS_FILTERS.map((filter) => (
              <button
                key={filter.key}
                type="button"
                role="tab"
                aria-selected={statusFilter === filter.key}
                className={`pv-segmented__btn ${statusFilter === filter.key ? 'pv-segmented__btn--active' : ''}`.trim()}
                onClick={() => setStatusFilter(filter.key)}
              >
                {filter.label}
              </button>
            ))}
          </div>

          <span className="text-xs text-muted">
            {filteredPodcasts.length} of {podcasts.length}{' '}
            {podcasts.length === 1 ? 'recording' : 'recordings'}
            {activeIds.length > 0 ? ` · ${activeIds.length} active (auto-updating)` : ''}
          </span>
        </div>
      </Card>

      {/* Podcast List */}
      {isLoading ? (
        <Card>
          <Loader label="Loading your podcast library from MongoDB..." />
        </Card>
      ) : error ? (
        <Alert variant={error.variant} title={error.title}>
          <p style={{ marginBottom: 'var(--space-3)' }}>{error.message}</p>
          <Button variant="secondary" size="sm" icon={RefreshCw} onClick={() => loadPodcasts()}>
            Retry
          </Button>
        </Alert>
      ) : filteredPodcasts.length === 0 ? (
        <Card>
          <EmptyState
            icon={FileAudio}
            title={podcasts.length === 0 ? 'No podcasts uploaded yet' : 'No matching recordings'}
            description={
              podcasts.length === 0
                ? 'Upload your first MP3, WAV, or M4A recording to start building your podcast library.'
                : 'Try clearing your search or switching the status filter above.'
            }
            actions={
              podcasts.length === 0 ? (
                <Link to="/upload">
                  <Button variant="primary" icon={Upload}>
                    Upload Podcast
                  </Button>
                </Link>
              ) : (
                <Button
                  variant="secondary"
                  onClick={() => {
                    setQuery('');
                    setStatusFilter('all');
                  }}
                >
                  Clear filters
                </Button>
              )
            }
          />
        </Card>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
          {filteredPodcasts.map((podcast) => {
            const active = isActiveStatus(podcast.status);
            const busy = Boolean(reprocessingIds[podcast.id]) || active;
            const hasTranscript = Boolean(podcast.availableContent?.transcript);
            const hasSummary = Boolean(podcast.availableContent?.summary);
            const hasInsights = Boolean(
              podcast.availableContent?.topics ||
                podcast.availableContent?.chapters ||
                podcast.availableContent?.quotes ||
                podcast.availableContent?.sentiment
            );
            const unreliable = podcast.transcriptQuality?.reliable === false;
            const encodedId = encodeURIComponent(podcast.id);
            const resultsLink = hasTranscript
              ? `/podcasts/${encodedId}/transcript`
              : `/podcasts/${encodedId}/processing`;

            return (
              <Card key={podcast.id}>
                <CardHeader
                  title={
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 'var(--space-2)', flexWrap: 'wrap' }}>
                      <FileAudio size={18} color="var(--color-primary-600)" aria-hidden="true" />
                      <span>{podcast.title}</span>
                    </span>
                  }
                  subtitle={
                    <span className="text-xs text-muted" style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--space-2)', marginTop: 4 }}>
                      <span className="font-mono">{podcast.filename || 'Audio file'}</span>
                      <span>· Uploaded {formatDateTime(podcast.createdAt)}</span>
                      <span>· Duration {formatDuration(podcast.duration)}</span>
                      {podcast.fileSize ? <span>· {formatFileSize(podcast.fileSize)}</span> : null}
                      {podcast.reprocessCount > 0 ? (
                        <span>· Reprocessed {podcast.reprocessCount}x</span>
                      ) : null}
                    </span>
                  }
                  action={
                    <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)', flexWrap: 'wrap' }}>
                      {podcast.storageProvider && (
                        <Badge variant={podcast.storageProvider === 'local' ? 'warning' : 'neutral'}>
                          {getStorageLabel(podcast.storageProvider)}
                        </Badge>
                      )}
                      {podcast.language && <Badge variant="brand">{podcast.language}</Badge>}
                      <StatusBadge status={podcast.status} />
                    </div>
                  }
                />

                {active && (
                  <div style={{ marginBottom: 'var(--space-4)' }}>
                    <div
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        marginBottom: 'var(--space-2)',
                        fontSize: 'var(--text-xs)',
                        color: 'var(--color-ink-muted)',
                      }}
                    >
                      <span>{podcast.stage ? `Stage: ${podcast.stage}` : 'Processing audio...'}</span>
                      <span className="font-mono">{podcast.progress ?? 0}%</span>
                    </div>
                    <div className="pv-progress" role="progressbar" aria-valuenow={podcast.progress ?? 0} aria-valuemin={0} aria-valuemax={100}>
                      <div
                        className={`pv-progress__bar ${!podcast.progress ? 'pv-progress__bar--indeterminate' : ''}`.trim()}
                        style={podcast.progress ? { width: `${Math.min(100, Math.max(0, podcast.progress))}%` } : undefined}
                      />
                    </div>
                  </div>
                )}

                {podcast.status === 'failed' && podcast.errorMessage && (
                  <Alert variant="error" title="Last processing run failed">
                    <span className="text-xs">{podcast.errorMessage}</span>
                  </Alert>
                )}

                {unreliable && podcast.status === 'completed' && (
                  <Alert variant="warning" title="Transcript flagged as unreliable">
                    <span className="text-xs">{podcast.transcriptQuality.reason}</span>
                  </Alert>
                )}

                {/* Output readiness & actions */}
                <div
                  style={{
                    marginTop: 'var(--space-4)',
                    display: 'flex',
                    flexWrap: 'wrap',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: 'var(--space-3)',
                  }}
                >
                  <div className="pv-chip-list">
                    <span className={`pv-chip ${hasTranscript ? 'pv-chip--brand' : ''}`.trim()}>
                      <FileText size={12} aria-hidden="true" />
                      Transcript: {hasTranscript ? 'Ready' : '—'}
                    </span>
                    <span className={`pv-chip ${hasSummary ? 'pv-chip--brand' : ''}`.trim()}>
                      <Sparkles size={12} aria-hidden="true" />
                      Summary: {hasSummary ? 'Ready' : '—'}
                    </span>
                    <span className={`pv-chip ${hasInsights ? 'pv-chip--brand' : ''}`.trim()}>
                      <BarChart3 size={12} aria-hidden="true" />
                      Insights: {hasInsights ? 'Ready' : '—'}
                    </span>
                    {typeof podcast.availableContent?.assets_count === 'number' &&
                      podcast.availableContent.assets_count > 0 && (
                        <span className="pv-chip pv-chip--brand">
                          <Download size={12} aria-hidden="true" />
                          Assets: {podcast.availableContent.assets_count}
                        </span>
                      )}
                  </div>

                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--space-2)' }}>
                    <Link to={resultsLink}>
                      <Button variant="primary" size="sm" icon={FileText}>
                        View Results
                      </Button>
                    </Link>

                    {hasSummary && (
                      <Link to={`/summary?podcastId=${encodedId}`}>
                        <Button variant="secondary" size="sm" icon={Sparkles}>
                          Summary
                        </Button>
                      </Link>
                    )}

                    {hasInsights && (
                      <Link to={`/insights?podcastId=${encodedId}`}>
                        <Button variant="secondary" size="sm" icon={BarChart3}>
                          Insights
                        </Button>
                      </Link>
                    )}

                    <Button
                      variant="secondary"
                      size="sm"
                      icon={RotateCw}
                      loading={Boolean(reprocessingIds[podcast.id])}
                      disabled={busy || !podcast.hasStoredAudio}
                      title={
                        !podcast.hasStoredAudio
                          ? 'Original audio file is missing from persistent storage'
                          : 'Retrieve original saved audio and re-run the complete AI pipeline'
                      }
                      onClick={() => handleReprocess(podcast)}
                    >
                      {active ? 'Processing...' : 'Reprocess Audio'}
                    </Button>
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
