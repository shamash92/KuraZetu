import {networkStatus} from "./device/networkStatus.ts";

/** HTTP response failure carrying its status code for retry decisions. */
export class HttpError extends Error {
    readonly status: number;

    constructor(status: number, message = `HTTP ${status}`) {
        super(message);
        this.name = "HttpError";
        this.status = status;
    }
}

/**
 * Retry transient server and transport failures at most once; never retry
 * aborts or 4xx client errors (including 401 after sign-out).
 */
export function shouldRetryQuery(failureCount: number, error: unknown): boolean {
    if (failureCount >= 1) return false;
    if (error instanceof Error && error.name === "AbortError") return false;
    if (error instanceof HttpError && error.status >= 400 && error.status < 500) {
        return false;
    }
    return true;
}

const MAX_RETRY_DELAY_MS = 30_000;

/** Full-range half-to-full jittered backoff capped at 30 seconds. */
export function retryDelayMs(
    attemptIndex: number,
    random: () => number = Math.random,
): number {
    const base = Math.min(1000 * 2 ** attemptIndex, MAX_RETRY_DELAY_MS);
    return Math.round(base * (0.5 + 0.5 * random()));
}

/** React Native AppState counts as focused only while the app is active. */
export function isAppStateFocused(state: string): boolean {
    return state === "active";
}

/**
 * Mirror `networkStatus`: iOS leaves `isInternetReachable` unprobed, so only
 * an explicit `isConnected === false` marks TanStack Query offline.
 */
export function isNetInfoOnline(state: {isConnected: boolean | null}): boolean {
    return networkStatus(state) !== "offline";
}

export const defaultQueryOptions = {
    staleTime: 30_000,
    gcTime: 10 * 60_000,
    retry: shouldRetryQuery,
    retryDelay: (attemptIndex: number) => retryDelayMs(attemptIndex),
    refetchOnWindowFocus: true,
    refetchOnReconnect: true,
} as const;

export const querySettings = {
    liveResults: {
        staleTime: 30_000,
        refetchInterval: 30_000,
        refetchIntervalInBackground: false,
    },
    aspirants: {
        staleTime: Infinity,
        gcTime: Infinity,
    },
} as const;

export const stationQueryKeys = {
    all: ["station-results"] as const,
    station: (stationId: string) => ["station-results", stationId] as const,
    level: (stationId: string, level: string) =>
        ["station-results", stationId, level] as const,
    results: (stationId: string, level: string) =>
        ["station-results", stationId, level, "results"] as const,
    uploads: (stationId: string, level: string) =>
        ["station-results", stationId, level, "uploads"] as const,
    aspirants: (stationId: string, level: string) =>
        ["station-results", stationId, level, "aspirants"] as const,
} as const;
