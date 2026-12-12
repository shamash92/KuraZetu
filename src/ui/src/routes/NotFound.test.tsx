import {render, screen} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {HelmetProvider} from "react-helmet-async";
import {MemoryRouter} from "react-router-dom";

import RoutesApp from "./index";
import {NotFound} from "./NotFound";

test("an unknown URL offers home and sign in in both languages", async () => {
    const user = userEvent.setup();
    render(
        <MemoryRouter initialEntries={["/ui/missing-page"]}>
            <HelmetProvider>
                <RoutesApp />
            </HelmetProvider>
        </MemoryRouter>,
    );

    expect(screen.getByRole("heading", {name: /404.*Page not found/})).toBeVisible();
    expect(screen.getByRole("link", {name: "Go home"})).toHaveAttribute("href", "/");
    expect(screen.getByRole("link", {name: "Sign in"})).toHaveAttribute("href", "/accounts/login/");

    await user.click(screen.getByRole("button", {name: "Kiswahili"}));
    expect(screen.getByRole("heading", {name: /Ukurasa haupatikani/})).toBeVisible();
    expect(screen.getByRole("link", {name: "Ukurasa mkuu"})).toHaveAttribute("href", "/");
    expect(screen.getByRole("link", {name: "Ingia"})).toHaveAttribute("href", "/accounts/login/");
});

test("signed-in visitors can go home without being prompted to sign in", () => {
    render(
        <HelmetProvider>
            <NotFound isAuthenticated />
        </HelmetProvider>,
    );

    expect(screen.getByRole("link", {name: "Go home"})).toHaveAttribute("href", "/");
    expect(screen.queryByText(/sign in/i)).not.toBeInTheDocument();
});
