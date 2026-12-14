export function getCookie(name: string): string | undefined {
    if (typeof document === "undefined") return undefined;
    const prefix = `${name}=`;
    for (const raw of document.cookie.split(";")) {
        const entry = raw.trim();
        if (entry.startsWith(prefix)) {
            return decodeURIComponent(entry.slice(prefix.length));
        }
    }
    return undefined;
}

export function getCsrfToken(): string {
    return getCookie("csrftoken") ?? "";
}
