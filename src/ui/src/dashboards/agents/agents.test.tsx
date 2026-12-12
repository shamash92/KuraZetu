import {fireEvent, render, screen} from "@testing-library/react";

import PartyAgents from ".";

test("a representative adds agents and sees which numbers were refused", async () => {
    const calls: Array<{url: string; body?: string}> = [];
    global.fetch = jest.fn((url: string, init?: RequestInit) => {
        calls.push({url, body: init?.body as string | undefined});
        const body =
            init?.method === "POST"
                ? {approved: ["+254700800002"], refused: [{phone: "0700800003", reason: "No account with this verified phone number exists."}]}
                : {representative: true, party: "Party A", agents: [], refused: []};
        return Promise.resolve({ok: true, status: 200, json: () => Promise.resolve(body)});
    }) as unknown as typeof fetch;
    render(<PartyAgents />);

    fireEvent.change(await screen.findByLabelText("Add agents by phone number"), {
        target: {value: "0700800002\n0700800003"},
    });
    fireEvent.click(screen.getByRole("button", {name: "Add agents"}));

    expect(await screen.findByText("Added 1. Refused 1.")).toBeInTheDocument();
    expect(screen.getByText("No account with this verified phone number exists.")).toBeInTheDocument();
    expect(JSON.parse(calls.find((c) => c.body)!.body!)).toEqual({phones: ["0700800002", "0700800003"]});
});
