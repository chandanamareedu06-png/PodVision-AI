import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from 'lucide-react';
import { useToast } from '../hooks/useToast.js';

const TOAST_ICONS = {
  success: CheckCircle2,
  error: AlertCircle,
  warning: AlertTriangle,
  info: Info,
};

export function ToastContainer() {
  const { toasts, removeToast } = useToast();

  if (!toasts.length) return null;

  return (
    <div className="pv-toast-region" aria-live="polite" aria-label="Notifications">
      {toasts.map((toast) => {
        const Icon = TOAST_ICONS[toast.type] || Info;
        return (
          <div
            key={toast.id}
            className={`pv-toast pv-toast--${toast.type}`}
            role={toast.type === 'error' ? 'alert' : 'status'}
          >
            <Icon size={18} className="pv-toast__icon" aria-hidden="true" />
            <div className="pv-toast__content">
              {toast.title && <div className="pv-toast__title">{toast.title}</div>}
              {toast.message && <div className="pv-toast__message">{toast.message}</div>}
            </div>
            <button
              type="button"
              className="pv-toast__close"
              onClick={() => removeToast(toast.id)}
              aria-label="Close notification"
            >
              <X size={15} />
            </button>
          </div>
        );
      })}
    </div>
  );
}
