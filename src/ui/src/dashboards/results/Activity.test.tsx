import {render, screen, within} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {QueryClient, QueryClientProvider} from "@tanstack/react-query";

import {Activity} from "./Activity";

const station = {level: "station", id: 9, name: "Centre, Station 1", at: "2026-12-07T09:00:00Z"};

test("a contested station opens its forms in a sheet; a latest upload opens the station", async () => {
    const user = userEvent.setup();
    global.fetch = jest.fn((input: RequestInfo | URL) => {
        const url = String(input);
        const body = url.startsWith("/api/results/dashboard/uploads/")
            ? {
                  station,
                  candidates: [{id: 1, name: "Amina Otieno"}],
                  uploads: [
                      {id: "a", votes: {1: 20}, rejected: 1, disputed: 0, agreed: 0},
                      {id: "b", votes: {1: 25}, rejected: 1, disputed: 0, agreed: 0},
                  ],
              }
            : {contested_total: 1, contested: [station], recent: [station]};
        return Promise.resolve({ok: true, status: 200, json: () => Promise.resolve(body)});
    }) as unknown as typeof fetch;
    const onOpen = jest.fn();
    render(
        <QueryClientProvider client={new QueryClient()}>
            <Activity onOpen={onOpen} />
        </QueryClientProvider>,
    );

    const [contested, latest] = await screen.findAllByRole("button", {
        name: /Centre, Station 1/,
    });
    await user.click(contested);
    const sheet = await screen.findByRole("dialog", {name: "Centre, Station 1"});
    expect(await within(sheet).findByAltText("Form photo, upload 2")).toBeInTheDocument();
    expect(within(sheet).getByRole("row", {name: /Amina Otieno/})).toHaveClass("rd-differs");
    expect(onOpen).not.toHaveBeenCalled();

    await user.keyboard("{Escape}");
    await user.click(latest);
    expect(onOpen).toHaveBeenCalledWith(station);
});
