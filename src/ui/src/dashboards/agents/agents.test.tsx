import {fireEvent, render, screen} from "@testing-library/react";

import PartyAgents from ".";

test("a representative adds agents and sees which numbers were refused", async () => {
    const calls: Array<{url: string; body?: string}> = [];
    global.fetch = jest.fn((url: string, init?: RequestInit) => {
        calls.push({url, body: init?.body as string | undefined});
        const body =
            url === "/api/results/notifications/"
                ? []
                : init?.method === "POST"
                ? {invited: ["+254700800XXX"], refused: [{phone: "0700800003", reason: "No account with this verified phone number exists."}]}
                : {
                      representative: true,
                      party: "Party A",
                      agents: [],
                      invitations: [],
                      refused: [{phone: "07XXX", reason: "Invalid number."}],
                  };
        return Promise.resolve({ok: true, status: 200, json: () => Promise.resolve(body)});
    }) as unknown as typeof fetch;
    render(<PartyAgents />);

    const history = await screen.findByRole("button", {name: "Refused numbers"});
    expect(screen.queryByText("Invalid number.")).not.toBeInTheDocument();
    fireEvent.click(history);
    expect(await screen.findByText("Invalid number.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", {name: "Close"}));

    fireEvent.click(await screen.findByRole("button", {name: "Add agents"}));
    fireEvent.change(await screen.findByLabelText("Phone numbers"), {
        target: {value: "0700 800 002\n0700800003"},
    });
    fireEvent.click(screen.getByRole("button", {name: "Send invitations"}));

    expect(await screen.findByText("Invited 1. Refused 1.")).toBeInTheDocument();
    expect(screen.getByText("No account with this verified phone number exists.")).toBeInTheDocument();
    expect(JSON.parse(calls.find((c) => c.body)!.body!)).toEqual({phones: ["0700800002", "0700800003"]});
});
