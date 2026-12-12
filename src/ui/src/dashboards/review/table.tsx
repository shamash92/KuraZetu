import React from "react";
import {ArrowDown, ArrowUp} from "lucide-react";
import {
    type ReactTable,
    type RowData,
    columnFilteringFeature,
    createFilteredRowModel,
    createPaginatedRowModel,
    createSortedRowModel,
    filterFns,
    rowPaginationFeature,
    rowSelectionFeature,
    rowSortingFeature,
    sortFns,
    tableFeatures,
} from "@tanstack/react-table";

import {Button} from "@/src/@/components/ui/button";
import {Table, TableBody, TableCell, TableHead, TableHeader, TableRow} from "@/src/@/components/ui/table";

export const PAGE_SIZE = 100;

export const features = tableFeatures({
    rowSortingFeature,
    rowSelectionFeature,
    rowPaginationFeature,
    columnFilteringFeature,
    sortedRowModel: createSortedRowModel(),
    filteredRowModel: createFilteredRowModel(),
    paginatedRowModel: createPaginatedRowModel(),
    sortFns,
    filterFns,
});

export type Features = typeof features;

/** A sortable table on the shared Table component, 100 rows to a page. */
export function DataTable<T extends RowData>({
    table,
    label,
    rowClassName,
}: {
    table: ReactTable<Features, T>;
    label: string;
    rowClassName?: (row: T) => string | undefined;
}) {
    const filtered = table.getFilteredRowModel().rows.length;
    const {pageIndex} = table.state.pagination;
    const first = filtered === 0 ? 0 : pageIndex * PAGE_SIZE + 1;
    const last = Math.min((pageIndex + 1) * PAGE_SIZE, filtered);

    return (
        <>
            <Table aria-label={label}>
                <TableHeader>
                    {table.getHeaderGroups().map((group) => (
                        <TableRow key={group.id}>
                            {group.headers.map((header) => {
                                const sorted = header.column.getIsSorted();
                                return (
                                    <TableHead
                                        key={header.id}
                                        aria-sort={
                                            sorted === "asc" ? "ascending" : sorted === "desc" ? "descending" : undefined
                                        }
                                    >
                                        {header.column.getCanSort() ? (
                                            <button
                                                className="rv-sort"
                                                type="button"
                                                onClick={header.column.getToggleSortingHandler()}
                                            >
                                                <table.FlexRender header={header} />
                                                {sorted === "asc" ? (
                                                    <ArrowUp size={12} aria-hidden="true" />
                                                ) : sorted === "desc" ? (
                                                    <ArrowDown size={12} aria-hidden="true" />
                                                ) : null}
                                            </button>
                                        ) : (
                                            <table.FlexRender header={header} />
                                        )}
                                    </TableHead>
                                );
                            })}
                        </TableRow>
                    ))}
                </TableHeader>
                <TableBody>
                    {table.getRowModel().rows.map((row) => (
                        <TableRow key={row.id} selected={row.getIsSelected()} className={rowClassName?.(row.original)}>
                            {row.getAllCells().map((cell) => (
                                <TableCell key={cell.id}>
                                    <table.FlexRender cell={cell} />
                                </TableCell>
                            ))}
                        </TableRow>
                    ))}
                </TableBody>
            </Table>
            <div className="rv-table-pages">
                <span>
                    {first}–{last} of {filtered}
                </span>
                <Button variant="outline" size="xs" disabled={!table.getCanPreviousPage()} onClick={() => table.previousPage()}>
                    Previous 100
                </Button>
                <Button variant="outline" size="xs" disabled={!table.getCanNextPage()} onClick={() => table.nextPage()}>
                    Next 100
                </Button>
            </div>
        </>
    );
}
