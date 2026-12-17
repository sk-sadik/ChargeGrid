const DEFAULT_API_BASE_URL = 'http://localhost:8000/api/v1';

/**
 * Resolve the backend API base URL.
 *
 * Hosting platforms such as Render expose the backend service URL without the
 * `/api/v1` suffix. If the configured value has no path (e.g.
 * `https://chargegrid-api.onrender.com`), append the API prefix. Values that
 * already contain a path (e.g. `https://api.example.com/api/v1`) are used
 * as-is.
 */
export function resolveApiBaseUrl(rawValue?: string): string {
  const value = (rawValue ?? '').trim();
  if (!value) return DEFAULT_API_BASE_URL;

  const trimmed = value.replace(/\/+$/, '');

  try {
    const url = new URL(trimmed);
    if (!url.pathname || url.pathname === '/') {
      return `${trimmed}/api/v1`;
    }
  } catch {
    // Relative URL (e.g. a reverse-proxy path) - leave it untouched.
  }

  return trimmed;
}

export const API_BASE_URL = resolveApiBaseUrl(import.meta.env.VITE_API_BASE_URL);
