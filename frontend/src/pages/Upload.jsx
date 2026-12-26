import { useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  CheckCircle2,
  FileAudio,
  Info,
  Sparkles,
  Trash2,
  Upload as UploadIcon,
} from 'lucide-react';
import { Alert, Badge, Button, Card, CardHeader, FormField } from '../components/index.js';
import { useToast } from '../hooks/useToast.js';
import {
  SUPPORTED_AUDIO_EXTENSIONS,
  TRANSCRIPTION_LANGUAGES,
  startAudioProcessing,
  uploadAudio,
  validateAudioFile,
} from '../services/index.js';
import { WorkspaceHeader } from './workspace/WorkspaceHeader.jsx';
import { formatFileSize, getErrorPresentation } from './workspace/workspaceUtils.js';

export function Upload() {
  const navigate = useNavigate();
  const toast = useToast();
  const fileInputRef = useRef(null);

  const [file, setFile] = useState(null);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [language, setLanguage] = useState('');
  const [autoProcess, setAutoProcess] = useState(true);
  const [isDragging, setIsDragging] = useState(false);
  const [fileError, setFileError] = useState('');
  const [submitError, setSubmitError] = useState(null);
  const [phase, setPhase] = useState('idle'); // idle | uploading | starting

  function handleSelectedFile(candidate) {
    setSubmitError(null);
    const result = validateAudioFile(candidate);
    if (!result.valid) {
      setFile(null);
      setFileError(result.error);
      return;
    }

    setFileError('');
    setFile(candidate);
    if (!title.trim()) {
      const baseName = candidate.name.replace(/\.[^/.]+$/, '').replace(/[_-]+/g, ' ').trim();
      setTitle(baseName);
    }
  }

  function handleDrop(event) {
    event.preventDefault();
    setIsDragging(false);
    const dropped = event.dataTransfer?.files?.[0];
    if (dropped) {
      handleSelectedFile(dropped);
    }
  }

  function clearFile() {
    setFile(null);
    setFileError('');
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setSubmitError(null);

    const validation = validateAudioFile(file);
    if (!validation.valid) {
      setFileError(validation.error);
      return;
    }

    try {
      setPhase('uploading');
      const uploadResult = await uploadAudio({ file, title, description });
      const podcastId = uploadResult.podcastId;

      if (!podcastId) {
        toast.success('Audio uploaded', 'Your file was received by the backend.');
        navigate('/dashboard');
        return;
      }

      if (autoProcess) {
        setPhase('starting');
        try {
          await startAudioProcessing({
            podcastId,
            options: language ? { language } : {},
          });
          toast.success('Upload complete', 'Processing job queued. Tracking live status.');
        } catch (processErr) {
          const info = getErrorPresentation(processErr, 'Unable to start processing.');
          toast.warning(
            'Audio uploaded, processing not started',
            info.message
          );
        }
      } else {
        toast.success('Upload complete', 'Audio saved. Start processing when ready.');
      }

      navigate(`/podcasts/${encodeURIComponent(podcastId)}/processing`);
    } catch (err) {
      setSubmitError(getErrorPresentation(err, 'Audio upload failed.'));
    } finally {
      setPhase('idle');
    }
  }

  const isSubmitting = phase !== 'idle';

  return (
    <div className="pv-ws">
      <WorkspaceHeader
        title="Upload Podcast"
        subtitle="Upload an MP3, WAV, or M4A recording to send it to the backend processing pipeline."
        actions={
          <Link to="/dashboard">
            <Button variant="secondary" size="sm">
              Back to Dashboard
            </Button>
          </Link>
        }
      />

      <div className="pv-ws-grid-sidebar">
        <Card>
          <CardHeader
            title="Episode Audio & Metadata"
            subtitle="Uploads via POST /api/audio/upload (multipart/form-data)"
          />

          <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
            {submitError && (
              <Alert variant={submitError.variant} title={submitError.title}>
                <p>{submitError.message}</p>
                {submitError.errorCode && (
                  <p className="font-mono text-xs" style={{ marginTop: 'var(--space-1)', opacity: 0.85 }}>
                    Code: {submitError.errorCode}
                  </p>
                )}
              </Alert>
            )}

            <div>
              <input
                ref={fileInputRef}
                id="pv-audio-input"
                type="file"
                accept={SUPPORTED_AUDIO_EXTENSIONS.join(',')}
                onChange={(e) => {
                  const chosen = e.target.files?.[0];
                  if (chosen) handleSelectedFile(chosen);
                }}
                className="sr-only"
                disabled={isSubmitting}
              />

              {!file ? (
                <div
                  role="button"
                  tabIndex={0}
                  className={`pv-dropzone ${isDragging ? 'pv-dropzone--active' : ''}`.trim()}
                  onClick={() => fileInputRef.current?.click()}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault();
                      fileInputRef.current?.click();
                    }
                  }}
                  onDragOver={(e) => {
                    e.preventDefault();
                    setIsDragging(true);
                  }}
                  onDragLeave={() => setIsDragging(false)}
                  onDrop={handleDrop}
                  aria-label="Select or drop a podcast audio file"
                >
                  <div className="pv-dropzone__icon" aria-hidden="true">
                    <UploadIcon size={24} />
                  </div>
                  <div className="pv-dropzone__title">Drop your podcast audio here or click to browse</div>
                  <div className="pv-dropzone__hint">
                    Supported formats: MP3, WAV, M4A
                  </div>
                </div>
              ) : (
                <div className="pv-file-pill">
                  <div className="pv-file-pill__meta">
                    <FileAudio size={22} color="var(--color-primary-700)" aria-hidden="true" />
                    <div style={{ minWidth: 0 }}>
                      <div className="pv-file-pill__name" title={file.name}>
                        {file.name}
                      </div>
                      <div className="text-xs text-muted">
                        {formatFileSize(file.size)} · {file.type || 'audio'}
                      </div>
                    </div>
                  </div>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    icon={Trash2}
                    onClick={clearFile}
                    disabled={isSubmitting}
                    aria-label="Remove selected file"
                  >
                    Remove
                  </Button>
                </div>
              )}

              {fileError && (
                <p className="pv-field__error" role="alert" style={{ marginTop: 'var(--space-2)' }}>
                  {fileError}
                </p>
              )}
            </div>

            <FormField
              label="Episode Title"
              id="pv-episode-title"
              placeholder="e.g., Episode 12 — Building Reliable AI Systems"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              disabled={isSubmitting}
              hint="Optional label saved with your episode metadata."
            />

            <div className="pv-field">
              <label htmlFor="pv-episode-description" className="pv-field__label">
                Description (Optional)
              </label>
              <textarea
                id="pv-episode-description"
                className="pv-textarea"
                placeholder="Brief notes about this episode, guests, or topics..."
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                disabled={isSubmitting}
              />
            </div>

            <div className="pv-field">
              <label htmlFor="pv-audio-language" className="pv-field__label">
                Spoken Language
              </label>
              <select
                id="pv-audio-language"
                className="pv-ws-select"
                style={{ maxWidth: '100%' }}
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                disabled={isSubmitting}
              >
                {TRANSCRIPTION_LANGUAGES.map((item) => (
                  <option key={item.code || 'auto'} value={item.code}>
                    {item.label}
                  </option>
                ))}
              </select>
              <p className="pv-field__hint">
                Keep Auto-detect for general use, or choose Telugu/English explicitly if background music confuses language detection.
              </p>
            </div>

            <label
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 'var(--space-2)',
                fontSize: 'var(--text-sm)',
                color: 'var(--color-ink-secondary)',
                cursor: 'pointer',
              }}
            >
              <input
                type="checkbox"
                checked={autoProcess}
                onChange={(e) => setAutoProcess(e.target.checked)}
                disabled={isSubmitting}
              />
              <span>Automatically start AI processing job after upload (POST /api/audio/process)</span>
            </label>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--space-3)' }}>
              <Button
                type="submit"
                variant="primary"
                size="lg"
                icon={UploadIcon}
                loading={isSubmitting}
                disabled={isSubmitting || !file}
              >
                {phase === 'uploading'
                  ? 'Uploading audio...'
                  : phase === 'starting'
                    ? 'Starting processing...'
                    : autoProcess
                      ? 'Upload & Start Processing'
                      : 'Upload Audio'}
              </Button>
            </div>
          </form>
        </Card>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
          <Card>
            <CardHeader title="Supported Pipeline" subtitle="What happens after upload" />
            <div className="pv-steps">
              {[
                {
                  title: '1. Validation & Cloud Storage',
                  desc: 'Backend checks audio format and stores the binary in cloud object storage.',
                },
                {
                  title: '2. Background Transcription',
                  desc: 'Whisper-compatible speech-to-text job produces timestamped transcript text.',
                },
                {
                  title: '3. Insights & Content Generation',
                  desc: 'Generate summaries, topics, chapters, quotes, sentiment predictions, visuals, slides, and quizzes.',
                },
              ].map((step) => (
                <div key={step.title} className="pv-step">
                  <CheckCircle2 size={16} className="pv-step__icon" aria-hidden="true" />
                  <div>
                    <div className="pv-step__title">{step.title}</div>
                    <div className="pv-step__desc">{step.desc}</div>
                  </div>
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <CardHeader title="Quick Format Check" />
            <div className="pv-chip-list" style={{ marginBottom: 'var(--space-4)' }}>
              <Badge variant="brand">.MP3</Badge>
              <Badge variant="brand">.WAV</Badge>
              <Badge variant="brand">.M4A</Badge>
            </div>
            <Alert variant="info" title="No fake processing">
              <span className="text-xs">
                <Info size={12} style={{ display: 'inline', verticalAlign: '-2px', marginRight: 4 }} />
                If cloud storage or AI credentials are not configured on the backend, you will see a clear error/setup message instead of mock results.
              </span>
            </Alert>
            <div style={{ marginTop: 'var(--space-4)' }}>
              <Link to="/exports" className="text-xs" style={{ display: 'inline-flex', alignItems: 'center', gap: 4, color: 'var(--color-primary-600)', fontWeight: 600 }}>
                <Sparkles size={13} aria-hidden="true" />
                View generated assets in Export Center
                <ArrowRight size={13} aria-hidden="true" />
              </Link>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
