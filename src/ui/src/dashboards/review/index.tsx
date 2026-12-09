import React, {useCallback, useEffect, useRef, useState} from "react";

import {
    Alert,
    Entry,
    History,
    Home,
    Item,
    MyReview,
    RequestError,
    StaffStats,
    fetchAlerts,
    reviewRequest,
} from "./api";
import "./review.css";

type Screen = {name: "home"} | {name: "review"; item: Item} | {name: "history"; id: number} | {name: "mine"};

const CHECKLIST_QUESTIONS: Record<string, {label: string; answers: Array<[string, string]>}> = {
    valid_total: {
        label: "Total valid votes as written on the form",
        answers: [
            ["blank", "Blank"],
            ["unreadable", "Cannot read"],
        ],
    },
    registered_voters: {
        label: "Registered voters",
        answers: [
            ["filled", "Filled"],
            ["blank", "Blank"],
            ["unreadable", "Cannot read"],
        ],
    },
    blank_count: {
        label: "Is any candidate's count left blank?",
        answers: [
            ["yes", "Yes"],
            ["no", "No"],
        ],
    },
    figure_changed: {
        label: "Is any vote figure written over, added to, or corrected?",
        answers: [
            ["yes", "Yes"],
            ["no", "No"],
            ["cannot_tell", "Cannot tell"],
        ],
    },
    presiding_signature: {
        label: "Presiding officer's signature",
        answers: [
            ["present", "Present"],
            ["absent", "Absent"],
            ["cannot_tell", "Cannot tell"],
        ],
    },
    deputy_signature: {
        label: "Deputy presiding officer's signature",
        answers: [
            ["present", "Present"],
            ["absent", "Absent"],
            ["cannot_tell", "Cannot tell"],
        ],
    },
    stamp: {
        label: "Official stamp",
        answers: [
            ["present", "Present"],
            ["absent", "Absent"],
            ["cannot_tell", "Cannot tell"],
        ],
    },
    agent_signatures: {
        label: "Agents' signatures",
        answers: [
            ["at_least_one", "At least one"],
            ["none", "None"],
            ["cannot_tell", "Cannot tell"],
        ],
    },
};

const RACE_NAMES: Record<string, string> = {
    president: "President",
    governor: "Governor",
    senator: "Senator",
    women_rep: "Woman Representative",
    mp: "Member of the National Assembly",
    mca: "Member of the County Assembly",
};

const POLL_MS = 10_000;
// When this reviewer last opened the home screen's alerts.
const SEEN_KEY = "review-alerts-seen";

