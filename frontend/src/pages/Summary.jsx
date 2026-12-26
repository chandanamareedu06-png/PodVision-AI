import { useCallback, useEffect, useMemo, useState } from 'react';
import { Copy, RefreshCw, Sparkles } from 'lucide-react';
import { Alert, Badge, Button, Card, CardHeader, EmptyState, Loader } from '../components/index.js';
import { useToast } from '../hooks/useToast.js';
import { fetchSummary } from '../services/index.js';
import {
  EpisodeSelectionEmptyState,
  WorkspaceHeader,
  useActivePodcast,
} from './workspace/WorkspaceHeader.jsx';
import { copyToClipboard, getErrorPresentation } from './workspace/workspaceUtils.js';

const SUMMARY_TABS = [
  { key: 'short', label: 'Short Summary', hint: 'Concise overview for quick scanning' },
  { key: 'medium', label: 'Medium Summary', hint: 'Balanced episode breakdown' },
  { key: 'detailed', label: 'Detailed Summary', hint: 'In-depth narrative notes' },
];

function parseSummaryPayload(data) {
  if (!data) {
    return {
      short: '',
      medium: '',
      detailed: '',
      keyPoints: [],
      language: '',
      quality: null,
      provider: '',
      model: '',
    };
  }
  if (typeof data === 'string') {
    return {
      short: '',
      medium: data,
      detailed: '',
      keyPoints: [],
      language: '',
      quality: null,
      provider: '',
      model: '',
    };
  }

  const source = data.summary && typeof data.summary === 'object' ? data.summary : data;
  const keyPoints = Array.isArray(data.key_takeaways)
    ? data.key_takeaways
    : Array.isArray(data.key_points)
      ? data.key_points
      : Array.isArray(data.highlights)
        ? data.highlights
        : Array.isArray(data.takeaways)
          ? data.takeaways
          : [];

  return {
    short: String(source.short || source.short_summary || '').trim(),
    medium: String(
      source.medium ||
        source.medium_summary ||
        (typeof data.summary === 'string' ? data.summary : '')
    ).trim(),
    detailed: String(source.detailed || source.detailed_summary || source.long || '').trim(),
    keyPoints: keyPoints.map((p) => (typeof p === 'string' ? p : p?.text || p?.title || '')).filter(Boolean),
    language: data.language || '',
    quality: data.quality || null,
    provider: data.provider || '',
    model: data.model || '',
  };
}

