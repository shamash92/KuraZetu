const assert = require("node:assert/strict");
const test = require("node:test");

const {photoReview} = require("../../components/resultsForm/review/photoReview.ts");

test("review, manual turns and upload use the same corrected photo", async () => {
    const removed = [];
    const review = photoReview(
        "camera",
        async (uri, degrees) => ({uri: uri + degrees, width: 900, height: 1200}),
        (uri) => removed.push(uri),
    );
    const first = await review.prepare(async (uri) => {
        assert.equal(uri, "camera0");
        return {check: {kind: "match", stream: 1}, degrees: 180};
    });
    assert.equal(first.photo.uri, "camera180");
    assert.equal(first.check.kind, "match");
    assert.equal((await review.prepare()).photo.uri, "camera270");
    assert.equal((await review.prepare()).photo.uri, "camera0");
    assert.equal(review.accept(), "camera0");
    assert.deepEqual(removed, ["camera0", "camera180", "camera270", "camera"]);
});

test("retaking during QR detection discards the late photo", async () => {
    const removed = [];
    const review = photoReview(
        "camera",
        async () => ({uri: "copy", width: 1200, height: 900}),
        (uri) => removed.push(uri),
    );
    const result = await review.prepare(async () => {
        assert.equal(review.accept(), null);
        review.discard();
        return {check: {kind: "match", stream: 1}, degrees: 90};
    });
    assert.equal(result, null);
    assert.equal(review.accept(), null);
    assert.deepEqual(removed, ["camera", "copy"]);
});

test("the header QR determines which way the paper needs to turn", () => {
    const {toStoredPage} = require("../../components/resultsForm/review/pageTurn.ts");
    // The QR belongs at the top right of the upright form.
    assert.deepEqual(toStoredPage(0, 1, 0), [1, 0]);
    assert.deepEqual(toStoredPage(90, 1, 0), [0, 0]);
    assert.deepEqual(toStoredPage(180, 1, 0), [0, 1]);
    assert.deepEqual(toStoredPage(270, 1, 0), [1, 1]);
});
