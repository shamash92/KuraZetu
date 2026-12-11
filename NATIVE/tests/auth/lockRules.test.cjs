const assert = require("node:assert/strict");
const test = require("node:test");

const {
    BIOMETRIC_LOCK_AFTER_MS,
    PASSWORD_LOCK_AFTER_MS,
    shouldLock,
    unlockOutcome,
} = require("../../app/_utils/auth/lockRules.ts");

test("locks after the configured background grace and never without a background time", () => {
    const cases = [
        [0, PASSWORD_LOCK_AFTER_MS - 1, false, false],
        [0, PASSWORD_LOCK_AFTER_MS, false, true],
        [0, BIOMETRIC_LOCK_AFTER_MS - 1, true, false],
        [0, BIOMETRIC_LOCK_AFTER_MS, true, true],
        [null, PASSWORD_LOCK_AFTER_MS * 10, false, false],
    ];
    for (const [backgroundedAt, now, biometric, expected] of cases) {
        assert.equal(shouldLock(backgroundedAt, now, biometric), expected);
    }
});

async function unlock({token = "knox-token", promptError, status = 200}) {
    const done = [];
    const outcome = await unlockOutcome({
        async readToken() {
            if (promptError) throw promptError;
            return token;
        },
        checkSession: async () => status,
        logIn: (loggedInWith) => done.push(`logIn ${loggedInWith}`),
        signOut: async (biometricCopy) => done.push(`signOut ${biometricCopy}`),
    });
    return {outcome, done};
}

test("a valid session signs in with the token Face ID released", async () => {
    assert.deepEqual(await unlock({status: 200}), {
        outcome: "unlocked",
        done: ["logIn knox-token"],
    });
});

test("an ended session drops the copy and signs out", async () => {
    assert.deepEqual(await unlock({status: 401}), {
        outcome: "session_ended",
        done: ["signOut expire"],
    });
});

test("changed biometrics turn unlock off and sign out", async () => {
    assert.deepEqual(await unlock({token: null}), {
        outcome: "biometrics_changed",
        done: ["signOut turn_off"],
    });
});

test("an unreachable server or a dismissed or failed prompt leaves the session alone", async () => {
    assert.deepEqual(await unlock({status: null}), {outcome: "unreachable", done: []});
    assert.deepEqual(await unlock({status: 500}), {outcome: "unreachable", done: []});
    assert.deepEqual(
        await unlock({promptError: new Error("User canceled the operation.")}),
        {outcome: "cancelled", done: []},
    );
    assert.deepEqual(
        await unlock({
            promptError: new Error("Could not Authenticate the user: User canceled"),
        }),
        {outcome: "cancelled", done: []},
    );
    assert.deepEqual(
        await unlock({
            promptError: new Error("Could not Authenticate the user: Lockout"),
        }),
        {outcome: "prompt_failed", done: []},
    );
    assert.deepEqual(await unlock({promptError: "cancel"}), {
        outcome: "prompt_failed",
        done: [],
    });
});
