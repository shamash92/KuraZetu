import React, {useCallback, useEffect, useRef, useState} from "react";
import {ArrowLeft, ArrowRight, Clock3, History as HistoryIcon, TriangleAlert, Users} from "lucide-react";

import {Lockup} from "@/src/@/components/ui/brand";

import {
    Alert,
    Entry,
    History,
    Home,
    Item,
    MyReview,
    RequestError,
    RACE_NAMES,
    QueueFigures,
    fetchAlerts,
    reviewRequest,
} from "./api";
import Queue from "./queue";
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


/** The parts of the form a comparison can name, in words. */
const PART_NAMES: Record<string, string> = {
    candidate_votes: "Candidate votes",
    valid_votes_under_table: "Total valid votes under the table",
    valid_votes_in_counts: "Total valid votes in the station counts",
    registered_voters: "Registered voters",
    rejected: "Rejected ballot papers",
    rejection_objected: "Rejections objected to",
    disputed: "Disputed votes",
    declaration_signatures: "Declaration signatures",
    stamps: "Stamps",
    agents_table: "Agents' table",
    refusal_reasons: "Reasons for refusal to sign",
    comments: "Presiding officer's comments",
    identity: "Station details",
    other: "Another part",
};

/** The kinds of difference a comparison can report, in words. */
const KIND_NAMES: Record<string, string> = {
    figure_reads_differently: "A figure reads differently",
    digit_added: "A digit added",
    digit_written_over: "A digit written over",
    crossed_out: "Crossed out",
    correction_fluid: "Correction fluid",
    erasure: "Erased",
    mark_only_in_a: "A mark only in the first photo",
    mark_only_in_b: "A mark only in the photo you read",
    smudge_over_figure: "A smudge over a figure",
    other: "Another difference",
};

function clearDrafts(keep?: string) {
    for (const key of Object.keys(window.sessionStorage)) {
        if (key.startsWith("review-draft-") && key !== keep) window.sessionStorage.removeItem(key);
    }
}

const POLL_MS = 10_000;
// When this reviewer last opened the home screen's alerts.
const SEEN_KEY = "review-alerts-seen";