/** The reviewer dashboard: home, one review at a time, and its history. */
export default function ReviewDashboard() {
    const [home, setHome] = useState<Home | null>(null);
    const [offline, setOffline] = useState(false);
    const [screen, setScreen] = useState<Screen>({name: "home"});
    const [error, setError] = useState<string | null>(null);
    const lastPriority = useRef<number | null>(null);
    const [priorityRose, setPriorityRose] = useState(false);
    const [alerts, setAlerts] = useState<Alert[]>([]);
    const [seenAt, setSeenAt] = useState(() => window.localStorage.getItem(SEEN_KEY) ?? "");

    const load = useCallback(async () => {
        try {
            const [data, found] = await Promise.all([reviewRequest<Home>(""), fetchAlerts()]);
            setOffline(false);
            setHome(data);
            setAlerts(found);
            const priority = data?.counts?.priority ?? 0;
            if (lastPriority.current !== null && priority > lastPriority.current) setPriorityRose(true);
            lastPriority.current = priority;
        } catch {
            setOffline(true);
        }
    }, []);

    useEffect(() => {
        load();
        const timer = window.setInterval(load, POLL_MS);
        return () => window.clearInterval(timer);
    }, [load]);

    const fresh = alerts.filter((alert) => alert.at > seenAt && !alert.withdrawn);
    // The tab title shows new alerts to a reviewer working in another tab.
    useEffect(() => {
        document.title = fresh.length ? `(${fresh.length}) Reviewer dashboard` : "Reviewer dashboard";
    }, [fresh.length]);

    const reviewNext = async () => {
        setError(null);
        try {
            const item = await reviewRequest<Item>("next/", {method: "POST"});
            if (item) setScreen({name: "review", item});
            else setError("Nothing is waiting for review.");
        } catch (problem) {
            setError((problem as Error).message);
        }
        load();
    };

    const resume = async (id: number) => {
        try {
            const item = await reviewRequest<Item>(`items/${id}/`);
            if (item) setScreen({name: "review", item});
        } catch (problem) {
            setError((problem as Error).message);
            load();
        }
    };

    if (!home) {
        return <Shell offline={offline}>{offline ? null : <p className="rv-quiet">Loading…</p>}</Shell>;
    }
    const openHome = () => {
        const now = new Date().toISOString();
        window.localStorage.setItem(SEEN_KEY, now);
        setSeenAt(now);
        setPriorityRose(false);
        setScreen({name: "home"});
    };

    const take = async (id: number) => {
        setError(null);
        try {
            const item = await reviewRequest<Item>(`items/${id}/take/`, {method: "POST"});
            if (item) setScreen({name: "review", item});
        } catch (problem) {
            setError((problem as Error).message);
        }
    };

    if (!home.may_review && !home.party_reviewer)
        return (
            <Shell offline={offline} wide>
                <Apply home={home} onApplied={load} />
            </Shell>
        );

    const bar = (
        <Bar
            offline={offline}
            priorityRose={priorityRose}
            fresh={fresh}
            onOpen={openHome}
            onReview={screen.name === "review"}
        />
    );

    if (screen.name === "review") {
        return (
            <Shell bar={bar} wide>
                <ReviewScreen
                    item={screen.item}
                    onStored={(id) => setScreen({name: "history", id})}
                    onSkipped={() => {
                        setScreen({name: "home"});
                        load();
                    }}
                />
            </Shell>
        );
    }
    if (screen.name === "history") {
        return (
            <Shell bar={bar}>
                <HistoryScreen id={screen.id} onNext={home.may_review ? reviewNext : openHome} onHome={openHome} />
            </Shell>
        );
    }
    if (screen.name === "mine") {
        return (
            <Shell bar={bar}>
                <MyReviews onOpen={(id) => setScreen({name: "history", id})} onHome={openHome} />
            </Shell>
        );
    }
    return (
        <Shell bar={bar}>
            <section className="rv-home">
                <h1>Review uploads</h1>
                <Alerts alerts={alerts} />
                <div className="rv-counts" aria-live="polite">
                    <p>
                        <strong>{home.counts?.priority ?? 0}</strong> priority items waiting
                    </p>
                    <p>
                        <strong>{home.counts?.other ?? 0}</strong> other items waiting
                    </p>
                </div>
                {home.holding ? (
                    <button className="rv-primary" onClick={() => resume(home.holding!.id)}>
                        Continue your review ({minutesLeft(home.holding.held_until)} min left)
                    </button>
                ) : home.party_reviewer ? (
                    <ul className="rv-list">
                        {home.items?.map((row) => (
                            <li key={row.id}>
                                <button className="rv-link" onClick={() => take(row.id)}>
                                    Review {row.station} · {RACE_NAMES[row.race] ?? row.race} · {row.reason}
                                </button>
                            </li>
                        ))}
                        {home.items?.length ? null : <li>No alerted items to review.</li>}
                    </ul>
                ) : (
                    <button className="rv-primary" onClick={reviewNext}>
                        Review next
                    </button>
                )}
                {error ? <p className="rv-error">{error}</p> : null}
                <button className="rv-link" onClick={() => setScreen({name: "mine"})}>
                    My reviews
                </button>
                {home.staff ? <Staff /> : null}
            </section>
        </Shell>
    );
}

