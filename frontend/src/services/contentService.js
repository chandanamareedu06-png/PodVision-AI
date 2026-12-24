import { API_BASE_URL, ApiError, apiRequest, getAuthToken } from './apiClient.js';
import { triggerBlobDownload } from './downloadService.js';

function encodeId(podcastId) {
  return encodeURIComponent(String(podcastId || '').trim());
}

function requirePodcastId(podcastId) {
  const id = String(podcastId || '').trim();
  if (!id) {
    throw new Error('A valid podcast ID is required.');
  }
  return id;
}

function extractResult(response) {
  return {
    data: response?.data ?? response ?? null,
    message: response?.message || '',
  };
}

/**
 * Fetches podcast transcript from GET /api/transcript/<podcast_id>.
 */
export async function fetchTranscript(podcastId, { signal } = {}) {
  const id = requirePodcastId(podcastId);
  const response = await apiRequest(`/api/transcript/${encodeId(id)}`, {
    method: 'GET',
    signal,
  });
  return extractResult(response);
}

/**
 * Fetches short, medium, and detailed summaries from GET /api/summary/<podcast_id>.
 */
export async function fetchSummary(podcastId, { signal } = {}) {
  const id = requirePodcastId(podcastId);
  const response = await apiRequest(`/api/summary/${encodeId(id)}`, {
    method: 'GET',
    signal,
  });
  return extractResult(response);
}

/**
 * Fetches topics, subtopics, and combined insights from GET /api/insights/<podcast_id>.
 */
export async function fetchInsights(podcastId, { signal } = {}) {
  const id = requirePodcastId(podcastId);
  const response = await apiRequest(`/api/insights/${encodeId(id)}`, {
    method: 'GET',
    signal,
  });
  return extractResult(response);
}

/**
 * Fetches chapter markers and timestamps from GET /api/chapters/<podcast_id>.
 */
export async function fetchChapters(podcastId, { signal } = {}) {
  const id = requirePodcastId(podcastId);
  const response = await apiRequest(`/api/chapters/${encodeId(id)}`, {
    method: 'GET',
    signal,
  });
  return extractResult(response);
}

/**
 * Fetches extracted quotes from GET /api/quotes/<podcast_id>.
 */
export async function fetchQuotes(podcastId, { signal } = {}) {
  const id = requirePodcastId(podcastId);
  const response = await apiRequest(`/api/quotes/${encodeId(id)}`, {
    method: 'GET',
    signal,
  });
  return extractResult(response);
}

/**
 * Fetches sentiment model predictions from GET /api/sentiment/<podcast_id>.
 */
export async function fetchSentiment(podcastId, { signal } = {}) {
  const id = requirePodcastId(podcastId);
  const response = await apiRequest(`/api/sentiment/${encodeId(id)}`, {
    method: 'GET',
    signal,
  });
  return extractResult(response);
}

/**
 * Exports a transcript directly from GET /api/transcript/<podcast_id>?format=srt|vtt|txt.
 */
export async function downloadTranscriptExport(podcastId, format = 'txt', { fallbackFilename, signal } = {}) {
  const id = requirePodcastId(podcastId);
  const normalizedFormat = String(format || 'txt').toLowerCase();
  if (!['srt', 'vtt', 'txt'].includes(normalizedFormat)) {
    throw new Error(`Unsupported transcript export format: ${format}`);
  }

  const base = API_BASE_URL.endsWith('/api')
    ? `${API_BASE_URL}/transcript/${encodeId(id)}?format=${normalizedFormat}`
    : `${API_BASE_URL}/api/transcript/${encodeId(id)}?format=${normalizedFormat}`;

  const headers = {};
  const token = getAuthToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(base, { method: 'GET', headers, signal });
  } catch (err) {
    if (err?.name === 'AbortError') throw err;
    throw new ApiError(
      `Unable to reach the backend API at ${API_BASE_URL}. Confirm the Flask server is running and CORS allows this origin.`,
      { status: 0, errorCode: 'NETWORK_ERROR', details: err }
    );
  }

  if (!response.ok) {
    let payload = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }
    throw new ApiError(
      payload?.message || `Transcript export failed with status ${response.status}.`,
      { status: response.status, errorCode: payload?.error_code || 'EXPORT_FAILED', details: payload }
    );
  }

  const blob = await response.blob();
  const filename = fallbackFilename || `transcript-${id}.${normalizedFormat}`;
  triggerBlobDownload(blob, filename);
  return { filename, format: normalizedFormat };
}
