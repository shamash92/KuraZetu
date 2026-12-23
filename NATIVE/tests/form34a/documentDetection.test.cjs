const assert = require("node:assert/strict");
const test = require("node:test");

const {
    detectDocument,
} = require("../../components/resultsForm/camera/documentDetection.ts");

const WIDTH = 240;
const HEIGHT = 180;
const DESK = 60;
const PAPER = 220;

/** A grey desk with paper wherever `isPaper(x, y)` is true. */
function frame(isPaper, rotated = false) {
    const data = new Uint8Array(WIDTH * HEIGHT);
    for (let y = 0; y < HEIGHT; y++) {
        for (let x = 0; x < WIDTH; x++) {
            data[y * WIDTH + x] = isPaper(x, y) ? PAPER : DESK;
        }
    }
    return {data, width: WIDTH, height: HEIGHT, rotated};
}

/** Paper `width` by `height` in the middle of the frame, turned by `degrees`. */
function centredPage(width, height, degrees = 0) {
    const angle = (degrees * Math.PI) / 180;
    return (x, y) => {
        const dx = x - WIDTH / 2;
        const dy = y - HEIGHT / 2;
        const across = dx * Math.cos(angle) + dy * Math.sin(angle);
        const down = dy * Math.cos(angle) - dx * Math.sin(angle);
        return Math.abs(across) <= width / 2 && Math.abs(down) <= height / 2;
    };
}

function assertClose(actual, expected, tolerance) {
    assert.ok(
        Math.abs(actual - expected) <= tolerance,
        `${actual} is not within ${tolerance} of ${expected}`,
    );
}

test("finds a page and its box", () => {
    const found = detectDocument(frame(centredPage(100, 140)));

    assert.equal(found.bestPointCount, 4);
    assertClose(found.bounds.x, 70 / WIDTH, 0.02);
    assertClose(found.bounds.y, 20 / HEIGHT, 0.02);
    assertClose(found.bounds.width, 100 / WIDTH, 0.03);
    assertClose(found.bounds.height, 140 / HEIGHT, 0.04);
    assertClose(found.areaFraction, (100 * 140) / (WIDTH * HEIGHT), 0.03);
    assertClose(found.aspectRatio, 100 / 140, 0.03);
});

test("reports a sideways buffer the way the citizen sees it", () => {
    const found = detectDocument(frame(centredPage(140, 100), true));

    assertClose(found.aspectRatio, 100 / 140, 0.03);
});

test("ignores print inside the page", () => {
    const page = centredPage(100, 140);
    const found = detectDocument(
        frame((x, y) => page(x, y) && !(x > 90 && x < 150 && y % 12 < 3)),
    );

    assertClose(found.areaFraction, (100 * 140) / (WIDTH * HEIGHT), 0.03);
});

test("returns the corners of a tilted page when asked", () => {
    const thumbnail = frame(centredPage(90, 120, 15));

    const {corners} = detectDocument(thumbnail, {withCorners: true});

    assert.equal(corners.length, 4);
    const angle = (15 * Math.PI) / 180;
    for (const [across, down] of [
        [-45, -60],
        [45, -60],
        [45, 60],
        [-45, 60],
    ]) {
        const x = WIDTH / 2 + across * Math.cos(angle) - down * Math.sin(angle);
        const y = HEIGHT / 2 + across * Math.sin(angle) + down * Math.cos(angle);
        const nearest = Math.min(
            ...corners.map((corner) =>
                Math.hypot(corner.x * WIDTH - x, corner.y * HEIGHT - y),
            ),
        );
        assertClose(nearest, 0, 5);
    }
    assert.equal(detectDocument(thumbnail).corners, null);
});

test("finds nothing on an empty desk or a small scrap", () => {
    assert.equal(detectDocument(frame(() => false)).bounds, null);

    const scrap = detectDocument(frame(centredPage(30, 40)));
    assert.equal(scrap.bounds, null);
    assert.equal(scrap.areaFraction, 0);
    assert.ok(scrap.largestAreaFraction > 0);
});