function minutesLeft(until: string) {
    return Math.max(0, Math.ceil((new Date(until).getTime() - Date.now()) / 60_000));
}

function Shell({children, bar, offline, wide}: {children: React.ReactNode; bar?: React.ReactNode; offline?: boolean; wide?: boolean}) {
    return (
        <div className="rv">
            <header className="rv-nav">
                <a className="rv-brand" href="/ui/">
                    Kura Zetu
                </a>
                <span>Reviewer dashboard</span>
            </header>
            {bar ?? (offline ? <p className="rv-bar rv-bar-alert">The connection to the server is lost.</p> : null)}
            <p className="rv-narrow">The reviewer dashboard needs a tablet or a larger screen.</p>
            <main className={wide ? "rv-main rv-main-wide" : "rv-main"}>{children}</main>
        </div>
    );
}

const LEVEL_LABELS: Record<string, string> = {
    confirmed: "Seen by a reviewer",
    soft: "Automated check, not yet reviewed",
};

/** Alerts newest first, confirmed above soft. A withdrawn soft alert is struck through. */
export function Alerts({alerts}: {alerts: Alert[]}) {
    if (!alerts.length) return null;
    return (
        <ul className="rv-alerts" aria-label="Alerts">
            {alerts.map((alert) => (
                <li key={alert.id} className={`rv-alert rv-alert-${alert.level || "soft"}`}>
                    {alert.withdrawn ? <s>{alert.text}</s> : alert.text}
                    <small>
                        {LEVEL_LABELS[alert.level] ?? "Priority review waiting"} · {new Date(alert.at).toLocaleString()}
                    </small>
                </li>
            ))}
        </ul>
    );
}

function Bar({
    offline,
    priorityRose,
    fresh,
    onOpen,
    onReview,
}: {
    offline: boolean;
    priorityRose: boolean;
    fresh: Alert[];
    onOpen: () => void;
    onReview: boolean;
}) {
    if (offline) return <p className="rv-bar rv-bar-alert">The connection to the server is lost.</p>;
    if (fresh.length) {
        const confirmed = fresh.filter((alert) => alert.level === "confirmed").length;
        return (
            <button
                className="rv-bar"
                onClick={() => {
                    if (onReview && !window.confirm("Your current item is kept for you. Open the alerts?")) return;
                    onOpen();
                }}
            >
                {fresh.length} new: {confirmed} seen by a reviewer, {fresh.length - confirmed} automated. {fresh[0].text}
            </button>
        );
    }
    if (!priorityRose) return null;
    return (
        <button
            className="rv-bar"
            onClick={() => {
                if (onReview && !window.confirm("Your current item is kept for you. Open the home screen?")) return;
                onOpen();
            }}
        >
            A priority review is waiting.
        </button>
    );
}

function Apply({home, onApplied}: {home: Home; onApplied: () => void}) {
    const [error, setError] = useState<string | null>(null);
    const text: Record<string, string> = {
        applied: "Your application is waiting for a staff member to approve it.",
        declined: "Your application to review was declined.",
        removed: "Your reviewer access was removed.",
        approved: "Party reviewers work from the alerts sent to their party.",
    };
    return (
        <section className="rv-apply">
            <div className="rv-apply-text">
                <h1>Read results forms nobody has confirmed yet</h1>
                <p>
                    Some stations get one upload, and the machine reading of its photo does not match what was typed.
                    A reviewer reads the photo and types each figure exactly as written. That reading counts as one
                    more support for the result.
                </p>
                <ul>
                    <li>You get one photo at a time. You cannot pick a station, and you never get your own ward.</li>
                    <li>You type the figures before you see anyone else&apos;s.</li>
                    <li>You cannot approve, reject or change a result.</li>
                </ul>
                {home.grant ? (
                    <p className="rv-apply-status">{text[home.grant]}</p>
                ) : (
                    <button
                        className="rv-primary"
                        onClick={async () => {
                            try {
                                await reviewRequest("apply/", {method: "POST"});
                                onApplied();
                            } catch (problem) {
                                setError((problem as Error).message);
                            }
                        }}
                    >
                        Apply to review
                    </button>
                )}
                {error ? <p className="rv-error">{error}</p> : null}
            </div>
            <div className="rv-apply-picture" aria-hidden="true">
                <div className="rv-apply-photo">
                    {Array.from({length: 7}, (_, row) => (
                        <span key={row} />
                    ))}
                </div>
                <div className="rv-apply-boxes">
                    {Array.from({length: 4}, (_, row) => (
                        <span key={row} />
                    ))}
                </div>
            </div>
        </section>
    );
}

