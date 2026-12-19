import {
    IAggregatedResults,
    ICandidateDetails,
    IPollingCenterCandidateResults,
    IPollingCenterResultsProcessed,
    TLevelDjango,
} from "../types";

export const formatNumber = (num: number) => {
    return num.toString().replace(/(\d)(?=(\d{3})+(?!\d))/g, "$1,");
};

const neutralResultColors = [
    "#4b5563",
    "#6b7280",
    "#9ca3af",
    "#d1d5db",
    "#374151",
    "#71717a",
];

export function getResultPartyColor(
    partyColor: string | null | undefined,
    index: number,
) {
    const normalized = partyColor?.trim();
    if (normalized && /^#(?:[0-9a-fA-F]{3}){1,2}$/.test(normalized)) {
        return normalized;
    }

    return neutralResultColors[index % neutralResultColors.length];
}

// Categorical hues, ordered so that neighbouring slices stay apart.
const sliceColors = [
    "#257de0",
    "#f47230",
    "#00b894",
    "#f2a600",
    "#ee7fac",
    "#008a17",
    "#6a4ce2",
    "#ec4647",
];

export const OTHER_SLICE_COLOR = "#9ca3af";

/**
 * One colour per candidate, in the order given. A candidate keeps their party
 * colour when nobody else on the list has it. The rest take a hue each, most
 * votes first until the hues run out, and by name among themselves so that a
 * change in the ranking between them does not repaint them. Colours can still
 * change as results come in: a candidate who gets a first result, or who moves
 * in or out of the top eight, shifts the hues of the others.
 */
export function getSliceColors(
    candidates: ReadonlyArray<
        Pick<IPollingCenterResultsProcessed, "fullName" | "party_color" | "totalVotes">
    >,
): Array<string> {
    const colors = candidates.map((candidate) => {
        const color = candidate.party_color?.trim().toLowerCase() ?? "";
        return /^#[0-9a-f]{3}$/.test(color)
            ? `#${color[1]}${color[1]}${color[2]}${color[2]}${color[3]}${color[3]}`
            : color;
    });
    const kept = colors.map((color) =>
        /^#[0-9a-f]{6}$/.test(color) &&
        colors.indexOf(color) === colors.lastIndexOf(color)
            ? color
            : null,
    );
    const free = sliceColors.filter((color) => !kept.includes(color));
    const hued = candidates
        .filter((_, index) => kept[index] === null)
        .sort((a, b) => b.totalVotes - a.totalVotes)
        .slice(0, free.length)
        .sort((a, b) => a.fullName.localeCompare(b.fullName));

    return candidates.map(
        (candidate, index) =>
            kept[index] ?? free[hued.indexOf(candidate)] ?? OTHER_SLICE_COLOR,
    );
}

export function aggregateCandidateResults(
    data: IPollingCenterCandidateResults[],
    level: TLevelDjango,
): IAggregatedResults {
    const candidateMap: Record<
        number,
        {
            fullName: string;
            party: string;
            party_color: string;
            totalVotes: number;
            countedStreams: number;
        }
    > = {};

    const uniqueStreams = new Set(
        data.map(
            (item: IPollingCenterCandidateResults) =>
                `${item.polling_station.code}-${item.polling_station.stream_number}`,
        ),
    );
    const totalStreams = uniqueStreams.size;

    data.forEach((item: IPollingCenterCandidateResults) => {
        let candidate: ICandidateDetails | null = null;

        if (level === "president" && item.presidential_candidate) {
            candidate = item["presidential_candidate"];
        } else if (level === "governor" && item.governor_candidate) {
            candidate = item["governor_candidate"];
        } else if (level === "senator" && item.senator_candidate) {
            candidate = item["senator_candidate"];
        } else if (level === "women_rep" && item.woman_rep_candidate) {
            candidate = item["woman_rep_candidate"];
        } else if (level === "mp" && item.mp_candidate) {
            candidate = item["mp_candidate"];
        } else if (level === "mca" && item.mca_candidate) {
            candidate = item["mca_candidate"];
        }

        if (!candidate) {
            return;
        }

        const candidateId = candidate.id;
        const fullName = [candidate.first_name, candidate.last_name, candidate.surname]
            .filter(Boolean)
            .join(" ")
            .trim();

        if (!candidateMap[candidateId]) {
            candidateMap[candidateId] = {
                fullName,
                party: candidate.party,
                party_color: candidate.party_color,
                totalVotes: 0,
                countedStreams: 0,
            };
        }

        candidateMap[candidateId].totalVotes += item.votes;
        candidateMap[candidateId].countedStreams += 1;
    });

    const totalVotes = Object.values(candidateMap).reduce(
        (sum, c) => sum + c.totalVotes,
        0,
    );

    const sortedCandidates: IPollingCenterResultsProcessed[] = Object.values(
        candidateMap,
    )
        .map((c) => ({
            ...c,
            percentage: totalVotes > 0 ? (c.totalVotes / totalVotes) * 100 : 0,
        }))
        .sort((a, b) => b.totalVotes - a.totalVotes);


    return {
        totalStreams,
        candidates: sortedCandidates,
        totalVotes,
    };
}
