import React from "react";
import {ResultsChart} from "@/src/@/components/ui/results-chart";
import type {IPollingCenterResultsProcessed} from "../types";
import {getSliceColors, OTHER_SLICE_COLOR} from "../utils";

export default function PollingStationCandidatePieChart({data}: {data?: Array<IPollingCenterResultsProcessed> | null}) {
    const colors = getSliceColors(data ?? []);
    let slices = (data ?? []).map((entry, index) => ({name: entry.fullName, value: entry.totalVotes, color: colors[index]}));
    const others = slices.filter((slice) => slice.color === OTHER_SLICE_COLOR);
    if (others.length > 1) {
        slices = [...slices.filter((slice) => slice.color !== OTHER_SLICE_COLOR), {name: "Other candidates", value: others.reduce((sum, slice) => sum + slice.value, 0), color: OTHER_SLICE_COLOR}];
    }
    return <ResultsChart kind="donut" label="Votes by candidate" legend={false} data={slices} />;
}
