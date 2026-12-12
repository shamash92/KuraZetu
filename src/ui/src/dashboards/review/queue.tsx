import React, {useEffect, useState} from "react";
import {createColumnHelper, useTable} from "@tanstack/react-table";

import {QueueItem, RACE_NAMES, reviewRequest} from "./api";
import {DataTable, PAGE_SIZE, type Features, features} from "./table";

const column = createColumnHelper<Features, QueueItem>();

function waited(iso: string) {
    const minutes = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60_000));
    if (minutes < 60) return `${minutes} min`;
    const hours = Math.floor(minutes / 60);
    return hours < 24 ? `${hours} h ${minutes % 60} min` : `${Math.floor(hours / 24)} d ${hours % 24} h`;
}

const columns = column.columns([
    column.accessor("station", {
        header: "Station",
        cell: ({row}) =>
            row.original.stream ? `${row.original.station} · Stream ${row.original.stream}` : row.original.station,
    }),
    column.accessor("county", {header: "County"}),
    column.accessor((row) => RACE_NAMES[row.race] ?? row.race, {id: "race", header: "Race"}),
    column.accessor("reason", {header: "Reason"}),
    column.accessor("priority", {
        header: "Priority",
        cell: ({getValue}) => (getValue() ? "Priority" : "—"),
    }),
    column.accessor("waiting_since", {
        header: "Waiting",
        cell: ({getValue}) => waited(getValue()),
    }),
    column.accessor((row) => row.readings, {
        id: "readings",
        header: "Readings",
        cell: ({row}) => `${row.original.readings} of ${row.original.readings_needed}`,
    }),
    column.accessor((row) => row.held ?? "", {
        id: "held",
        header: "Now",
        cell: ({row}) =>
            row.original.held === "other" ? "Being reviewed" : row.original.held === "you" ? "Held by you" : "",
    }),
]);

/** The open review items, in the order the system gives them out. None can
 * be opened from here: Review next stays the only way in. */
export default function Queue({refresh}: {refresh: unknown}) {
    const [items, setItems] = useState<QueueItem[]>([]);

    useEffect(() => {
        reviewRequest<{items: QueueItem[]}>("queue/")
            .then((data) => setItems(data?.items ?? []))
            .catch(() => undefined);
    }, [refresh]);

    const table = useTable({
        features,
        columns,
        data: items,
        getRowId: (row) => String(row.id),
        initialState: {pagination: {pageIndex: 0, pageSize: PAGE_SIZE}},
    });

    if (items.length === 0) return null;
    return (
        <section className="rv-queue">
            <h2>Waiting for review</h2>
            <DataTable
                table={table}
                label="Items waiting for review"
                rowClassName={(row) => (row.held === "other" ? "rv-row-held" : undefined)}
            />
        </section>
    );
}
