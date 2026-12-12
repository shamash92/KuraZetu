const assert = require("node:assert/strict");
const test = require("node:test");

const {
    isReadingOverdue,
} = require("../../components/resultsForm/camera/readingSlot.ts");

test("abandons a slow reading after two seconds or on a backwards camera clock", () => {
    assert.equal(isReadingOverdue(10, 11.99), false);
    assert.equal(isReadingOverdue(10, 12), true);
    assert.equal(isReadingOverdue(10, 2), true);
});
