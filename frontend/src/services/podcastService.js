import { apiRequest } from './apiClient.js';

function normalizePodcast(item) {
  if (!item || typeof item !== 'object') return null;

  return {
    id: item.id || item._id || item.podcast_id || '',
    title: item.title || item.original_filename || item.filename || 'Untitled podcast',
    filename: item.original_filename || item.filename || '',
    status: String(item.status || 'queued').toLowerCase(),
    duration: item.duration ?? item.duration_seconds ?? null,
    fileSize: item.file_size ?? item.size ?? null,
    createdAt: item.created_at || item.uploaded_at || item.createdAt || null,
    updatedAt: item.updated_at || item.updatedAt || null,
    raw: item,
  };
}

/**
 * Fetches the authenticated user's podcast history from GET /api/audio/history.
 */
export async function fetchPodcastHistory({ signal } = {}) {
  const response = await apiRequest('/api/audio/history', {
    method: 'GET',
    signal,
  });

  const data = response?.data ?? response;
  const list = Array.isArray(data)
    ? data
    : Array.isArray(data?.podcasts)
      ? data.podcasts
      : Array.isArray(data?.items)
        ? data.items
        : Array.isArray(data?.history)
          ? data.history
          : [];

  return {
    podcasts: list.map(normalizePodcast).filter(Boolean),
    message: response?.message || '',
  };
}
