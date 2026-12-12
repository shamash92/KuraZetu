import React, {useCallback, useEffect, useMemo, useState} from "react";
import cookie from "react-cookies";
import {createColumnHelper, useTable} from "@tanstack/react-table";
import {History, Mail, SlidersHorizontal, UserPlus} from "lucide-react";

import {Button} from "@/src/@/components/ui/button";
import {Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger} from "@/src/@/components/ui/sheet";
import {Textarea} from "@/src/@/components/ui/textarea";
import {Alerts, Shell} from "../review";
import {type Alert, fetchAlerts} from "../review/api";
import "../review/review.css";
import {DataTable, PAGE_SIZE, type Features, features} from "../review/table";
import "./agents.css";

type Place = {id: number; name: string} | null;
type Agent = {id: number; phone: string; registered_at: string; county: Place; constituency: Place; ward: Place};
type Refused = {phone: string; reason: string; at?: string};
type Invitation = {phone: string; status: "open" | "declined" | "expired"; at: string};
type Listing =
    | {representative: false}
    | {representative: true; party: string; agents: Agent[]; invitations: Invitation[]; refused: Refused[]};

const API = "/api/results/agents/";
const LEVELS = ["county", "constituency", "ward"] as const;
type Level = (typeof LEVELS)[number];
const LEVEL_NAMES: Record<Level, string> = {county: "Every county", constituency: "Every constituency", ward: "Every ward"};

async function send<T>(url: string, body?: unknown): Promise<T | null> {
    const response = await fetch(url, {
        method: body === undefined ? "GET" : "POST",
        credentials: "same-origin",
        cache: "no-store",
        headers: {
            Accept: "application/json",
            ...(body !== undefined
                ? {"Content-Type": "application/json", "X-CSRFToken": cookie.load("csrftoken") ?? ""}
                : {}),
        },
        ...(body !== undefined ? {body: JSON.stringify(body)} : {}),
    });
    if (response.status === 204) return null;
    const data = await response.json().catch(() => null);
    if (!response.ok) throw new Error(data?.error ?? "The request did not go through. Try again.");
    return data as T;
}

const day = (iso?: string) => (iso ? new Date(iso).toLocaleDateString(undefined, {day: "numeric", month: "short"}) : "—");

const agentColumn = createColumnHelper<Features, Agent>();
const refusedColumn = createColumnHelper<Features, Refused>();
const invitationColumn = createColumnHelper<Features, Invitation>();

const STATUS_NAMES: Record<Invitation["status"], string> = {
    open: "Waiting for an answer",
    declined: "Declined",
    expired: "Expired after 14 days",
};

const invitationColumns = invitationColumn.columns([
    invitationColumn.accessor("phone", {header: "Number", enableSorting: false}),
    invitationColumn.accessor("status", {header: "Status", cell: ({getValue}) => STATUS_NAMES[getValue()]}),
    invitationColumn.accessor("at", {header: "Date", cell: ({getValue}) => day(getValue())}),
]);

const refusedColumns = refusedColumn.columns([
    refusedColumn.accessor("phone", {header: "Number", enableSorting: false}),
    refusedColumn.accessor("reason", {header: "Reason", enableSorting: false}),
    refusedColumn.accessor((row) => row.at ?? "", {id: "at", header: "Submitted", cell: ({getValue}) => day(getValue())}),
]);

