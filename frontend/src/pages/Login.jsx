import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Lock, Mail } from 'lucide-react';
import { Alert, Button, FormField } from '../components/index.js';
import { useAuth } from '../hooks/useAuth.js';
import { useToast } from '../hooks/useToast.js';

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function Login() {
  const { login, sessionError, clearSessionError } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const location = useLocation();

  const registeredEmail = location.state?.registeredEmail || '';
  const redirectTo = location.state?.from?.pathname || '/dashboard';

  const [values, setValues] = useState({
    email: registeredEmail,
    password: '',
  });
  const [fieldErrors, setFieldErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  function handleChange(event) {
    const { name, value } = event.target;
    setValues((prev) => ({ ...prev, [name]: value }));
    if (fieldErrors[name]) {
      setFieldErrors((prev) => ({ ...prev, [name]: '' }));
    }
    if (formError) setFormError('');
    if (sessionError) clearSessionError();
  }

  function validate() {
    const errors = {};
    if (!values.email.trim()) {
      errors.email = 'Please enter your email address.';
    } else if (!EMAIL_PATTERN.test(values.email.trim())) {
      errors.email = 'Please enter a valid email address.';
    }
    if (!values.password) {
      errors.password = 'Please enter your password.';
    }
    return errors;
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const errors = validate();
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    setIsSubmitting(true);
    setFormError('');

    try {
      const result = await login({
        email: values.email,
        password: values.password,
      });

      const name = result.user?.name || result.user?.full_name || 'back';
      toast.success('Signed in', `Welcome ${name}!`);
      navigate(redirectTo, { replace: true });
    } catch (err) {
      setFormError(err?.message || 'Unable to sign in. Please verify your credentials.');
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div>
      <div className="pv-auth-form__header">
        <h1>Welcome back</h1>
        <p>Sign in to access your podcast dashboard and processing history.</p>
      </div>

      <form className="pv-auth-form" onSubmit={handleSubmit} noValidate>
        {registeredEmail && !formError && (
          <Alert variant="success" title="Account ready">
            Your account has been created. Sign in below to continue.
          </Alert>
        )}

        {sessionError && !formError && (
          <Alert variant="warning" onDismiss={clearSessionError}>
            {sessionError}
          </Alert>
        )}

        {formError && (
          <Alert variant="error" title="Sign-in failed" onDismiss={() => setFormError('')}>
            {formError}
          </Alert>
        )}

        <FormField
          label="Email address"
          name="email"
          type="email"
          icon={Mail}
          placeholder="you@example.com"
          autoComplete="email"
          value={values.email}
          onChange={handleChange}
          error={fieldErrors.email}
          disabled={isSubmitting}
          required
        />

        <FormField
          label="Password"
          name="password"
          type="password"
          icon={Lock}
          placeholder="Enter your password"
          autoComplete="current-password"
          value={values.password}
          onChange={handleChange}
          error={fieldErrors.password}
          disabled={isSubmitting}
          required
        />

        <Button
          type="submit"
          variant="primary"
          size="lg"
          fullWidth
          loading={isSubmitting}
          style={{ marginTop: 'var(--space-2)' }}
        >
          {isSubmitting ? 'Signing in...' : 'Sign in'}
        </Button>
      </form>

      <div className="pv-auth-form__footer">
        Don&apos;t have an account yet?{' '}
        <Link to="/register" className="pv-auth-form__link">
          Create one
        </Link>
      </div>
    </div>
  );
}