export function Summary() {
  const toast = useToast();
  const podcastState = useActivePodcast();
  const { podcastId } = podcastState;

  const [payload, setPayload] = useState(null);
  const [activeLength, setActiveLength] = useState('medium');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);

  const loadSummary = useCallback(
    async ({ signal } = {}) => {
      if (!podcastId) return;
      setIsLoading(true);
      setError(null);
      try {
        const result = await fetchSummary(podcastId, { signal });
        setPayload(result.data);
      } catch (err) {
        if (err?.name === 'AbortError') return;
        setError(getErrorPresentation(err, 'Unable to load summary.'));
      } finally {
        setIsLoading(false);
      }
    },
    [podcastId]
  );

  useEffect(() => {
    setPayload(null);
    setError(null);
    if (!podcastId) return undefined;

    const controller = new AbortController();
    loadSummary({ signal: controller.signal });
    return () => controller.abort();
  }, [loadSummary, podcastId]);

  const parsed = useMemo(() => parseSummaryPayload(payload), [payload]);
  const hasAny = Boolean(parsed.short || parsed.medium || parsed.detailed || parsed.keyPoints.length > 0);
  const currentText = parsed[activeLength] || '';

  useEffect(() => {
    if (!parsed[activeLength] && hasAny) {
      if (parsed.medium) setActiveLength('medium');
      else if (parsed.short) setActiveLength('short');
      else if (parsed.detailed) setActiveLength('detailed');
    }
  }, [activeLength, hasAny, parsed]);

  async function handleCopy(text, label) {
    if (!text) return;
    try {
      await copyToClipboard(text);
      toast.success('Copied', `${label} copied to clipboard.`);
    } catch {
      toast.error('Copy failed', 'Your browser blocked clipboard access.');
    }
  }

  return (
    <div className="pv-ws">
      <WorkspaceHeader
        title="Summary"
        subtitle="Short, medium, and detailed episode summaries from GET /api/summary/:podcastId."
        activeModule="summary"
        podcastState={podcastState}
        showEpisodeSelector
        showModuleNav={Boolean(podcastId)}
        actions={
          podcastId && (
            <>
              <Button variant="secondary" size="sm" icon={RefreshCw} onClick={() => loadSummary()} loading={isLoading}>
                Refresh
              </Button>
              <Button
                variant="primary"
                size="sm"
                icon={Copy}
                onClick={() => handleCopy(currentText, `${activeLength} summary`)}
                disabled={!currentText}
              >
                Copy Summary
              </Button>
            </>
          )
        }
      />

      {!podcastId ? (
        <EpisodeSelectionEmptyState podcastState={podcastState} />
      ) : isLoading ? (
        <Card>
          <Loader label="Loading summaries from backend..." />
        </Card>
      ) : error ? (
        <Alert variant={error.variant} title={error.title}>
          <p style={{ marginBottom: 'var(--space-3)' }}>{error.message}</p>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--space-2)' }}>
            <Button variant="secondary" size="sm" icon={RefreshCw} onClick={() => loadSummary()}>
              Retry
            </Button>
          </div>
        </Alert>
      ) : !hasAny ? (
        <Card>
          <EmptyState
            icon={Sparkles}
            title="No summary available yet"
            description="Summaries are generated from the real transcript content. Once processing finishes, short, medium, and detailed summaries will appear here."
            actions={
              <Button variant="secondary" icon={RefreshCw} onClick={() => loadSummary()}>
                Check Again
              </Button>
            }
          />
        </Card>
      ) : (
        <>
          {parsed.quality?.warnings?.length > 0 && (
            <Alert variant={parsed.quality.reliable === false ? 'warning' : 'info'} title={parsed.quality.status === 'short' ? 'Short audio summary notice' : 'Transcription notice'}>
              <p>{parsed.quality.warnings[0]}</p>
            </Alert>
          )}

          <Card>
            <CardHeader
              title="Summary View"
              subtitle={
                [
                  SUMMARY_TABS.find((t) => t.key === activeLength)?.hint,
                  parsed.language ? `Language: ${parsed.language}` : '',
                ]
                  .filter(Boolean)
                  .join(' · ')
              }
              action={
                <div className="pv-segmented" role="tablist" aria-label="Summary length">
                  {SUMMARY_TABS.map((tab) => (
                    <button
                      key={tab.key}
                      type="button"
                      role="tab"
                      aria-selected={activeLength === tab.key}
                      className={`pv-segmented__btn ${activeLength === tab.key ? 'pv-segmented__btn--active' : ''}`.trim()}
                      onClick={() => setActiveLength(tab.key)}
                    >
                      {tab.label.replace(' Summary', '')}
                    </button>
                  ))}
                </div>
              }
            />

            {currentText ? (
              <p className="pv-prose">{currentText}</p>
            ) : (
              <Alert variant="info" title="Not generated for this length">
                The backend did not return a {activeLength} summary for this episode.
              </Alert>
            )}
          </Card>

          {parsed.keyPoints.length > 0 && (
            <Card>
              <CardHeader
                title="Key Takeaways"
                action={
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--space-2)' }}>
                    {parsed.provider ? <Badge variant="neutral">{parsed.provider}</Badge> : null}
                    <Badge variant="brand">{parsed.keyPoints.length} points</Badge>
                  </div>
                }
              />
              <ul style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
                {parsed.keyPoints.map((point, index) => (
                  <li key={`${index}-${point.slice(0, 12)}`} className="pv-step">
                    <Badge variant="neutral">{index + 1}</Badge>
                    <p className="text-sm" style={{ color: 'var(--color-ink-secondary)', flex: 1 }}>
                      {point}
                    </p>
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
