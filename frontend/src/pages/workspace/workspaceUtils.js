export function formatDuration(value) {
  if (value === null || value === undefined || value === '') return '—';
  if (typeof value === 'string' && value.includes(':')) return value;
  const totalSeconds = Number(value);
  if (!Number.isFinite(totalSeconds) || totalSeconds < 0) return '—';

  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = Math.floor(totalSeconds % 60);

  if (hours > 0) {
    return `${hours}:${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
  }
  return `${minutes}:${String(seconds).padStart(2, '0')}`;
}

export function formatTimestamp(value) {
  if (value === null || value === undefined || value === '') return '0:00';
  if (typeof value === 'string' && value.includes(':')) return value;
  const num = Number(value);
  if (!Number.isFinite(num) || num < 0) return '0:00';
  return formatDuration(num);
}

export function formatFileSize(bytes) {
  const num = Number(bytes);
  if (!Number.isFinite(num) || num <= 0) return '—';
  if (num < 1024) return `${num} B`;
  if (num < 1024 * 1024) return `${(num / 1024).toFixed(1)} KB`;
  if (num < 1024 * 1024 * 1024) return `${(num / (1024 * 1024)).toFixed(2)} MB`;
  return `${(num / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

export function formatDateTime(value) {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export async function copyToClipboard(text) {
  const value = String(text ?? '');
  if (!value) return false;
  if (navigator?.clipboard?.writeText) {
    await navigator.clipboard.writeText(value);
    return true;
  }
  const textarea = document.createElement('textarea');
  textarea.value = value;
  textarea.style.position = 'fixed';
  textarea.style.opacity = '0';
  document.body.appendChild(textarea);
  textarea.focus();
  textarea.select();
  const ok = document.execCommand('copy');
  textarea.remove();
  return ok;
}

export function isNotConfiguredError(error) {
  if (!error) return false;
  const code = String(error.errorCode || '').toUpperCase();
  const status = Number(error.status || 0);
  if (status === 501 || status === 503) return true;
  return /(CONFIG|CREDENTIAL|UNAVAILABLE|API_KEY|MODEL_MISSING|NOT_IMPLEMENTED|STORAGE_ERROR)/.test(
    code
  );
}

export function getErrorPresentation(error, fallbackMessage = 'Request failed.') {
  if (!error) return null;
  const code = String(error.errorCode || '').toUpperCase();
  const notConfigured = isNotConfiguredError(error);
  const unreliableTranscript = code === 'TRANSCRIPT_UNRELIABLE';
  return {
    variant: notConfigured || unreliableTranscript ? 'warning' : 'error',
    title: unreliableTranscript
      ? 'Transcript unreliable — summary skipped'
      : notConfigured
        ? 'Service or AI model not configured'
        : 'Unable to complete request',
    message: error.message || fallbackMessage,
    errorCode: error.errorCode || '',
    status: error.status || 0,
    notConfigured,
    unreliableTranscript,
  };
}

/**
 * Extracts normalized asset entries from varied backend response envelopes.
 */
export function normalizeAssets(payload, defaultType = 'asset') {
  if (!payload) return [];
  const candidates = Array.isArray(payload)
    ? payload
    : Array.isArray(payload.generated_assets)
      ? payload.generated_assets
      : Array.isArray(payload.assets)
        ? payload.assets
        : Array.isArray(payload.items)
          ? payload.items
          : Array.isArray(payload.files)
            ? payload.files
            : Array.isArray(payload.highlights)
              ? payload.highlights
              : Array.isArray(payload.cards)
                ? payload.cards
                : Array.isArray(payload.posters)
                  ? payload.posters
                  : payload.asset
                    ? [payload.asset]
                    : payload.poster
                      ? [payload.poster]
                      : payload.asset_id || payload.id || payload._id || payload.url || payload.file_url
                        ? [payload]
                        : [];

  return candidates
    .filter((item) => item && typeof item === 'object')
    .map((item, idx) => {
      const rawUrl = item.url || item.file_url || item.image_url || null;
      const previewUrl =
        rawUrl && /^https?:\/\//i.test(rawUrl) ? rawUrl : null;
      return {
        id: String(item.asset_id || item.id || item._id || ''),
        title:
          item.title ||
          item.name ||
          item.filename ||
          item.original_filename ||
          `${defaultType} ${idx + 1}`,
        type: String(item.asset_type || item.type || item.category || defaultType).toLowerCase(),
        format: item.content_type || item.format || item.mime_type || item.extension || '',
        url: previewUrl,
        size: item.size_bytes ?? item.file_size ?? item.size ?? null,
        createdAt: item.created_at || item.generated_at || null,
        raw: item,
      };
    });
}

/**
 * Downloads plain text generated on the client (e.g., transcript copy export).
 */
export function downloadTextFile(text, filename, mimeType = 'text/plain;charset=utf-8') {
  const blob = new Blob([text], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
