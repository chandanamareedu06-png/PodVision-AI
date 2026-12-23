import { Link, Outlet } from 'react-router-dom';
import { ArrowLeft, FileText, Image as ImageIcon, ShieldCheck, Sparkles } from 'lucide-react';
import { BrandLogo, Card } from '../components/index.js';

const WAVE_HEIGHTS = [32, 60, 88, 52, 95, 68, 42, 78, 100, 62, 46, 84, 58, 74, 38, 66, 90, 50];

export function AuthLayout({ title, subtitle }) {
  return (
    <div className="pv-auth">
      <aside className="pv-auth__visual" aria-label="About PodVision AI">
        <div>
          <Link to="/" aria-label="PodVision AI home">
            <BrandLogo variant="light" />
          </Link>
        </div>

        <div className="pv-auth__visual-content">
          <h2 className="pv-auth__visual-title">
            {title || 'Turn every episode into a complete content studio.'}
          </h2>
          <p className="pv-auth__visual-text">
            {subtitle ||
              'Upload podcast audio once and manage transcripts, summaries, insights, highlight cards, slides, and quizzes from one secure workspace.'}
          </p>

          <ul className="pv-auth__highlights">
            <li className="pv-auth__highlight">
              <span className="pv-auth__highlight-icon" aria-hidden="true">
                <FileText size={16} />
              </span>
              <span>Timestamped transcripts, chapters, quotes, and multi-length summaries</span>
            </li>
            <li className="pv-auth__highlight">
              <span className="pv-auth__highlight-icon" aria-hidden="true">
                <ImageIcon size={16} />
              </span>
              <span>Visual highlight cards, podcast posters, captions, PPTX decks &amp; quizzes</span>
            </li>
            <li className="pv-auth__highlight">
              <span className="pv-auth__highlight-icon" aria-hidden="true">
                <Sparkles size={16} />
              </span>
              <span>Genuine AI processing states with no fabricated or mock results</span>
            </li>
            <li className="pv-auth__highlight">
              <span className="pv-auth__highlight-icon" aria-hidden="true">
                <ShieldCheck size={16} />
              </span>
              <span>Protected user sessions backed by Flask APIs and MongoDB Atlas</span>
            </li>
          </ul>
        </div>

        <div className="pv-auth__waveform" aria-hidden="true">
          {WAVE_HEIGHTS.map((height, index) => (
            <span
              key={index}
              style={{
                height: `${height}%`,
                animationDelay: `${(index % 6) * 0.18}s`,
              }}
            />
          ))}
        </div>
      </aside>

      <main className="pv-auth__panel">
        <div className="pv-auth__mobile-brand">
          <Link to="/" aria-label="PodVision AI home">
            <BrandLogo />
          </Link>
        </div>

        <Card className="pv-auth__card" elevated>
          <Link to="/" className="pv-auth__back">
            <ArrowLeft size={15} aria-hidden="true" />
            <span>Back to home</span>
          </Link>
          <Outlet />
        </Card>
      </main>
    </div>
  );
}
