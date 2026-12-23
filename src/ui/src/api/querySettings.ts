// Timing policies, centralised so cadence is decided in one place, and spread
// into each `useQuery` so the consuming component still shows which policy it
// picked.
//
// `Infinity` means the lifetime of the in-memory QueryClient — not persistence
// across a page reload. Nothing here is written to disk.

export const querySettings = {
    /**
     * Administrative boundaries. These change between elections, not between
     * page views, so they are fetched once per session and never refetched.
     */
    boundaries: {
        staleTime: Infinity,
        gcTime: Infinity,
        refetchInterval: false,
    },

    /**
     * Election results. Serve cached data immediately on tab switches and poll
     * every 30 seconds while the tab is visible, aligned with the backend's
     * shared tally cache TTL. Polling pauses in background tabs.
     */
    results: {
        staleTime: 15_000,
        gcTime: 10 * 60_000,
        refetchInterval: 30_000,
        refetchIntervalInBackground: false,
        refetchOnWindowFocus: false,
    },

    /**
     * The national presidential tally. Polls every 30 seconds while the tab is
     * visible and pauses when hidden, aligned with the shared Redis tally
     * cache. `retry: false` stays off so an origin outage is never amplified.
     */
    national: {
        staleTime: 15_000,
        gcTime: 10 * 60_000,
        refetchInterval: 30_000,
        refetchIntervalInBackground: false,
        refetchOnWindowFocus: false,
        retry: false,
    },

    /**
     * A random draw, which is the one kind of response caching cannot help
     * with: its whole value is being different each time, so a cache hit would
     * hand the volunteer a centre they have just dealt with. Nothing is kept
     * between rounds, and the next round is an explicit refetch.
     *
     * `retry: false` overrides the client's global single retry. The endpoint
     * behind this sorts the whole polling-centre table randomly on every call
     * (#122), so a failed request is the worst possible one to repeat.
     */
    gameRound: {
        staleTime: 0,
        gcTime: 0,
        refetchInterval: false,
        refetchOnWindowFocus: false,
        retry: false,
    },

    /**
     * Specifications. What a person may read is decided by the server on each
     * request, and losing access must take effect on the next one, so nothing
     * is served from cache and a restricted body is dropped from memory as
     * soon as its page unmounts.
     */
    specs: {
        staleTime: 0,
        gcTime: 0,
        refetchInterval: false,
        refetchOnWindowFocus: false,
    },
} as const;
