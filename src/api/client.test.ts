import { afterEach, describe, expect, it, vi } from 'vitest';
import { DEFAULT_API_BASE_URL, getApiBaseUrl } from './client';

describe('getApiBaseUrl', () => {
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.restoreAllMocks();
  });

  it('appends /api/v1 when VITE_API_BASE_URL is configured as a bare origin', () => {
    vi.stubEnv('VITE_API_BASE_URL', 'https://energygrid-api.vercel.app/');
    expect(getApiBaseUrl()).toBe('https://energygrid-api.vercel.app/api/v1');
  });

  it('preserves an explicit /api/v1 path and strips trailing slashes', () => {
    vi.stubEnv('VITE_API_BASE_URL', 'https://energygrid-api.vercel.app/api/v1/');
    expect(getApiBaseUrl()).toBe('https://energygrid-api.vercel.app/api/v1');
  });

  it('falls back to DEFAULT_API_BASE_URL when unset in development', () => {
    vi.stubEnv('VITE_API_BASE_URL', '');
    expect(getApiBaseUrl()).toBe(DEFAULT_API_BASE_URL);
  });

  it('warns once when VITE_API_BASE_URL is unset in production', () => {
    const warnSpy = vi.spyOn(console, 'warn').mockImplementation(() => {});
    vi.stubEnv('VITE_API_BASE_URL', '');
    vi.stubEnv('PROD', true);

    expect(getApiBaseUrl()).toBe(DEFAULT_API_BASE_URL);
    expect(warnSpy).toHaveBeenCalledTimes(1);
    expect(warnSpy.mock.calls[0][0]).toContain('VITE_API_BASE_URL');
  });
});
