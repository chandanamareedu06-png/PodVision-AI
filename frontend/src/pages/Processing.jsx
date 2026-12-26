import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Clock,
  Download,
  FileText,
  Loader2,
  Play,
  RefreshCw,
  Sparkles,
} from 'lucide-react';
import { Alert, Button, Card, CardHeader, Loader, StatusBadge } from '../components/index.js';
import { useToast } from '../hooks/useToast.js';
import {
  TRANSCRIPTION_LANGUAGES,
  fetchAudioStatus,
  startAudioProcessing,
} from '../services/index.js';
import {
  EpisodeSelectionEmptyState,
  WorkspaceHeader,
  useActivePodcast,
} from './workspace/WorkspaceHeader.jsx';
import {
  formatDateTime,
  formatDuration,
  formatFileSize,
  getErrorPresentation,
} from './workspace/workspaceUtils.js';

const TERMINAL_STATUSES = new Set(['completed', 'failed']);
const POLL_INTERVAL_MS = 4000;

function getStepState(status, stepKey) {
  const normalized = String(status || '').toLowerCase();
  if (normalized === 'completed') return 'done';
  if (normalized === 'failed') {
    if (stepKey === 'uploaded') return 'done';
    if (stepKey === 'processing') return 'error';
    return 'pending';
  }
  if (normalized === 'processing') {
    if (stepKey === 'uploaded' || stepKey === 'queued') return 'done';
    if (stepKey === 'processing') return 'active';
    return 'pending';
  }
  if (normalized === 'queued' || normalized === 'pending') {
    if (stepKey === 'uploaded') return 'done';
    if (stepKey === 'queued') return 'active';
    return 'pending';
  }
  if (stepKey === 'uploaded') return 'done';
  return 'pending';
}

