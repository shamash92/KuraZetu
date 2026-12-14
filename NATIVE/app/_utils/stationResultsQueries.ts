import type {QueryClient} from "@tanstack/react-query";

import type {IPollingStationResult, TLevelTabs} from "../types.ts";
import type {
    ConfirmedTally,
    ResultState,
} from "../(tabs)/communityNotes/[id]/_components/ConfirmedTallies.tsx";
import type {StationUploadList} from "../(tabs)/communityNotes/[id]/_components/StationUploads.tsx";
import {HttpError, stationQueryKeys} from "./queryPolicy.ts";

/** A request with no answer by then is treated as failed, with Try again. */
export const LOAD_TIMEOUT_MS = 20_000;

export interface IAspirant {
    constituency: null | string;
    county: null | string;
    first_name: string;
    full_name?: string;
    id: number;
    is_verified: boolean;
    last_name: string;
    level: string;
    party: string;
    party_color: string;
    passport_photo: null | string;
    surname: null | string;
    verified_by_party: boolean;
    ward: null | string;
}

export interface StationResultsPayload {
    data: IPollingStationResult[];
    tallies: ConfirmedTally[];
    tagged: ConfirmedTally[];
    state: ResultState;
    waiting: boolean;
}

export interface StationFetchOptions {
    apiBaseURL: string;
    stationId: string;
    level: TLevelTabs;
    token: string;
    signal?: AbortSignal;
    timeoutMs?: number;
    fetchImpl?: typeof fetch;
    onUnauthorized?: (response: Response) => Promise<boolean>;
}

async function fetchJson<T>(
    url: string,
    {
        token,
        signal,
        timeoutMs = LOAD_TIMEOUT_MS,
        fetchImpl = fetch,
        onUnauthorized,
    }: Pick<
        StationFetchOptions,
        "token" | "signal" | "timeoutMs" | "fetchImpl" | "onUnauthorized"
    >,
): Promise<T> {
    const controller = new AbortController();
    const onAbort = () => controller.abort();

    if (signal?.aborted) {
        controller.abort();
    } else {
        signal?.addEventListener("abort", onAbort, {once: true});
    }

    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
        const response = await fetchImpl(url, {
            method: "GET",
            headers: {
                Authorization: `Bearer ${token}`,
            },
            signal: controller.signal,
        });
        if (onUnauthorized && (await onUnauthorized(response))) {
            throw new HttpError(response.status);
        }
        if (!response.ok) {
            throw new HttpError(response.status);
        }
        return (await response.json()) as T;
    } finally {
        clearTimeout(timer);
        signal?.removeEventListener("abort", onAbort);
    }
}

export async function fetchStationResults(
    options: StationFetchOptions,
): Promise<StationResultsPayload> {
    const station = encodeURIComponent(options.stationId);
    const url = `${options.apiBaseURL}/api/results/polling-station/${station}/results/${options.level}/`;
    const body = await fetchJson<Partial<StationResultsPayload>>(url, options);
    return {
        data: body.data ?? [],
        tallies: body.tallies ?? [],
        tagged: body.tagged ?? [],
        state: body.state ?? "no_result",
        waiting: body.waiting === true,
    };
}

export async function fetchStationUploads(
    options: StationFetchOptions,
): Promise<StationUploadList> {
    const station = encodeURIComponent(options.stationId);
    const url = `${options.apiBaseURL}/api/results/polling-station/${station}/uploads/${options.level}/`;
    return fetchJson<StationUploadList>(url, options);
}

export async function fetchStationAspirants(
    options: StationFetchOptions,
): Promise<IAspirant[]> {
    const station = encodeURIComponent(options.stationId);
    const url = `${options.apiBaseURL}/api/results/polling-station/aspirants/${station}/${options.level}/`;
    const body = await fetchJson<{data?: IAspirant[]}>(url, options);
    return body?.data ?? [];
}

/**
 * Invalidate only the station-level results and uploads after a form upload
 * succeeds, leaving the cached aspirant list intact.
 */
export function invalidateStationLevelResults(
    client: Pick<QueryClient, "invalidateQueries">,
    stationId: string,
    level: TLevelTabs,
): Promise<void[]> {
    return Promise.all([
        client.invalidateQueries({
            queryKey: stationQueryKeys.results(stationId, level),
            exact: true,
        }),
        client.invalidateQueries({
            queryKey: stationQueryKeys.uploads(stationId, level),
            exact: true,
        }),
    ]);
}
