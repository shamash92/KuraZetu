import {ArrowLeft} from "lucide-react";
import {Helmet} from "react-helmet-async";

import {Lockup} from "@/src/@/components/ui/brand";
import {NotFoundScene} from "./NotFoundScene";
import "./not-found.css";

export function NotFound({isAuthenticated}: {isAuthenticated: boolean}) {
    return (
        <div className="not-found">
            <Helmet>
                <title>404 · Page not found | KuraZetu</title>
            </Helmet>
            <header>
                <a href="/">
                    <Lockup width={164} />
                </a>
            </header>
            <main>
                <NotFoundScene />
                <h1><span className="sr-only">404 — </span>Page not found</h1>
                <p>
                    {isAuthenticated
                        ? "This page may have moved or no longer exists."
                        : "This page may have moved, or you may need to sign in to see it."}
                </p>
                <nav>
                    <a href="/" className="not-found-home">
                        <ArrowLeft aria-hidden="true" size={22} />
                        Go home
                    </a>
                    {!isAuthenticated && <a href="/accounts/login/">Sign in</a>}
                </nav>
            </main>
        </div>
    );
}
