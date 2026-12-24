import { apiRequest } from './apiClient.js';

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
 * Generates visual highlight cards via POST /api/generate/highlights.
 */
export async function generateHighlights({ podcastId, options = {}, signal } = {}) {
  const id = requirePodcastId(podcastId);
  const response = await apiRequest('/api/generate/highlights', {
    method: 'POST',
    body: {
      podcast_id: id,
      ...options,
    },
    signal,
  });
  return extractResult(response);
}

/**
 * Generates a podcast poster via POST /api/generate/poster.
 */
export async function generatePoster({ podcastId, options = {}, signal } = {}) {
  const id = requirePodcastId(podcastId);
  const response = await apiRequest('/api/generate/poster', {
    method: 'POST',
    body: {
      podcast_id: id,
      ...options,
    },
    signal,
  });
  return extractResult(response);
}

/**
 * Generates social-media captions via POST /api/generate/captions.
 */
export async function generateCaptions({ podcastId, options = {}, signal } = {}) {
  const id = requirePodcastId(podcastId);
  const response = await apiRequest('/api/generate/captions', {
    method: 'POST',
    body: {
      podcast_id: id,
      ...options,
    },
    signal,
  });
  return extractResult(response);
}

/**
 * Generates a PowerPoint (PPTX) presentation via POST /api/generate/slides.
 */
export async function generateSlides({ podcastId, options = {}, signal } = {}) {
  const id = requirePodcastId(podcastId);
  const response = await apiRequest('/api/generate/slides', {
    method: 'POST',
    body: {
      podcast_id: id,
      ...options,
    },
    signal,
  });
  return extractResult(response);
}

/**
 * Generates quiz questions via POST /api/generate/quiz.
 */
export async function generateQuiz({ podcastId, options = {}, signal } = {}) {
  const id = requirePodcastId(podcastId);
  const response = await apiRequest('/api/generate/quiz', {
    method: 'POST',
    body: {
      podcast_id: id,
      ...options,
    },
    signal,
  });
  return extractResult(response);
}

/**
 * Generates a PDF episode report via POST /api/generate/report.
 */
export async function generateReport({ podcastId, signal } = {}) {
  const id = requirePodcastId(podcastId);
  const response = await apiRequest('/api/generate/report', {
    method: 'POST',
    body: {
      podcast_id: id,
    },
    signal,
  });
  return extractResult(response);
}
