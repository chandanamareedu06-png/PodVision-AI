import { apiRequest, clearAuthToken, setAuthToken } from './apiClient.js';

function extractAuthPayload(response) {
  const data = response?.data ?? response ?? {};
  const token = data.token || data.access_token || response?.token || null;
  const user = data.user || (data.email || data.id || data._id ? data : null);

  return {
    token,
    user,
    message: response?.message || '',
  };
}

export async function registerUser({ name, email, password }) {
  const response = await apiRequest('/api/auth/register', {
    method: 'POST',
    auth: false,
    body: {
      name: name.trim(),
      email: email.trim().toLowerCase(),
      password,
    },
  });

  const parsed = extractAuthPayload(response);
  if (parsed.token) {
    setAuthToken(parsed.token);
  }
  return parsed;
}

export async function loginUser({ email, password }) {
  const response = await apiRequest('/api/auth/login', {
    method: 'POST',
    auth: false,
    body: {
      email: email.trim().toLowerCase(),
      password,
    },
  });

  const parsed = extractAuthPayload(response);
  if (parsed.token) {
    setAuthToken(parsed.token);
  }
  return parsed;
}

export async function logoutUser() {
  try {
    await apiRequest('/api/auth/logout', {
      method: 'POST',
      skipUnauthorizedHandler: true,
    });
  } finally {
    clearAuthToken();
  }
}

export async function fetchCurrentUser({ signal } = {}) {
  const response = await apiRequest('/api/auth/me', {
    method: 'GET',
    skipUnauthorizedHandler: true,
    signal,
  });

  const data = response?.data ?? response ?? {};
  const user = data.user || data;
  return {
    user,
    message: response?.message || '',
  };
}

export async function checkApiHealth({ signal } = {}) {
  return apiRequest('/api/health', {
    method: 'GET',
    auth: false,
    signal,
  });
}