/** A party representative invites, finds and revokes the party's agents. */
export default function PartyAgents() {
    const [listing, setListing] = useState<Listing | null>(null);
    const [showFilters, setShowFilters] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [confirming, setConfirming] = useState<number | null>(null);
    const [query, setQuery] = useState("");
    const [filters, setFilters] = useState<Record<Level, string>>({county: "", constituency: "", ward: ""});
    const [places, setPlaces] = useState<Record<Level, Map<number, string>>>({
        county: new Map(),
        constituency: new Map(),
        ward: new Map(),
    });

    const [alerts, setAlerts] = useState<Alert[]>([]);
    const [revision, setRevision] = useState(0);
    const reload = useCallback(() => setRevision((value) => value + 1), []);

    useEffect(() => {
        fetchAlerts()
            .then(setAlerts)
            .catch(() => setAlerts([]));
    }, []);

    useEffect(() => {
        let current = true;
        const params = new URLSearchParams({q: query, ...filters});
        send<Listing>(`${API}?${params}`)
            .then((data) => {
                if (!current) return;
                setListing(data);
                // Filter choices come from the unfiltered list, so picking one keeps the others.
                if (data?.representative && !query && !filters.county && !filters.constituency && !filters.ward) {
                    const found: Record<Level, Map<number, string>> = {
                        county: new Map(),
                        constituency: new Map(),
                        ward: new Map(),
                    };
                    for (const agent of data.agents)
                        for (const level of LEVELS) {
                            const place = agent[level];
                            if (place) found[level].set(place.id, place.name);
                        }
                    setPlaces(found);
                }
            })
            .catch((problem: Error) => {
                if (current) setError(problem.message);
            });
        return () => {
            current = false;
        };
    }, [query, filters, revision]);

    const revoke = useCallback(
        async (agent: Agent) => {
            setError(null);
            try {
                await send(`${API}${agent.id}/revoke/`, {});
                setConfirming(null);
                reload();
            } catch (problem) {
                setError((problem as Error).message);
            }
        },
        [reload],
    );

    const agentColumns = useMemo(
        () =>
            agentColumn.columns([
                agentColumn.accessor("phone", {header: "Phone", enableSorting: false}),
                ...LEVELS.map((level) =>
                    agentColumn.accessor((row) => row[level]?.name ?? "", {
                        id: level,
                        header: level[0].toUpperCase() + level.slice(1),
                        cell: ({getValue}) => getValue() || "—",
                    }),
                ),
                agentColumn.accessor("registered_at", {header: "Added", cell: ({getValue}) => day(getValue())}),
                agentColumn.display({
                    id: "revoke",
                    header: () => <span className="sr-only">Revoke</span>,
                    cell: ({row}) =>
                        confirming === row.original.id ? (
                            <span className="ag-confirm">
                                <button type="button" className="ag-revoke-now" onClick={() => revoke(row.original)}>
                                    Revoke {row.original.phone}
                                </button>
                                <button type="button" className="ag-text" onClick={() => setConfirming(null)}>
                                    Keep
                                </button>
                            </span>
                        ) : (
                            <button type="button" className="ag-text" onClick={() => setConfirming(row.original.id)}>
                                Revoke
                            </button>
                        ),
                }),
            ]),
        [confirming, revoke],
    );

    const representative = listing?.representative ? listing : null;

    const agentsTable = useTable({
        features,
        columns: agentColumns,
        data: representative?.agents ?? [],
        getRowId: (row) => String(row.id),
        initialState: {sorting: [{id: "registered_at", desc: true}], pagination: {pageIndex: 0, pageSize: PAGE_SIZE}},
    });
    const invitationsTable = useTable({
        features,
        columns: invitationColumns,
        data: representative?.invitations ?? [],
        initialState: {pagination: {pageIndex: 0, pageSize: PAGE_SIZE}},
    });
    const refusedTable = useTable({
        features,
        columns: refusedColumns,
        data: representative?.refused ?? [],
        initialState: {pagination: {pageIndex: 0, pageSize: PAGE_SIZE}},
    });

    if (!listing)
        return (
            <Shell title="Party agents">
                {error ? <p className="rv-error">{error}</p> : <p className="rv-quiet">Loading…</p>}
            </Shell>
        );
    if (!representative)
        return (
            <Shell title="Party agents">
                <h1>Party agents</h1>
                <p className="rv-quiet">Only party representatives approved by staff can manage agents.</p>
            </Shell>
        );

    const activeFilters = Object.values(filters).filter(Boolean).length;
    const filtered = Boolean(query || activeFilters);

    return (
        <Shell title="Party agents" wide>
            <section className="ag">
                <header className="rv-home-head">
                    <h1>{representative.party} agents</h1>
                    <div className="rv-home-actions">
                        <Sheet>
                            <SheetTrigger asChild>
                                <Button variant="outline">
                                    <Mail aria-hidden="true" /> Invitations
                                </Button>
                            </SheetTrigger>
                            <SheetContent className="overflow-y-auto p-6 sm:max-w-2xl">
                                <SheetHeader className="p-0 pr-10">
                                    <SheetTitle>Invitations</SheetTitle>
                                    <SheetDescription>
                                        Numbers that have not accepted yet. Phone numbers are masked.
                                    </SheetDescription>
                                </SheetHeader>
                                {representative.invitations.length ? (
                                    <div className="ag-single-page">
                                        <DataTable table={invitationsTable} label="Invitations" />
                                    </div>
                                ) : (
                                    <p>No open, declined or expired invitations.</p>
                                )}
                            </SheetContent>
                        </Sheet>
                        <Sheet>
                            <SheetTrigger asChild>
                                <Button variant="outline">
                                    <History aria-hidden="true" /> Refused numbers
                                </Button>
                            </SheetTrigger>
                            <SheetContent className="overflow-y-auto p-6 sm:max-w-2xl">
                                <SheetHeader className="p-0 pr-10">
                                    <SheetTitle>Refused numbers</SheetTitle>
                                    <SheetDescription>Up to 100 recent submissions. Phone numbers are masked.</SheetDescription>
                                </SheetHeader>
                                {representative.refused.length ? (
                                    <div className="ag-single-page">
                                        <DataTable table={refusedTable} label="Refused numbers" />
                                    </div>
                                ) : (
                                    <p>No refused numbers yet.</p>
                                )}
                            </SheetContent>
                        </Sheet>
                        <Sheet>
                            <SheetTrigger asChild>
                                <Button variant="secondary">
                                    <UserPlus aria-hidden="true" /> Add agents
                                </Button>
                            </SheetTrigger>
                            <SheetContent className="overflow-y-auto p-6 sm:max-w-md">
                                <AddAgents onAdded={reload} />
                            </SheetContent>
                        </Sheet>
                    </div>
                </header>
                <Alerts alerts={alerts} />
                {error ? <p className="rv-error" role="alert">{error}</p> : null}
                <div className="rv-applications-tools">
                    <input
                        className="rv-applications-filter"
                        type="search"
                        placeholder="Search by phone number"
                        aria-label="Search by phone number"
                        value={query}
                        onChange={(event) => setQuery(event.target.value)}
                    />
                    <Button variant="outline" size="sm" aria-expanded={showFilters} onClick={() => setShowFilters(!showFilters)}>
                        <SlidersHorizontal aria-hidden="true" /> Location filters
                        {activeFilters ? ` (${activeFilters})` : null}
                    </Button>
                    {filtered ? (
                        <button className="ag-text" onClick={() => {
                            setFilters({county: "", constituency: "", ward: ""});
                            setQuery("");
                        }}>
                            Clear all
                        </button>
                    ) : null}
                    <span className="ag-count">
                        {representative.agents.length} {representative.agents.length === 1 ? "agent" : "agents"}
                    </span>
                </div>
                {showFilters ? (
                    <div className="ag-filters">
                        {LEVELS.map((level) => (
                            <select
                                key={level}
                                className="ag-select"
                                aria-label={`Filter by ${level}`}
                                value={filters[level]}
                                onChange={(event) => setFilters({...filters, [level]: event.target.value})}
                            >
                                <option value="">{LEVEL_NAMES[level]}</option>
                                {Array.from(places[level]).map(([id, name]) => (
                                    <option key={id} value={id}>
                                        {name}
                                    </option>
                                ))}
                            </select>
                        ))}
                    </div>
                ) : null}
                {representative.agents.length ? (
                    <div className={representative.agents.length <= PAGE_SIZE ? "ag-single-page" : undefined}>
                        <DataTable table={agentsTable} label="Approved agents" />
                    </div>
                ) : (
                    <p className="ag-empty">
                        {filtered
                            ? "No agents match this search."
                            : "No agents yet. Select Add agents to send invitations by SMS."}
                    </p>
                )}
            </section>
        </Shell>
    );
}

