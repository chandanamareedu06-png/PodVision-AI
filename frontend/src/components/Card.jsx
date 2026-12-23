export function Card({
  children,
  padding = 'default',
  elevated = false,
  interactive = false,
  className = '',
  ...props
}) {
  const paddingClass =
    padding === 'none'
      ? ''
      : padding === 'compact'
        ? 'pv-card--compact'
        : 'pv-card--padded';

  const classes = [
    'pv-card',
    paddingClass,
    elevated ? 'pv-card--elevated' : '',
    interactive ? 'pv-card--interactive' : '',
    className,
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <div className={classes} {...props}>
      {children}
    </div>
  );
}

export function CardHeader({ title, subtitle, action, className = '' }) {
  return (
    <div className={`pv-card__header ${className}`.trim()}>
      <div>
        <h2 className="pv-card__title">{title}</h2>
        {subtitle && <p className="pv-card__subtitle">{subtitle}</p>}
      </div>
      {action && <div>{action}</div>}
    </div>
  );
}
