import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Download,
  FileAudio,
  FileText,
  Image as ImageIcon,
  Layers,
  Mic,
  Presentation,
  Share2,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { Badge, Button, Card } from '../components/index.js';
import { useAuth } from '../hooks/useAuth.js';

const PREVIEW_BARS = [28, 52, 74, 42, 92, 66, 38, 82, 58, 96, 62, 46, 78, 54, 88, 36, 64, 48, 72, 40];

const FEATURES = [
  {
    icon: FileText,
    title: 'Transcripts & Timestamps',
    description:
      'Speech-to-text transcription powered by Whisper-compatible models with optional speaker diarization when configured.',
  },
  {
    icon: Sparkles,
    title: 'Multi-Length Summaries',
    description:
      'Generate concise, medium, and detailed episode summaries plus structured chapters and notable quotations.',
  },
  {
    icon: BarChart3,
    title: 'Topics & Sentiment Insights',
    description:
      'Extract key topics, subtopics, and clearly labeled model-predicted sentiment estimates across your episode.',
  },
  {
    icon: ImageIcon,
    title: 'Visual Cards & Posters',
    description:
      'Create shareable highlight cards and podcast episode posters generated directly from your processed transcript.',
  },
  {
    icon: Share2,
    title: 'Social Captions & Quizzes',
    description:
      'Draft platform-ready social media captions and knowledge-check quizzes grounded in your actual audio content.',
  },
  {
    icon: Download,
    title: 'Presentations & Exports',
    description:
      'Export slide decks (PPTX), PDF summaries, transcripts, and generated media assets from a unified Export Center.',
  },
];

const WORKFLOW_STEPS = [
  {
    number: '1',
    title: 'Upload Audio',
    description: 'Sign in and upload MP3, WAV, or M4A recordings validated by the backend pipeline.',
  },
  {
    number: '2',
    title: 'Track Processing',
    description: 'Background jobs transcribe and analyze audio while displaying live queued, processing, or failed status.',
  },
  {
    number: '3',
    title: 'Explore Insights',
    description: 'Inspect timestamps, summaries, chapters, topics, quotes, and sentiment predictions in one workspace.',
  },
  {
    number: '4',
    title: 'Generate & Export',
    description: 'Create highlight cards, posters, captions, PPTX slides, and quizzes ready to download and share.',
  },
];

const RELIABILITY_POINTS = [
  {
    icon: CheckCircle2,
    title: 'No Fabricated Results',
    description:
      'When an AI provider or storage credential is unavailable, PodVision AI displays a clear setup message instead of mock output.',
  },
  {
    icon: ShieldCheck,
    title: 'Authenticated & Private',
    description:
      'Token-based authentication protects your routes and isolates podcast history per user account in MongoDB Atlas.',
  },
  {
    icon: Layers,
    title: 'Modular Architecture',
    description:
      'Decoupled React + Vite frontend and Flask + PyMongo backend built for clean deployment on Vercel and Render.',
  },
];