function Photo({src}: {src: string}) {
    const [zoom, setZoom] = useState(1);
    const [turns, setTurns] = useState(0);
    return (
        <section className="rv-photo" aria-label="Photograph of the form">
            <div className="rv-photo-tools">
                <button onClick={() => setZoom((z) => Math.min(z * 1.5, 8))}>Zoom in</button>
                <button onClick={() => setZoom((z) => Math.max(z / 1.5, 1))}>Zoom out</button>
                <button onClick={() => setTurns((t) => (t + 1) % 4)}>Rotate</button>
                <button
                    onClick={() => {
                        setZoom(1);
                        setTurns(0);
                    }}
                >
                    Whole page
                </button>
            </div>
            <div className="rv-photo-scroll">
                <img
                    src={src}
                    alt="The results form"
                    draggable={false}
                    onContextMenu={(event) => event.preventDefault()}
                    style={{width: `${zoom * 100}%`, transform: `rotate(${turns * 90}deg)`}}
                />
            </div>
        </section>
    );
}

type Draft = {votes: Record<string, string>; rejected: string; disputed: string; checklist: Record<string, string>};

function emptyDraft(): Draft {
    return {votes: {}, rejected: "", disputed: "", checklist: {}};
}

function ReviewScreen({item, onStored, onSkipped}: {item: Item; onStored: (id: number) => void; onSkipped: () => void}) {
    const key = `review-draft-${item.id}`;
    const [draft, setDraft] = useState<Draft>(() => {
        const kept = window.sessionStorage.getItem(key);
        return kept ? (JSON.parse(kept) as Draft) : emptyDraft();
    });
    const [confirming, setConfirming] = useState(false);
    const [skipping, setSkipping] = useState<null | "choose" | "unreadable">(null);
    const [error, setError] = useState<string | null>(null);
    const form = useRef<HTMLFormElement>(null);

    // Kept in this browser until the item's time runs out; never sent.
    useEffect(() => {
        window.sessionStorage.setItem(key, JSON.stringify(draft));
    }, [key, draft]);

    const figures = [...item.candidates.map((c) => draft.votes[c.id] ?? ""), draft.rejected, draft.disputed];
    const complete = figures.every((value) => value !== "") && item.checklist.every((q) => (draft.checklist[q] ?? "") !== "");

    const digits = (value: string) => value.replace(/\D/g, "");

    const submit = async () => {
        setError(null);
        const total = draft.checklist.valid_total;
        try {
            const stored = await reviewRequest<{review: number}>(`items/${item.id}/reading/`, {
                method: "POST",
                body: {
                    votes: Object.fromEntries(item.candidates.map((c) => [c.id, Number(draft.votes[c.id])])),
                    rejected_votes: Number(draft.rejected),
                    disputed_votes: Number(draft.disputed),
                    checklist: {...draft.checklist, valid_total: /^\d+$/.test(total) ? Number(total) : total},
                },
            });
            if (stored) {
                window.sessionStorage.removeItem(key);
                onStored(item.id);
            }
        } catch (problem) {
            setConfirming(false);
            setError((problem as Error).message);
        }
    };

    const skip = async (body: Record<string, string>) => {
        try {
            await reviewRequest(`items/${item.id}/skip/`, {method: "POST", body});
            window.sessionStorage.removeItem(key);
            if (body.reason === "unreadable") onStored(item.id);
            else onSkipped();
        } catch (problem) {
            setError((problem as Error).message);
        }
    };

    // Enter moves to the next empty box or question, and submits when none is left.
    const onKeyDown = (event: React.KeyboardEvent<HTMLFormElement>) => {
        if (event.key !== "Enter" || (event.target as HTMLElement).tagName === "BUTTON") return;
        event.preventDefault();
        const fields = Array.from(form.current?.querySelectorAll<HTMLInputElement>("[data-entry]") ?? []);
        const empty = fields.find((field) => (field.type === "radio" ? !draft.checklist[field.name] : field.value === ""));
        if (empty) empty.focus();
        else if (complete) setConfirming(true);
    };

    return (
        <div className="rv-workspace">
            <Photo src={item.photo} />
            <aside className="rv-panel">
                <p className="rv-form-name">
                    Form {item.form} · {RACE_NAMES[item.race] ?? item.race}
                </p>
                <h1>Type the figures exactly as they are written on the form.</h1>
                <p className="rv-quiet">Your item is kept for {minutesLeft(item.held_until)} more minutes.</p>
                <form
                    ref={form}
                    onKeyDown={onKeyDown}
                    onSubmit={(event) => {
                        event.preventDefault();
                        if (complete) setConfirming(true);
                    }}
                >
                    <fieldset className="rv-tally">
                        <legend>Votes</legend>
                        {item.candidates.map((candidate) => (
                            <label key={candidate.id}>
                                <span>
                                    {candidate.name}
                                    <small>{candidate.party}</small>
                                </span>
                                <input
                                    data-entry
                                    inputMode="numeric"
                                    autoComplete="off"
                                    value={draft.votes[candidate.id] ?? ""}
                                    onChange={(event) =>
                                        setDraft({...draft, votes: {...draft.votes, [candidate.id]: digits(event.target.value)}})
                                    }
                                />
                            </label>
                        ))}
                        <label>
                            <span>Rejected votes</span>
                            <input
                                data-entry
                                inputMode="numeric"
                                autoComplete="off"
                                value={draft.rejected}
                                onChange={(event) => setDraft({...draft, rejected: digits(event.target.value)})}
                            />
                        </label>
                        <label>
                            <span>Disputed votes</span>
                            <input
                                data-entry
                                inputMode="numeric"
                                autoComplete="off"
                                value={draft.disputed}
                                onChange={(event) => setDraft({...draft, disputed: digits(event.target.value)})}
                            />
                        </label>
                    </fieldset>
                    {item.checklist.map((question) => (
                        <fieldset key={question} className="rv-question">
                            <legend>{CHECKLIST_QUESTIONS[question].label}</legend>
                            {question === "valid_total" ? (
                                <input
                                    data-entry
                                    inputMode="numeric"
                                    autoComplete="off"
                                    aria-label="Total valid votes as a number"
                                    placeholder="Number"
                                    value={/^\d+$/.test(draft.checklist.valid_total ?? "") ? draft.checklist.valid_total : ""}
                                    onChange={(event) =>
                                        setDraft({...draft, checklist: {...draft.checklist, valid_total: digits(event.target.value)}})
                                    }
                                />
                            ) : null}
                            {CHECKLIST_QUESTIONS[question].answers.map(([value, label]) => (
                                <label key={value} className="rv-choice">
                                    <input
                                        data-entry
                                        type="radio"
                                        name={question}
                                        checked={draft.checklist[question] === value}
                                        onChange={() => setDraft({...draft, checklist: {...draft.checklist, [question]: value}})}
                                    />
                                    {label}
                                </label>
                            ))}
                        </fieldset>
                    ))}
                    {error ? <p className="rv-error">{error}</p> : null}
                    {confirming ? (
                        <div className="rv-confirm" role="alertdialog" aria-label="Confirm your reading">
                            <p>Your reading cannot be changed once stored. Earlier reviews of this item are then shown.</p>
                            <button type="button" className="rv-primary" onClick={submit} autoFocus>
                                Store my reading
                            </button>
                            <button type="button" className="rv-link" onClick={() => setConfirming(false)}>
                                Go back
                            </button>
                        </div>
                    ) : (
                        <button type="submit" className="rv-primary" disabled={!complete}>
                            Submit
                        </button>
                    )}
                </form>
                {skipping === null ? (
                    <button className="rv-link" onClick={() => setSkipping("choose")}>
                        Skip
                    </button>
                ) : null}
                {skipping === "choose" ? (
                    <div className="rv-skip">
                        <button onClick={() => setSkipping("unreadable")}>I cannot read the photograph</button>
                        <button onClick={() => skip({reason: "other"})}>Skip for another reason</button>
                        <button className="rv-link" onClick={() => setSkipping(null)}>
                            Go back
                        </button>
                    </div>
                ) : null}
                {skipping === "unreadable" ? (
                    <div className="rv-skip">
                        <p>Which part cannot be read?</p>
                        <button onClick={() => skip({reason: "unreadable", part: "figures"})}>The candidate figures</button>
                        <button onClick={() => skip({reason: "unreadable", part: "totals"})}>The totals</button>
                        <button onClick={() => skip({reason: "unreadable", part: "whole"})}>The whole photograph</button>
                    </div>
                ) : null}
            </aside>
        </div>
    );
}

