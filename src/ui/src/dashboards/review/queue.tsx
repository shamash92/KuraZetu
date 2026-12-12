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

type QueuePage = {items: QueueItem[]; total: number; page: number};

/** Keep the server's priority order across pages. */
export default function Queue({refresh}: {refresh: unknown}) {
    const [index, setIndex] = useState(0);
    const [page, setPage] = useState<QueuePage | null>(null);
    const [failed, setFailed] = useState(false);

    useEffect(() => {
        let current = true;
        reviewRequest<QueuePage>(index ? `queue/?page=${index + 1}` : "queue/")
            .then((data) => {
                if (!current || !data) return;
                setFailed(false);
                setPage(data);
                setIndex(data.page - 1);
            })
            .catch(() => {if (current) setFailed(true);});
        return () => {current = false;};
    }, [index, refresh]);

    const table = useTable({
        features,
        columns,
        data: page?.items ?? [],
        enableSorting: false,
        getRowId: (row) => String(row.id),
        initialState: {pagination: {pageIndex: 0, pageSize: PAGE_SIZE}},
    });

    if (failed) return <p role="alert">The staff queue could not be refreshed.</p>;
    if (!page?.items.length) return null;
    return (
        <section className="rv-queue">
            <h2>Waiting for review</h2>
            <DataTable
                table={table}
                page={{index: page.page - 1, total: page.total, select: setIndex}}
                label="Items waiting for review"
                rowClassName={(row) => (row.held === "other" ? "rv-row-held" : undefined)}
            />
        </section>
    );
}
