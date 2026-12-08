import cookie from "react-cookies";

export const REVIEW_API = "/api/results/review/";

export type Grant = "applied" | "approved" | "declined" | "removed" | null;

export type Home = {
    grant: Grant;
    party: string | null;
    may_review: boolean;
    party_reviewer: boolean;
    staff: boolean;
    /** For a party reviewer: the items behind alerts to party representatives. */
    items?: Array<{id: number; station: string; race: string; reason: string}>;
    counts?: {priority: number; other: number};
    holding?: {id: number; held_until: string} | null;
};

export type Item = {
    id: number;
    form: string;
    race: string;
    held_until: string;
    photo: string;
    candidates: Array<{id: number; name: string; party: string}>;
    checklist: string[];
};

export type Entry = {
    id: number;
    at: string;
    source: string;
    party: string | null;
    kind: "reading" | "unreadable";
    unreadable_part: string;
    votes?: Record<string, number>;
    rejected?: number;
    disputed?: number;
    checklist: Record<string, string | number>;
};

export type History = {
    id: number;
    reason: string;
    candidates: Array<{id: number; name: string}>;
    own: Entry;
    earlier: Entry[];
    photo: string;
    equals_uploader?: boolean;
    equals_machine?: boolean | null;
    sum?: number;
    written_total?: number | string;
    changed_form?: {
        earlier_photo: string;
        differences: Array<{id: string; part: string; kind: string; answer: string | null}>;
    } | null;
};

export type MyReview = {item: number; at: string; outcome: "stored" | "unreadable"; station: string | null};

export type StaffStats = {
    waiting: Record<string, number>;
    reviewers_active: number;
    average_wait_minutes: number | null;
    read_twice: number;
    readings_differ: number;
};

export type Alert = {
    id: number;
    kind: string;
    level: "soft" | "confirmed" | "";
    text: string;
    at: string;
    withdrawn: boolean;
};

/** The alerts this account can read, newest first, confirmed above soft. */
export async function fetchAlerts(): Promise<Alert[]> {
    const response = await fetch("/api/results/notifications/", {credentials: "same-origin", cache: "no-store"});
    if (!response.ok) throw new Error("Alerts could not be loaded.");
    return response.json();
}

export class RequestError extends Error {
    constructor(message: string, readonly status: number) {
        super(message);
    }
}

/** A JSON request to the review API, signed with the session. */
export async function reviewRequest<T>(
    path: string,
    {method = "GET", body}: {method?: "GET" | "POST"; body?: unknown} = {},
): Promise<T | null> {
    const response = await fetch(REVIEW_API + path, {
        method,
        credentials: "same-origin",
        cache: "no-store",
        headers: {
            Accept: "application/json",
            ...(body ? {"Content-Type": "application/json"} : {}),
            ...(method !== "GET" ? {"X-CSRFToken": cookie.load("csrftoken") ?? ""} : {}),
        },
        ...(body ? {body: JSON.stringify(body)} : {}),
    });
    if (response.status === 204) return null;
    const data = await response.json().catch(() => null);
    if (!response.ok) {
        throw new RequestError(data?.error ?? "The request did not go through. Try again.", response.status);
    }
    return data as T;
}
