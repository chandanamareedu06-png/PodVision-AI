import { useState } from 'react';
import { Download, Presentation as PresentationIcon, Sparkles } from 'lucide-react';
import { Alert, Badge, Button, Card, CardHeader, EmptyState } from '../components/index.js';
import { useToast } from '../hooks/useToast.js';
import { downloadAsset, generateSlides } from '../services/index.js';
import {
  EpisodeSelectionEmptyState,
  WorkspaceHeader,
  useActivePodcast,
} from './workspace/WorkspaceHeader.jsx';
import { formatFileSize, getErrorPresentation, normalizeAssets } from './workspace/workspaceUtils.js';

export function Presentation() {
  const toast = useToast();
  const podcastState = useActivePodcast();
  const { podcastId } = podcastState;

  const [slidesAsset, setSlidesAsset] = useState(null);
  const [slidePreview, setSlidePreview] = useState([]);
  const [slideCount, setSlideCount] = useState(8);
  const [isGenerating, setIsGenerating] = useState(false);
  const [isDownloading, setIsDownloading] = useState(false);
  const [error, setError] = useState(null);

  async function handleGenerate() {
    if (!podcastId) return;
    setIsGenerating(true);
    setError(null);
    try {
      const result = await generateSlides({
        podcastId,
        options: { slide_count: Math.max(3, Math.min(20, Number(slideCount) || 8)) },
      });
      const data = result.data || {};
      const assets = normalizeAssets(data, 'presentation');
      setSlidesAsset(assets[0] || null);
      setSlidePreview(Array.isArray(data.slides) ? data.slides : []);
      toast.success('Presentation generated', result.message || 'PPTX deck is ready.');
    } catch (err) {
      setError(getErrorPresentation(err, 'Unable to generate presentation slides.'));
    } finally {
      setIsGenerating(false);
    }
  }

  async function handleDownload() {
    if (!slidesAsset?.id) return;
    setIsDownloading(true);
    try {
      const res = await downloadAsset(slidesAsset.id, {
        fallbackFilename: slidesAsset.title || 'podvision-presentation.pptx',
      });
      toast.success('Download started', res.filename);
    } catch (err) {
      const info = getErrorPresentation(err, 'PPTX download failed.');
      toast.error(info.title, info.message);
    } finally {
      setIsDownloading(false);
    }
  }

  return (
    <div className="pv-ws">
      <WorkspaceHeader
        title="Presentation Generator"
        subtitle="Generate and download a PowerPoint (PPTX) deck via POST /api/generate/slides."
        activeModule="presentation"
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
              title="Build Slide Deck (.PPTX)"
              subtitle="Uses python-pptx on the backend to convert episode takeaways into slides."
              action={
                <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 'var(--space-3)' }}>
                  <label htmlFor="pv-slide-count" className="text-xs text-muted" style={{ fontWeight: 600 }}>
                    Slides
                  </label>
                  <input
                    id="pv-slide-count"
                    type="number"
                    min={3}
                    max={20}
                    className="pv-input"
                    style={{ width: 76, minHeight: 36 }}
                    value={slideCount}
                    onChange={(e) => setSlideCount(e.target.value)}
                  />
                  <Button
                    variant="primary"
                    icon={Sparkles}
                    loading={isGenerating}
                    onClick={handleGenerate}
                  >
                    Generate Presentation
                  </Button>
                </div>
              }
            />
            {slidesAsset && (
              <div className="pv-file-pill">
                <div className="pv-file-pill__meta">
                  <PresentationIcon size={22} color="var(--color-primary-700)" aria-hidden="true" />
                  <div>
                    <div className="pv-file-pill__name">{slidesAsset.title}</div>
                    <div className="text-xs text-muted">
                      {slidesAsset.format || 'PPTX'}
                      {slidesAsset.size ? ` · ${formatFileSize(slidesAsset.size)}` : ''}
                    </div>
                  </div>
                </div>
                {slidesAsset.id ? (
                  <Button
                    variant="primary"
                    size="sm"
                    icon={Download}
                    loading={isDownloading}
                    onClick={handleDownload}
                  >
                    Download .PPTX
                  </Button>
                ) : slidesAsset.url ? (
                  <a href={slidesAsset.url} target="_blank" rel="noreferrer">
                    <Button variant="secondary" size="sm" icon={Download}>
                      Open File
                    </Button>
                  </a>
                ) : null}
              </div>
            )}
          </Card>

          {error && (
            <Alert variant={error.variant} title={error.title}>
              {error.message}
            </Alert>
          )}

          {!slidesAsset && slidePreview.length === 0 ? (
            <Card>
              <EmptyState
                icon={PresentationIcon}
                title="No presentation generated yet"
                description="Generate a slide deck above to receive a downloadable PPTX file and optional slide outline from the backend."
              />
            </Card>
          ) : slidePreview.length > 0 ? (
            <div className="pv-ws-grid-2">
              {slidePreview.map((slide, idx) => (
                <Card key={slide.id || idx}>
                  <CardHeader
                    title={slide.title || `Slide ${idx + 1}`}
                    action={<Badge variant="brand">Slide {idx + 1}</Badge>}
                  />
                  {Array.isArray(slide.bullets) ? (
                    <ul style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-2)', paddingLeft: 'var(--space-4)', listStyle: 'disc' }}>
                      {slide.bullets.map((bullet, bIdx) => (
                        <li key={bIdx} className="text-sm" style={{ color: 'var(--color-ink-secondary)' }}>
                          {bullet}
                        </li>
                      ))}
                    </ul>
                  ) : slide.content ? (
                    <p className="pv-prose">{slide.content}</p>
                  ) : null}
                </Card>
              ))}
            </div>
          ) : null}
        </>
      )}
    </div>
  );
}
