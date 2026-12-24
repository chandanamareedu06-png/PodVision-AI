import { useCallback, useEffect, useState } from 'react';
import {
  Download,
  FileAudio,
  FileText,
  Image as ImageIcon,
  Presentation,
  RefreshCw,
  Sparkles,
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
} from '../components/index.js';
import { useToast } from '../hooks/useToast.js';
import { downloadAsset, fetchInsights, generateReport } from '../services/index.js';
import {
  EpisodeSelectionEmptyState,
  WorkspaceHeader,
  useActivePodcast,
} from './workspace/WorkspaceHeader.jsx';
import {
  formatDateTime,
  formatFileSize,
  getErrorPresentation,
  normalizeAssets,
} from './workspace/workspaceUtils.js';

function getAssetIcon(type) {
  if (type.includes('image') || type.includes('poster') || type.includes('highlight')) {
    return ImageIcon;
  }
  if (type.includes('slide') || type.includes('pptx') || type.includes('presentation')) {
    return Presentation;
  }
  if (type.includes('audio')) {
    return FileAudio;
  }
  return FileText;
}

export function ExportCenter() {
  const toast = useToast();
  const podcastState = useActivePodcast();
  const { podcastId } = podcastState;

  const [assets, setAssets] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isGeneratingPdf, setIsGeneratingPdf] = useState(false);
  const [downloadingId, setDownloadingId] = useState('');
  const [manualAssetId, setManualAssetId] = useState('');
  const [error, setError] = useState(null);

  const loadAssets = useCallback(
    async ({ signal } = {}) => {
      if (!podcastId) return;
      setIsLoading(true);
      setError(null);
      try {
        const result = await fetchInsights(podcastId, { signal });
        setAssets(normalizeAssets(result.data));
      } catch (err) {
        if (err?.name === 'AbortError') return;
        setError(getErrorPresentation(err, 'Unable to load downloadable assets for this episode.'));
      } finally {
        setIsLoading(false);
      }
    },
    [podcastId]
  );

  async function handleGeneratePdf() {
    if (!podcastId) return;
    setIsGeneratingPdf(true);
    setError(null);
    try {
      const result = await generateReport({ podcastId });
      const created = normalizeAssets(result.data, 'pdf_report');
      if (created.length > 0) {
        setAssets((prev) => [...created, ...prev.filter((a) => !created.some((c) => c.id && c.id === a.id))]);
      }
      toast.success('PDF report generated', result.message || 'Your episode PDF report is ready to download.');
    } catch (err) {
      setError(getErrorPresentation(err, 'Unable to generate PDF report.'));
    } finally {
      setIsGeneratingPdf(false);
    }
  }

  useEffect(() => {
    setAssets([]);
    setError(null);
    if (!podcastId) return undefined;

    const controller = new AbortController();
    loadAssets({ signal: controller.signal });
    return () => controller.abort();
  }, [loadAssets, podcastId]);

  async function handleDownload(assetId, fallbackFilename) {
    if (!assetId) return;
    setDownloadingId(assetId);
    try {
      const result = await downloadAsset(assetId, { fallbackFilename });
      toast.success('Download started', result.filename);
    } catch (err) {
      const info = getErrorPresentation(err, 'Download failed.');
      toast.error(info.title, info.message);
    } finally {
      setDownloadingId('');
    }
  }

  async function handleManualDownload(event) {
    event.preventDefault();
    const trimmed = manualAssetId.trim();
    if (!trimmed) return;
    await handleDownload(trimmed, `podvision-${trimmed}`);
  }

  return (
    <div className="pv-ws">
      <WorkspaceHeader
        title="Export Center"
        subtitle="Download generated highlight cards, posters, PDFs, PPTX decks, and transcripts via GET /api/download/:assetId."
        activeModule="exports"
        podcastState={podcastState}
        showEpisodeSelector
        showModuleNav={Boolean(podcastId)}
        actions={
          podcastId && (
            <>
              <Button variant="secondary" size="sm" icon={RefreshCw} onClick={() => loadAssets()} loading={isLoading}>
                Refresh Assets
              </Button>
              <Button variant="primary" size="sm" icon={Sparkles} onClick={handleGeneratePdf} loading={isGeneratingPdf}>
                Generate PDF Report
              </Button>
            </>
          )
        }
      />

      {!podcastId ? (
        <EpisodeSelectionEmptyState podcastState={podcastState} />
      ) : isLoading ? (
        <Card>
          <Loader label="Checking available assets..." />
        </Card>
      ) : (
        <>
          {error && (
            <Alert variant={error.variant} title={error.title}>
              <p style={{ marginBottom: 'var(--space-3)' }}>{error.message}</p>
              <Button variant="secondary" size="sm" icon={RefreshCw} onClick={() => loadAssets()}>
                Retry
              </Button>
            </Alert>
          )}

          {assets.length === 0 ? (
            <Card>
              <EmptyState
                icon={Download}
                title="No downloadable assets listed yet"
                description="Generate highlight cards, posters, slides, or other exports from the workspace tabs. If your backend returns asset IDs separately, you can also download directly by Asset ID below."
              />
            </Card>
          ) : (
            <div className="pv-asset-grid">
              {assets.map((asset, index) => {
                const Icon = getAssetIcon(asset.type);
                const isImage = Boolean(
                  asset.url &&
                    (asset.type.includes('image') ||
                      asset.type.includes('poster') ||
                      asset.type.includes('highlight'))
                );
                return (
                  <Card key={asset.id || `${asset.title}-${index}`} padding="none" className="pv-asset-card">
                    <div className="pv-asset-card__preview">
                      {isImage ? (
                        <img src={asset.url} alt={asset.title} />
                      ) : (
                        <Icon size={34} aria-hidden="true" />
                      )}
                    </div>
                    <div className="pv-asset-card__body">
                      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 'var(--space-2)' }}>
                        <Badge variant="brand">{asset.type || 'asset'}</Badge>
                        {asset.size ? (
                          <span className="font-mono text-xs text-muted">{formatFileSize(asset.size)}</span>
                        ) : null}
                      </div>
                      <div className="pv-asset-card__title">{asset.title}</div>
                      {asset.createdAt && (
                        <div className="text-xs text-muted">{formatDateTime(asset.createdAt)}</div>
                      )}
                      <div className="pv-asset-card__footer">
                        {asset.id ? (
                          <Button
                            variant="primary"
                            size="sm"
                            icon={Download}
                            loading={downloadingId === asset.id}
                            onClick={() => handleDownload(asset.id, asset.title)}
                          >
                            Download
                          </Button>
                        ) : asset.url ? (
                          <a href={asset.url} target="_blank" rel="noreferrer">
                            <Button variant="secondary" size="sm" icon={Download}>
                              Open File
                            </Button>
                          </a>
                        ) : null}
                      </div>
                    </div>
                  </Card>
                );
              })}
            </div>
          )}

          <Card>
            <CardHeader
              title="Direct Download by Asset ID"
              subtitle="Use this helper to test GET /api/download/:assetId directly during backend integration."
            />
            <form
              onSubmit={handleManualDownload}
              style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'flex-end', gap: 'var(--space-3)' }}
            >
              <div style={{ flex: 1, minWidth: 220 }}>
                <FormField
                  id="pv-manual-asset-id"
                  label="Asset ID"
                  placeholder="Enter MongoDB asset ID returned by a generator"
                  value={manualAssetId}
                  onChange={(e) => setManualAssetId(e.target.value)}
                />
              </div>
              <Button
                type="submit"
                variant="secondary"
                icon={Download}
                loading={Boolean(manualAssetId.trim() && downloadingId === manualAssetId.trim())}
                disabled={!manualAssetId.trim()}
              >
                Download Asset
              </Button>
            </form>
          </Card>
        </>
      )}
    </div>
  );
}
