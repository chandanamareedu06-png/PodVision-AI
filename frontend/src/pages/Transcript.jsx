import { useCallback, useEffect, useMemo, useState } from 'react';
import { Copy, Download, FileText, RefreshCw, Search } from 'lucide-react';
import { Alert, Badge, Button, Card, CardHeader, EmptyState, FormField, Loader } from '../components/index.js';
import { useToast } from '../hooks/useToast.js';
import { downloadTranscriptExport, fetchTranscript } from '../services/index.js';
import {
  EpisodeSelectionEmptyState,
  WorkspaceHeader,
  useActivePodcast,
} from './workspace/WorkspaceHeader.jsx';
import {
  copyToClipboard,
  formatTimestamp,
  getErrorPresentation,
} from './workspace/workspaceUtils.js';

function parseTranscriptPayload(data) {
  if (!data) {
    return {
      fullText: '',
      segments: [],
      language: '',
      wordCount: null,
      provider: '',
      quality: null,
      diarizationStatus: null,
      diarizationReason: '',
    };
  }

  if (typeof data === 'string') {
    return {
      fullText: data,
      segments: [],
      language: '',
      wordCount: null,
      provider: '',
      quality: null,
      diarizationStatus: null,
      diarizationReason: '',
    };
  }

  const rawSegments = Array.isArray(data.segments)
    ? data.segments
    : Array.isArray(data.utterances)
      ? data.utterances
      : Array.isArray(data.entries)
        ? data.entries
        : [];

  const segments = rawSegments
    .filter((seg) => seg && typeof seg === 'object')
    .map((seg, idx) => ({
      id: seg.id || `${idx}-${seg.start ?? 0}`,
      start: seg.start ?? seg.start_time ?? seg.timestamp ?? null,
      end: seg.end ?? seg.end_time ?? null,
      speaker: seg.speaker || seg.speaker_label || '',
      text: String(seg.text || seg.content || '').trim(),
    }))
    .filter((seg) => seg.text);

  const fullText =
    typeof data.full_text === 'string'
      ? data.full_text
      : typeof data.text === 'string'
        ? data.text
        : typeof data.transcript === 'string'
          ? data.transcript
          : segments.map((s) => `${s.speaker ? `[${s.speaker}] ` : ''}${s.text}`).join('\n\n');

  const hasSpeakers = segments.some((s) => Boolean(s.speaker));
  const diarizationStatus =
    data.diarization_status ||
    (typeof data.diarization_available === 'boolean'
      ? data.diarization_available
        ? 'completed'
        : 'unavailable'
      : hasSpeakers
        ? 'completed'
        : null);

  return {
    fullText: fullText.trim(),
    segments,
    language: data.language || '',
    wordCount: typeof data.word_count === 'number' ? data.word_count : null,
    provider: data.provider || '',
    quality: data.quality || null,
    diarizationStatus,
    diarizationReason: data.diarization_reason || '',
  };
}