/** The reviewer dashboard: home, one review at a time, and its history. */
export default function ReviewDashboard() {
    const [home, setHome] = useState<Home | null>(null);
    const [offline, setOffline] = useState(false);
    const [screen, setScreen] = useState<Screen>({name: "home"});
    const [error, setError] = useState<string | null>(null);
    const identity = useRef<number | null | undefined>(undefined);
    const lastPriority = useRef<number | null>(null);
    const [priorityRose, setPriorityRose] = useState(false);
    const [alerts, setAlerts] = useState<Alert[]>([]);
    const [seenAt, setSeenAt] = useState(() => window.localStorage.getItem(SEEN_KEY) ?? "");

    const load = useCallback(async () => {
        try {
            const [data, found] = await Promise.all([reviewRequest<Home>(""), fetchAlerts()]);
            setOffline(false);
            if (!data?.may_review) clearDrafts();
            if (identity.current !== data?.reviewer || !data?.may_review) {
                if (identity.current !== undefined) clearDrafts();
                identity.current = data?.reviewer;
                setScreen({name: "home"});
            }
            setHome(data);
            setAlerts(found);
            const priority = data?.counts?.priority ?? 0;
            if (lastPriority.current !== null && priority > lastPriority.current) setPriorityRose(true);
            lastPriority.current = priority;
        } catch (problem) {
            if ([401, 403].includes((problem as RequestError).status)) {
                clearDrafts();
                setHome(null);
                setScreen({name: "home"});
            }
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
    if (!home.may_review && !home.staff) {
        return (
            <Shell offline={offline} wide>
                <Apply home={home} onApplied={load} />
            </Shell>
        );
    }

    const goHome = () => {
        setScreen({name: "home"});
        load();
    };

    const bar = (
        <Bar
            offline={offline}
            priorityRose={priorityRose}
            fresh={fresh}
            onOpen={() => {
                const now = new Date().toISOString();
                window.localStorage.setItem(SEEN_KEY, now);
                setSeenAt(now);
                setPriorityRose(false);
                setScreen({name: "home"});
            }}
            onReview={screen.name === "review"}
        />
    );

    if (home.may_review && screen.name === "review") {
        return (
            <Shell bar={bar} wide onBack={goHome}>
                <ReviewScreen
                    key={screen.item.held_until}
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
    if (home.may_review && screen.name === "history") {
        return (
            <Shell bar={bar} wide onBack={goHome}>
                {error ? <p className="rv-error">{error}</p> : null}
                <HistoryScreen key={screen.id} id={screen.id} onNext={reviewNext} onHome={goHome} />
            </Shell>
        );
    }
    if (home.may_review && screen.name === "mine") {
        return (
            <Shell bar={bar} onBack={goHome}>
                <MyReviews onOpen={(id) => setScreen({name: "history", id})} onHome={goHome} />
            </Shell>
        );
    }
    const {comparison, holding, counts, may_review: reviewer} = home;
    const waiting = home.additional || (counts?.priority ?? 0) + (counts?.other ?? 0) > 0;
    const remaining = holding ? minutesLeft(holding.held_until) : 0;
    return (
        <Shell bar={bar} wide>
            <section className="rv-home">
                <header className="rv-home-head">
                    <div>
                        <h1>{reviewer ? "Review uploads" : "Manage reviews"}</h1>
                        {reviewer && !comparison && holding ? (
                            <span className="rv-reservation">
                                <Clock3 aria-hidden="true" size={16} />
                                {remaining ? `${remaining} min left on your review` : "Reservation expired"}
                            </span>
                        ) : null}
                        {reviewer && !comparison && !holding && !waiting ? (
                            <p>Nothing is waiting for review.</p>
                        ) : null}
                    </div>
                    <div className="rv-home-actions">
                        {reviewer ? (
                            <button className="rv-shortcut" onClick={() => setScreen({name: "mine"})}>
                                <HistoryIcon aria-hidden="true" size={19} /> My reviews
                            </button>
                        ) : null}
                        {home.staff ? (
                            <a className={reviewer ? "rv-shortcut" : "rv-action"} href="/ui/review/applications/">
                                <Users aria-hidden="true" size={20} /> Approve reviewers
                            </a>
                        ) : null}
                        {reviewer && (comparison || holding || waiting) ? (
                            <button
                                className="rv-action"
                                onClick={() => {
                                    if (comparison) setScreen({name: "history", id: comparison});
                                    else if (holding) resume(holding.id);
                                    else reviewNext();
                                }}
                            >
                                {comparison ? "Continue comparing photos" : holding ? "Continue your review" : "Review next"}
                                <ArrowRight aria-hidden="true" size={21} />
                            </button>
                        ) : null}
                    </div>
                </header>
                {error ? <p className="rv-error">{error}</p> : null}
                <Alerts alerts={alerts} />
                <QueueStats key={`${home.staff}-${home.reviewer}`} refresh={home} reviewer={reviewer} />
                {home.staff ? <Queue refresh={home} /> : null}
            </section>
        </Shell>
    );
}

function minutesLeft(until: string) {
    return Math.max(0, Math.ceil((new Date(until).getTime() - Date.now()) / 60_000));
}

/** Leaves the dashboard for the page the person came from, or the site home. */
function leave() {
    if (window.history.length > 1) window.history.back();
    else window.location.assign("/");
}

/** The reviewer dashboard's page frame: nav, alert bar and main area. */
export function Shell({
    children,
    bar,
    offline,
    wide,
    onBack = leave,
    title = "Reviewer dashboard",
    anyWidth,
}: {
    children: React.ReactNode;
    bar?: React.ReactNode;
    offline?: boolean;
    wide?: boolean;
    onBack?: () => void;
    title?: string;
    /** Show the page on phones too, instead of asking for a larger screen. */
    anyWidth?: boolean;
}) {
    return (
        <div className="rv">
            <header className="rv-nav">
                <button className="rv-back" type="button" onClick={onBack}>
                    <ArrowLeft size={18} strokeWidth={2.25} aria-hidden="true" />
                    Back
                </button>
                <a className="rv-brand" href="/" aria-label="Kura Zetu home">
                    <Lockup width={112} />
                </a>
                <span className="rv-nav-title">{title}</span>
            </header>
            {bar ?? (offline ? <p className="rv-bar rv-bar-alert">The connection to the server is lost.</p> : null)}
            {anyWidth ? null : <p className="rv-narrow">{title} needs a tablet or a larger screen.</p>}
            <main className={`rv-main${wide ? " rv-main-wide" : ""}${anyWidth ? " rv-main-any" : ""}`}>
                {children}
            </main>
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
        approved: home.party ? "Party reviewers work from the alerts sent to their party." : "Check your phone verification, polling centre and account role before reviewing.",
    };
    return (
        <section className="rv-apply">
            <h1>Volunteer to check conflicting results forms</h1>
            <p className="rv-apply-tagline">Read the photo, type the figures, and help confirm the result.</p>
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
            <ApplyPicture />
        </section>
    );
}

/** A results form under a magnifying glass, read figure by figure. */
function ApplyPicture() {
    return (
        <figure className="rv-apply-picture" aria-hidden="true">
            <svg viewBox="0 0 560 740" preserveAspectRatio="xMidYMid slice">
                <defs>
                    <pattern id="rv-dots" width="24" height="24" patternUnits="userSpaceOnUse">
                        <circle cx="2" cy="2" r="1.2" fill="#555" />
                    </pattern>
                    <pattern id="rv-row" width="420" height="74" patternUnits="userSpaceOnUse">
                        <path d="M0 0H420M275 0V74" stroke="#666" strokeWidth="2" />
                        <path d="M20 31H189M20 47H136" stroke="#b4b3ad" strokeWidth="8" />
                    </pattern>
                    <filter id="rv-grain">
                        <feTurbulence baseFrequency=".6" numOctaves={3} />
                    </filter>
                </defs>
                <rect width="560" height="740" fill="url(#rv-dots)" />
                <g transform="translate(-81 159) rotate(-12 240 310)">
                    <rect width="490" height="680" rx="7" fill="#e9e8e2" />
                    <path d="M35 47H242" stroke="#212121" strokeWidth="15" />
                    <path d="M35 72H310" stroke="#aaa9a3" strokeWidth="7" />
                    <g transform="translate(35 110)">
                        <rect width="420" height="518" fill="url(#rv-row)" stroke="#555" />
                        <path d="M0 0H420" stroke="#222" strokeWidth="5" />
                        <g fill="none" stroke="#282828" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round">
                            <path d="M316 30l11-10-5 35m18-25q10-20 20-7t-23 32l23-2m12-31h21l-19 34" />
                            <path d="M326 102q-6 28 5 26t11-26q-4-17-16 0M379 95q-26-4-22 13t20-6l-12 27" />
                            <path d="M324 254l12-11-6 34m23-34h20l-17 35M366 317l-21 22h26m-8-18-5 31M324 400l13-10-5 35m21-33h22l-18 34" />
                        </g>
                    </g>
                    <rect width="490" height="680" filter="url(#rv-grain)" opacity=".16" />
                </g>
                <path d="M434 450L597 613" stroke="#121212" strokeWidth="71" />
                <path d="M434 450L597 613" stroke="#c4ff5e" strokeWidth="49" />
                <circle cx="339" cy="355" r="155" fill="#121212" />
                <circle cx="339" cy="355" r="133" fill="#faf9f6" stroke="#c4ff5e" strokeWidth="27" />
                <g transform="translate(339 355) rotate(-12)" fill="none">
                    <path d="M-105-80H105M-105 80H105" stroke="#858581" strokeWidth="3" />
                    <path
                        d="M-85-14l26-25-12 80M-26-18Q-12-53 10-35T-34 38l48-3M73-44Q33-15 36 23Q42 54 69 30T70-6Q55-13 39 5"
                        stroke="#141414"
                        strokeWidth="10"
                        strokeLinejoin="round"
                        strokeLinecap="round"
                    />
                </g>
            </svg>
        </figure>
    );
}

type View = {scale: number; x: number; y: number};

const FIT: View = {scale: 1, x: 0, y: 0};
const MAX_SCALE = 8;

/** Zoom the view by a factor while the point (px, py) stays under the
 * pointer. Coordinates are relative to the canvas centre. */
function zoomAt(view: View, factor: number, px: number, py: number): View {
    const scale = Math.min(Math.max(view.scale * factor, 1), MAX_SCALE);
    if (scale === 1) return FIT;
    const ratio = scale / view.scale;
    return {scale, x: px - ratio * (px - view.x), y: py - ratio * (py - view.y)};
}

/** The form photo: wheel or pinch to zoom, drag to move, double-click to
 * zoom in, and an optional maximise button that fills the window. */
function Photo({src, caption, maximise = true}: {src: string; caption?: string; maximise?: boolean}) {
    const canvas = useRef<HTMLDivElement>(null);
    const [view, setView] = useState<View>(FIT);
    const [turns, setTurns] = useState(0);
    const [maximised, setMaximised] = useState(false);
    const pointers = useRef(new Map<number, {x: number; y: number}>());

    const fromCentre = (clientX: number, clientY: number) => {
        const box = canvas.current!.getBoundingClientRect();
        return {x: clientX - box.left - box.width / 2, y: clientY - box.top - box.height / 2};
    };

    useEffect(() => {
        const element = canvas.current;
        if (!element) return;
        const onWheel = (event: WheelEvent) => {
            event.preventDefault();
            const point = fromCentre(event.clientX, event.clientY);
            setView((current) => zoomAt(current, Math.exp(-event.deltaY * 0.0015), point.x, point.y));
        };
        element.addEventListener("wheel", onWheel, {passive: false});
        return () => element.removeEventListener("wheel", onWheel);
    }, []);

    useEffect(() => {
        if (!maximised) return;
        const onKey = (event: KeyboardEvent) => {
            if (event.key === "Escape") setMaximised(false);
        };
        window.addEventListener("keydown", onKey);
        return () => window.removeEventListener("keydown", onKey);
    }, [maximised]);

    const onPointerMove = (event: React.PointerEvent) => {
        const known = pointers.current;
        const before = known.get(event.pointerId);
        if (!before) return;
        const now = {x: event.clientX, y: event.clientY};
        if (known.size === 1) {
            setView((current) =>
                current.scale === 1
                    ? current
                    : {...current, x: current.x + now.x - before.x, y: current.y + now.y - before.y},
            );
        } else if (known.size === 2) {
            const other = Array.from(known.entries()).find(([id]) => id !== event.pointerId)![1];
            const was = Math.hypot(before.x - other.x, before.y - other.y);
            const is = Math.hypot(now.x - other.x, now.y - other.y);
            const middle = fromCentre((now.x + other.x) / 2, (now.y + other.y) / 2);
            if (was > 0) setView((current) => zoomAt(current, is / was, middle.x, middle.y));
        }
        known.set(event.pointerId, now);
    };

    const release = (event: React.PointerEvent) => {
        pointers.current.delete(event.pointerId);
    };

    return (
        <section
            className={maximised ? "rv-photo rv-photo-max" : "rv-photo"}
            aria-label={caption ?? "Photograph of the form"}
        >
            <div className="rv-photo-tools">
                {caption ? <span className="rv-photo-caption">{caption}</span> : null}
                <button onClick={() => setView(FIT)} disabled={view.scale === 1}>
                    Fit
                </button>
                <button onClick={() => setTurns((t) => (t + 1) % 4)}>Rotate</button>
                {maximise ? (
                    <button onClick={() => setMaximised((m) => !m)}>{maximised ? "Minimise" : "Maximise"}</button>
                ) : null}
            </div>
            <div
                ref={canvas}
                className={view.scale > 1 ? "rv-photo-canvas rv-photo-zoomed" : "rv-photo-canvas"}
                onPointerDown={(event) => {
                    event.currentTarget.setPointerCapture(event.pointerId);
                    pointers.current.set(event.pointerId, {x: event.clientX, y: event.clientY});
                }}
                onPointerMove={onPointerMove}
                onPointerUp={release}
                onPointerCancel={release}
                onDoubleClick={(event) => {
                    const point = fromCentre(event.clientX, event.clientY);
                    setView((current) => (current.scale > 1 ? FIT : zoomAt(current, 2.5, point.x, point.y)));
                }}
            >
                <img
                    src={src}
                    alt="The results form"
                    draggable={false}
                    onContextMenu={(event) => event.preventDefault()}
                    style={{
                        transform: `translate(${view.x}px, ${view.y}px) scale(${view.scale}) rotate(${turns * 90}deg)`,
                    }}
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
    const key = `review-draft-${item.reviewer}-${item.id}-${item.held_until}`;
    const [expired, setExpired] = useState(() => Date.parse(item.held_until) <= Date.now());
    useEffect(() => {
        clearDrafts(key);
        const timer = window.setTimeout(() => {
            window.sessionStorage.removeItem(key);
            setExpired(true);
        }, Math.max(0, Date.parse(item.held_until) - Date.now()));
        return () => window.clearTimeout(timer);
    }, [key, item.held_until]);
    const [draft, setDraft] = useState<Draft>(() => {
        const kept = window.sessionStorage.getItem(key);
        try {
            return kept && !expired ? (JSON.parse(kept) as Draft) : emptyDraft();
        } catch {
            return emptyDraft();
        }
    });
    const [part, setPart] = useState("");
    const [sending, setSending] = useState(false);
    const [confirming, setConfirming] = useState(false);
    const [skipping, setSkipping] = useState<null | "choose" | "unreadable">(null);
    const [error, setError] = useState<string | null>(null);
    const form = useRef<HTMLFormElement>(null);

    // Kept in this browser until the item's time runs out; never sent.
    useEffect(() => {
        if (!expired) window.sessionStorage.setItem(key, JSON.stringify(draft));
    }, [key, draft, expired]);
    if (expired) return <p role="alert">Your reservation expired. Go back to review another photo.</p>;

    const figures = [...item.candidates.map((c) => draft.votes[c.id] ?? ""), draft.rejected, draft.disputed];
    const complete = figures.every((value) => value !== "") && item.checklist.every((q) => (draft.checklist[q] ?? "") !== "");

    const digits = (value: string) => value.replace(/\D/g, "");

    const submit = async () => {
        if (sending || !complete) return;
        setSending(true);
        setError(null);
        const total = draft.checklist.valid_total;
        try {
            const stored = await reviewRequest<{review: number}>(`items/${item.id}/reading/`, {
                method: "POST",
                body: {
                    held_until: item.held_until,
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
            // A lost response may follow a successful commit. Only the
            // current reviewer can read this receipt.
            const receipt = await reviewRequest<History>(`items/${item.id}/history/`).catch(() => null);
            if (receipt?.own.kind === "reading") {
                window.sessionStorage.removeItem(key);
                onStored(item.id);
                return;
            }
            setConfirming(false);
            setError((problem as RequestError).status ? (problem as Error).message :
                "Storage could not be confirmed. Reconnect and check My reviews before retrying.");
        } finally {
            setSending(false);
        }
    };

    const skip = async (body: Record<string, string>) => {
        try {
            await reviewRequest(`items/${item.id}/skip/`, {method: "POST", body: {...body, held_until: item.held_until}});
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
        const empty = fields.find((field) =>
            field.type === "radio" || field.name === "valid_total" ? !draft.checklist[field.name] : field.value === "",
        );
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
                    <fieldset disabled={confirming || skipping !== null} className="rv-tally">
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
                        <fieldset disabled={confirming || skipping !== null} key={question} className="rv-question">
                            <legend>{CHECKLIST_QUESTIONS[question].label}</legend>
                            {question === "valid_total" ? (
                                <input
                                    data-entry
                                    inputMode="numeric"
                                    autoComplete="off"
                                    name="valid_total"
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
                            <button type="button" className="rv-primary" disabled={sending} onClick={submit} autoFocus>
                                Store my reading
                            </button>
                            <button type="button" className="rv-link" disabled={sending} onClick={() => setConfirming(false)}>
                                Go back
                            </button>
                        </div>
                    ) : (
                        <button type="submit" className="rv-primary" disabled={!complete || skipping !== null}>
                            Submit
                        </button>
                    )}
                </form>
                {skipping === null && !confirming ? (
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
                        <fieldset className="rv-question">
                            <legend>Which part cannot be read?</legend>
                            {[["figures", "The candidate figures"], ["totals", "The totals"], ["whole", "The whole photograph"]].map(([value, label]) => (
                                <label key={value} className="rv-choice">
                                    <input type="radio" name="part" checked={part === value} onChange={() => setPart(value)} />
                                    {label}
                                </label>
                            ))}
                        </fieldset>
                        <button disabled={!part} onClick={() => skip({reason: "unreadable", part})}>Confirm unreadable</button>
                        <button className="rv-link" onClick={() => {setPart(""); setSkipping(null);}}>Go back</button>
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

/** The first photo and the photo the reviewer read, side by side, each
 * zoomed on its own. Maximise opens both in a sheet that fills the window. */
function Compare({first, second}: {first: string; second: string}) {
    const [open, setOpen] = useState(false);

    useEffect(() => {
        if (!open) return;
        const onKey = (event: KeyboardEvent) => {
            if (event.key === "Escape") setOpen(false);
        };
        window.addEventListener("keydown", onKey);
        document.body.style.overflow = "hidden";
        return () => {
            window.removeEventListener("keydown", onKey);
            document.body.style.overflow = "";
        };
    }, [open]);

    const pair = (
        <div className="rv-compare-pair">
            <Photo src={first} caption="The first photo" maximise={false} />
            <Photo src={second} caption="The second photo, which you read" maximise={false} />
        </div>
    );
    return (
        <section className="rv-compare" aria-label="The two photographs">
            <div className="rv-compare-head">
                <h2>The two photographs</h2>
                <button onClick={() => setOpen(true)}>Maximise</button>
            </div>
            {open ? <div className="rv-compare-pair" aria-hidden /> : pair}
            {open ? (
                <div className="rv-sheet" role="dialog" aria-modal="true" aria-label="The two photographs">
                    <div className="rv-sheet-head">
                        <h2>The two photographs</h2>
                        <button onClick={() => setOpen(false)} autoFocus>
                            Close
                        </button>
                    </div>
                    {pair}
                </div>
            ) : null}
        </section>
    );
}

function HistoryScreen({id, onNext, onHome}: {id: number; onNext: () => void; onHome: () => void}) {
    const [history, setHistory] = useState<History | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [answers, setAnswers] = useState<Record<string, string>>({});
    const [choice, setChoice] = useState("");
    const [saved, setSaved] = useState(false);

    useEffect(() => {
        reviewRequest<History>(`items/${id}/history/`)
            .then(setHistory)
            .catch((problem: RequestError) => setError(problem.message));
    }, [id]);

    if (error && !history) return <p className="rv-error">{error}</p>;
    if (!history) return <p className="rv-quiet">Loading…</p>;
    const finished = saved || !!history.changed_form?.choice || !!history.changed_form?.closed;
    const entries = [history.own, ...history.earlier];
    const rows: Array<[string, string]> = [
        ...history.candidates.map((c): [string, string] => [String(c.id), c.name]),
        ["rejected", "Rejected votes"],
        ["disputed", "Disputed votes"],
    ];

    return (
        <section className="rv-history-page">
            <h1>Reviews of this item</h1>
            <p className="rv-quiet">Reason it was reviewed: {history.reason}</p>
            {history.changed_form ? (
                <Compare first={history.changed_form.earlier_photo} second={history.photo} />
            ) : null}
            <div className={history.changed_form ? "rv-history-grid" : undefined}>
                <div>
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
                                        {entry.kind === "unreadable" ? <small>Could not read {entry.unreadable_part === "whole" ? "the photo" : entry.unreadable_part}</small> : null}
                                        <small>{new Date(entry.at).toLocaleString()}</small>
                                    </th>
                                ))}
                            </tr>
                        </thead>
                        <tbody>
                            {rows.map(([key, label]) => {
                                const values = entries.map((entry) => cell(entry, key));
                                const differ = new Set(values.filter((value) => value !== "—").map(String)).size > 1;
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
                </div>
                {history.changed_form ? (
                    <div className="rv-differences">
                        <h2>Differences the machine reported</h2>
                        <p className="rv-quiet">Say whether you can see each one in the two photographs.</p>
                        {history.changed_form.differences.map((difference) => (
                            <fieldset disabled={finished} key={difference.id} className="rv-question">
                                <legend>
                                    {PART_NAMES[difference.part] ?? "Another part"}:{" "}
                                    {(KIND_NAMES[difference.kind] ?? "another difference").toLowerCase()}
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
                                            onChange={() => {
                                                setAnswers({...answers, [difference.id]: value});
                                                setSaved(false);
                                            }}
                                        />
                                        {label}
                                    </label>
                                ))}
                            </fieldset>
                        ))}
                        <fieldset disabled={finished} className="rv-question">
                            <legend>Which photograph shows the form as posted?</legend>
                            {[["first", "The first photo"], ["second", "The second photo"], ["cannot_tell", "Cannot tell which is correct"]].map(([value, label]) => (
                                <label key={value} className="rv-choice">
                                    <input type="radio" name="photo" checked={(choice || history.changed_form?.choice) === value}
                                        onChange={() => setChoice(value)} />
                                    {label}
                                </label>
                            ))}
                        </fieldset>
                        {error ? <p role="alert">{error}</p> : null}
                        <button
                            className="rv-primary"
                            disabled={finished || !choice || history.changed_form.differences.some((d) => !answers[d.id])}
                            onClick={() =>
                                reviewRequest(`items/${id}/differences/`, {method: "POST", body: {answers, choice}})
                                    .then(() => {setError(null); setSaved(true);})
                                    .catch((problem: RequestError) => setError(problem.message))
                            }
                        >
                            Save answers
                        </button>
                        {saved ? <p className="rv-quiet">Answers saved.</p> : null}
                    </div>
                ) : null}
            </div>
            <div className="rv-history-actions">
                <button className="rv-primary" disabled={!!history.changed_form && !finished} onClick={onNext}>
                    Review next
                </button>
                <button className="rv-link" onClick={onHome}>
                    Home
                </button>
            </div>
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

const REASON_NAMES: Record<string, string> = {
    uploader_asked: "Uploader asked",
    changed_figure: "Changed figure reported",
    different_reading: "Different reading",
    arithmetic: "Arithmetic",
    changed_form: "Changed form",
    contradicted: "Contradicted entry disputed",
    stream_outlier: "Stream outlier",
    screen_photo: "Photograph of a screen",
};

function duration(minutes: number) {
    if (minutes < 60) return `${minutes} min`;
    const hours = Math.floor(minutes / 60);
    return hours < 24 ? `${hours} h ${minutes % 60} min` : `${Math.floor(hours / 24)} d ${hours % 24} h`;
}

/** Queue figures for staff and reviewers. Reasons and unresolved
 * comparisons arrive only for staff, so reviewers stay blind to them. */
function QueueStats({refresh, reviewer}: {refresh: unknown; reviewer: boolean}) {
    const [stats, setStats] = useState<QueueFigures | null>(null);
    useEffect(() => {
        reviewRequest<QueueFigures>("stats/").then(setStats).catch(() => setStats(null));
    }, [refresh]);
    if (!stats) return null;
    const reasons = Object.entries(stats.waiting ?? {}).sort(([, a], [, b]) => b - a);
    return (
        <section className="rv-staff">
            <h2>Queue overview</h2>
            {stats.unresolved ? (
                <p className="rv-staff-alert" role="alert">
                    <TriangleAlert aria-hidden="true" size={20} />
                    {stats.unresolved} disputed {stats.unresolved === 1 ? "comparison needs" : "comparisons need"} further review.
                </p>
            ) : null}
            <div className="rv-stats">
                {reviewer ? (
                    <p>
                        <strong>{stats.mine}</strong> {stats.mine === 1 ? "reading" : "readings"} stored by you
                    </p>
                ) : null}
                <p>
                    <strong>{stats.priority + stats.other}</strong> Waiting · {stats.priority} priority
                </p>
                <p>
                    <strong>{stats.average_wait_minutes === null ? "—" : duration(stats.average_wait_minutes)}</strong>
                    Average time to close
                </p>
                <p>
                    <strong>{stats.reviewers_active}</strong>
                    {stats.reviewers_active === 1 ? "Active reviewer" : "Active reviewers"}
                </p>
                <p>
                    <strong>{stats.readings_differ} of {stats.read_twice}</strong>
                    Repeated reviews with differences
                </p>
            </div>
            {reasons.length ? (
                <>
                    <h3>Waiting by reason</h3>
                    <ul className="rv-reasons">
                        {reasons.map(([reason, count]) => (
                            <li key={reason}>
                                <span>{REASON_NAMES[reason] ?? reason}</span>
                                <strong>{count}</strong>
                                <span className="rv-reason-bar" aria-hidden="true">
                                    <span style={{width: `${(100 * count) / reasons[0][1]}%`}} />
                                </span>
                            </li>
                        ))}
                    </ul>
                </>
            ) : null}
        </section>
    );
}
