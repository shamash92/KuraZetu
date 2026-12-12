import React, {useCallback, useEffect, useState} from "react";
import cookie from "react-cookies";

import {Button} from "@/src/@/components/ui/button";
import {Shell} from "../review";
import "../review/review.css";
import "./agents.css";

type Invitation = {id: number; party: string};

const API = "/api/results/agents/invitations/";

/** The signed-in person's open agent invitations, each accepted or declined. */
export default function AgentInvitation() {
    const [invitations, setInvitations] = useState<Invitation[] | null>(null);
    const [answered, setAnswered] = useState<string | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [busy, setBusy] = useState(false);

    const load = useCallback(() => {
        fetch(API, {credentials: "same-origin", cache: "no-store", headers: {Accept: "application/json"}})
            .then((response) => (response.ok ? response.json() : Promise.reject()))
            .then((data: {invitations: Invitation[]}) => setInvitations(data.invitations))
            .catch(() => setError("The invitations could not be loaded. Try again."));
    }, []);

    useEffect(load, [load]);

    const answer = async (invitation: Invitation, accept: boolean) => {
        setError(null);
        setBusy(true);
        const response = await fetch(`${API}${invitation.id}/${accept ? "accept" : "decline"}/`, {
            method: "POST",
            credentials: "same-origin",
            headers: {Accept: "application/json", "X-CSRFToken": cookie.load("csrftoken") ?? ""},
        }).catch(() => null);
        setBusy(false);
        if (response?.ok) {
            setAnswered(
                accept ? `You are now an agent of ${invitation.party}.` : `You declined ${invitation.party}'s invitation.`,
            );
        } else {
            const data = await response?.json().catch(() => null);
            setError(data?.error ?? "The answer did not go through. Try again.");
        }
        load();
    };

    return (
        <Shell title="Agent invitation" anyWidth>
            <section className="ag-invitation">
                {answered ? <p className="ag-answered" role="status">{answered}</p> : null}
                {error ? (
                    <p className="rv-error" role="alert">
                        {error}
                    </p>
                ) : null}
                {invitations === null ? (
                    error ? null : (
                        <p className="rv-quiet">Loading…</p>
                    )
                ) : invitations.length === 0 ? (
                    answered ? null : (
                        <>
                            <h1>No open invitations</h1>
                            <p className="rv-quiet">
                                Invitations are shown to the account whose verified phone number received the SMS.
                            </p>
                        </>
                    )
                ) : (
                    invitations.map((invitation) => (
                        <article key={invitation.id} className="ag-invite">
                            <h1>{invitation.party} invited you to be its agent</h1>
                            <ul>
                                <li>Your uploads are shown to everyone at once, tagged as from a party agent.</li>
                                <li>The tag does not name you or the party.</li>
                                <li>A party agent cannot also be a reviewer.</li>
                                <li>The party can revoke you at any time.</li>
                            </ul>
                            <div className="ag-invite-actions">
                                <Button variant="secondary" disabled={busy} onClick={() => answer(invitation, true)}>
                                    Accept
                                </Button>
                                <Button variant="outline" disabled={busy} onClick={() => answer(invitation, false)}>
                                    Decline
                                </Button>
                            </div>
                        </article>
                    ))
                )}
            </section>
        </Shell>
    );
}
