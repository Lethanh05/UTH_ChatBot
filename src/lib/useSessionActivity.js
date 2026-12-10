import { useEffect } from 'react';
import { sessionHasExpired } from './api';

export function useSessionActivity(request, onExpired, { onSession, paused = false } = {}) {
  useEffect(() => {
    if (paused) return;
    const controller = new AbortController();
    let lastSent = -Infinity;
    const check = (path, method) => {
      request(path, { method, signal: controller.signal })
        .then((data) => {
          if (!controller.signal.aborted && method === 'GET') onSession?.(data);
        })
        .catch((error) => {
          if (!controller.signal.aborted && sessionHasExpired(error)) onExpired(error);
        });
    };
    const record = (event) => {
      if (!event.isTrusted || performance.now() - lastSent < 15000) return;
      lastSent = performance.now();
      check('/auth/activity', 'POST');
    };
    const inspect = () => {
      if (!document.hidden) check('/auth/session', 'GET');
    };
    const timer = window.setInterval(inspect, 60000);
    window.addEventListener('pointerdown', record);
    window.addEventListener('keydown', record);
    document.addEventListener('visibilitychange', inspect);
    return () => {
      controller.abort();
      window.clearInterval(timer);
      window.removeEventListener('pointerdown', record);
      window.removeEventListener('keydown', record);
      document.removeEventListener('visibilitychange', inspect);
    };
  }, [request, onExpired, onSession, paused]);
}
