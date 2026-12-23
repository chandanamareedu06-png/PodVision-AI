export function Loader({ label = 'Loading...', size = 'md', fullScreen = false }) {
  const spinnerSize = size === 'md' ? '' : `pv-spinner--${size}`;

  return (
    <div
      className={`pv-loader ${fullScreen ? 'pv-loader--fullscreen' : ''}`.trim()}
      role="status"
      aria-live="polite"
    >
      <div className={`pv-spinner ${spinnerSize}`.trim()} aria-hidden="true" />
      {label && <span>{label}</span>}
    </div>
  );
}

export function Skeleton({ width = '100%', height = '16px', className = '' }) {
  return (
    <span
      className={`pv-skeleton ${className}`.trim()}
      style={{ display: 'block', width, height }}
      aria-hidden="true"
    />
  );
}
