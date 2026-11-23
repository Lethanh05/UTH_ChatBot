const configuredBaseUrl = import.meta.env.VITE_API_URL || '/api';
export const API_URL = configuredBaseUrl.replace(/\/+$/, '');

export class ApiError extends Error {
  constructor(message, status = 0, payload = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.payload = payload;
  }
}

function getPayloadMessage(payload) {
  if (typeof payload?.message === 'string') return payload.message;
  if (typeof payload?.detail === 'string') return payload.detail;
  if (typeof payload?.detail?.message === 'string') return payload.detail.message;
  return '';
}

export async function apiRequest(path, options = {}) {
  const { token, headers: customHeaders, ...requestOptions } = options;
  const headers = new Headers(customHeaders || {});
  headers.set('Accept', 'application/json');
  if (requestOptions.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  if (token) headers.set('Authorization', `Bearer ${token}`);

  let response;
  try {
    response = await fetch(`${API_URL}${path}`, { ...requestOptions, headers });
  } catch (error) {
    throw new ApiError(error?.message || 'Network request failed');
  }

  const raw = await response.text();
  let payload = null;
  if (raw) {
    try {
      payload = JSON.parse(raw);
    } catch {
      payload = null;
    }
  }

  if (!response.ok || payload?.success === false) {
    const message = getPayloadMessage(payload) || `Request failed (${response.status})`;
    throw new ApiError(message, response.status, payload);
  }
  return payload || {};
}

export function apiErrorMessage(error, locale, fallback) {
  if (locale === 'en') {
    if (error?.status === 401) return 'Your session has expired. Please sign in again.';
    if (error?.status === 403) return 'You do not have permission to perform this action.';
    if (!error?.status) return 'Could not reach the server. Check your connection and try again.';
    return fallback || 'The request could not be completed. Please try again.';
  }
  return error?.message || fallback;
}
