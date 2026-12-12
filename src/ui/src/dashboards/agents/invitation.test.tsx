import {fireEvent, render, screen} from "@testing-library/react";

import AgentInvitation from "./invitation";

test("an invited person accepts and is told they are now an agent", async () => {
    const posts: string[] = [];
    let open = [{id: 7, party: "Party A"}];
    global.fetch = jest.fn((url: string, init?: RequestInit) => {
        if (init?.method === "POST") {
            posts.push(url);
            open = [];
            return Promise.resolve({ok: true, status: 204, json: () => Promise.resolve(null)});
        }
        return Promise.resolve({ok: true, status: 200, json: () => Promise.resolve({invitations: open})});
    }) as unknown as typeof fetch;
    render(<AgentInvitation />);

    expect(await screen.findByRole("heading", {name: "Party A invited you to be its agent"})).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", {name: "Accept"}));

    expect(await screen.findByText("You are now an agent of Party A.")).toBeInTheDocument();
    expect(posts).toEqual(["/api/results/agents/invitations/7/accept/"]);
});
