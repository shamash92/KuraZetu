const assert = require("node:assert/strict");
const test = require("node:test");

const {QueryClient} = require("@tanstack/react-query");

const {
    HttpError,
    defaultQueryOptions,
    querySettings,
    stationQueryKeys,
} = require("../../app/_utils/queryPolicy.ts");
const {
    fetchStationAspirants,
    fetchStationResults,
    fetchStationUploads,
    invalidateStationLevelResults,
} = require("../../app/_utils/stationResultsQueries.ts");

function jsonResponse(body, status = 200) {
    return new Response(JSON.stringify(body), {
        status,
        headers: {"Content-Type": "application/json"},
    });
}

test("caches level reads, skips modal-toggle churn, and invalidates only results and uploads on upload", async () => {
    const client = new QueryClient({
        defaultOptions: {queries: {...defaultQueryOptions, gcTime: Infinity}},
    });

    const requested = [];
    const fetchImpl = async (url) => {
        requested.push(url);
        if (url.includes("/aspirants/")) {
            return jsonResponse({
                data: [{id: 1, first_name: "Ada", last_name: "Lovelace", party: "IND"}],
            });
        }
        if (url.includes("/uploads/")) {
            return jsonResponse({uploads: []});
        }
        if (url.includes("/results/")) {
            return jsonResponse({
                data: [],
                tallies: [],
                tagged: [],
                state: "no_result",
                waiting: false,
            });
        }
        return jsonResponse({}, 404);
    };

    const opts = {
        apiBaseURL: "https://api.example.test",
        stationId: "001/01",
        level: "president",
        token: "tok",
        fetchImpl,
    };

    try {
        // 1. Open level screen: fetches results + uploads (2 requests).
        await Promise.all([
            client.ensureQueryData({
                ...querySettings.liveResults,
                queryKey: stationQueryKeys.results(opts.stationId, opts.level),
                queryFn: ({signal}) => fetchStationResults({...opts, signal}),
            }),
            client.ensureQueryData({
                ...querySettings.liveResults,
                queryKey: stationQueryKeys.uploads(opts.stationId, opts.level),
                queryFn: ({signal}) => fetchStationUploads({...opts, signal}),
            }),
        ]);
        assert.equal(requested.length, 2);
        assert.ok(requested[0].includes("001%2F01/results/president/"));
        assert.ok(requested[1].includes("001%2F01/uploads/president/"));

        // 2. Open modal: fetches aspirants once (+1 request = 3 total).
        const aspirants = await client.ensureQueryData({
            ...querySettings.aspirants,
            queryKey: stationQueryKeys.aspirants(opts.stationId, opts.level),
            queryFn: ({signal}) => fetchStationAspirants({...opts, signal}),
        });
        assert.equal(aspirants.length, 1);
        assert.equal(requested.length, 3);

        // 3. Cancel + reopen modal and revisit level within staleTime: 0 requests.
        await Promise.all([
            client.ensureQueryData({
                ...querySettings.liveResults,
                revalidateIfStale: true,
                queryKey: stationQueryKeys.results(opts.stationId, opts.level),
                queryFn: ({signal}) => fetchStationResults({...opts, signal}),
            }),
            client.ensureQueryData({
                ...querySettings.liveResults,
                revalidateIfStale: true,
                queryKey: stationQueryKeys.uploads(opts.stationId, opts.level),
                queryFn: ({signal}) => fetchStationUploads({...opts, signal}),
            }),
            client.ensureQueryData({
                ...querySettings.aspirants,
                revalidateIfStale: true,
                queryKey: stationQueryKeys.aspirants(opts.stationId, opts.level),
                queryFn: ({signal}) => fetchStationAspirants({...opts, signal}),
            }),
        ]);
        assert.equal(requested.length, 3);

        // 4. Successful upload invalidates results + uploads, leaving aspirants cached.
        await invalidateStationLevelResults(client, opts.stationId, opts.level);
        assert.equal(
            client.getQueryState(stationQueryKeys.results(opts.stationId, opts.level))
                ?.isInvalidated,
            true,
        );
        assert.equal(
            client.getQueryState(stationQueryKeys.uploads(opts.stationId, opts.level))
                ?.isInvalidated,
            true,
        );
        assert.equal(
            client.getQueryState(stationQueryKeys.aspirants(opts.stationId, opts.level))
                ?.isInvalidated,
            false,
        );
        await Promise.all([
            client.ensureQueryData({
                ...querySettings.liveResults,
                revalidateIfStale: true,
                queryKey: stationQueryKeys.results(opts.stationId, opts.level),
                queryFn: ({signal}) => fetchStationResults({...opts, signal}),
            }),
            client.ensureQueryData({
                ...querySettings.liveResults,
                revalidateIfStale: true,
                queryKey: stationQueryKeys.uploads(opts.stationId, opts.level),
                queryFn: ({signal}) => fetchStationUploads({...opts, signal}),
            }),
            client.ensureQueryData({
                ...querySettings.aspirants,
                revalidateIfStale: true,
                queryKey: stationQueryKeys.aspirants(opts.stationId, opts.level),
                queryFn: ({signal}) => fetchStationAspirants({...opts, signal}),
            }),
        ]);
        assert.equal(requested.length, 5);
        assert.equal(
            requested.filter((url) => url.includes("/aspirants/")).length,
            1,
        );
    } finally {
        client.clear();
    }
});

test("invokes onUnauthorized on 401 and throws non-retryable HttpError", async () => {
    let unauthorizedCalls = 0;
    const fetchImpl = async () => jsonResponse({detail: "expired"}, 401);

    await assert.rejects(
        () =>
            fetchStationResults({
                apiBaseURL: "https://api.example.test",
                stationId: "001-01",
                level: "president",
                token: "expired",
                fetchImpl,
                onUnauthorized: async (response) => {
                    if (response.status === 401) {
                        unauthorizedCalls += 1;
                        return true;
                    }
                    return false;
                },
            }),
        (err) => err instanceof HttpError && err.status === 401,
    );
    assert.equal(unauthorizedCalls, 1);
});

test("forwards external AbortSignal and enforces request timeout", async () => {
    const external = new AbortController();
    let seenAborted = false;

    const hangingFetch = (_url, init) =>
        new Promise((_resolve, reject) => {
            init.signal.addEventListener("abort", () => {
                seenAborted = true;
                const err = new Error("Aborted");
                err.name = "AbortError";
                reject(err);
            });
        });

    const pending = fetchStationUploads({
        apiBaseURL: "https://api.example.test",
        stationId: "001-01",
        level: "president",
        token: "tok",
        signal: external.signal,
        timeoutMs: 5_000,
        fetchImpl: hangingFetch,
    });
    external.abort();

    await assert.rejects(pending, (err) => err.name === "AbortError");
    assert.equal(seenAborted, true);

    await assert.rejects(
        () =>
            fetchStationAspirants({
                apiBaseURL: "https://api.example.test",
                stationId: "001-01",
                level: "president",
                token: "tok",
                timeoutMs: 15,
                fetchImpl: hangingFetch,
            }),
        (err) => err.name === "AbortError",
    );
});
