import {
    ICountyPresResults,
    IPollingCenterCandidateResults,
    IPollingCenterResultsProcessed,
    TLevelDjango,
} from "./types";
import {aggregateCandidateResults, formatNumber} from "./utils";
import {useState} from "react";
import {useQuery} from "@tanstack/react-query";

import NoResultsComponent from "./components/noResults";
import CandidateResultsTable from "./components/candidateResultsTable";
import PollingStationCandidatePieChart from "./components/pollingStationCandidatePieChart";
import {useUser} from "../../authContext";
import {countyResultsUrl} from "../../api/apiUrls";
import {resultKeys} from "../../api/queryKeys";
import {querySettings} from "../../api/querySettings";

const levelsArray: TLevelDjango[] = [
    "president",
    "governor",
    "senator",
    "women_rep",
    "mp",
    "mca",
];

interface CountyResultsResponse {
    results: ICountyPresResults[];
}

function CountyResults() {
    const [activeTab, setActiveTab] = useState<TLevelDjango>("president");

    const {
        djangoUserPollingCenterCode,
        djangoUserPollingCenterName,
        djangoUserWardNumber,
        djangoUserConstName,
        djangoUserCountyName,
        djangoUserCountyNumber,
        djangoUserWardName,
    } = useUser();

    // One query for whichever tab is open. Switching tabs changes the key, so
    // a race is fetched the first time it is opened and served from cache
    // afterwards — the six near-identical branches this replaced each guarded
    // themselves with a `=== null` check to get the same effect.
    const resultsQuery = useQuery({
        queryKey: resultKeys.county(djangoUserCountyNumber, activeTab),

        queryFn: async ({signal}): Promise<CountyResultsResponse> => {
            const response = await fetch(countyResultsUrl(activeTab), {
                method: "GET",
                credentials: "same-origin",
                headers: {
                    Accept: "application/json",
                },
                signal,
            });

            const data = await response.json().catch(() => null);

            if (!response.ok) {
                throw Object.assign(
                    new Error(data?.error ?? "Could not load results"),
                    {
                        status: response.status,
                        payload: data,
                    },
                );
            }

            return data;
        },

        ...querySettings.results,
    });

    // Read straight off `data` so the reference stays stable between renders.
    const results = resultsQuery.data?.results;
    const hasResults = results !== undefined && results.length > 0;

    return (
        <div className="w-full min-w-0 p-4 mb-6 bg-white rounded-lg shadow-md">
            <h2 className="mb-4 text-xl font-extrabold tracking-wide text-center md:text-2xl bg-clip-text drop-shadow-lg">
                {djangoUserCountyName} County Election Results
            </h2>
            {/* Tabs */}
            <div className="flex w-full max-w-full mb-4 overflow-x-auto border-b">
                {levelsArray.map((tab) => (
                    <button
                        key={tab}
                        type="button"
                        className={`shrink-0 whitespace-nowrap px-4 py-2 font-medium active:opacity-80 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 ${
                            activeTab === tab
                                ? "border-b-2 border-blue-500 text-blue-600"
                                : "text-gray-500"
                        }`}
                        onClick={() => setActiveTab(tab)}
                    >
                        {tab === "women_rep"
                            ? "Women Rep"
                            : tab === "mp"
                            ? djangoUserConstName + " MP"
                            : tab === "mca"
                            ? djangoUserWardName + " Ward MCA"
                            : tab.charAt(0).toUpperCase() + tab.slice(1)}
                    </button>
                ))}
            </div>
            {/* Tab Content */}
            <div>
                {resultsQuery.isPending ? (
                    <p className="py-4 text-center text-gray-500">Loading results…</p>
                ) : resultsQuery.isError ? (
                    <div className="py-4 space-y-2 text-center">
                        <p className="text-red-600">{resultsQuery.error.message}</p>
                        <button
                            type="button"
                            className="px-3 py-1 text-sm border rounded active:opacity-80 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600"
                            onClick={() => resultsQuery.refetch()}
                        >
                            Try again
                        </button>
                    </div>
                ) : hasResults ? (
                    <div className="grid grid-cols-1 gap-4 lg:grid-cols-[3fr_2fr]">
                        {/* Left side: Table of candidates */}
                        <div className="min-w-0">
                            <h3 className="mb-3 font-semibold">Candidates</h3>
                            <CandidateResultsTable
                                candidates={results.map((candidate) => ({
                                    ...candidate,
                                    allStreams: candidate.county_polling_stations_count,
                                }))}
                            />
                        </div>

                        {/* Right side: Pie chart */}
                        <div className="min-w-0">
                            <h3 className="mb-3 font-semibold text-center">
                                Vote Distribution
                            </h3>
                            <div className="min-h-64">
                                <PollingStationCandidatePieChart data={results} />
                            </div>
                        </div>
                    </div>
                ) : (
                    <div className="py-4">
                        <NoResultsComponent />
                    </div>
                )}
            </div>
        </div>
    );
}

export default CountyResults;
