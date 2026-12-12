import {render, screen} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {QueryClient, QueryClientProvider} from "@tanstack/react-query";

import CountyResults from "./countyResults";

function renderCountyResults() {
    const client = new QueryClient({
        defaultOptions: {queries: {retry: false}},
    });
    return render(
        <QueryClientProvider client={client}>
            <CountyResults />
        </QueryClientProvider>,
    );
}

function candidate(fullName: string, party: string) {
    return {
        fullName,
        party,
        party_color: "#000000",
        totalVotes: 1200,
        countedStreams: 3,
        percentage: 60,
        county_polling_stations_count: 5,
    };
}

const RESULTS: Record<string, unknown[]> = {
    president: [candidate("Asha Wanjiru", "Party A")],
    governor: [candidate("Baraka Otieno", "Party B")],
    senator: [],
};

test("shows the presidential race first, switches tabs, reuses cached races, and shows empty races", async () => {
    global.fetch = jest.fn((input: RequestInfo | URL) => {
        const level = String(input).split("/").filter(Boolean).at(-1) ?? "";
        return Promise.resolve({
            ok: true,
            json: () => Promise.resolve({results: RESULTS[level] ?? []}),
        });
    }) as unknown as typeof fetch;

    const user = userEvent.setup();
    renderCountyResults();

    expect((await screen.findAllByText("Asha Wanjiru"))[0]).toBeVisible();
    expect(screen.queryByText("Baraka Otieno")).not.toBeInTheDocument();
    expect(global.fetch).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole("button", {name: /governor/i}));
    expect((await screen.findAllByText("Baraka Otieno"))[0]).toBeVisible();
    expect(screen.queryByText("Asha Wanjiru")).not.toBeInTheDocument();
    expect(global.fetch).toHaveBeenCalledTimes(2);

    await user.click(screen.getByRole("button", {name: /president/i}));
    expect((await screen.findAllByText("Asha Wanjiru"))[0]).toBeVisible();
    expect(global.fetch).toHaveBeenCalledTimes(2);

    await user.click(screen.getByRole("button", {name: /senator/i}));
    expect(
        await screen.findByText(/no results available for this level yet/i),
    ).toBeInTheDocument();
    expect(global.fetch).toHaveBeenCalledTimes(3);
});
