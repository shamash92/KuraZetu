import React from "react";

export function BrandPage({title, children}: {title: string; children: React.ReactNode}) {
    return (
        <section className="kz-brand-section" aria-labelledby="kz-brand-page-title">
            <h1 id="kz-brand-page-title">{title}</h1>
            {children}
        </section>
    );
}

export function BrandSubsection({
    id,
    title,
    children,
}: {
    id: string;
    title: string;
    children: React.ReactNode;
}) {
    return (
        <section className="kz-brand-section" aria-labelledby={id}>
            <h2 id={id}>{title}</h2>
            {children}
        </section>
    );
}
