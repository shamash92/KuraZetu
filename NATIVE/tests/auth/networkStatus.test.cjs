const assert = require("node:assert/strict");
const test = require("node:test");

const {networkStatus} = require("../../app/_utils/device/networkStatus.ts");

test("classifies device connectivity and ignores unprobed iOS reachability", () => {
    const cases = [
        [{isConnected: false}, "offline"],
        [{isConnected: null}, "checking"],
        // iOS reports isInternetReachable as false without an active probe.
        [{isConnected: true, isInternetReachable: false}, "online"],
    ];
    for (const [state, expected] of cases) {
        assert.equal(networkStatus(state), expected);
    }
});
