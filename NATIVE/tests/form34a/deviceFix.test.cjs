const assert = require("node:assert/strict");
const test = require("node:test");

const {
    currentFix,
    isPrecise,
    uploadFix,
} = require("../../components/resultsForm/upload/deviceFix.ts");

const METRES_PER_DEGREE = 111_195;

const fix = (accuracy, metresNorth = 0) => ({
    latitude: 0.5 + metresNorth / METRES_PER_DEGREE,
    longitude: 36.5,
    accuracy,
});

test("the more accurate of two fixes is kept while the phone stays in place", () => {
    assert.deepEqual(currentFix(null, fix(80)), fix(80));
    assert.deepEqual(currentFix(fix(40), fix(15)), fix(15));
    // Stepping indoors gives a rougher reading of the same place.
    assert.deepEqual(currentFix(fix(5), fix(80, 60)), fix(5));
});

test("a phone that has moved away does not keep its earlier, more accurate fix", () => {
    assert.deepEqual(currentFix(fix(5), fix(10, 300)), fix(10, 300));
});

test("an upload carries where the photo was taken, not where it was sent", () => {
    assert.deepEqual(uploadFix(fix(10), fix(5, 300)), fix(10));
    // An imprecise fix at the photo leaves room to wait for a better one.
    assert.deepEqual(uploadFix(fix(150), fix(20)), fix(20));
    assert.deepEqual(uploadFix(null, fix(20)), fix(20));
});

test("a fix counts as precise only within 100 m", () => {
    assert.equal(isPrecise(fix(100)), true);
    assert.equal(isPrecise(fix(101)), false);
    assert.equal(isPrecise(null), false);
});
