import { API_BASE_URL, ApiError, getAuthToken } from './apiClient.js';

function buildDownloadUrl(assetId) {
  const encodedId = encodeURIComponent(String(assetId || '').trim());
  const path = `/api/download/${encodedId}`;
  if (API_BASE_URL.endsWith('/api')) {
    return `${API_BASE_URL}/download/${encodedId}`;
  }
  return `${API_BASE_URL}${path}`;
}

function parseFilenameFromHeader(contentDisposition, fallback) {
  if (!contentDisposition) return fallback;

  const utf8Match = contentDisposition.match(/filename\*=UTF-8''([^;]+)/i);
  if (utf8Match?.[1]) {
    try {
      return decodeURIComponent(utf8Match[1].trim());
    } catch {
      return utf8Match[1].trim();
    }
  }

  const asciiMatch = contentDisposition.match(/filename="?([^";]+)"?/i);
  if (asciiMatch?.[1]) {
    return asciiMatch[1].trim();
  }

  return fallback;
}

/**
 * Downloads a generated asset as a Blob from GET /api/download/<asset_id>.
 * Returns { blob, filename, contentType }.
 */
export async function fetchAssetBlob(assetId, { fallbackFilename = 'podvision-asset', signal } = {}) {
  const id = String(assetId || '').trim();
  if (!id) {
    throw new Error('A valid asset ID is required to download this file.');
  }

  const headers = {};
  const token = getAuthToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(buildDownloadUrl(id), {
      method: 'GET',
      headers,
      signal,
    });
  } catch (err) {
    if (err?.name === 'AbortError') {
      throw err;
    }
    throw new ApiError(
      `Unable to reach the backend API at ${API_BASE_URL}. Confirm the Flask server is running and CORS allows this origin.`,
      { status: 0, errorCode: 'NETWORK_ERROR', details: err }
    );
  }

  const contentType = response.headers.get('content-type') || '';

  if (!response.ok) {
    let payload = null;
    if (contentType.includes('application/json')) {
      try {
        payload = await response.json();
      } catch {
        payload = null;
      }
    }

    throw new ApiError(
      payload?.message || `Download failed with status ${response.status}.`,
      {
        status: response.status,
        errorCode: payload?.error_code || 'DOWNLOAD_FAILED',
        details: payload,
      }
    );
  }

  const blob = await response.blob();
  const filename = parseFilenameFromHeader(
    response.headers.get('content-disposition'),
    fallbackFilename
  );

  return { blob, filename, contentType };
}

/**
 * Triggers a browser download for a Blob.
 */
export function triggerBlobDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/**
 * Fetches an asset from GET /api/download/<asset_id> and saves it via the browser.
 */
export async function downloadAsset(assetId, { fallbackFilename = 'podvision-asset', signal } = {}) {
  const result = await fetchAssetBlob(assetId, { fallbackFilename, signal });
  triggerBlobDownload(result.blob, result.filename);
  return result;
}
