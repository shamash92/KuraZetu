import React from "react";
import {
    Table,
    TableBody,
    TableCell,
    TableHead,
    TableHeader,
    TableRow,
} from "@/src/@/components/ui/table";
import type {IPollingCenterResultsProcessed} from "../types";
import {formatNumber, getSliceColors} from "../utils";

type CandidateRow = IPollingCenterResultsProcessed & {allStreams: number};

export default function CandidateResultsTable({
    candidates,
}: {
    candidates: ReadonlyArray<CandidateRow>;
}) {
    const colors = getSliceColors(candidates);

    return (
        <Table aria-label="Candidate results" className="[&_td]:px-2 [&_td]:py-2 [&_th]:px-2 max-sm:text-[13px] max-sm:[&_td]:px-1 max-sm:[&_th]:px-1 max-sm:[&_th]:tracking-normal">
            <TableHeader>
                <TableRow>
                    <TableHead>Candidate</TableHead>
                    <TableHead className="max-sm:hidden">Party</TableHead>
                    <TableHead className="text-right">Votes</TableHead>
                    <TableHead className="text-right">Share</TableHead>
                    <TableHead className="text-right">Streams</TableHead>
                </TableRow>
            </TableHeader>
            <TableBody>
                {candidates.map((candidate, index) => (
                    <TableRow key={candidate.fullName}>
                        <TableCell>
                            <span className="flex items-center gap-2 font-medium">
                                <i
                                    aria-hidden="true"
                                    className="w-3 h-3 rounded-sm shrink-0"
                                    style={{background: colors[index]}}
                                />
                                {candidate.fullName}
                            </span>
                            {/* The party column does not fit on a phone. */}
                            <small className="block pl-5 sm:hidden">
                                {candidate.party}
                            </small>
                        </TableCell>
                        <TableCell className="max-sm:hidden">
                            {candidate.party}
                        </TableCell>
                        <TableCell className="font-bold text-right">
                            {formatNumber(candidate.totalVotes)}
                        </TableCell>
                        <TableCell className="text-right">
                            {candidate.percentage.toFixed(2)}%
                        </TableCell>
                        <TableCell className="text-right">
                            {candidate.countedStreams}/{candidate.allStreams}
                        </TableCell>
                    </TableRow>
                ))}
            </TableBody>
        </Table>
    );
}