export function Processing() {
  const toast = useToast();
  const podcastState = useActivePodcast();
  const { podcastId } = podcastState;

  const [job, setJob] = useState(null);
  const [retryLanguage, setRetryLanguage] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isStarting, setIsStarting] = useState(false);
  const [error, setError] = useState(null);

  const loadStatus = useCallback(
    async ({ signal, silent = false } = {}) => {
      if (!podcastId) return null;
      if (!silent) setIsLoading(true);
      setError(null);
      try {
        const result = await fetchAudioStatus(podcastId, { signal });
        setJob(result);
        return result;
      } catch (err) {
        if (err?.name === 'AbortError') return null;
        setError(getErrorPresentation(err, 'Unable to fetch processing status.'));
        return null;
      } finally {
        if (!silent) setIsLoading(false);
      }
    },
    [podcastId]
  );

  useEffect(() => {
    setJob(null);
    setError(null);
    if (!podcastId) return undefined;

    const controller = new AbortController();
    loadStatus({ signal: controller.signal });
    return () => controller.abort();
  }, [loadStatus, podcastId]);

  useEffect(() => {
    if (!podcastId || error) return undefined;
    const status = String(job?.status || '').toLowerCase();
    if (!status || TERMINAL_STATUSES.has(status)) return undefined;

    const timer = window.setInterval(() => {
      loadStatus({ silent: true });
    }, POLL_INTERVAL_MS);

    return () => window.clearInterval(timer);
  }, [error, job?.status, loadStatus, podcastId]);

  async function handleStartOrRetry(overrideLanguage) {
    if (!podcastId) return;
    setIsStarting(true);
    setError(null);
    try {
      const lang = typeof overrideLanguage === 'string' ? overrideLanguage : retryLanguage;
      const result = await startAudioProcessing({
        podcastId,
        options: lang ? { language: lang } : {},
      });
      setJob(result);
      toast.info('Processing requested', 'Tracking live job status from the backend.');
    } catch (err) {
      setError(getErrorPresentation(err, 'Unable to start processing job.'));
    } finally {
      setIsStarting(false);
    }
  }

  const currentStatus = String(job?.status || podcastState.activePodcast?.status || '').toLowerCase();
  const isCompleted = currentStatus === 'completed';
  const isFailed = currentStatus === 'failed';
  const isActive = currentStatus === 'queued' || currentStatus === 'pending' || currentStatus === 'processing';
  const progressValue = typeof job?.progress === 'number' ? Math.min(100, Math.max(0, job.progress)) : null;

  const steps = [
    {
      key: 'uploaded',
      title: 'Audio Uploaded',
      desc: 'File metadata recorded by the backend.',
    },
    {
      key: 'queued',
      title: 'Queued for Processing',
      desc: 'Waiting for background audio worker to start.',
    },
    {
      key: 'processing',
      title: 'Transcription & Analysis',
      desc: job?.stage ? `Current stage: ${job.stage}` : 'Running speech-to-text and audio extraction.',
    },
    {
      key: 'completed',
      title: 'Ready in Workspace',
      desc: 'Transcript, summary, insights, and generators are ready to open.',
    },
  ];

  return (
    <div className="pv-ws">
      <WorkspaceHeader
        title="Processing Status"
        subtitle="Live job state polled from GET /api/audio/status/:podcastId."
        activeModule="processing"
        podcastState={podcastState}
        showEpisodeSelector
        showModuleNav={Boolean(podcastId)}
        onSelectRouteBuilder={(id) => `/podcasts/${encodeURIComponent(id)}/processing`}
        actions={
          podcastId && (
            <Button
              variant="secondary"
              size="sm"
              icon={RefreshCw}
              onClick={() => loadStatus()}
              loading={isLoading}
            >
              Refresh Status
            </Button>
          )
        }
      />

      {!podcastId ? (
        <EpisodeSelectionEmptyState podcastState={podcastState} />
      ) : (
        <div className="pv-ws-grid-sidebar">
          <Card>
            <CardHeader
              title={job?.title || podcastState.activePodcast?.title || `Episode ${podcastId}`}
              subtitle={isActive ? 'Auto-refreshing every 4 seconds while active' : 'Current backend job snapshot'}
              action={currentStatus ? <StatusBadge status={currentStatus} /> : null}
            />

            {isLoading && !job ? (
              <Loader label="Checking live processing status..." />
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
                {error && (
                  <Alert variant={error.variant} title={error.title}>
                    <p>{error.message}</p>
                    <div style={{ marginTop: 'var(--space-3)', display: 'flex', flexWrap: 'wrap', gap: 'var(--space-2)' }}>
                      <Button variant="secondary" size="sm" icon={RefreshCw} onClick={() => loadStatus()}>
                        Retry Status Check
                      </Button>
                    </div>
                  </Alert>
                )}

                {isFailed && (
                  <Alert variant="error" title="Processing failed">
                    <p>{job?.error || 'The backend reported a failed processing job with no additional details.'}</p>
                    {job?.errorCode && (
                      <p className="font-mono text-xs" style={{ marginTop: 'var(--space-1)', opacity: 0.85 }}>
                        Code: {job.errorCode}
                      </p>
                    )}
                    <div style={{ marginTop: 'var(--space-3)' }}>
                      <Button
                        variant="secondary"
                        size="sm"
                        icon={Play}
                        loading={isStarting}
                        onClick={handleStartOrRetry}
                      >
                        Retry Processing
                      </Button>
                    </div>
                  </Alert>
                )}

                {job?.transcriptQuality && job.transcriptQuality.reliable === false && (
                  <Alert variant="warning" title="Transcript unreliable — summary skipped">
                    <p style={{ marginBottom: 'var(--space-3)' }}>
                      {job.transcriptQuality.reason}
                    </p>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--space-2)', alignItems: 'center' }}>
                      <select
                        aria-label="Language for re-transcription"
                        className="pv-ws-select"
                        style={{ minWidth: 190, maxWidth: 240, minHeight: 36 }}
                        value={retryLanguage}
                        onChange={(e) => setRetryLanguage(e.target.value)}
                        disabled={isStarting}
                      >
                        {TRANSCRIPTION_LANGUAGES.map((item) => (
                          <option key={item.code || 'auto'} value={item.code}>
                            {item.label}
                          </option>
                        ))}
                      </select>
                      <Button
                        variant="secondary"
                        size="sm"
                        icon={Play}
                        loading={isStarting}
                        onClick={() => handleStartOrRetry(retryLanguage)}
                      >
                        Re-process Audio
                      </Button>
                    </div>
                  </Alert>
                )}

                {job?.aiWarnings?.length > 0 && (
                  <Alert variant="warning" title="Processing warnings">
                    <ul style={{ paddingLeft: 'var(--space-4)', listStyle: 'disc' }}>
                      {job.aiWarnings.map((warning, idx) => (
                        <li key={idx} className="text-xs">{warning}</li>
                      ))}
                    </ul>
                  </Alert>
                )}

                {job?.diarizationStatus === 'unavailable' && job?.diarizationReason && (
                  <Alert variant="info" title="Speaker diarization unavailable">
                    <span className="text-xs">{job.diarizationReason}</span>
                  </Alert>
                )}

                {isCompleted && (
                  <Alert variant="success" title="Processing completed">
                    <p style={{ marginBottom: 'var(--space-3)' }}>
                      Your episode finished processing. Open Transcript, Summary, Insights, or Export Center to inspect the real backend output.
                    </p>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--space-2)' }}>
                      <Link to={`/podcasts/${encodeURIComponent(podcastId)}/transcript`}>
                        <Button variant="primary" size="sm" icon={FileText} iconRight={ArrowRight}>
                          View Transcript
                        </Button>
                      </Link>
                      <Link to={`/summary?podcastId=${encodeURIComponent(podcastId)}`}>
                        <Button variant="secondary" size="sm" icon={Sparkles}>
                          View Summary
                        </Button>
                      </Link>
                      <Link to={`/exports?podcastId=${encodeURIComponent(podcastId)}`}>
                        <Button variant="secondary" size="sm" icon={Download}>
                          Export Center
                        </Button>
                      </Link>
                    </div>
                  </Alert>
                )}

                {(job || currentStatus) && (
                  <div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 'var(--space-2)', fontSize: 'var(--text-xs)', color: 'var(--color-ink-muted)' }}>
                      <span>{job?.stage || (isCompleted ? 'Completed' : isFailed ? 'Failed' : isActive ? 'Running...' : 'Status reported')}</span>
                      <span className="font-mono">
                        {isCompleted ? '100%' : progressValue !== null ? `${progressValue}%` : '—'}
                      </span>
                    </div>
                    <div className="pv-progress" role="progressbar" aria-valuenow={progressValue ?? undefined} aria-valuemin={0} aria-valuemax={100}>
                      <div
                        className={[
                          'pv-progress__bar',
                          isCompleted ? 'pv-progress__bar--success' : '',
                          isFailed ? 'pv-progress__bar--error' : '',
                          isActive && progressValue === null ? 'pv-progress__bar--indeterminate' : '',
                        ]
                          .filter(Boolean)
                          .join(' ')}
                        style={
                          isCompleted
                            ? { width: '100%' }
                            : progressValue !== null
                              ? { width: `${progressValue}%` }
                              : isFailed
                                ? { width: '100%' }
                                : { width: '12%' }
                        }
                      />
                    </div>
                  </div>
                )}

                <div className="pv-steps">
                  {steps.map((step) => {
                    const state = getStepState(currentStatus, step.key);
                    const Icon =
                      state === 'done'
                        ? CheckCircle2
                        : state === 'error'
                          ? AlertCircle
                          : state === 'active'
                            ? Loader2
                            : Clock;

                    return (
                      <div
                        key={step.key}
                        className={[
                          'pv-step',
                          state === 'active' ? 'pv-step--active' : '',
                          state === 'done' ? 'pv-step--done' : '',
                          state === 'error' ? 'pv-step--error' : '',
                        ]
                          .filter(Boolean)
                          .join(' ')}
                      >
                        <Icon
                          size={18}
                          className="pv-step__icon"
                          style={state === 'active' ? { animation: 'pv-spin 1s linear infinite' } : undefined}
                          aria-hidden="true"
                        />
                        <div>
                          <div className="pv-step__title">{step.title}</div>
                          <div className="pv-step__desc">{step.desc}</div>
                        </div>
                      </div>
                    );
                  })}
                </div>

                {!isActive && !isCompleted && !isFailed && (
                  <div>
                    <Button
                      variant="primary"
                      icon={Play}
                      loading={isStarting}
                      onClick={handleStartOrRetry}
                    >
                      Start Processing
                    </Button>
                  </div>
                )}
              </div>
            )}
          </Card>

          <Card>
            <CardHeader title="Job Details" subtitle="Metadata returned by backend" />
            <div className="pv-kv-list">
              <div className="pv-kv-row">
                <span className="pv-kv-row__key">Podcast ID</span>
                <span className="pv-kv-row__value font-mono text-xs">{podcastId}</span>
              </div>
              <div className="pv-kv-row">
                <span className="pv-kv-row__key">Job ID</span>
                <span className="pv-kv-row__value font-mono text-xs">{job?.jobId || '—'}</span>
              </div>
              <div className="pv-kv-row">
                <span className="pv-kv-row__key">Filename</span>
                <span className="pv-kv-row__value">{job?.filename || podcastState.activePodcast?.filename || '—'}</span>
              </div>
              <div className="pv-kv-row">
                <span className="pv-kv-row__key">Duration</span>
                <span className="pv-kv-row__value font-mono">{formatDuration(job?.duration ?? podcastState.activePodcast?.duration)}</span>
              </div>
              <div className="pv-kv-row">
                <span className="pv-kv-row__key">File Size</span>
                <span className="pv-kv-row__value font-mono">{formatFileSize(job?.fileSize ?? podcastState.activePodcast?.fileSize)}</span>
              </div>
              <div className="pv-kv-row">
                <span className="pv-kv-row__key">Created</span>
                <span className="pv-kv-row__value text-xs">{formatDateTime(job?.createdAt ?? podcastState.activePodcast?.createdAt)}</span>
              </div>
              <div className="pv-kv-row">
                <span className="pv-kv-row__key">Last Updated</span>
                <span className="pv-kv-row__value text-xs">{formatDateTime(job?.updatedAt ?? podcastState.activePodcast?.updatedAt)}</span>
              </div>
              {job?.language && (
                <div className="pv-kv-row">
                  <span className="pv-kv-row__key">Language</span>
                  <span className="pv-kv-row__value text-xs">{job.language}</span>
                </div>
              )}
              {job?.transcriptQuality?.status && (
                <div className="pv-kv-row">
                  <span className="pv-kv-row__key">Transcript Quality</span>
                  <span className="pv-kv-row__value text-xs">{job.transcriptQuality.status}</span>
                </div>
              )}
              {job?.diarizationStatus && (
                <div className="pv-kv-row">
                  <span className="pv-kv-row__key">Diarization</span>
                  <span className="pv-kv-row__value text-xs">{job.diarizationStatus}</span>
                </div>
              )}
            </div>

            {job?.availableContent && (
              <div style={{ marginTop: 'var(--space-5)' }}>
                <div className="text-xs text-muted" style={{ fontWeight: 700, marginBottom: 'var(--space-2)' }}>
                  AVAILABLE OUTPUTS
                </div>
                <div className="pv-chip-list">
                  {[
                    ['Transcript', job.availableContent.transcript],
                    ['Summary', job.availableContent.summary],
                    ['Topics', job.availableContent.topics],
                    ['Chapters', job.availableContent.chapters],
                    ['Quotes', job.availableContent.quotes],
                    ['Sentiment', job.availableContent.sentiment],
                    ['Quiz', job.availableContent.quiz],
                  ].map(([label, ready]) => (
                    <span
                      key={label}
                      className={`pv-chip ${ready ? 'pv-chip--brand' : ''}`.trim()}
                    >
                      {label}: {ready ? 'Ready' : '—'}
                    </span>
                  ))}
                  {typeof job.availableContent.assets_count === 'number' && (
                    <span className="pv-chip pv-chip--brand">
                      Assets: {job.availableContent.assets_count}
                    </span>
                  )}
                </div>
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
