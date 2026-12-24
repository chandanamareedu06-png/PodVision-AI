import { useState } from 'react';
import { Copy, Share2, Sparkles } from 'lucide-react';
import { Alert, Badge, Button, Card, CardHeader, EmptyState } from '../components/index.js';
import { useToast } from '../hooks/useToast.js';
import { generateCaptions } from '../services/index.js';
import {
  EpisodeSelectionEmptyState,
  WorkspaceHeader,
  useActivePodcast,
} from './workspace/WorkspaceHeader.jsx';
import { copyToClipboard, getErrorPresentation } from './workspace/workspaceUtils.js';

function normalizeCaptions(data) {
  if (!data) return [];
  if (typeof data === 'string') {
    return [{ platform: 'General', text: data, hashtags: [] }];
  }

  const list = Array.isArray(data.captions)
    ? data.captions
    : Array.isArray(data.posts)
      ? data.posts
      : Array.isArray(data)
        ? data
        : null;

  if (list) {
    return list
      .map((item, idx) => {
        if (typeof item === 'string') {
          return { platform: `Caption ${idx + 1}`, text: item, hashtags: [] };
        }
        return {
          platform: item.platform || item.channel || `Caption ${idx + 1}`,
          text: String(item.text || item.caption || item.content || '').trim(),
          hashtags: Array.isArray(item.hashtags) ? item.hashtags : [],
        };
      })
      .filter((item) => item.text);
  }

  if (data.captions && typeof data.captions === 'object') {
    return Object.entries(data.captions)
      .filter(([, value]) => value)
      .map(([platform, value]) => ({
        platform,
        text: typeof value === 'string' ? value : String(value?.text || value?.caption || ''),
        hashtags: Array.isArray(value?.hashtags) ? value.hashtags : [],
      }))
      .filter((item) => item.text);
  }

  return Object.entries(data)
    .filter(([key, value]) => typeof value === 'string' && !['podcast_id', 'message', 'status'].includes(key))
    .map(([platform, text]) => ({ platform, text, hashtags: [] }));
}

export function SocialMedia() {
  const toast = useToast();
  const podcastState = useActivePodcast();
  const { podcastId } = podcastState;

  const [tone, setTone] = useState('engaging');
  const [platforms, setPlatforms] = useState(['linkedin', 'twitter', 'instagram']);
  const [captions, setCaptions] = useState([]);
  const [isGenerating, setIsGenerating] = useState(false);
  const [error, setError] = useState(null);

  function togglePlatform(name) {
    setPlatforms((prev) =>
      prev.includes(name) ? prev.filter((item) => item !== name) : [...prev, name]
    );
  }

  async function handleGenerate() {
    if (!podcastId) return;
    setIsGenerating(true);
    setError(null);
    try {
      const result = await generateCaptions({
        podcastId,
        options: {
          tone,
          ...(platforms.length > 0 ? { platforms } : {}),
        },
      });
      const parsed = normalizeCaptions(result.data);
      setCaptions(parsed);
      toast.success('Captions generated', `${parsed.length} caption(s) ready to copy.`);
    } catch (err) {
      setError(getErrorPresentation(err, 'Unable to generate social media captions.'));
    } finally {
      setIsGenerating(false);
    }
  }

  async function handleCopy(item) {
    const content = [item.text, item.hashtags.join(' ')].filter(Boolean).join('\n\n');
    try {
      await copyToClipboard(content);
      toast.success('Copied', `${item.platform} caption copied.`);
    } catch {
      toast.error('Copy failed', 'Your browser blocked clipboard access.');
    }
  }

  return (
    <div className="pv-ws">
      <WorkspaceHeader
        title="Social Media Captions"
        subtitle="Generate platform-ready promotional captions via POST /api/generate/captions."
        activeModule="social-media"
        podcastState={podcastState}
        showEpisodeSelector
        showModuleNav={Boolean(podcastId)}
      />

      {!podcastId ? (
        <EpisodeSelectionEmptyState podcastState={podcastState} />
      ) : (
        <>
          <Card>
            <CardHeader
              title="Caption Generator"
              subtitle="Choose a preferred tone and request captions from the backend LLM service."
            />
            <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--space-3)' }}>
                {['linkedin', 'twitter', 'instagram', 'youtube'].map((name) => (
                  <label
                    key={name}
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: 'var(--space-2)',
                      fontSize: 'var(--text-sm)',
                      color: 'var(--color-ink-secondary)',
                      cursor: 'pointer',
                    }}
                  >
                    <input
                      type="checkbox"
                      checked={platforms.includes(name)}
                      onChange={() => togglePlatform(name)}
                    />
                    <span style={{ textTransform: 'capitalize' }}>{name}</span>
                  </label>
                ))}
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: 'var(--space-4)' }}>
                <div className="pv-segmented" role="group" aria-label="Caption tone">
                  {['engaging', 'professional', 'conversational', 'punchy'].map((option) => (
                    <button
                      key={option}
                      type="button"
                      className={`pv-segmented__btn ${tone === option ? 'pv-segmented__btn--active' : ''}`.trim()}
                      onClick={() => setTone(option)}
                    >
                      {option.charAt(0).toUpperCase() + option.slice(1)}
                    </button>
                  ))}
                </div>
                <Button
                  variant="primary"
                  icon={Sparkles}
                  loading={isGenerating}
                  onClick={handleGenerate}
                >
                  Generate Captions
                </Button>
              </div>
            </div>
          </Card>

          {error && (
            <Alert variant={error.variant} title={error.title}>
              {error.message}
            </Alert>
          )}

          {captions.length === 0 ? (
            <Card>
              <EmptyState
                icon={Share2}
                title="No captions generated yet"
                description="Click Generate Captions above to create social posts from your episode transcript and summary."
              />
            </Card>
          ) : (
            <div className="pv-ws-grid-2">
              {captions.map((item, idx) => (
                <Card key={`${item.platform}-${idx}`} className="pv-caption-card">
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 'var(--space-3)' }}>
                    <Badge variant="brand">{item.platform}</Badge>
                    <Button variant="secondary" size="sm" icon={Copy} onClick={() => handleCopy(item)}>
                      Copy
                    </Button>
                  </div>
                  <div className="pv-caption-card__text">{item.text}</div>
                  {item.hashtags.length > 0 && (
                    <div className="pv-chip-list">
                      {item.hashtags.map((tag) => (
                        <span key={tag} className="pv-chip">
                          {tag.startsWith('#') ? tag : `#${tag}`}
                        </span>
                      ))}
                    </div>
                  )}
                </Card>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
