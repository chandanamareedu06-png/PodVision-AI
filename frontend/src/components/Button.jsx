export function Button({
  children,
  type = 'button',
  variant = 'primary',
  size = 'md',
  fullWidth = false,
  loading = false,
  disabled = false,
  icon: Icon,
  iconRight: IconRight,
  className = '',
  ...props
}) {
  const classes = [
    'pv-btn',
    `pv-btn--${variant}`,
    size !== 'md' ? `pv-btn--${size}` : '',
    fullWidth ? 'pv-btn--full' : '',
    className,
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <button
      type={type}
      className={classes}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...props}
    >
      {loading ? (
        <span className="pv-btn__spinner" aria-hidden="true" />
      ) : (
        Icon && <Icon size={size === 'sm' ? 14 : 16} aria-hidden="true" />
      )}
      <span>{children}</span>
      {!loading && IconRight && <IconRight size={size === 'sm' ? 14 : 16} aria-hidden="true" />}
    </button>
  );
}
