import {fireEvent, render, screen} from "@testing-library/react";

import ReviewDashboard from ".";

const ITEM = {
    id: 7,
    form: "35A",
    race: "mp",
    held_until: new Date(Date.now() + 15 * 60_000).toISOString(),
    photo: "/api/results/review/items/7/photo/",
    candidates: [
        {id: 1, name: "Amina Otieno", party: "Party A"},
        {id: 2, name: "Brian Kamau", party: "Party B"},
    ],
    checklist: [
        "valid_total",
        "registered_voters",
        "blank_count",
        "figure_changed",
        "presiding_signature",
        "deputy_signature",
        "stamp",
        "agent_signatures",
    ],
};

function serve(routes: Record<string, unknown>) {
    global.fetch = jest.fn((url: string) => {
        const path = url.replace("/api/results/review/", "");
        const body = url === "/api/results/notifications/" ? [] : routes[path];
        return Promise.resolve({ok: true, status: 200, json: () => Promise.resolve(body)});
    }) as unknown as typeof fetch;
}

test("a person without a grant is shown how to apply", async () => {
    serve({"": {grant: null, party: null, may_review: false, party_reviewer: false, staff: false}});
    render(<ReviewDashboard />);

    expect(await screen.findByRole("button", {name: "Apply to review"})).toBeInTheDocument();
});

test("a reviewer reads a photo blind and submits only once every answer is given", async () => {
    serve({
        "": {
            grant: "approved",
            party: null,
            may_review: true,
            party_reviewer: false,
            staff: false,
            counts: {priority: 1, other: 0},
            holding: null,
        },
        "next/": ITEM,
    });
    render(<ReviewDashboard />);
    fireEvent.click(await screen.findByRole("button", {name: "Review next"}));

    expect(await screen.findByText("Type the figures exactly as they are written on the form.")).toBeInTheDocument();
    const boxes = screen.getAllByRole("textbox");
    // Two candidates, rejected, disputed and the written total: all empty.
    expect(boxes.map((box) => (box as HTMLInputElement).value)).toEqual(["", "", "", "", ""]);
    const submit = screen.getByRole("button", {name: "Submit"});
    expect(submit).toBeDisabled();

    boxes.slice(0, 4).forEach((box) => fireEvent.change(box, {target: {value: "4"}}));
    for (const group of screen.getAllByRole("group").slice(1)) {
        const choices = group.querySelectorAll("input[type=radio]");
        fireEvent.click(choices[0]);
    }

    expect(submit).toBeEnabled();
});
