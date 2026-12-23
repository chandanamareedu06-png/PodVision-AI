import { useId, useState } from 'react';
import { Eye, EyeOff } from 'lucide-react';

export function FormField({
  label,
  id,
  type = 'text',
  icon: Icon,
  hint,
  error,
  className = '',
  ...inputProps
}) {
  const generatedId = useId();
  const fieldId = id || generatedId;
  const [showPassword, setShowPassword] = useState(false);

  const isPassword = type === 'password';
  const resolvedType = isPassword && showPassword ? 'text' : type;
  const describedBy = [
    error ? `${fieldId}-error` : null,
    hint && !error ? `${fieldId}-hint` : null,
  ]
    .filter(Boolean)
    .join(' ');

  const inputClasses = [
    'pv-input',
    Icon ? 'pv-input--with-icon' : '',
    isPassword ? 'pv-input--with-action' : '',
    error ? 'pv-input--error' : '',
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <div className={`pv-field ${className}`.trim()}>
      {label && (
        <label htmlFor={fieldId} className="pv-field__label">
          {label}
        </label>
      )}
      <div className="pv-field__control">
        {Icon && (
          <span className="pv-field__icon" aria-hidden="true">
            <Icon size={16} />
          </span>
        )}
        <input
          id={fieldId}
          type={resolvedType}
          className={inputClasses}
          aria-invalid={Boolean(error) || undefined}
          aria-describedby={describedBy || undefined}
          {...inputProps}
        />
        {isPassword && (
          <button
            type="button"
            className="pv-field__toggle"
            onClick={() => setShowPassword((prev) => !prev)}
            aria-label={showPassword ? 'Hide password' : 'Show password'}
          >
            {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
          </button>
        )}
      </div>
      {error && (
        <p id={`${fieldId}-error`} className="pv-field__error" role="alert">
          {error}
        </p>
      )}
      {!error && hint && (
        <p id={`${fieldId}-hint`} className="pv-field__hint">
          {hint}
        </p>
      )}
    </div>
  );
}
