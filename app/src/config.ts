// Runtime configuration. EXPO_PUBLIC_* variables are inlined at build time.
export const API_URL = (process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000').replace(/\/+$/, '');

export const REQUEST_TIMEOUT_MS = 10_000;

/** How long a fetched schedule counts as fresh before the app asks the server again. */
export const SCHEDULE_STALE_MS = 5 * 60_000;
