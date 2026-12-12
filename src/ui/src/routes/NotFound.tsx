import {ArrowLeft} from "lucide-react";
import {useState} from "react";
import {Helmet} from "react-helmet-async";

import {Lockup} from "@/src/@/components/ui/brand";
import {NotFoundScene} from "./NotFoundScene";
import "./not-found.css";

const messages = {
    en: {
        title: "Page not found",
        signedIn: "This page may have moved or no longer exists.",
        signedOut: "This page may have moved, or you may need to sign in to see it.",
        home: "Go home",
        login: "Sign in",
    },
    sw: {
        title: "Ukurasa haupatikani",
        signedIn: "Huenda ukurasa huu umehamishwa au haupo tena.",
        signedOut: "Huenda ukurasa huu umehamishwa au unahitaji kuingia ili kuuona.",
        home: "Ukurasa mkuu",
        login: "Ingia",
    },
};

export function NotFound({isAuthenticated}: {isAuthenticated: boolean}) {
    const [language, setLanguage] = useState<"en" | "sw">("en");
    const copy = messages[language];

    return (
        <div className="not-found" lang={language}>
            <Helmet>
                <title>{`404 · ${copy.title} | KuraZetu`}</title>
            </Helmet>
            <header>
                <a href="/">
                    <Lockup width={164} />
                </a>
                <div role="group" aria-label="Language / Lugha">
                    <button lang="en" aria-label="English" aria-pressed={language === "en"}
                        onClick={() => setLanguage("en")}>
                        EN
                    </button>
                    <button lang="sw" aria-label="Kiswahili" aria-pressed={language === "sw"}
                        onClick={() => setLanguage("sw")}>
                        SW
                    </button>
                </div>
            </header>
            <main>
                <NotFoundScene />
                <h1><span className="sr-only">404 — </span>{copy.title}</h1>
                <p>{isAuthenticated ? copy.signedIn : copy.signedOut}</p>
                <nav>
                    <a href="/" className="not-found-home">
                        <ArrowLeft aria-hidden="true" size={22} />
                        {copy.home}
                    </a>
                    {!isAuthenticated && <a href="/accounts/login/">{copy.login}</a>}
                </nav>
            </main>
        </div>
    );
}