export function Transcript() {
  const toast = useToast();
  const podcastState = useActivePodcast();
  const { podcastId } = podcastState;

  const [payload, setPayload] = useState(null);
  const [query, setQuery] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);

  const loadTranscript = useCallback(
    async ({ signal } = {}) => {
      if (!podcastId) return;
      setIsLoading(true);
      setError(null);
      try {
        const result = await fetchTranscript(podcastId, { signal });
        setPayload(result.data);
      } catch (err) {
        if (err?.name === 'AbortError') return;
        setError(getErrorPresentation(err, 'Unable to load transcript.'));
      } finally {
        setIsLoading(false);
      }
    },
    [podcastId]
  );

  useEffect(() => {
    setPayload(null);
    setError(null);
    setQuery('');
    if (!podcastId) return undefined;

    const controller = new AbortController();
    loadTranscript({ signal: controller.signal });
    return () => controller.abort();
  }, [loadTranscript, podcastId]);

  const parsed = useMemo(() => parseTranscriptPayload(payload), [payload]);

  const filteredSegments = useMemo(() => {
    const term = query.trim().toLowerCase();
    if (!term) return parsed.segments;
    return parsed.segments.filter(
      (seg) =>
        seg.text.toLowerCase().includes(term) ||
        seg.speaker.toLowerCase().includes(term)
    );
  }, [parsed.segments, query]);

  async function handleCopy() {
    if (!parsed.fullText) return;
    try {
      await copyToClipboard(parsed.fullText);
      toast.success('Copied', 'Full transcript copied to clipboard.');
    } catch {
      toast.error('Copy failed', 'Your browser blocked clipboard access.');
    }
  }

  async function handleExport(format) {
    if (!podcastId) return;
    const base = (podcastState.activePodcast?.title || podcastId || 'transcript')
      .replace(/[^a-z0-9-_]+/gi, '_')
      .toLowerCase();
    try {
      const res = await downloadTranscriptExport(podcastId, format, {
        fallbackFilename: `${base}.${format}`,
      });
      toast.success('Export ready', `Downloaded ${res.filename}`);
    } catch (err) {
      const info = getErrorPresentation(err, `Unable to export ${format.toUpperCase()} transcript.`);
      toast.error(info.title, info.message);
    }
  }

  return (
    <div className="pv-ws">
      <WorkspaceHeader
        title="Transcript"
        subtitle="Timestamped speech-to-text transcript loaded from GET /api/transcript/:podcastId."
        activeModule="transcript"
        podcastState={podcastState}
        showEpisodeSelector
        showModuleNav={Boolean(podcastId)}
        onSelectRouteBuilder={(id) => `/podcasts/${encodeURIComponent(id)}/transcript`}
        actions={
          podcastId && (
            <>
              <Button variant="secondary" size="sm" icon={RefreshCw} onClick={() => loadTranscript()} loading={isLoading}>
                Refresh
              </Button>
              <Button variant="secondary" size="sm" icon={Copy} onClick={handleCopy} disabled={!parsed.fullText}>
                Copy
              </Button>
              <Button variant="secondary" size="sm" icon={Download} onClick={() => handleExport('srt')} disabled={!parsed.fullText}>
                SRT
              </Button>
              <Button variant="secondary" size="sm" icon={Download} onClick={() => handleExport('vtt')} disabled={!parsed.fullText}>
                VTT
              </Button>
              <Button variant="primary" size="sm" icon={Download} onClick={() => handleExport('txt')} disabled={!parsed.fullText}>
                TXT
              </Button>
            </>
          )
        }
      />

      {!podcastId ? (
        <EpisodeSelectionEmptyState podcastState={podcastState} />
      ) : isLoading ? (
        <Card>
          <Loader label="Loading transcript from backend..." />
        </Card>
      ) : error ? (
        <Alert variant={error.variant} title={error.title}>
          <p style={{ marginBottom: 'var(--space-3)' }}>{error.message}</p>
          <Button variant="secondary" size="sm" icon={RefreshCw} onClick={() => loadTranscript()}>
            Retry
          </Button>
        </Alert>
      ) : !parsed.fullText && parsed.segments.length === 0 ? (
        <Card>
          <EmptyState
            icon={FileText}
            title="No transcript available yet"
            description="Processing may still be running, or the backend has not generated a transcript for this episode."
            actions={
              <Button variant="secondary" icon={RefreshCw} onClick={() => loadTranscript()}>
                Check Again
              </Button>
            }
          />
        </Card>
      ) : (
        <>
          {parsed.quality?.reliable === false && (
            <Alert variant="warning" title="Transcript may be incomplete or unreliable">
              <p>{parsed.quality.reason}</p>
            </Alert>
          )}

          {parsed.quality?.status === 'short' && parsed.quality?.warnings?.length > 0 && (
            <Alert variant="info" title="Short audio notice">
              <p>{parsed.quality.warnings[0]}</p>
            </Alert>
          )}

          {parsed.diarizationStatus === 'unavailable' && (
            <Alert variant="info" title="Speaker diarization unavailable">
              {parsed.diarizationReason ||
                'Speaker labels are optional and not configured on the backend for this transcript. Showing plain timestamped segments.'}
            </Alert>
          )}

          <Card padding="none">
            <div style={{ padding: 'var(--space-5) var(--space-6)', borderBottom: '1px solid var(--color-border)' }}>
              <CardHeader
                title="Transcript Content"
                subtitle={
                  parsed.segments.length > 0
                    ? `${filteredSegments.length} of ${parsed.segments.length} segments${parsed.wordCount !== null ? ` · ${parsed.wordCount} words` : ''}`
                    : parsed.wordCount !== null
                      ? `${parsed.wordCount} words`
                      : 'Full transcript text'
                }
                action={
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--space-2)' }}>
                    {parsed.language ? <Badge variant="brand">Language: {parsed.language}</Badge> : null}
                    {parsed.provider ? <Badge variant="neutral">{parsed.provider}</Badge> : null}
                  </div>
                }
              />
              {parsed.segments.length > 0 && (
                <FormField
                  id="pv-transcript-search"
                  icon={Search}
                  placeholder="Search transcript text or speaker..."
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
              )}
            </div>

            {parsed.segments.length > 0 ? (
              filteredSegments.length === 0 ? (
                <EmptyState
                  icon={Search}
                  title="No matching segments"
                  description={`No transcript segments matched "${query}".`}
                />
              ) : (
                <div className="pv-transcript-list">
                  {filteredSegments.map((segment) => (
                    <div key={segment.id} className="pv-segment">
                      <span className="pv-segment__time">{formatTimestamp(segment.start)}</span>
                      <div>
                        {segment.speaker && (
                          <span className="pv-segment__speaker">{segment.speaker}</span>
                        )}
                        <p className="pv-segment__text">{segment.text}</p>
                      </div>
                    </div>
                  ))}
                </div>
              )
            ) : (
              <div style={{ padding: 'var(--space-6)' }}>
                <p className="pv-prose">{parsed.fullText}</p>
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
