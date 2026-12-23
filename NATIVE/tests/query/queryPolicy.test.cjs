const assert = require("node:assert/strict");
const test = require("node:test");

const {QueryClient} = require("@tanstack/react-query");

const {
    HttpError,
    defaultQueryOptions,
    isAppStateFocused,
    isNetInfoOnline,
    querySettings,
    retryDelayMs,
    shouldRetryQuery,
    stationQueryKeys,
} = require("../../app/_utils/queryPolicy.ts");

test("retries transient failures once and skips 4xx and aborts", () => {
    const abort = new Error("aborted");
    abort.name = "AbortError";

    assert.equal(shouldRetryQuery(0, abort), false);
    assert.equal(shouldRetryQuery(0, new HttpError(401)), false);
    assert.equal(shouldRetryQuery(0, new HttpError(404)), false);
    assert.equal(shouldRetryQuery(0, new HttpError(500)), true);
    assert.equal(shouldRetryQuery(1, new HttpError(500)), false);
    assert.equal(shouldRetryQuery(0, new TypeError("Network request failed")), true);
    assert.equal(shouldRetryQuery(1, new TypeError("Network request failed")), false);
});

test("applies jittered backoff capped at 30 seconds", () => {
    assert.equal(retryDelayMs(0, () => 0), 500);
    assert.equal(retryDelayMs(0, () => 1), 1000);
    assert.equal(retryDelayMs(1, () => 0.5), 1500);
    assert.equal(retryDelayMs(10, () => 1), 30_000);
    assert.equal(retryDelayMs(10, () => 0), 15_000);
});

test("maps AppState and NetInfo to TanStack Query lifecycle state", () => {
    assert.equal(isAppStateFocused("active"), true);
    assert.equal(isAppStateFocused("background"), false);
    assert.equal(isAppStateFocused("inactive"), false);

    assert.equal(isNetInfoOnline({isConnected: false}), false);
    assert.equal(isNetInfoOnline({isConnected: null}), true);
    // iOS leaves isInternetReachable unprobed; connectivity alone decides.
    assert.equal(isNetInfoOnline({isConnected: true, isInternetReachable: false}), true);
});

test("keys station results and uploads under a shared level prefix", () => {
    const levelKey = stationQueryKeys.level("001-01", "president");
    assert.deepEqual(
        stationQueryKeys.results("001-01", "president").slice(0, levelKey.length),
        levelKey,
    );
    assert.deepEqual(
        stationQueryKeys.uploads("001-01", "president").slice(0, levelKey.length),
        levelKey,
    );
    assert.equal(querySettings.liveResults.refetchIntervalInBackground, false);
    assert.equal(querySettings.aspirants.staleTime, Infinity);
});

test("QueryClient defaults serve fresh cache hits and stop retrying 4xx", async () => {
    const client = new QueryClient({
        defaultOptions: {queries: {...defaultQueryOptions, gcTime: Infinity}},
    });
    try {
        let calls = 0;

        const first = await client.ensureQueryData({
            queryKey: stationQueryKeys.results("001-01", "president"),
            queryFn: async () => {
                calls += 1;
                return {data: [1]};
            },
        });
        const second = await client.ensureQueryData({
            queryKey: stationQueryKeys.results("001-01", "president"),
            queryFn: async () => {
                calls += 1;
                return {data: [2]};
            },
        });

        assert.deepEqual(first, {data: [1]});
        assert.deepEqual(second, {data: [1]});
        assert.equal(calls, 1);

        let unauthorizedCalls = 0;
        await assert.rejects(
            () =>
                client.fetchQuery({
                    queryKey: stationQueryKeys.uploads("001-01", "president"),
                    queryFn: async () => {
                        unauthorizedCalls += 1;
                        throw new HttpError(401);
                    },
                }),
            (err) => err instanceof HttpError && err.status === 401,
        );
        assert.equal(unauthorizedCalls, 1);
    } finally {
        client.clear();
    }
});
