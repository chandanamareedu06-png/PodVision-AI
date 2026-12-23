import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Layers } from 'lucide-react';
import { Card } from './Card.jsx';
import { Badge } from './Badge.jsx';
import { Button } from './Button.jsx';

/**
 * Temporary placeholder for workspace routes owned by Member 4
 * (Upload, Processing, Transcript, Summary, Insights, Visual Studio,
 * Social Media, Presentation, Quiz, Export Center, and Settings).
 *
 * Replace each route in App.jsx with the real Member 4 page component
 * as those modules are merged into main.
 */
export function WorkspacePlaceholder({
  title,
  description,
  routePath,
  expectedFile,
  owner = 'Member 4 — Podcast Workspace',
}) {
  const params = useParams();
  const resolvedPath = params.podcastId
    ? routePath.replace(':podcastId', params.podcastId)
    : routePath;

  return (
    <Card className="pv-placeholder" elevated>
      <div className="pv-empty__icon" style={{ margin: '0 auto var(--space-4)' }} aria-hidden="true">
        <Layers size={26} />
      </div>
      <Badge variant="brand">Reserved Route</Badge>
      <h1 style={{ fontSize: 'var(--text-2xl)', margin: 'var(--space-3) 0 var(--space-2)' }}>
        {title}
      </h1>
      <p className="text-muted text-sm" style={{ maxWidth: 480, margin: '0 auto' }}>
        {description ||
          `This feature screen is assigned to ${owner}. The navigation slot and protected layout are ready for integration.`}
      </p>
      <div className="pv-placeholder__meta">
        <span>{resolvedPath}</span>
        {expectedFile && <span>→ {expectedFile}</span>}
      </div>
      <div style={{ marginTop: 'var(--space-6)' }}>
        <Link to="/dashboard">
          <Button variant="secondary" icon={ArrowLeft}>
            Back to Dashboard
          </Button>
        </Link>
      </div>
    </Card>
  );
}
