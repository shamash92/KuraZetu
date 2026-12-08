import {ArrowLeft, ArrowRight} from "lucide-react";
import {Button} from "@/src/@/components/ui/button";
import {ListView, ListViewItem} from "@/src/@/components/ui/list-view";
import {Progress} from "@/src/@/components/ui/progress";
import {Heading} from "@/src/@/components/ui/typography";

import React from "react";

export type SelectorVariant = "county" | "constituency" | "ward" | "polling";

const NAMES: Record<SelectorVariant, {one: string; many: string}> = {
    county: {one: "county", many: "Counties"},
    constituency: {one: "constituency", many: "Constituencies"},
    ward: {one: "ward", many: "Wards"},
    polling: {one: "polling centre", many: "Polling centres"},
};

export interface SelectorItem {
    id: string | number;
    label: string;
}

interface SelectorShellProps {
    variant: SelectorVariant;
    /** 1-based position in the 4-step geo ladder, for the progress bar. */
    step: 1 | 2 | 3 | 4;
    items: SelectorItem[];
    activeId: string | number | null;
    /** Click on a row — highlights it (and pans the map). */
    onPick: (id: string | number) => void;
    /** Confirm the highlighted row with the Continue button. */
    onSelect: (id: string | number) => void;
    /** Back to the previous step. Omit to hide the button. */
    onBack?: () => void;
    /** Map column — a <BoundaryMap> with this step's layers. */
    map: React.ReactNode;
}

export default function SelectorShell({
    variant,
    step,
    items,
    activeId,
    onPick,
    onSelect,
    onBack,
    map,
}: SelectorShellProps) {
    const names = NAMES[variant];
    const active = items.find((item) => item.id === activeId);

    return (
        <div className="geo">
            <div className="geo-list">
                <div className="grid gap-4 px-6 pt-6 pb-4">
                    <div className="flex items-center justify-between gap-3">
                        <Heading as="h1" size="title" className="text-balance">
                            Choose your {names.one}.
                        </Heading>
                        {onBack && (
                            <Button variant="outline" size="sm" onClick={onBack}>
                                <ArrowLeft aria-hidden="true" />
                                Back
                            </Button>
                        )}
                    </div>
                    <Progress
                        label={`Step ${step} of 4`}
                        value={step}
                        max={4}
                        size="thin"
                        showValue={false}
                    />
                </div>

                <div className="min-h-0 flex-1 px-4.5 max-[860px]:h-[50vh] max-[860px]:flex-none">
                    <ListView label={names.many} maxHeight="100%">
                        {items.map((item) => (
                            <ListViewItem
                                key={item.id}
                                selected={activeId === item.id}
                                onSelect={() => onPick(item.id)}
                            >
                                {item.label}
                            </ListViewItem>
                        ))}
                    </ListView>
                </div>

                <div className="px-6 pt-4 pb-6">
                    <Button
                        className="w-full"
                        disabled={!active}
                        onClick={() => {
                            if (active) onSelect(active.id);
                        }}
                    >
                        Continue
                        <ArrowRight aria-hidden="true" />
                    </Button>
                </div>
            </div>

            {map}
        </div>
    );
}
