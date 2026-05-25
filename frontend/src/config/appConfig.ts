const DEFAULT_API_BASE_URL = "http://localhost:8000/api/v1";

export const APP_CONFIG = {
  apiBaseUrl: process.env.NEXT_PUBLIC_API_BASE_URL ?? DEFAULT_API_BASE_URL,
  endpoints: {
    assets: "/assets",
    groups: "/groups",
    compare: "/compare",
  },
} as const;

function joinUrl(base: string, path: string): string {
  const normalizedBase = base.endsWith("/") ? base.slice(0, -1) : base;
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${normalizedBase}${normalizedPath}`;
}

export const API_ENDPOINTS = {
  assets(): string {
    return joinUrl(APP_CONFIG.apiBaseUrl, APP_CONFIG.endpoints.assets);
  },
  groups(): string {
    return joinUrl(APP_CONFIG.apiBaseUrl, APP_CONFIG.endpoints.groups);
  },
  compare(params?: URLSearchParams): string {
    const base = joinUrl(APP_CONFIG.apiBaseUrl, APP_CONFIG.endpoints.compare);
    if (!params || params.toString().length === 0) {
      return base;
    }
    return `${base}?${params.toString()}`;
  },
} as const;
