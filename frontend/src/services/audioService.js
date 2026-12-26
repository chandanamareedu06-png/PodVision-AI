import { apiRequest } from './apiClient.js';

export const SUPPORTED_AUDIO_EXTENSIONS = ['.mp3', '.wav', '.m4a'];
export const TRANSCRIPTION_LANGUAGES = [
  { code: '', label: 'Auto-detect language' },
  { code: 'en', label: 'English (en)' },
  { code: 'te', label: 'Telugu (te)' },
  { code: 'hi', label: 'Hindi (hi)' },
  { code: 'ta', label: 'Tamil (ta)' },
  { code: 'kn', label: 'Kannada (kn)' },
  { code: 'ml', label: 'Malayalam (ml)' },
  { code: 'es', label: 'Spanish (es)' },
  { code: 'fr', label: 'French (fr)' },
  { code: 'de', label: 'German (de)' },
];
export const SUPPORTED_AUDIO_MIME_TYPES = [
  'audio/mpeg',
  'audio/mp3',
  'audio/wav',
  'audio/x-wav',
  'audio/wave',
  'audio/mp4',
  'audio/x-m4a',
  'audio/m4a',
];

function extractData(response) {
  return response?.data ?? response ?? {};
}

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

/**
 * Validates that a selected file is a supported podcast audio format (MP3, WAV, M4A).
 * Returns { valid: boolean, error?: string }.
 */
export function validateAudioFile(file) {
  if (!file) {
    return { valid: false, error: 'Please select an audio file to upload.' };
  }

  const name = String(file.name || '').toLowerCase();
  const hasValidExt = SUPPORTED_AUDIO_EXTENSIONS.some((ext) => name.endsWith(ext));
  const mime = String(file.type || '').toLowerCase();
  const hasValidMime = !mime || SUPPORTED_AUDIO_MIME_TYPES.includes(mime);

  if (!hasValidExt && !hasValidMime) {
    return {
      valid: false,
      error: 'Unsupported file type. Please upload an MP3, WAV, or M4A audio file.',
    };
  }

  if (file.size === 0) {
    return { valid: false, error: 'The selected audio file is empty.' };
  }

  return { valid: true };
}

/**
 * Normalizes upload/status responses from backend Members 2 & 3 into a consistent shape.
 */
export function normalizeAudioJob(payload) {
  const data = payload?.data ?? payload ?? {};
  const podcast = data.podcast || data.job || data;

  return {
    podcastId: podcast.podcast_id || podcast.id || podcast._id || data.podcast_id || '',
    jobId: podcast.job_id || data.job_id || null,
    title: podcast.title || podcast.original_filename || podcast.filename || '',
    filename: podcast.original_filename || podcast.filename || '',
    status: String(podcast.status || data.status || 'queued').toLowerCase(),
    progress: typeof podcast.progress === 'number' ? podcast.progress : null,
    stage: podcast.stage || podcast.current_step || data.stage || '',
    error: podcast.error || podcast.error_message || data.error_message || null,
    errorCode: podcast.error_code || data.error_code || null,
    storageProvider: podcast.storage_provider || data.storage_provider || null,
    hasStoredAudio:
      typeof podcast.has_stored_audio === 'boolean'
        ? podcast.has_stored_audio
        : typeof data.has_stored_audio === 'boolean'
          ? data.has_stored_audio
          : null,
    reprocessCount: Number(podcast.reprocess_count ?? data.reprocess_count ?? 0),
    language: podcast.language || data.language || null,
    transcriptQuality: podcast.transcript_quality || data.transcript_quality || null,
    diarizationStatus: podcast.diarization_status || data.diarization_status || null,
    diarizationReason: podcast.diarization_reason || data.diarization_reason || null,
    aiWarnings: Array.isArray(podcast.ai_warnings)
      ? podcast.ai_warnings
      : Array.isArray(data.ai_warnings)
        ? data.ai_warnings
        : [],
    availableContent: podcast.available_content || data.available_content || null,
    duration: podcast.duration ?? podcast.duration_seconds ?? null,
    fileSize:
      podcast.file_size ??
      podcast.size ??
      podcast.audio_metadata?.size_bytes ??
      null,
    audioUrl: podcast.audio_url || podcast.file_url || null,
    createdAt: podcast.created_at || podcast.uploaded_at || null,
    startedAt: podcast.started_at || data.started_at || null,
    completedAt: podcast.completed_at || data.completed_at || null,
    updatedAt: podcast.updated_at || null,
    assets: Array.isArray(data.generated_assets)
      ? data.generated_assets
      : Array.isArray(data.assets)
        ? data.assets
        : Array.isArray(podcast.assets)
          ? podcast.assets
          : [],
    raw: data,
  };
}

/**
 * Uploads an audio file to POST /api/audio/upload using multipart/form-data.
 */
export async function uploadAudio({ file, title, description, signal } = {}) {
  const validation = validateAudioFile(file);
  if (!validation.valid) {
    throw new Error(validation.error);
  }

  const formData = new FormData();
  formData.append('file', file);
  if (title && title.trim()) {
    formData.append('title', title.trim());
  }
  if (description && description.trim()) {
    formData.append('description', description.trim());
  }

  const response = await apiRequest('/api/audio/upload', {
    method: 'POST',
    body: formData,
    signal,
  });

  return {
    ...normalizeAudioJob(response),
    message: response?.message || '',
  };
}

/**
 * Triggers asynchronous processing for an uploaded podcast via POST /api/audio/process.
 */
export async function startAudioProcessing({ podcastId, options = {}, signal } = {}) {
  const id = requirePodcastId(podcastId);
  const response = await apiRequest('/api/audio/process', {
    method: 'POST',
    body: {
      podcast_id: id,
      ...options,
    },
    signal,
  });

  return {
    ...normalizeAudioJob(response),
    message: response?.message || '',
  };
}

/**
 * Re-runs the full AI processing pipeline for an existing podcast using its
 * original audio file stored in persistent storage via POST /api/audio/reprocess/<podcast_id>.
 */
export async function reprocessAudio({ podcastId, options = {}, signal } = {}) {
  const id = requirePodcastId(podcastId);
  const response = await apiRequest(`/api/audio/reprocess/${encodeId(id)}`, {
    method: 'POST',
    body: {
      ...options,
    },
    signal,
  });

  return {
    ...normalizeAudioJob(response),
    message: response?.message || '',
  };
}

/**
 * Fetches current processing status from GET /api/audio/status/<podcast_id>.
 */
export async function fetchAudioStatus(podcastId, { signal } = {}) {
  const id = requirePodcastId(podcastId);
  const response = await apiRequest(`/api/audio/status/${encodeId(id)}`, {
    method: 'GET',
    signal,
  });

  return {
    ...normalizeAudioJob(response),
    message: response?.message || '',
    data: extractData(response),
  };
}

/**
 * Fetches non-secret AI and storage provider status from GET /api/audio/providers.
 */
export async function fetchProviderStatus({ signal } = {}) {
  const response = await apiRequest('/api/audio/providers', {
    method: 'GET',
    signal,
  });

  return {
    data: extractData(response),
    message: response?.message || '',
  };
}
