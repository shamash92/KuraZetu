import type {NavbarItem} from "@/src/@/components/ui/navbar";

export type NavSection = "pinverify" | "specs" | "brand";

export function siteNavigationItems(current?: NavSection): ReadonlyArray<NavbarItem> {
    return [
        {label: "How it works", href: "/how-it-works/"},
        {label: "Docs", href: "https://docs.kurazetu.com/", external: true},
        {label: "Blog", href: "/blog/"},
        {label: "Volunteers", current: current === "pinverify", items: [
            {label: "pinVerify254", href: "/ui/game/", current: current === "pinverify"},
            {label: "Reviewers", href: "/ui/review/"},
        ]},
        {label: "Design", current: current === "brand", items: [
            {label: "Brand", href: "/ui/brand/", current: current === "brand"},
            {label: "Components", href: "/components/"},
        ]},
        {label: "Developers", current: current === "specs", items: [
            {label: "Specs", href: "/ui/specs/", current: current === "specs"},
            {label: "API", href: "/api/schema/rapidoc/"},
            {label: "Contribute", href: "https://github.com/shamash92/KuraZetu", external: true},
        ]},
    ];
}
