import { useCallback, useEffect, useMemo, useState } from 'react';
import { fetchPodcastHistory } from '../services/index.js';

export function usePodcasts({ autoFetch = true } = {}) {
  const [podcasts, setPodcasts] = useState([]);
  const [isLoading, setIsLoading] = useState(autoFetch);
  const [error, setError] = useState(null);

  const loadPodcasts = useCallback(async ({ signal } = {}) => {
    setIsLoading(true);
    setError(null);

    try {
      const result = await fetchPodcastHistory({ signal });
      setPodcasts(result.podcasts);
      return result.podcasts;
    } catch (err) {
      if (err?.name === 'AbortError') return [];
      setError({
        message: err?.message || 'Unable to load podcast history.',
        errorCode: err?.errorCode || 'REQUEST_FAILED',
        status: err?.status || 0,
      });
      return [];
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!autoFetch) return;
    const controller = new AbortController();
    loadPodcasts({ signal: controller.signal });
    return () => controller.abort();
  }, [autoFetch, loadPodcasts]);

  const stats = useMemo(() => {
    const counts = { total: podcasts.length, completed: 0, processing: 0, failed: 0 };
    for (const podcast of podcasts) {
      const status = podcast.status;
      if (status === 'completed') {
        counts.completed += 1;
      } else if (status === 'failed') {
        counts.failed += 1;
      } else {
        counts.processing += 1;
      }
    }
    return counts;
  }, [podcasts]);

  return {
    podcasts,
    stats,
    isLoading,
    error,
    refresh: () => loadPodcasts(),
  };
}
