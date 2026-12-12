import cookie from "react-cookies";

export const REVIEW_API = "/api/results/review/";

export type Grant = "applied" | "approved" | "declined" | "removed" | null;

export type Home = {
    reviewer: number | null;
    comparison?: number | null;
    additional?: boolean;
    grant: Grant;
    party: string | null;
    may_review: boolean;
    staff: boolean;
    counts?: {priority: number; other: number};
    holding?: {id: number; held_until: string} | null;
};

export type Item = {
    id: number;
    reviewer: number;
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
        choice: string;
        closed: boolean;
        earlier_photo: string;
        differences: Array<{id: string; part: string; kind: string; answer: string | null}>;
    } | null;
};

export type MyReview = {item: number; at: string; outcome: "stored" | "unreadable"; station: string | null};

export type QueueFigures = {
    priority: number;
    other: number;
    reviewers_active: number;
    average_wait_minutes: number | null;
    read_twice: number;
    readings_differ: number;
    mine: number;
    unresolved?: number;
    waiting?: Record<string, number>;
};

export type Application = {
    id: number;
    phone: string;
    ward: string | null;
    county: string | null;
    applied_at: string;
};

export type QueueItem = {
    id: number;
    reason: string;
    priority: boolean;
    waiting_since: string;
    readings: number;
    readings_needed: number;
    station: string;
    stream: number | null;
    county: string;
    race: string;
    /** "you" or "other" while a reviewer holds the item. */
    held: "you" | "other" | null;
};

export const RACE_NAMES: Record<string, string> = {
    president: "President",
    governor: "Governor",
    senator: "Senator",
    women_rep: "Woman Representative",
    mp: "Member of the National Assembly",
    mca: "Member of the County Assembly",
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
