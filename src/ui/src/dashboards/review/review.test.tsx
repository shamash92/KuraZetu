import {fireEvent, render, screen} from "@testing-library/react";

import ReviewDashboard from ".";
import ReviewApplications from "./applications";

const ITEM = {
    id: 7,
    reviewer: 1,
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
    global.fetch = jest.fn((url: string, init?: RequestInit) => {
        if (init?.method === "POST" && !(url.replace("/api/results/review/", "") in routes)) {
            return Promise.resolve({ok: true, status: 204, json: () => Promise.resolve(null)});
        }
        const path = url.replace("/api/results/review/", "");
        const body = url === "/api/results/notifications/" ? [] : routes[path];
        return Promise.resolve({ok: true, status: 200, json: () => Promise.resolve(body)});
    }) as unknown as typeof fetch;
}

test("a person without a grant is shown how to apply", async () => {
    serve({"": {grant: null, party: null, may_review: false, staff: false}});
    render(<ReviewDashboard />);

    expect(await screen.findByRole("button", {name: "Apply to review"})).toBeInTheDocument();
});

test("staff without reviewer access see the queue and no apply button", async () => {
    serve({
        "": {grant: null, party: null, may_review: false, staff: true},
        "stats/": {
            priority: 0,
            other: 2,
            unresolved: 0,
            waiting: {stream_outlier: 2},
            reviewers_active: 0,
            average_wait_minutes: 90,
            read_twice: 5,
            readings_differ: 1,
            mine: 0,
        },
        "queue/": {page: 1, total: 0, items: []},
    });
    render(<ReviewDashboard />);

    expect(await screen.findByText("Stream outlier")).toBeInTheDocument();
    expect(screen.getByText("1 h 30 min")).toBeInTheDocument();
    expect(screen.queryByRole("button", {name: "Apply to review"})).not.toBeInTheDocument();
    expect(screen.queryByRole("button", {name: "Review next"})).not.toBeInTheDocument();
    expect(screen.getByRole("link", {name: "Approve reviewers"})).toHaveAttribute("href", "/ui/review/applications/");
});

test("reviewers see queue figures and their own count, but no reasons", async () => {
    serve({
        "": {grant: "approved", reviewer: 1, may_review: true, staff: false, counts: {priority: 3, other: 1}, holding: null},
        "stats/": {
            priority: 3,
            other: 1,
            reviewers_active: 2,
            average_wait_minutes: 12,
            read_twice: 4,
            readings_differ: 0,
            mine: 7,
        },
        "mine/": [{item: 7, at: ITEM.held_until, outcome: "stored"}],
    });
    render(<ReviewDashboard />);

    expect(await screen.findByText("readings stored by you")).toBeInTheDocument();
    expect(screen.getByText("12 min")).toBeInTheDocument();
    expect(screen.queryByText("Waiting by reason")).not.toBeInTheDocument();
    expect(screen.getByRole("button", {name: "Review next"})).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", {name: "My reviews"}));
    expect(await screen.findByRole("button", {name: /Reading stored/})).toBeInTheDocument();
});

test("a reviewer reads a photo blind and submits only once every answer is given", async () => {
    serve({
        "": {
            grant: "approved",
            party: null,
            may_review: true,
            staff: false,
            counts: {priority: 1, other: 0},
            holding: null,
        },
        "next/": ITEM,
    });
    render(<ReviewDashboard />);
    fireEvent.click(await screen.findByRole("button", {name: "Review next"}));

    expect(await screen.findByText("Type the figures exactly as they are written on the form.")).toBeInTheDocument();
    expect(global.fetch).not.toHaveBeenCalledWith("/api/results/review/queue/", expect.anything());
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
    fireEvent.click(submit);
    expect(boxes[0]).toBeDisabled();
    (global.fetch as jest.Mock).mockRejectedValueOnce(new Error("Connection lost"));
    const receipt = {own: {id: 1, kind: "reading", votes: {}, at: ITEM.held_until}, earlier: [], candidates: ITEM.candidates};
    const response = {ok: true, status: 200, json: async () => receipt};
    (global.fetch as jest.Mock).mockResolvedValueOnce(response).mockResolvedValueOnce(response);
    fireEvent.click(screen.getByRole("button", {name: "Store my reading"}));
    expect(await screen.findByText("Reviews of this item")).toBeInTheDocument();
    expect((global.fetch as jest.Mock).mock.calls.filter(([url]) => url.endsWith("/reading/"))).toHaveLength(1);
});

test("an empty queue offers nothing to review", async () => {
    serve({
        "": {grant: "approved", party: null, may_review: true, staff: false, counts: {priority: 0, other: 0}, holding: null},
    });
    render(<ReviewDashboard />);

    expect(await screen.findByText("Nothing is waiting for review.")).toBeInTheDocument();
    expect(screen.queryByRole("button", {name: "Review next"})).not.toBeInTheDocument();
});