export function Landing() {
  const { isAuthenticated } = useAuth();

  return (
    <>
      {/* Hero Section */}
      <section className="pv-hero">
        <div className="container pv-hero__grid">
          <div>
            <div className="pv-hero__eyebrow">
              <Badge variant="brand" dot>
                Audio-to-Visual Podcast Studio
              </Badge>
            </div>
            <h1 className="pv-hero__title">
              Transform podcast audio into{' '}
              <span className="pv-hero__title-accent">visual content &amp; insights</span>
            </h1>
            <p className="pv-hero__subtitle">
              PodVision AI turns your recorded episodes into timestamped transcripts, structured
              summaries, sentiment insights, highlight cards, social captions, PowerPoint decks,
              and quizzes from one responsive workspace.
            </p>
            <div className="pv-hero__actions">
              {isAuthenticated ? (
                <Link to="/dashboard">
                  <Button variant="primary" size="lg" iconRight={ArrowRight}>
                    Open Dashboard
                  </Button>
                </Link>
              ) : (
                <>
                  <Link to="/register">
                    <Button variant="primary" size="lg" iconRight={ArrowRight}>
                      Create free account
                    </Button>
                  </Link>
                  <Link to="/login">
                    <Button variant="secondary" size="lg">
                      Sign in
                    </Button>
                  </Link>
                </>
              )}
            </div>
            <div className="pv-hero__formats">
              <span>Supported uploads:</span>
              <Badge variant="neutral">MP3</Badge>
              <Badge variant="neutral">WAV</Badge>
              <Badge variant="neutral">M4A</Badge>
            </div>
          </div>

          <div className="pv-studio-preview" aria-label="PodVision AI pipeline overview">
            <div className="pv-studio-preview__top">
              <div className="pv-studio-preview__dots" aria-hidden="true">
                <span />
                <span />
                <span />
              </div>
              <span>Pipeline Preview</span>
            </div>

            <div className="pv-studio-preview__wave-box">
              <div className="pv-studio-preview__play" aria-hidden="true">
                <Mic size={18} />
              </div>
              <div className="pv-studio-preview__bars" aria-hidden="true">
                {PREVIEW_BARS.map((height, idx) => (
                  <span key={idx} style={{ height: `${height}%` }} />
                ))}
              </div>
            </div>

            <div className="pv-studio-preview__outputs">
              <div className="pv-studio-preview__tile">
                <span className="pv-studio-preview__tile-icon" aria-hidden="true">
                  <FileText size={16} />
                </span>
                <div>
                  <div className="pv-studio-preview__tile-title">Transcript</div>
                  <div className="pv-studio-preview__tile-sub">Timestamped text</div>
                </div>
              </div>
              <div className="pv-studio-preview__tile">
                <span className="pv-studio-preview__tile-icon" aria-hidden="true">
                  <Sparkles size={16} />
                </span>
                <div>
                  <div className="pv-studio-preview__tile-title">Summaries</div>
                  <div className="pv-studio-preview__tile-sub">Short to detailed</div>
                </div>
              </div>
              <div className="pv-studio-preview__tile">
                <span className="pv-studio-preview__tile-icon" aria-hidden="true">
                  <ImageIcon size={16} />
                </span>
                <div>
                  <div className="pv-studio-preview__tile-title">Visual Cards</div>
                  <div className="pv-studio-preview__tile-sub">Posters &amp; highlights</div>
                </div>
              </div>
              <div className="pv-studio-preview__tile">
                <span className="pv-studio-preview__tile-icon" aria-hidden="true">
                  <Presentation size={16} />
                </span>
                <div>
                  <div className="pv-studio-preview__tile-title">Slides &amp; Quiz</div>
                  <div className="pv-studio-preview__tile-sub">PPTX &amp; Q&amp;A assets</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section id="features" className="pv-section">
        <div className="container">
          <div className="pv-section__header">
            <Badge variant="brand">Capabilities</Badge>
            <h2 className="pv-section__title">Everything built around your podcast audio</h2>
            <p className="pv-section__subtitle">
              A focused workflow covering speech transcription, content understanding, visual asset
              generation, and downloadable exports.
            </p>
          </div>

          <div className="pv-features-grid">
            {FEATURES.map(({ icon: Icon, title, description }) => (
              <Card key={title} className="pv-feature-card" interactive padding="none">
                <div className="pv-feature-card__icon" aria-hidden="true">
                  <Icon size={21} />
                </div>
                <h3 className="pv-feature-card__title">{title}</h3>
                <p className="pv-feature-card__text">{description}</p>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* Workflow Section */}
      <section id="workflow" className="pv-section pv-section--subtle">
        <div className="container">
          <div className="pv-section__header">
            <Badge variant="brand">Workflow</Badge>
            <h2 className="pv-section__title">From recording to ready-to-share assets</h2>
            <p className="pv-section__subtitle">
              Long-running audio tasks run asynchronously so you can track genuine status updates
              from your dashboard.
            </p>
          </div>

          <div className="pv-steps-grid">
            {WORKFLOW_STEPS.map((step) => (
              <Card key={step.number} className="pv-step-card" padding="none">
                <span className="pv-step-card__num">{step.number}</span>
                <h3>{step.title}</h3>
                <p className="text-sm text-muted" style={{ lineHeight: 1.6 }}>
                  {step.description}
                </p>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* Reliability Section */}
      <section id="reliability" className="pv-section">
        <div className="container">
          <div className="pv-section__header">
            <Badge variant="brand">Built for transparency</Badge>
            <h2 className="pv-section__title">Modular, secure, and honest by design</h2>
            <p className="pv-section__subtitle">
              Every output comes from real configured backend services and stored cloud assets.
            </p>
          </div>

          <div className="pv-trust-grid">
            {RELIABILITY_POINTS.map(({ icon: Icon, title, description }) => (
              <Card key={title} className="pv-trust-item" padding="none">
                <Icon size={22} className="pv-trust-item__icon" aria-hidden="true" />
                <div>
                  <h3 style={{ fontSize: 'var(--text-base)', marginBottom: 'var(--space-1)' }}>
                    {title}
                  </h3>
                  <p className="text-sm text-muted" style={{ lineHeight: 1.6 }}>
                    {description}
                  </p>
                </div>
              </Card>
            ))}
          </div>

          <div className="pv-cta-banner" style={{ marginTop: 'var(--space-16)' }}>
            <h2 className="pv-cta-banner__title">Ready to start your podcast workspace?</h2>
            <p className="pv-cta-banner__text">
              Create your account to access your dashboard, monitor episode processing history, and
              launch the PodVision AI studio.
            </p>
            <div className="pv-cta-banner__actions">
              <Link to={isAuthenticated ? '/dashboard' : '/register'}>
                <Button variant="primary" size="lg" icon={FileAudio}>
                  {isAuthenticated ? 'Go to Dashboard' : 'Get started now'}
                </Button>
              </Link>
              {!isAuthenticated && (
                <Link to="/login">
                  <Button variant="secondary" size="lg" className="pv-cta-banner__secondary">
                    Sign in
                  </Button>
                </Link>
              )}
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
