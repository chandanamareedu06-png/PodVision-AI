export function Badge({
  children,
  variant = 'neutral',
  dot = false,
  pulse = false,
  className = '',
}) {
  const classes = [
    'pv-badge',
    `pv-badge--${variant}`,
    pulse ? 'pv-badge--pulse' : '',
    className,
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <span className={classes}>
      {dot && <span className="pv-badge__dot" aria-hidden="true" />}
      {children}
    </span>
  );
}

const STATUS_MAP = {
  queued: { label: 'Queued', variant: 'info', pulse: false },
  pending: { label: 'Queued', variant: 'info', pulse: false },
  uploaded: { label: 'Uploaded', variant: 'brand', pulse: false },
  processing: { label: 'Processing', variant: 'warning', pulse: true },
  completed: { label: 'Completed', variant: 'success', pulse: false },
  failed: { label: 'Failed', variant: 'error', pulse: false },
};

export function StatusBadge({ status }) {
  const key = String(status || 'unknown').toLowerCase();
  const config = STATUS_MAP[key] || {
    label: status ? String(status) : 'Unknown',
    variant: 'neutral',
    pulse: false,
  };

  return (
    <Badge variant={config.variant} dot pulse={config.pulse}>
      {config.label}
    </Badge>
  );
}
