import React, {useCallback, useEffect, useMemo, useState} from "react";
import cookie from "react-cookies";

import {Alert, fetchAlerts} from "../review/api";
import {Alerts} from "../review";
import "../review/review.css";

type Place = {id: number; name: string} | null;
type Agent = {id: number; phone: string; registered_at: string; county: Place; constituency: Place; ward: Place};
type Refused = {phone: string; reason: string; at?: string};
type Listing =
    | {representative: false}
    | {representative: true; party: string; agents: Agent[]; refused: Refused[]};

const API = "/api/results/agents/";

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

type Level = "county" | "constituency" | "ward";

/** A party representative registers, finds and revokes the party's agents. */
export default function PartyAgents() {
    const [listing, setListing] = useState<Listing | null>(null);
    const [numbers, setNumbers] = useState("");
    const [error, setError] = useState<string | null>(null);
    const [latest, setLatest] = useState<{approved: string[]; refused: Refused[]} | null>(null);
    const [query, setQuery] = useState("");
    const [filters, setFilters] = useState<Record<Level, string>>({county: "", constituency: "", ward: ""});
    const [alerts, setAlerts] = useState<Alert[]>([]);
    const [nominee, setNominee] = useState("");
    const [nominated, setNominated] = useState<string | null>(null);

    useEffect(() => {
        fetchAlerts()
            .then(setAlerts)
            .catch(() => setAlerts([]));
    }, []);

    const load = useCallback(() => {
        const params = new URLSearchParams({q: query, ...filters});
        send<Listing>(`${API}?${params}`)
            .then(setListing)
            .catch((problem: Error) => setError(problem.message));
    }, [query, filters]);

    useEffect(load, [load]);

    const places = useMemo(() => {
        const found: Record<Level, Map<number, string>> = {county: new Map(), constituency: new Map(), ward: new Map()};
        if (listing?.representative) {
            for (const agent of listing.agents) {
                for (const level of ["county", "constituency", "ward"] as Level[]) {
                    const place = agent[level];
                    if (place) found[level].set(place.id, place.name);
                }
            }
        }
        return found;
    }, [listing]);

    if (!listing) return <Page>{error ? <p className="rv-error">{error}</p> : <p className="rv-quiet">Loading…</p>}</Page>;
    if (!listing.representative) {
        return (
            <Page>
                <h1>Party agents</h1>
                <p>This page is for party representatives. A staff member approves each representative.</p>
            </Page>
        );
    }

    const register = async (event: React.FormEvent) => {
        event.preventDefault();
        setError(null);
        const phones = numbers
            .split(/[\s,;]+/)
            .map((n) => n.trim())
            .filter(Boolean);
        if (!phones.length) return;
        try {
            setLatest(await send(API, {phones}));
            setNumbers("");
            load();
        } catch (problem) {
            setError((problem as Error).message);
        }
    };

    const revoke = async (agent: Agent) => {
        if (!window.confirm(`Revoke ${agent.phone}? Their unconfirmed uploads will no longer be shown.`)) return;
        try {
            await send(`${API}${agent.id}/revoke/`, {});
            load();
        } catch (problem) {
            setError((problem as Error).message);
        }
    };

    return (
        <Page>
            <h1>{listing.party} agents</h1>
            <Alerts alerts={alerts} />
            <form onSubmit={register} className="rv-history">
                <label htmlFor="agent-numbers">
                    <strong>Add agents by phone number</strong>
                </label>
                <p className="rv-quiet">One number per line, or separated by commas. Each needs a verified Kura Zetu account.</p>
                <textarea
                    id="agent-numbers"
                    rows={5}
                    value={numbers}
                    onChange={(event) => setNumbers(event.target.value)}
                    style={{width: "100%", font: "inherit", padding: 8}}
                />
                <button type="submit" className="rv-primary">
                    Add agents
                </button>
            </form>
            {latest ? (
                <p aria-live="polite">
                    Added {latest.approved.length}. Refused {latest.refused.length}.
                </p>
            ) : null}
            {error ? <p className="rv-error">{error}</p> : null}

            <h2>Approved agents</h2>
            <div style={{display: "flex", gap: 8, flexWrap: "wrap"}}>
                <input
                    aria-label="Search by phone number"
                    placeholder="Search by phone number"
                    value={query}
                    onChange={(event) => setQuery(event.target.value)}
                />
                {(["county", "constituency", "ward"] as Level[]).map((level) => (
                    <select
                        key={level}
                        aria-label={`Filter by ${level}`}
                        value={filters[level]}
                        onChange={(event) => setFilters({...filters, [level]: event.target.value})}
                    >
                        <option value="">Every {level}</option>
                        {Array.from(places[level]).map(([id, name]) => (
                            <option key={id} value={id}>
                                {name}
                            </option>
                        ))}
                    </select>
                ))}
            </div>
            <table className="rv-table">
                <thead>
                    <tr>
                        <th scope="col">Phone</th>
                        <th scope="col">County</th>
                        <th scope="col">Constituency</th>
                        <th scope="col">Ward</th>
                        <th scope="col">Added</th>
                        <th scope="col" />
                    </tr>
                </thead>
                <tbody>
                    {listing.agents.map((agent) => (
                        <tr key={agent.id}>
                            <td>{agent.phone}</td>
                            <td>{agent.county?.name ?? "—"}</td>
                            <td>{agent.constituency?.name ?? "—"}</td>
                            <td>{agent.ward?.name ?? "—"}</td>
                            <td>{new Date(agent.registered_at).toLocaleDateString()}</td>
                            <td>
                                <button className="rv-link" onClick={() => revoke(agent)}>
                                    Revoke
                                </button>
                            </td>
                        </tr>
                    ))}
                </tbody>
            </table>
            {listing.agents.length === 0 ? <p>No agents found.</p> : null}

            <h2>Party reviewers</h2>
            <form
                className="rv-history"
                onSubmit={async (event) => {
                    event.preventDefault();
                    setNominated(null);
                    try {
                        await send(`${API}reviewers/`, {phone: nominee});
                        setNominated(`${nominee} is nominated. A staff member approves each party reviewer.`);
                        setNominee("");
                    } catch (problem) {
                        setNominated((problem as Error).message);
                    }
                }}
            >
                <label htmlFor="reviewer-number">
                    <strong>Nominate a party reviewer by phone number</strong>
                </label>
                <input id="reviewer-number" value={nominee} onChange={(event) => setNominee(event.target.value)} />
                <button type="submit" className="rv-primary">
                    Nominate
                </button>
                {nominated ? <p aria-live="polite">{nominated}</p> : null}
            </form>

            <h2>Refused numbers</h2>
            {listing.refused.length === 0 ? <p>None.</p> : null}
            <ul className="rv-list">
                {listing.refused.map((row, index) => (
                    <li key={`${row.phone}-${index}`}>
                        {row.phone}: {row.reason}
                    </li>
                ))}
            </ul>
        </Page>
    );
}

function Page({children}: {children: React.ReactNode}) {
    return (
        <div className="rv">
            <header className="rv-nav">
                <a className="rv-brand" href="/ui/">
                    Kura Zetu
                </a>
                <span>Party agents</span>
            </header>
            <main className="rv-main">{children}</main>
        </div>
    );
}
