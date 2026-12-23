const TOKEN_STORAGE_KEY = 'podvision_auth_token';

const rawBaseUrl = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:5000').trim();
export const API_BASE_URL = rawBaseUrl.replace(/\/+$/, '');

let unauthorizedHandler = null;

export class ApiError extends Error {
  constructor(message, { status = 0, errorCode = 'UNKNOWN_ERROR', details = null } = {}) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.errorCode = errorCode;
    this.details = details;
  }
}

export function getAuthToken() {
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setAuthToken(token) {
  try {
    if (token) {
      window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // Ignore storage failures (e.g., restricted browser context).
  }
}

export function clearAuthToken() {
  setAuthToken(null);
}

export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = handler;
}

function buildUrl(path) {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  // Avoid duplicating /api if VITE_API_BASE_URL already includes it.
  if (API_BASE_URL.endsWith('/api') && normalizedPath.startsWith('/api/')) {
    return `${API_BASE_URL}${normalizedPath.slice(4)}`;
  }
  return `${API_BASE_URL}${normalizedPath}`;
}

/**
 * Shared HTTP client following the PodVision AI API response convention:
 *   Success: { success: true, message: "...", data: {} }
 *   Error:   { success: false, message: "...", error_code: "..." }
 *
 * Member 4 services (audioService, contentService, generationService,
 * downloadService) should import apiRequest from this module.
 */
export async function apiRequest(path, options = {}) {
  const {
    method = 'GET',
    body,
    headers = {},
    auth = true,
    skipUnauthorizedHandler = false,
    signal,
  } = options;

  const isFormData = typeof FormData !== 'undefined' && body instanceof FormData;
  const requestHeaders = {
    Accept: 'application/json',
    ...headers,
  };

  if (body !== undefined && !isFormData && !requestHeaders['Content-Type']) {
    requestHeaders['Content-Type'] = 'application/json';
  }

  if (auth) {
    const token = getAuthToken();
    if (token && !requestHeaders.Authorization) {
      requestHeaders.Authorization = `Bearer ${token}`;
    }
  }

  const fetchOptions = {
    method,
    headers: requestHeaders,
    signal,
  };

  if (body !== undefined) {
    fetchOptions.body = isFormData ? body : JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(buildUrl(path), fetchOptions);
  } catch (err) {
    if (err?.name === 'AbortError') {
      throw err;
    }
    throw new ApiError(
      `Unable to reach the backend API at ${API_BASE_URL}. Confirm the Flask server is running and CORS allows this origin.`,
      { status: 0, errorCode: 'NETWORK_ERROR', details: err }
    );
  }

  let payload = null;
  const contentType = response.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }
  } else {
    const text = await response.text();
    payload = text ? { message: text } : null;
  }

  if (!response.ok || (payload && payload.success === false)) {
    const status = response.status;
    const errorCode =
      payload?.error_code || (status === 401 ? 'UNAUTHORIZED' : status === 404 ? 'NOT_FOUND' : 'REQUEST_FAILED');
    const message =
      payload?.message ||
      (status === 401
        ? 'Your session has expired. Please sign in again.'
        : status >= 500
          ? 'The server encountered an unexpected error. Please try again.'
          : `Request failed with status ${status}.`);

    if (status === 401 && auth && !skipUnauthorizedHandler && typeof unauthorizedHandler === 'function') {
      unauthorizedHandler();
    }

    throw new ApiError(message, { status, errorCode, details: payload });
  }

  return payload;
}
