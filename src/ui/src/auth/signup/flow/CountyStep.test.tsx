import {QueryClient, QueryClientProvider} from "@tanstack/react-query";
import {render, screen} from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import CountyStep from "./CountyStep";
import type {SignupFlow} from "../useSignupFlow";

// The success path mounts a Leaflet map, which jsdom cannot lay out, so it is
// verified by hand. This journey covers every non-map state in order:
// loading -> retryable error -> retry -> empty state.

function renderStep() {
    const queryClient = new QueryClient({
        defaultOptions: {queries: {retry: false}},
    });

    return render(
        <QueryClientProvider client={queryClient}>
            <CountyStep flow={{back: jest.fn()} as unknown as SignupFlow} />
        </QueryClientProvider>,
    );
}

afterEach(() => {
    jest.restoreAllMocks();
});

test("shows loading, recovers from a failed load on retry, and renders an empty state", async () => {
    let settleFirst: (value: unknown) => void = () => {};
    const firstResponse = new Promise((resolve) => {
        settleFirst = resolve;
    });
    const fetchMock = jest
        .fn()
        .mockReturnValueOnce(firstResponse)
        .mockResolvedValueOnce({
            ok: true,
            status: 200,
            json: () => Promise.resolve({features: []}),
        });
    global.fetch = fetchMock as unknown as typeof fetch;

    const user = userEvent.setup();
    renderStep();

    expect(await screen.findByText(/loading counties/i)).toBeInTheDocument();

    settleFirst({
        ok: false,
        status: 500,
        json: () => Promise.resolve({error: "Boundaries are unavailable"}),
    });

    expect(await screen.findByText("Boundaries are unavailable")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole("button", {name: /try again/i}));

    expect(await screen.findByText(/no counties available/i)).toBeInTheDocument();
    expect(screen.queryByText(/could not load/i)).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);
});
