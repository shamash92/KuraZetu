const assert = require("node:assert/strict");
const test = require("node:test");

const {
    getCameraPermissionRecovery,
} = require("../../components/resultsForm/camera/cameraPermission.ts");

test("requests camera permission while askable and falls back to settings once denied", () => {
    const askable = getCameraPermissionRecovery(true);
    const denied = getCameraPermissionRecovery(false);

    assert.equal(askable.action, "request");
    assert.ok(askable.message && askable.buttonLabel);
    assert.equal(denied.action, "settings");
    assert.ok(denied.message && denied.buttonLabel);
});
