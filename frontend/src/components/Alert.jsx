import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from 'lucide-react';

const ALERT_ICONS = {
  info: Info,
  success: CheckCircle2,
  warning: AlertTriangle,
  error: AlertCircle,
};

export function Alert({
  variant = 'info',
  title,
  children,
  onDismiss,
  className = '',
}) {
  const Icon = ALERT_ICONS[variant] || Info;

  return (
    <div
      className={`pv-alert pv-alert--${variant} ${className}`.trim()}
      role={variant === 'error' ? 'alert' : 'status'}
    >
      <Icon size={18} className="pv-alert__icon" aria-hidden="true" />
      <div className="pv-alert__body">
        {title && <div className="pv-alert__title">{title}</div>}
        <div>{children}</div>
      </div>
      {onDismiss && (
        <button
          type="button"
          className="pv-alert__dismiss"
          onClick={onDismiss}
          aria-label="Dismiss alert"
        >
          <X size={16} />
        </button>
      )}
    </div>
  );
}
