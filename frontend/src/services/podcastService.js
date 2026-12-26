import { apiRequest } from './apiClient.js';

function normalizePodcast(item) {
  if (!item || typeof item !== 'object') return null;

  const audioStorage = item.audio_storage || {};
  const audioMeta = item.audio_metadata || {};

  return {
    id: item.id || item._id || item.podcast_id || '',
    title: item.title || item.original_filename || item.filename || 'Untitled podcast',
    filename: item.original_filename || item.filename || '',
    status: String(item.status || 'queued').toLowerCase(),
    stage: item.stage || '',
    progress: typeof item.progress === 'number' ? item.progress : 0,
    duration: item.duration ?? item.duration_seconds ?? null,
    fileSize:
      item.file_size ??
      item.size ??
      audioStorage.size_bytes ??
      audioMeta.size_bytes ??
      null,
    storageProvider: item.storage_provider || audioStorage.provider || null,
    hasStoredAudio:
      typeof item.has_stored_audio === 'boolean'
        ? item.has_stored_audio
        : Boolean(item.audio_url || audioStorage.object_key),
    language: item.language || null,
    transcriptQuality: item.transcript_quality || null,
    reprocessCount: Number(item.reprocess_count || 0),
    availableContent: item.available_content || null,
    aiWarnings: Array.isArray(item.ai_warnings) ? item.ai_warnings : [],
    errorMessage: item.error_message || null,
    errorCode: item.error_code || null,
    completedAt: item.completed_at || null,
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
