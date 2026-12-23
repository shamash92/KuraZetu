const assert = require("node:assert/strict");
const {execFileSync} = require("node:child_process");
const {mkdtempSync, rmSync} = require("node:fs");
const {registerHooks} = require("node:module");
const {tmpdir} = require("node:os");
const path = require("node:path");
const test = require("node:test");

const buildFolder = mkdtempSync(path.join(tmpdir(), "page-detection-"));
const program = path.join(buildFolder, "detectPage");
test.after(() => rmSync(buildFolder, {recursive: true}));

execFileSync("c++", [
    "-std=c++17",
    "-O2",
    require.resolve("./detectPage.cpp"),
    require.resolve("../../modules/page-detection/cpp/PageDetection.cpp"),
    "-o",
    program,
]);

/** The native module the app loads, backed here by the same C++ code. */
const PageDetection = {
    detect: (data, width, height) =>
        execFileSync(program, [width, height], {
            input: data,
            encoding: "utf8",
            stdio: ["pipe", "pipe", "ignore"],
        })
            .trim()
            .split("\n")
            .map(Number),
};
globalThis.pageDetection = {native: PageDetection};
const hooks = registerHooks({
    resolve: (specifier, context, next) =>
        specifier === "@/modules/page-detection"
            ? {
                  url: `data:text/javascript,
                      export let PageDetection = pageDetection.native;
                      pageDetection.replace = (value) => (PageDetection = value);`,
                  shortCircuit: true,
              }
            : next(specifier, context),
});
const {
    detectDocument,
} = require("../../components/resultsForm/camera/documentDetection.ts");
hooks.deregister();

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

test("reports a failed detection as null, not as no page", (context) => {
    context.mock.method(console, "warn", () => {});
    context.mock.method(PageDetection, "detect", () => {
        throw new Error("broken");
    });

    assert.equal(detectDocument(frame(centredPage(100, 140))), null);
});

test("finds nothing in an image too small to hold a page", () => {
    const tiny = {data: new Uint8Array(9), width: 3, height: 3, rotated: false};

    assert.equal(detectDocument(tiny).bounds, null);
});

test("returns the corners of a page with a torn side", () => {
    const page = centredPage(100, 140);
    const isPaper = (x, y) => page(x, y) && !(x > 150 && y > 60 && y < 110);

    const found = detectDocument(frame(isPaper), {withCorners: true});

    assert.ok(found.bestPointCount > 4);
    for (const [x, y] of [
        [70, 20],
        [170, 20],
        [170, 160],
        [70, 160],
    ]) {
        const nearest = Math.min(
            ...found.corners.map((corner) =>
                Math.hypot(corner.x * WIDTH - x, corner.y * HEIGHT - y),
            ),
        );
        assertClose(nearest, 0, 5);
    }
});

test("reports an image that does not match its size as a failure", (context) => {
    context.mock.method(console, "warn", () => {});
    const {data} = frame(centredPage(100, 140));

    for (const [width, height] of [
        [WIDTH, HEIGHT + 1],
        [0, HEIGHT],
        [-WIDTH, -HEIGHT],
        [65536, 65536],
    ]) {
        assert.equal(detectDocument({data, width, height, rotated: false}), null);
    }
});

test("reports a failure when the app build has no page detector", (context) => {
    context.mock.method(console, "warn", () => {});
    context.after(() => globalThis.pageDetection.replace(PageDetection));
    globalThis.pageDetection.replace(null);

    assert.equal(detectDocument(frame(centredPage(100, 140))), null);
});