test("staff tick an application, approve it, and it leaves the table", async () => {
    serve({
        "applications/": {
            applications: [
                {id: 3, phone: "+254700900XXX", ward: "Kilimani", county: "Nairobi", applied_at: "2026-12-12T07:00:00Z"},
                {id: 4, phone: "+254700901XXX", ward: "Kileleshwa", county: "Nairobi", applied_at: "2026-12-12T08:00:00Z"},
            ],
        },
        "applications/decide/": {decided: [3]},
    });
    render(<ReviewApplications />);
    fireEvent.click(await screen.findByRole("checkbox", {name: "Select +254700900XXX"}));
    fireEvent.click(screen.getByRole("button", {name: "Approve 1"}));

    expect(await screen.findByText("1–1 of 1")).toBeInTheDocument();
    expect(screen.queryByText("+254700900XXX")).not.toBeInTheDocument();
    expect(global.fetch).toHaveBeenLastCalledWith(
        "/api/results/review/applications/decide/",
        expect.objectContaining({method: "POST", body: JSON.stringify({ids: [3], decision: "approved"})}),
    );
});

test("the staff home page lists waiting items and greys out held ones", async () => {
    serve({
        "": {grant: "approved", party: null, may_review: true, staff: true, counts: {priority: 1, other: 0}, holding: null},
        "queue/": {
            page: 1,
            total: 101,
            items: [
                {
                    id: 9,
                    reason: "Different reading",
                    priority: true,
                    waiting_since: new Date().toISOString(),
                    readings: 1,
                    readings_needed: 2,
                    station: "TEST PRIMARY SCHOOL",
                    stream: 1,
                    county: "TEST COUNTY",
                    race: "mp",
                    held: "other",
                },
            ],
        },
    });
    render(<ReviewDashboard />);

    expect(await screen.findByText("1 of 2")).toBeInTheDocument();
    expect(screen.getByText("TEST PRIMARY SCHOOL · Stream 1")).toBeInTheDocument();
    expect(screen.getByText("Being reviewed").closest("tr")).toHaveClass("rv-row-held");
    expect(screen.queryByRole("button", {name: /open/i})).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", {name: "Next 100"}));
    expect(global.fetch).toHaveBeenCalledWith("/api/results/review/queue/?page=2", expect.anything());
});

test("a pending comparison requires all differences and a photo choice before continuing", async () => {
    serve({
        "": {grant: "approved", reviewer: 1, may_review: true, staff: false, comparison: 7},
        "items/7/history/": {
            own: {id: 2, kind: "reading", votes: {"1": 120}, at: new Date().toISOString()},
            earlier: [],
            candidates: ITEM.candidates,
            photo: ITEM.photo,
            changed_form: {
                earlier_photo: "/earlier/",
                choice: "",
                differences: [{id: "0", part: "candidate_votes", kind: "digit_added"}],
            },
        },
    });
    render(<ReviewDashboard />);
    fireEvent.click(await screen.findByRole("button", {name: "Continue comparing photos"}));
    const save = await screen.findByRole("button", {name: "Save answers"});
    fireEvent.click(screen.getByLabelText("I can see this"));
    expect(save).toBeDisabled();
    expect(screen.getByRole("button", {name: "Review next"})).toBeDisabled();
    fireEvent.click(screen.getByLabelText("The second photo"));
    fireEvent.click(save);
    expect(await screen.findByText("Answers saved.")).toBeInTheDocument();
    expect(screen.getByRole("button", {name: "Review next"})).toBeEnabled();
    expect(screen.getByRole("radio", {name: "The first photo"})).toBeDisabled();
});

test("an unreadable observation can be cancelled without releasing the photo", async () => {
    serve({"": {reviewer: 1, may_review: true, counts: {priority: 1, other: 0}}, "next/": ITEM});
    render(<ReviewDashboard />);
    fireEvent.click(await screen.findByRole("button", {name: "Review next"}));
    fireEvent.click(await screen.findByRole("button", {name: "Skip"}));
    fireEvent.click(screen.getByRole("button", {name: "I cannot read the photograph"}));
    fireEvent.click(screen.getByLabelText("The totals"));
    fireEvent.click(screen.getByRole("button", {name: "Go back"}));
    expect(screen.getAllByRole("textbox")[0]).toBeEnabled();
    expect(global.fetch).not.toHaveBeenCalledWith("/api/results/review/items/7/skip/", expect.anything());
});

test("an additional blind reading is available without increasing the backlog", async () => {
    serve({"": {reviewer: 1, may_review: true, counts: {priority: 0, other: 0}, additional: true}, "next/": ITEM});
    render(<ReviewDashboard />);
    fireEvent.click(await screen.findByRole("button", {name: "Review next"}));
    expect(await screen.findByText("Type the figures exactly as they are written on the form.")).toBeInTheDocument();
    expect(screen.getAllByRole("textbox").every((box) => (box as HTMLInputElement).value === "")).toBe(true);
});