function cell(entry: Entry, key: string) {
    if (entry.kind !== "reading") return "—";
    if (key === "rejected") return entry.rejected;
    if (key === "disputed") return entry.disputed;
    return entry.votes?.[key];
}

function HistoryScreen({id, onNext, onHome}: {id: number; onNext: () => void; onHome: () => void}) {
    const [history, setHistory] = useState<History | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [answers, setAnswers] = useState<Record<string, string>>({});

    useEffect(() => {
        reviewRequest<History>(`items/${id}/history/`)
            .then(setHistory)
            .catch((problem: RequestError) => setError(problem.message));
    }, [id]);

    if (error) return <p className="rv-error">{error}</p>;
    if (!history) return <p className="rv-quiet">Loading…</p>;
    const entries = [history.own, ...history.earlier];
    const rows: Array<[string, string]> = [
        ...history.candidates.map((c): [string, string] => [String(c.id), c.name]),
        ["rejected", "Rejected votes"],
        ["disputed", "Disputed votes"],
    ];

    return (
        <section className="rv-history">
            <h1>Reviews of this item</h1>
            <p>Reason it was reviewed: {history.reason}</p>
            {history.equals_uploader !== undefined ? (
                <p>
                    Your reading {history.equals_uploader ? "equals" : "differs from"} the uploader's.{" "}
                    {history.equals_machine === null || history.equals_machine === undefined
                        ? "The machine did not read every figure."
                        : `It ${history.equals_machine ? "equals" : "differs from"} the machine reading.`}
                </p>
            ) : null}
            {history.sum !== undefined ? (
                <p>
                    Sum of your candidate figures: {history.sum}. Total valid votes you read: {String(history.written_total)}.
                </p>
            ) : null}
            <table className="rv-table">
                <thead>
                    <tr>
                        <th scope="col">Entry</th>
                        {entries.map((entry, index) => (
                            <th scope="col" key={entry.id}>
                                {index === 0 ? "You" : entry.party ? `${entry.source}, ${entry.party}` : entry.source}
                                <small>{new Date(entry.at).toLocaleString()}</small>
                            </th>
                        ))}
                    </tr>
                </thead>
                <tbody>
                    {rows.map(([key, label]) => {
                        const values = entries.map((entry) => cell(entry, key));
                        const differ = new Set(values.map(String)).size > 1;
                        return (
                            <tr key={key} className={differ ? "rv-differs" : undefined}>
                                <th scope="row">
                                    {label}
                                    {differ ? <span className="rv-differs-label"> · differs</span> : null}
                                </th>
                                {values.map((value, index) => (
                                    <td key={index}>{value}</td>
                                ))}
                            </tr>
                        );
                    })}
                </tbody>
            </table>
            {history.changed_form ? (
                <div className="rv-changed">
                    <h2>The two photographs</h2>
                    <div className="rv-pair">
                        <img src={history.changed_form.earlier_photo} alt="The earlier photograph" draggable={false} />
                        <img src={history.photo} alt="The photograph you read" draggable={false} />
                    </div>
                    {history.changed_form.differences.map((difference) => (
                        <fieldset key={difference.id} className="rv-question">
                            <legend>
                                {difference.part}: {difference.kind}
                            </legend>
                            {[
                                ["seen", "I can see this"],
                                ["not_seen", "I cannot see this"],
                                ["cannot_tell", "Cannot tell"],
                            ].map(([value, label]) => (
                                <label key={value} className="rv-choice">
                                    <input
                                        type="radio"
                                        name={`difference-${difference.id}`}
                                        checked={(answers[difference.id] ?? difference.answer) === value}
                                        onChange={() => setAnswers({...answers, [difference.id]: value})}
                                    />
                                    {label}
                                </label>
                            ))}
                        </fieldset>
                    ))}
                    <button
                        className="rv-primary"
                        disabled={!Object.keys(answers).length}
                        onClick={() =>
                            reviewRequest(`items/${id}/differences/`, {method: "POST", body: {answers}}).catch(
                                (problem: RequestError) => setError(problem.message),
                            )
                        }
                    >
                        Save answers
                    </button>
                </div>
            ) : null}
            <button className="rv-primary" onClick={onNext}>
                Review next
            </button>
            <button className="rv-link" onClick={onHome}>
                Home
            </button>
        </section>
    );
}

