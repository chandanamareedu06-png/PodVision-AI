import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Lock, Mail, User } from 'lucide-react';
import { Alert, Button, FormField } from '../components/index.js';
import { useAuth } from '../hooks/useAuth.js';
import { useToast } from '../hooks/useToast.js';

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function validateForm({ name, email, password, confirmPassword }) {
  const errors = {};

  if (!name.trim()) {
    errors.name = 'Please enter your full name.';
  } else if (name.trim().length < 2) {
    errors.name = 'Name must be at least 2 characters.';
  }

  if (!email.trim()) {
    errors.email = 'Please enter your email address.';
  } else if (!EMAIL_PATTERN.test(email.trim())) {
    errors.email = 'Please enter a valid email address.';
  }

  if (!password) {
    errors.password = 'Please create a password.';
  } else if (password.length < 8) {
    errors.password = 'Password must be at least 8 characters long.';
  }

  if (!confirmPassword) {
    errors.confirmPassword = 'Please confirm your password.';
  } else if (confirmPassword !== password) {
    errors.confirmPassword = 'Passwords do not match.';
  }

  return errors;
}

export function Register() {
  const { register } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();

  const [values, setValues] = useState({
    name: '',
    email: '',
    password: '',
    confirmPassword: '',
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
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const errors = validateForm(values);
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    setIsSubmitting(true);
    setFormError('');

    try {
      const result = await register({
        name: values.name,
        email: values.email,
        password: values.password,
      });

      if (result.autoAuthenticated) {
        toast.success('Account created', 'Welcome to PodVision AI!');
        navigate('/dashboard', { replace: true });
      } else {
        toast.success('Account created', 'You can now sign in with your new credentials.');
        navigate('/login', {
          replace: true,
          state: { registeredEmail: values.email.trim().toLowerCase() },
        });
      }
    } catch (err) {
      setFormError(err?.message || 'Registration failed. Please check your details and try again.');
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div>
      <div className="pv-auth-form__header">
        <h1>Create your account</h1>
        <p>Start organizing podcasts, transcripts, and visual assets in PodVision AI.</p>
      </div>

      <form className="pv-auth-form" onSubmit={handleSubmit} noValidate>
        {formError && (
          <Alert variant="error" title="Could not create account" onDismiss={() => setFormError('')}>
            {formError}
          </Alert>
        )}

        <FormField
          label="Full name"
          name="name"
          type="text"
          icon={User}
          placeholder="Jane Doe"
          autoComplete="name"
          value={values.name}
          onChange={handleChange}
          error={fieldErrors.name}
          disabled={isSubmitting}
          required
        />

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
          placeholder="At least 8 characters"
          autoComplete="new-password"
          hint="Use 8 or more characters for a stronger password."
          value={values.password}
          onChange={handleChange}
          error={fieldErrors.password}
          disabled={isSubmitting}
          required
        />

        <FormField
          label="Confirm password"
          name="confirmPassword"
          type="password"
          icon={Lock}
          placeholder="Re-enter your password"
          autoComplete="new-password"
          value={values.confirmPassword}
          onChange={handleChange}
          error={fieldErrors.confirmPassword}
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
          {isSubmitting ? 'Creating account...' : 'Create account'}
        </Button>
      </form>

      <div className="pv-auth-form__footer">
        Already have an account?{' '}
        <Link to="/login" className="pv-auth-form__link">
          Sign in
        </Link>
      </div>
    </div>
  );
}
