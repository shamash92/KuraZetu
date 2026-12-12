import React, {useCallback, useEffect, useMemo, useState} from "react";
import cookie from "react-cookies";
import {createColumnHelper, useTable} from "@tanstack/react-table";
import {UserPlus} from "lucide-react";

import {Shell} from "../review";
import "../review/review.css";
import {DataTable, PAGE_SIZE, type Features, features} from "../review/table";
import "./agents.css";

type Place = {id: number; name: string} | null;
type Agent = {id: number; phone: string; registered_at: string; county: Place; constituency: Place; ward: Place};
type Refused = {phone: string; reason: string; at?: string};
type Listing =
    | {representative: false}
    | {representative: true; party: string; agents: Agent[]; refused: Refused[]};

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

const refusedColumns = refusedColumn.columns([
    refusedColumn.accessor("phone", {header: "Number", enableSorting: false}),
    refusedColumn.accessor("reason", {header: "Reason", enableSorting: false}),
    refusedColumn.accessor((row) => row.at ?? "", {id: "at", header: "Submitted", cell: ({getValue}) => day(getValue())}),
]);

/** A party representative registers, finds and revokes the party's agents. */
export default function PartyAgents() {
    const [listing, setListing] = useState<Listing | null>(null);
    const [numbers, setNumbers] = useState("");
    const [error, setError] = useState<string | null>(null);
    const [latest, setLatest] = useState<{approved: string[]; refused: Refused[]} | null>(null);
    const [busy, setBusy] = useState(false);
    const [confirming, setConfirming] = useState<number | null>(null);
    const [query, setQuery] = useState("");
    const [filters, setFilters] = useState<Record<Level, string>>({county: "", constituency: "", ward: ""});
    const [places, setPlaces] = useState<Record<Level, Map<number, string>>>({
        county: new Map(),
        constituency: new Map(),
        ward: new Map(),
    });

    const load = useCallback(() => {
        const params = new URLSearchParams({q: query, ...filters});
        send<Listing>(`${API}?${params}`)
            .then((data) => {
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
            .catch((problem: Error) => setError(problem.message));
    }, [query, filters]);

    useEffect(load, [load]);

    const revoke = useCallback(
        async (agent: Agent) => {
            setError(null);
            try {
                await send(`${API}${agent.id}/revoke/`, {});
                setConfirming(null);
                load();
            } catch (problem) {
                setError((problem as Error).message);
            }
        },
        [load],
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

    const register = async (event: React.FormEvent) => {
        event.preventDefault();
        setError(null);
        const phones = numbers
            .split(/[\s,;]+/)
            .map((n) => n.trim())
            .filter(Boolean);
        if (!phones.length) return;
        setBusy(true);
        try {
            setLatest(await send(API, {phones}));
            setNumbers("");
            load();
        } catch (problem) {
            setError((problem as Error).message);
        } finally {
            setBusy(false);
        }
    };

    const filtered = Boolean(query || filters.county || filters.constituency || filters.ward);

    return (
        <Shell title="Party agents" wide>
            <section className="ag">
                <header className="rv-home-head">
                    <h1>{representative.party} agents</h1>
                    {!filtered ? (
                        <p className="ag-count">
                            <strong>{representative.agents.length}</strong>{" "}
                            {representative.agents.length === 1 ? "agent" : "agents"}
                        </p>
                    ) : null}
                </header>
                {error ? <p className="rv-error">{error}</p> : null}

                <div className="ag-layout">
                    <form className="ag-add" onSubmit={register}>
                        <h2>
                            <label htmlFor="agent-numbers">Add agents by phone number</label>
                        </h2>
                        <p className="rv-quiet">
                            One number per line or separated by commas. Each needs a verified Kura Zetu account.
                        </p>
                        <textarea
                            id="agent-numbers"
                            rows={7}
                            placeholder={"0712 345 678\n0798 765 432"}
                            value={numbers}
                            onChange={(event) => setNumbers(event.target.value)}
                        />
                        <button type="submit" className="rv-action ag-submit" disabled={busy || !numbers.trim()}>
                            <UserPlus aria-hidden="true" size={20} />
                            Add agents
                        </button>
                        {latest ? (
                            <div className="ag-result" aria-live="polite">
                                <p className="ag-added">
                                    Added {latest.approved.length}. Refused {latest.refused.length}.
                                </p>
                                {latest.refused.length ? (
                                    <ul className="ag-refused">
                                        {latest.refused.map((row, index) => (
                                            <li key={`${row.phone}-${index}`}>
                                                <strong>{row.phone}</strong>
                                                {row.reason}
                                            </li>
                                        ))}
                                    </ul>
                                ) : null}
                            </div>
                        ) : null}
                    </form>

                    <div className="ag-list">
                        <div className="rv-applications-tools ag-tools">
                            <input
                                className="rv-applications-filter"
                                type="search"
                                placeholder="Search by phone number"
                                aria-label="Search by phone number"
                                value={query}
                                onChange={(event) => setQuery(event.target.value)}
                            />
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
                        {representative.agents.length ? (
                            <DataTable table={agentsTable} label="Approved agents" />
                        ) : (
                            <p className="ag-empty">
                                {filtered ? "No agents match this search." : "No agents yet. Add their numbers on the left."}
                            </p>
                        )}
                    </div>
                </div>

                {representative.refused.length ? (
                    <section className="ag-history">
                        <h2>Refused numbers</h2>
                        <DataTable table={refusedTable} label="Refused numbers" />
                    </section>
                ) : null}
            </section>
        </Shell>
    );
}
