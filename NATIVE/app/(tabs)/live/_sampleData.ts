// Fixed sample streams for the Live tab prototype. Replaced by the feed API.

export type AreaTab = "county" | "constituency" | "ward" | "station";

export type SampleStream = {
    id: string;
    centreName: string;
    streamNumber: number;
    streamerName: string;
    role: string;
    affiliation: string;
};

export const AREA_TABS: ReadonlyArray<{key: AreaTab; label: string}> = [
    {key: "county", label: "County"},
    {key: "constituency", label: "Constituency"},
    {key: "ward", label: "Ward"},
    {key: "station", label: "Station"},
];

const constituencyOnly: Array<SampleStream> = [
    {
        id: "s1",
        centreName: "Sample Centre B",
        streamNumber: 1,
        streamerName: "Streamer Name",
        role: "Party agent",
        affiliation: "Party A",
    },
    {
        id: "s2",
        centreName: "Sample Centre B",
        streamNumber: 2,
        streamerName: "Streamer Name",
        role: "Media",
        affiliation: "Media House",
    },
];

const ward: Array<SampleStream> = [
    {
        id: "s3",
        centreName: "Sample Centre A",
        streamNumber: 1,
        streamerName: "Streamer Name",
        role: "Party agent",
        affiliation: "Party B",
    },
];

const countyOnly: Array<SampleStream> = [
    {
        id: "s4",
        centreName: "Sample Centre C",
        streamNumber: 3,
        streamerName: "Streamer Name",
        role: "Party agent",
        affiliation: "Party A",
    },
];

// Made-up streams until the feed API exists; no real centre is named, so no
// real place is tied to a made-up streamer. Every tab includes the narrower
// ones. The home station has no stream, so the Station tab shows the empty
// state.
export const SAMPLE_STREAMS: Record<AreaTab, ReadonlyArray<SampleStream>> = {
    station: [],
    ward,
    constituency: [...ward, ...constituencyOnly],
    county: [...ward, ...constituencyOnly, ...countyOnly],
};