function MyReviews({onOpen, onHome}: {onOpen: (id: number) => void; onHome: () => void}) {
    const [rows, setRows] = useState<MyReview[] | null>(null);
    useEffect(() => {
        reviewRequest<MyReview[]>("mine/").then(setRows);
    }, []);
    return (
        <section className="rv-history">
            <h1>My reviews</h1>
            {rows === null ? <p className="rv-quiet">Loading…</p> : null}
            {rows?.length === 0 ? <p>You have not stored a review yet.</p> : null}
            <ul className="rv-list">
                {rows?.map((row) => (
                    <li key={`${row.item}-${row.at}`}>
                        <button className="rv-link" onClick={() => onOpen(row.item)}>
                            {new Date(row.at).toLocaleString()} ·{" "}
                            {row.outcome === "stored" ? "Reading stored" : "Marked as cannot read"}
                            {row.station ? ` · ${row.station}` : ""}
                        </button>
                    </li>
                ))}
            </ul>
            <button className="rv-link" onClick={onHome}>
                Home
            </button>
        </section>
    );
}

function Staff() {
    const [stats, setStats] = useState<StaffStats | null>(null);
    useEffect(() => {
        reviewRequest<StaffStats>("staff/").then(setStats).catch(() => setStats(null));
    }, []);
    if (!stats) return null;
    return (
        <section className="rv-staff">
            <h2>Queue</h2>
            <ul className="rv-list">
                {Object.entries(stats.waiting).map(([reason, count]) => (
                    <li key={reason}>
                        {reason.replaceAll("_", " ")}: {count}
                    </li>
                ))}
            </ul>
            <p>Reviewers holding an item now: {stats.reviewers_active}</p>
            <p>Average wait: {stats.average_wait_minutes ?? "—"} minutes</p>
            <p>
                Items read twice: {stats.read_twice}. Readings differed on {stats.readings_differ}.
            </p>
        </section>
    );
}