function AddAgents({onAdded}: {onAdded: () => void}) {
    const [numbers, setNumbers] = useState("");
    const [error, setError] = useState<string | null>(null);
    const [latest, setLatest] = useState<{invited: string[]; refused: Refused[]} | null>(null);
    const [busy, setBusy] = useState(false);

    const register = async (event: React.FormEvent) => {
        event.preventDefault();
        setError(null);
        const phones = numbers
            .split(/[\n,;]+/)
            .map((n) => n.replace(/\s/g, ""))
            .filter(Boolean);
        if (!phones.length) return;
        setBusy(true);
        try {
            setLatest(await send(API, {phones}));
            setNumbers("");
            onAdded();
        } catch (problem) {
            setError((problem as Error).message);
        } finally {
            setBusy(false);
        }
    };

    return (
        <form onSubmit={register} className="flex flex-col gap-4">
            <SheetHeader className="p-0 pr-10">
                <SheetTitle>Add agents</SheetTitle>
                <SheetDescription>
                    Each number gets an SMS invitation and becomes an agent after accepting it. Enter one per line or
                    separate them with commas.
                </SheetDescription>
            </SheetHeader>
            <label className="font-semibold" htmlFor="agent-numbers">Phone numbers</label>
            <Textarea
                id="agent-numbers"
                rows={7}
                value={numbers}
                disabled={busy}
                onChange={(event) => {
                    setNumbers(event.target.value);
                    setLatest(null);
                }}
            />
            <Button type="submit" variant="secondary" disabled={busy || !/[^\s,;]/.test(numbers)}>
                <UserPlus aria-hidden="true" /> {busy ? "Sending…" : "Send invitations"}
            </Button>
            {error ? <p role="alert">{error}</p> : null}
            <div role="status">
                {latest ? (
                    <>
                        <p className="font-bold">
                            Invited {latest.invited.length}. Refused {latest.refused.length}.
                        </p>
                        <ul className="divide-y text-sm">
                            {latest.refused.map((row, index) => (
                                <li key={index} className="py-3">
                                    <strong className="block">{row.phone}</strong>
                                    {row.reason}
                                </li>
                            ))}
                        </ul>
                    </>
                ) : null}
            </div>
        </form>
    );
}
