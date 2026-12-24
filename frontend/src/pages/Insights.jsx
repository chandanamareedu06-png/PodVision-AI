import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  ArcElement,
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  Legend,
  LinearScale,
  Tooltip,
} from 'chart.js';
import { Bar, Doughnut } from 'react-chartjs-2';
import { BarChart3, Copy, Info, Quote, RefreshCw } from 'lucide-react';
import { Alert, Badge, Button, Card, CardHeader, EmptyState, Loader } from '../components/index.js';
import { useToast } from '../hooks/useToast.js';
import {
  fetchChapters,
  fetchInsights,
  fetchQuotes,
  fetchSentiment,
} from '../services/index.js';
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

ChartJS.register(ArcElement, BarElement, CategoryScale, LinearScale, Tooltip, Legend);

function extractArray(data, keys) {
  if (!data) return [];
  if (Array.isArray(data)) return data;
  for (const key of keys) {
    if (Array.isArray(data[key])) return data[key];
  }
  return [];
}

function normalizeSentiment(data) {
  if (!data || typeof data !== 'object') {
    return {
      overall: '',
      overallScore: null,
      dominantEmotions: [],
      disclaimer: '',
      distribution: [],
      timeline: [],
    };
  }

  const overall = String(
    data.overall_label || data.overall || data.overall_sentiment || data.label || data.dominant || ''
  );
  const overallScore = Number.isFinite(Number(data.overall_score))
    ? Number(data.overall_score)
    : null;
  const dominantEmotions = Array.isArray(data.dominant_emotions)
    ? data.dominant_emotions.map((e) => (typeof e === 'string' ? e : e?.label || e?.name || '')).filter(Boolean)
    : [];
  const disclaimer = String(data.disclaimer || '');

  let distribution = [];
  const rawScores = data.distribution || data.scores || data.breakdown || data.counts || null;
  if (rawScores && typeof rawScores === 'object' && !Array.isArray(rawScores)) {
    distribution = Object.entries(rawScores)
      .filter(([, value]) => Number.isFinite(Number(value)))
      .map(([label, value]) => ({ label, value: Number(value) }));
  } else if (Array.isArray(rawScores)) {
    distribution = rawScores
      .filter((item) => item && Number.isFinite(Number(item.score ?? item.value ?? item.count)))
      .map((item) => ({
        label: String(item.label || item.sentiment || item.name || 'Score'),
        value: Number(item.score ?? item.value ?? item.count),
      }));
  }

  const rawTimeline = extractArray(data, ['segments', 'timeline', 'points', 'series']);
  const timeline = rawTimeline
    .filter((item) => item && typeof item === 'object')
    .map((item, idx) => ({
      label:
        item.timestamp !== undefined
          ? formatTimestamp(item.timestamp)
          : item.start !== undefined
            ? formatTimestamp(item.start)
            : item.label || `#${idx + 1}`,
      score: Number(item.score ?? item.polarity ?? item.compound ?? item.value),
      sentiment: item.label || item.sentiment || '',
    }))
    .filter((item) => Number.isFinite(item.score));

  return { overall, overallScore, dominantEmotions, disclaimer, distribution, timeline };
}

const CHART_PALETTE = ['#10b981', '#64748b', '#ef4444', '#6366f1', '#f59e0b', '#06b6d4'];

