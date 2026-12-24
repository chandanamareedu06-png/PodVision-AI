import { useState } from 'react';
import { Download, Image as ImageIcon, LayoutTemplate, Sparkles } from 'lucide-react';
import { Alert, Badge, Button, Card, CardHeader, EmptyState } from '../components/index.js';
import { useToast } from '../hooks/useToast.js';
import { downloadAsset, generateHighlights, generatePoster } from '../services/index.js';
import {
  EpisodeSelectionEmptyState,
  WorkspaceHeader,
  useActivePodcast,
} from './workspace/WorkspaceHeader.jsx';
import { getErrorPresentation, normalizeAssets } from './workspace/workspaceUtils.js';

export function VisualStudio() {
  const toast = useToast();
  const podcastState = useActivePodcast();
  const { podcastId } = podcastState;

  const [highlights, setHighlights] = useState([]);
  const [posters, setPosters] = useState([]);
  const [theme, setTheme] = useState('midnight');
  const [aspect, setAspect] = useState('square');
  const [maxCards, setMaxCards] = useState(3);
  const [hostLabel, setHostLabel] = useState('');
  const [posterSubtitle, setPosterSubtitle] = useState('');
  const [isGeneratingHighlights, setIsGeneratingHighlights] = useState(false);
  const [isGeneratingPoster, setIsGeneratingPoster] = useState(false);
  const [downloadingId, setDownloadingId] = useState('');
  const [error, setError] = useState(null);

  async function handleGenerateHighlights() {
    if (!podcastId) return;
    setIsGeneratingHighlights(true);
    setError(null);
    try {
      const result = await generateHighlights({
        podcastId,
        options: { theme, aspect, max_cards: Number(maxCards) || 3 },
      });
      const items = normalizeAssets(result.data, 'highlight');
      setHighlights(items);
      toast.success('Highlights generated', result.message || `${items.length} card(s) returned.`);
    } catch (err) {
      setError(getErrorPresentation(err, 'Unable to generate highlight cards.'));
    } finally {
      setIsGeneratingHighlights(false);
    }
  }

  async function handleGeneratePoster() {
    if (!podcastId) return;
    setIsGeneratingPoster(true);
    setError(null);
    try {
      const result = await generatePoster({
        podcastId,
        options: {
          theme,
          aspect,
          host_label: hostLabel.trim(),
          subtitle: posterSubtitle.trim(),
        },
      });
      const items = normalizeAssets(result.data, 'poster');
      setPosters(items);
      toast.success('Poster generated', result.message || `${items.length} poster(s) returned.`);
    } catch (err) {
      setError(getErrorPresentation(err, 'Unable to generate podcast poster.'));
    } finally {
      setIsGeneratingPoster(false);
    }
  }

  async function handleDownload(asset) {
    if (!asset?.id) return;
    setDownloadingId(asset.id);
    try {
      const res = await downloadAsset(asset.id, { fallbackFilename: asset.title || 'visual.png' });
      toast.success('Download started', res.filename);
    } catch (err) {
      const info = getErrorPresentation(err, 'Download failed.');
      toast.error(info.title, info.message);
    } finally {
      setDownloadingId('');
    }
  }

  const allVisuals = [...posters, ...highlights];

  return (
    <div className="pv-ws">
      <WorkspaceHeader
        title="Visual Studio"
        subtitle="Generate visual highlight cards and a podcast poster from your real episode content."
        activeModule="visual-studio"
        podcastState={podcastState}
        showEpisodeSelector
        showModuleNav={Boolean(podcastId)}
      />

      {!podcastId ? (
        <EpisodeSelectionEmptyState podcastState={podcastState} />
      ) : (
        <>
          <Card>
            <CardHeader title="Visual Style Options" subtitle="Passed to both highlight cards and poster generators" />
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--space-4)', alignItems: 'flex-end' }}>
              <div className="pv-field" style={{ minWidth: 160 }}>
                <label htmlFor="pv-visual-theme" className="pv-field__label">Theme</label>
                <select id="pv-visual-theme" className="pv-ws-select" value={theme} onChange={(e) => setTheme(e.target.value)}>
                  <option value="midnight">Midnight</option>
                  <option value="indigo">Indigo</option>
                  <option value="sunset">Sunset</option>
                  <option value="emerald">Emerald</option>
                </select>
              </div>
              <div className="pv-field" style={{ minWidth: 160 }}>
                <label htmlFor="pv-visual-aspect" className="pv-field__label">Aspect Ratio</label>
                <select id="pv-visual-aspect" className="pv-ws-select" value={aspect} onChange={(e) => setAspect(e.target.value)}>
                  <option value="square">Square (1:1)</option>
                  <option value="landscape">Landscape (16:9)</option>
                  <option value="portrait">Portrait (4:5)</option>
                </select>
              </div>
              <div className="pv-field" style={{ width: 120 }}>
                <label htmlFor="pv-max-cards" className="pv-field__label">Max Cards</label>
                <input
                  id="pv-max-cards"
                  type="number"
                  min={1}
                  max={10}
                  className="pv-input"
                  value={maxCards}
                  onChange={(e) => setMaxCards(e.target.value)}
                />
              </div>
              <div className="pv-field" style={{ flex: 1, minWidth: 180 }}>
                <label htmlFor="pv-host-label" className="pv-field__label">Host Label (Poster)</label>
                <input
                  id="pv-host-label"
                  type="text"
                  className="pv-input"
                  placeholder="Optional host name"
                  value={hostLabel}
                  onChange={(e) => setHostLabel(e.target.value)}
                />
              </div>
              <div className="pv-field" style={{ flex: 1, minWidth: 180 }}>
                <label htmlFor="pv-poster-subtitle" className="pv-field__label">Subtitle (Poster)</label>
                <input
                  id="pv-poster-subtitle"
                  type="text"
                  className="pv-input"
                  placeholder="Optional subtitle"
                  value={posterSubtitle}
                  onChange={(e) => setPosterSubtitle(e.target.value)}
                />
              </div>
            </div>
          </Card>

          <div className="pv-ws-grid-2">
            <Card>
              <CardHeader
                title="Highlight Cards"
                subtitle="POST /api/generate/highlights"
              />
              <p className="text-sm text-muted" style={{ marginBottom: 'var(--space-4)' }}>
                Creates shareable visual quote/insight cards generated by the backend Pillow/AI pipeline.
              </p>
              <Button
                variant="primary"
                icon={Sparkles}
                loading={isGeneratingHighlights}
                disabled={isGeneratingHighlights}
                onClick={handleGenerateHighlights}
              >
                Generate Highlight Cards
              </Button>
            </Card>

            <Card>
              <CardHeader
                title="Podcast Poster"
                subtitle="POST /api/generate/poster"
              />
              <p className="text-sm text-muted" style={{ marginBottom: 'var(--space-4)' }}>
                Creates a promotional episode poster stored in cloud object storage and returned as a downloadable asset.
              </p>
              <Button
                variant="primary"
                icon={LayoutTemplate}
                loading={isGeneratingPoster}
                disabled={isGeneratingPoster}
                onClick={handleGeneratePoster}
              >
                Generate Podcast Poster
              </Button>
            </Card>
          </div>

          {error && (
            <Alert variant={error.variant} title={error.title}>
              {error.message}
            </Alert>
          )}

          {allVisuals.length === 0 ? (
            <Card>
              <EmptyState
                icon={ImageIcon}
                title="No visuals generated in this session yet"
                description="Choose an action above to request highlight cards or a podcast poster from the backend API. Assets are never faked locally."
              />
            </Card>
          ) : (
            <div className="pv-asset-grid">
              {allVisuals.map((asset, index) => (
                <Card key={asset.id || `${asset.title}-${index}`} padding="none" className="pv-asset-card">
                  <div className="pv-asset-card__preview">
                    {asset.url ? (
                      <img src={asset.url} alt={asset.title} />
                    ) : (
                      <ImageIcon size={34} aria-hidden="true" />
                    )}
                  </div>
                  <div className="pv-asset-card__body">
                    <Badge variant="brand">{asset.type}</Badge>
                    <div className="pv-asset-card__title">{asset.title}</div>
                    <div className="pv-asset-card__footer">
                      {asset.id ? (
                        <Button
                          variant="primary"
                          size="sm"
                          icon={Download}
                          loading={downloadingId === asset.id}
                          onClick={() => handleDownload(asset)}
                        >
                          Download
                        </Button>
                      ) : asset.url ? (
                        <a href={asset.url} target="_blank" rel="noreferrer">
                          <Button variant="secondary" size="sm" icon={Download}>
                            Open Image
                          </Button>
                        </a>
                      ) : null}
                    </div>
                  </div>
                </Card>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
