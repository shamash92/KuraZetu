import React, {useEffect, useState} from "react";
import {createColumnHelper, useTable} from "@tanstack/react-table";

import {Button} from "@/src/@/components/ui/button";

import {Shell} from ".";
import {Application, RequestError, reviewRequest} from "./api";
import "./review.css";
import {DataTable, PAGE_SIZE, type Features, features} from "./table";

const column = createColumnHelper<Features, Application>();

const appliedOn = (iso: string) => new Date(iso).toLocaleDateString(undefined, {day: "numeric", month: "short"});

const columns = column.columns([
    column.display({
        id: "select",
        header: ({table}) => (
            <input
                type="checkbox"
                aria-label="Select every application on this page"
                checked={table.getIsAllPageRowsSelected()}
                onChange={table.getToggleAllPageRowsSelectedHandler()}
            />
        ),
        cell: ({row}) => (
            <input
                type="checkbox"
                aria-label={`Select ${row.original.phone}`}
                checked={row.getIsSelected()}
                onChange={row.getToggleSelectedHandler()}
            />
        ),
    }),
    column.accessor("phone", {header: "Phone", enableSorting: false}),
    column.accessor((row) => row.ward ?? "", {
        id: "ward",
        header: "Ward",
        cell: ({getValue}) => getValue() || "—",
        filterFn: "includesString",
    }),
    column.accessor((row) => row.county ?? "", {
        id: "county",
        header: "County",
        cell: ({getValue}) => getValue() || "—",
    }),
    column.accessor("applied_at", {
        header: "Applied",
        cell: ({getValue}) => appliedOn(getValue()),
    }),
]);

/** Staff approve or decline open reviewer applications, 100 to a page. */
export default function ReviewApplications() {
    const [applications, setApplications] = useState<Application[] | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [busy, setBusy] = useState(false);

    useEffect(() => {
        reviewRequest<{applications: Application[]}>("applications/")
            .then((data) => setApplications(data?.applications ?? []))
            .catch((problem: RequestError) =>
                setError(problem.status === 403 ? "Only staff can approve volunteers." : problem.message),
            );
    }, []);

    const table = useTable({
        features,
        columns,
        data: applications ?? [],
        getRowId: (row) => String(row.id),
        initialState: {
            sorting: [{id: "applied_at", desc: false}],
            pagination: {pageIndex: 0, pageSize: PAGE_SIZE},
        },
    });

    const selected = table.getSelectedRowModel().rows.map((row) => row.original.id);

    const decide = async (ids: number[], decision: "approved" | "declined") => {
        setError(null);
        setBusy(true);
        try {
            const result = await reviewRequest<{decided: number[]}>("applications/decide/", {
                method: "POST",
                body: {ids, decision},
            });
            const decided = new Set(result?.decided ?? []);
            setApplications((rows) => rows?.filter((row) => !decided.has(row.id)) ?? null);
            table.resetRowSelection();
            if (decided.size < ids.length) {
                setError("Some applications were already decided or their phone is not verified. They stay in the list.");
            }
        } catch (problem) {
            setError((problem as Error).message);
        } finally {
            setBusy(false);
        }
    };

    return (
        <Shell wide>
            <section className="rv-applications">
                <h1>Volunteer applications</h1>
                {error ? <p className="rv-error">{error}</p> : null}
                {applications === null ? (
                    error ? null : (
                        <p className="rv-quiet">Loading…</p>
                    )
                ) : applications.length === 0 ? (
                    <p className="rv-quiet">No applications are waiting.</p>
                ) : (
                    <>
                        <div className="rv-applications-tools">
                            <input
                                className="rv-applications-filter"
                                type="search"
                                placeholder="Filter by ward"
                                aria-label="Filter by ward"
                                value={(table.getColumn("ward")?.getFilterValue() as string) ?? ""}
                                onChange={(event) => table.getColumn("ward")?.setFilterValue(event.target.value)}
                            />
                            <Button
                                variant="secondary"
                                size="sm"
                                disabled={busy || selected.length === 0}
                                onClick={() => decide(selected, "approved")}
                            >
                                Approve {selected.length || ""}
                            </Button>
                            <Button
                                variant="outline"
                                size="sm"
                                disabled={busy || selected.length === 0}
                                onClick={() => decide(selected, "declined")}
                            >
                                Decline {selected.length || ""}
                            </Button>
                        </div>
                        <DataTable table={table} label="Volunteer applications" />
                    </>
                )}
            </section>
        </Shell>
    );
}