export function Insights() {
  const toast = useToast();
  const podcastState = useActivePodcast();
  const { podcastId } = podcastState;

  const [insightsData, setInsightsData] = useState(null);
  const [chaptersData, setChaptersData] = useState(null);
  const [quotesData, setQuotesData] = useState(null);
  const [sentimentData, setSentimentData] = useState(null);
  const [errors, setErrors] = useState([]);
  const [isLoading, setIsLoading] = useState(false);

  const loadAll = useCallback(
    async ({ signal } = {}) => {
      if (!podcastId) return;
      setIsLoading(true);
      setErrors([]);

      const [insRes, chapRes, quoteRes, sentRes] = await Promise.allSettled([
        fetchInsights(podcastId, { signal }),
        fetchChapters(podcastId, { signal }),
        fetchQuotes(podcastId, { signal }),
        fetchSentiment(podcastId, { signal }),
      ]);

      const nextErrors = [];
      const handleResult = (res, label, setter) => {
        if (res.status === 'fulfilled') {
          setter(res.value.data);
        } else if (res.reason?.name !== 'AbortError') {
          nextErrors.push({
            label,
            ...getErrorPresentation(res.reason, `Unable to load ${label.toLowerCase()}.`),
          });
        }
      };

      handleResult(insRes, 'Insights', setInsightsData);
      handleResult(chapRes, 'Chapters', setChaptersData);
      handleResult(quoteRes, 'Quotes', setQuotesData);
      handleResult(sentRes, 'Sentiment', setSentimentData);

      setErrors(nextErrors);
      setIsLoading(false);
    },
    [podcastId]
  );

  useEffect(() => {
    setInsightsData(null);
    setChaptersData(null);
    setQuotesData(null);
    setSentimentData(null);
    setErrors([]);
    if (!podcastId) return undefined;

    const controller = new AbortController();
    loadAll({ signal: controller.signal });
    return () => controller.abort();
  }, [loadAll, podcastId]);

  const topics = useMemo(() => extractArray(insightsData, ['topics', 'main_topics', 'items']), [insightsData]);
  const subtopics = useMemo(() => extractArray(insightsData, ['subtopics', 'keywords', 'themes']), [insightsData]);
  const aiWarnings = useMemo(() => extractArray(insightsData, ['ai_warnings']), [insightsData]);
  const speakers = useMemo(() => extractArray(insightsData, ['speakers']), [insightsData]);
  const chapters = useMemo(() => extractArray(chaptersData, ['chapters', 'items']), [chaptersData]);
  const quotes = useMemo(() => extractArray(quotesData, ['quotes', 'quotations', 'items']), [quotesData]);
  const sentiment = useMemo(() => normalizeSentiment(sentimentData), [sentimentData]);

  const hasAnyData = Boolean(
    topics.length ||
      subtopics.length ||
      chapters.length ||
      quotes.length ||
      sentiment.overall ||
      sentiment.distribution.length ||
      sentiment.timeline.length
  );

  const doughnutData = useMemo(() => {
    if (sentiment.distribution.length === 0) return null;
    return {
      labels: sentiment.distribution.map((item) => item.label),
      datasets: [
        {
          label: 'Predicted score / count',
          data: sentiment.distribution.map((item) => item.value),
          backgroundColor: sentiment.distribution.map((_, idx) => CHART_PALETTE[idx % CHART_PALETTE.length]),
          borderWidth: 1,
          borderColor: '#ffffff',
        },
      ],
    };
  }, [sentiment.distribution]);

  const barData = useMemo(() => {
    if (sentiment.timeline.length === 0) return null;
    return {
      labels: sentiment.timeline.map((item) => item.label),
      datasets: [
        {
          label: 'Sentiment prediction score',
          data: sentiment.timeline.map((item) => item.score),
          backgroundColor: sentiment.timeline.map((item) =>
            item.score > 0.05 ? '#10b981' : item.score < -0.05 ? '#ef4444' : '#6366f1'
          ),
          borderRadius: 6,
        },
      ],
    };
  }, [sentiment.timeline]);

  async function handleCopyQuote(text) {
    try {
      await copyToClipboard(text);
      toast.success('Copied', 'Quote copied to clipboard.');
    } catch {
      toast.error('Copy failed', 'Your browser blocked clipboard access.');
    }
  }

  return (
    <div className="pv-ws">
      <WorkspaceHeader
        title="Insights & Sentiment"
        subtitle="Topics, chapters, quotes, and sentiment model predictions from your backend APIs."
        activeModule="insights"
        podcastState={podcastState}
        showEpisodeSelector
        showModuleNav={Boolean(podcastId)}
        actions={
          podcastId && (
            <Button variant="secondary" size="sm" icon={RefreshCw} onClick={() => loadAll()} loading={isLoading}>
              Refresh Insights
            </Button>
          )
        }
      />

      {!podcastId ? (
        <EpisodeSelectionEmptyState podcastState={podcastState} />
      ) : isLoading ? (
        <Card>
          <Loader label="Loading insights, chapters, quotes, and sentiment..." />
        </Card>
      ) : (
        <>
          <Alert variant="info" title="Sentiment labels are model predictions">
            <span className="text-xs">
              <Info size={12} style={{ display: 'inline', verticalAlign: '-2px', marginRight: 4 }} />
              {sentiment.disclaimer ||
                'Sentiment and emotion charts represent automated estimates returned by the backend AI model, not objective facts.'}
            </span>
          </Alert>

          {aiWarnings.length > 0 && (
            <Alert variant="warning" title="AI pipeline warnings">
              <ul style={{ paddingLeft: 'var(--space-4)', listStyle: 'disc' }}>
                {aiWarnings.map((warning, idx) => (
                  <li key={idx} className="text-xs">{warning}</li>
                ))}
              </ul>
            </Alert>
          )}

          {errors.length > 0 && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
              {errors.map((err) => (
                <Alert key={err.label} variant={err.variant} title={`${err.label}: ${err.title}`}>
                  {err.message}
                </Alert>
              ))}
            </div>
          )}

          {!hasAnyData && errors.length === 0 ? (
            <Card>
              <EmptyState
                icon={BarChart3}
                title="No insights available yet"
                description="Once your backend finishes extracting topics, chapters, quotes, and sentiment predictions for this episode, they will appear here."
              />
            </Card>
          ) : null}

          {(doughnutData || barData || sentiment.overall) && (
            <div className="pv-ws-grid-2">
              <Card>
                <CardHeader
                  title="Sentiment Breakdown"
                  subtitle={
                    sentiment.overallScore !== null
                      ? `Model-predicted distribution · Score: ${sentiment.overallScore}`
                      : 'Model-predicted distribution'
                  }
                  action={sentiment.overall ? <Badge variant="brand">{sentiment.overall}</Badge> : null}
                />
                {sentiment.dominantEmotions.length > 0 && (
                  <div className="pv-chip-list" style={{ marginBottom: 'var(--space-4)' }}>
                    {sentiment.dominantEmotions.map((emotion) => (
                      <span key={emotion} className="pv-chip">
                        {emotion}
                      </span>
                    ))}
                  </div>
                )}
                {doughnutData ? (
                  <div className="pv-chart-box">
                    <Doughnut
                      data={doughnutData}
                      options={{
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: { legend: { position: 'bottom' } },
                      }}
                    />
                  </div>
                ) : (
                  <p className="text-sm text-muted">
                    No distribution breakdown returned by <code>GET /api/sentiment/:podcastId</code>.
                  </p>
                )}
              </Card>

              <Card>
                <CardHeader
                  title="Sentiment Over Segments"
                  subtitle="Model-predicted score per segment/timestamp"
                />
                {barData ? (
                  <div className="pv-chart-box">
                    <Bar
                      data={barData}
                      options={{
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: { legend: { display: false } },
                        scales: {
                          y: { beginAtZero: true },
                        },
                      }}
                    />
                  </div>
                ) : (
                  <p className="text-sm text-muted">
                    No timeline scores returned by <code>GET /api/sentiment/:podcastId</code>.
                  </p>
                )}
              </Card>
            </div>
          )}

          {(topics.length > 0 || subtopics.length > 0 || speakers.length > 0) && (
            <Card>
              <CardHeader
                title="Topics, Subtopics & Speakers"
                subtitle="Loaded from GET /api/insights/:podcastId"
              />
              {speakers.length > 0 && (
                <div style={{ marginBottom: topics.length || subtopics.length ? 'var(--space-4)' : 0 }}>
                  <div className="text-xs text-muted" style={{ fontWeight: 700, marginBottom: 'var(--space-2)' }}>
                    DETECTED SPEAKERS
                  </div>
                  <div className="pv-chip-list">
                    {speakers.map((speaker, idx) => {
                      const label = typeof speaker === 'string' ? speaker : speaker.label || speaker.name || speaker.speaker_id || `Speaker ${idx + 1}`;
                      return (
                        <span key={`${label}-${idx}`} className="pv-chip">
                          {label}
                        </span>
                      );
                    })}
                  </div>
                </div>
              )}
              {topics.length > 0 && (
                <div style={{ marginBottom: subtopics.length ? 'var(--space-4)' : 0 }}>
                  <div className="text-xs text-muted" style={{ fontWeight: 700, marginBottom: 'var(--space-2)' }}>
                    MAIN TOPICS
                  </div>
                  <div className="pv-chip-list">
                    {topics.map((topic, idx) => {
                      const label = typeof topic === 'string' ? topic : topic.name || topic.title || topic.topic || '';
                      return label ? (
                        <span key={`${label}-${idx}`} className="pv-chip pv-chip--brand">
                          {label}
                        </span>
                      ) : null;
                    })}
                  </div>
                </div>
              )}
              {subtopics.length > 0 && (
                <div>
                  <div className="text-xs text-muted" style={{ fontWeight: 700, marginBottom: 'var(--space-2)' }}>
                    SUBTOPICS & KEYWORDS
                  </div>
                  <div className="pv-chip-list">
                    {subtopics.map((item, idx) => {
                      const label = typeof item === 'string' ? item : item.name || item.title || item.keyword || '';
                      return label ? (
                        <span key={`${label}-${idx}`} className="pv-chip">
                          {label}
                        </span>
                      ) : null;
                    })}
                  </div>
                </div>
              )}
            </Card>
          )}

          <div className="pv-ws-grid-2">
            {chapters.length > 0 && (
              <Card>
                <CardHeader
                  title="Chapters"
                  subtitle="Loaded from GET /api/chapters/:podcastId"
                  action={<Badge variant="neutral">{chapters.length}</Badge>}
                />
                <div className="pv-kv-list">
                  {chapters.map((chapter, idx) => (
                    <div key={chapter.id || `${chapter.title}-${idx}`} className="pv-kv-row" style={{ alignItems: 'flex-start' }}>
                      <div style={{ flex: 1 }}>
                        <div className="text-sm" style={{ fontWeight: 600, color: 'var(--color-ink)' }}>
                          {chapter.title || chapter.name || `Chapter ${idx + 1}`}
                        </div>
                        {chapter.summary || chapter.description ? (
                          <div className="text-xs text-muted" style={{ marginTop: 2 }}>
                            {chapter.summary || chapter.description}
                          </div>
                        ) : null}
                      </div>
                      <Badge variant="brand">
                        {formatTimestamp(chapter.start ?? chapter.start_time ?? chapter.timestamp)}
                      </Badge>
                    </div>
                  ))}
                </div>
              </Card>
            )}

            {quotes.length > 0 && (
              <Card>
                <CardHeader
                  title="Notable Quotes"
                  subtitle="Loaded from GET /api/quotes/:podcastId"
                  action={<Badge variant="neutral">{quotes.length}</Badge>}
                />
                <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
                  {quotes.map((quote, idx) => {
                    const text = typeof quote === 'string' ? quote : quote.text || quote.quote || '';
                    if (!text) return null;
                    return (
                      <div key={quote.id || `${idx}-${text.slice(0, 10)}`} className="pv-quote-card">
                        <p className="pv-quote-card__text">
                          <Quote size={13} style={{ display: 'inline', verticalAlign: '-2px', marginRight: 6, color: 'var(--color-primary-500)' }} aria-hidden="true" />
                          {text}
                        </p>
                        <div className="pv-quote-card__meta">
                          <span>
                            {quote.speaker ? `${quote.speaker} · ` : ''}
                            {quote.timestamp !== undefined || quote.start !== undefined
                              ? formatTimestamp(quote.timestamp ?? quote.start)
                              : ''}
                          </span>
                          <Button variant="ghost" size="sm" icon={Copy} onClick={() => handleCopyQuote(text)}>
                            Copy
                          </Button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </Card>
            )}
          </div>
        </>
      )}
    </div>
  );
}
