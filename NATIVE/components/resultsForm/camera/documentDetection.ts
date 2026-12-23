/**
 * Document edge detection for the Form 34A camera, in plain TypeScript.
 *
 * This answers a question the luma metrics cannot: is the *whole* form in
 * frame? It blurs a small grey frame, finds edges (Canny), thickens them until
 * the paper's boundary closes, then takes the largest outline.
 */

import type {LumaThumbnail} from "./frameQuality";

type Point = {x: number; y: number};

type DetectedDocument = {
    /** How much of the frame the largest qualifying shape covers, 0..1. */
    areaFraction: number;
    /** Width over height of the shape as the citizen sees it; A4 is ~0.71. */
    aspectRatio: number;
    /**
     * Bounding box as shares of the thumbnail, in the buffer's own orientation
     * (`rotated` is not undone), or null when nothing large enough was found.
     */
    bounds: {x: number; y: number; width: number; height: number} | null;
    /** Four corners in the same units as `bounds`, unordered, when asked for. */
    corners: Array<Point> | null;
    /** Largest outline found at all, ignoring the minimum-area threshold. */
    largestAreaFraction: number;
    contourCount: number;
    bestPointCount: number;
};

/** Ignore outlines smaller than this share of the frame: noise, not paper. */
const MIN_AREA_FRACTION = 0.05;

/** Outline simplification, as a share of its perimeter. Larger loses corners. */
const APPROX_EPSILON_RATIO = 0.02;

/** An edge starts above the high contrast and continues above the low one. */
const EDGE_LOW = 50;
const EDGE_HIGH = 150;

/** Slope of a 22.5° line, which splits edge directions into eight. */
const TAN_22 = Math.SQRT2 - 1;
const TAN_67 = Math.SQRT2 + 1;

/** The eight neighbours of a pixel, clockwise from the right. */
const STEP_X = [1, 1, 0, -1, -1, -1, 0, 1];
const STEP_Y = [0, 1, 1, 1, 0, -1, -1, -1];

function mirror(index: number, size: number) {
    if (index < 0) return -index;
    return index >= size ? 2 * size - 2 - index : index;
}

/** 5×5 Gaussian blur, as a horizontal then a vertical 1-4-6-4-1 pass. */
function blur(source: Uint8Array, width: number, height: number) {
    const rows = new Uint16Array(width * height);
    const out = new Uint8Array(width * height);

    for (let y = 0; y < height; y++) {
        const row = y * width;
        for (let x = 0; x < width; x++) {
            const i = row + x;
            const inside = x > 1 && x < width - 2;
            const a = inside ? i - 2 : row + mirror(x - 2, width);
            const b = inside ? i - 1 : row + mirror(x - 1, width);
            const c = inside ? i + 1 : row + mirror(x + 1, width);
            const d = inside ? i + 2 : row + mirror(x + 2, width);
            rows[i] =
                source[a] +
                4 * source[b] +
                6 * source[i] +
                4 * source[c] +
                source[d];
        }
    }

    for (let y = 0; y < height; y++) {
        const a = mirror(y - 2, height) * width;
        const b = mirror(y - 1, height) * width;
        const row = y * width;
        const c = mirror(y + 1, height) * width;
        const d = mirror(y + 2, height) * width;
        for (let x = 0; x < width; x++) {
            out[row + x] =
                (rows[a + x] +
                    4 * rows[b + x] +
                    6 * rows[row + x] +
                    4 * rows[c + x] +
                    rows[d + x] +
                    128) >>
                8;
        }
    }
    return out;
}

/** Canny edges as a 0/1 mask. */
function findEdges(source: Uint8Array, width: number, height: number) {
    // One pixel of zero padding, so no neighbour lookup needs a bounds check.
    const stride = width + 2;
    const size = stride * (height + 2);
    const gradientX = new Int16Array(size);
    const gradientY = new Int16Array(size);
    const strength = new Int16Array(size);

    for (let y = 0; y < height; y++) {
        const above = (y > 0 ? y - 1 : 0) * width;
        const row = y * width;
        const below = (y < height - 1 ? y + 1 : y) * width;
        for (let x = 0; x < width; x++) {
            const left = x > 0 ? x - 1 : 0;
            const right = x < width - 1 ? x + 1 : x;
            const topLeft = source[above + left];
            const topRight = source[above + right];
            const bottomLeft = source[below + left];
            const bottomRight = source[below + right];
            const gx =
                topRight +
                2 * source[row + right] +
                bottomRight -
                topLeft -
                2 * source[row + left] -
                bottomLeft;
            const gy =
                bottomLeft +
                2 * source[below + x] +
                bottomRight -
                topLeft -
                2 * source[above + x] -
                topRight;
            const i = (y + 1) * stride + x + 1;
            gradientX[i] = gx;
            gradientY[i] = gy;
            strength[i] = (gx < 0 ? -gx : gx) + (gy < 0 ? -gy : gy);
        }
    }

    // Keep only the ridge of each edge: 1 is a weak ridge, 2 a kept edge.
    const ridge = new Uint8Array(size);
    const pending: Array<number> = [];
    for (let y = 1; y <= height; y++) {
        for (let x = 1; x <= width; x++) {
            const i = y * stride + x;
            const value = strength[i];
            if (value <= EDGE_LOW) continue;
            const gx = gradientX[i];
            const gy = gradientY[i];
            const across = gx < 0 ? -gx : gx;
            const down = gy < 0 ? -gy : gy;
            let isRidge: boolean;
            if (down < across * TAN_22) {
                isRidge = value > strength[i - 1] && value >= strength[i + 1];
            } else if (down > across * TAN_67) {
                isRidge =
                    value > strength[i - stride] && value >= strength[i + stride];
            } else {
                const lean = (gx ^ gy) < 0 ? -1 : 1;
                isRidge =
                    value > strength[i - stride - lean] &&
                    value > strength[i + stride + lean];
            }
            if (!isRidge) continue;
            if (value > EDGE_HIGH) {
                ridge[i] = 2;
                pending.push(i);
            } else {
                ridge[i] = 1;
            }
        }
    }

    // Weak ridges count only where they touch a kept edge.
    while (pending.length > 0) {
        const i = pending.pop()!;
        for (let direction = 0; direction < 8; direction++) {
            const next = i + STEP_Y[direction] * stride + STEP_X[direction];
            if (ridge[next] === 1) {
                ridge[next] = 2;
                pending.push(next);
            }
        }
    }

    const mask = new Uint8Array(width * height);
    for (let y = 0; y < height; y++) {
        const row = (y + 1) * stride + 1;
        for (let x = 0; x < width; x++) {
            mask[y * width + x] = ridge[row + x] >> 1;
        }
    }
    return mask;
}

/** Grow a 0/1 mask by one pixel in every direction. */
function grow(mask: Uint8Array, width: number, height: number) {
    const rows = new Uint8Array(mask.length);
    const out = new Uint8Array(mask.length);
    for (let y = 0; y < height; y++) {
        const start = y * width;
        const end = start + width - 1;
        for (let i = start; i <= end; i++) {
            rows[i] =
                mask[i] |
                (i > start ? mask[i - 1] : 0) |
                (i < end ? mask[i + 1] : 0);
        }
    }
    const lastRow = mask.length - width;
    for (let i = 0; i < mask.length; i++) {
        out[i] =
            rows[i] |
            (i >= width ? rows[i - width] : 0) |
            (i < lastRow ? rows[i + width] : 0);
    }
    return out;
}

/** Shrink a 0/1 mask by one pixel in every direction. */
function shrink(mask: Uint8Array, width: number, height: number) {
    const inverted = mask.map((value) => value ^ 1);
    return grow(inverted, width, height).map((value) => value ^ 1);
}

/** Outer outline of every connected shape in a 0/1 mask. */
function traceOutlines(mask: Uint8Array, width: number, height: number) {
    const seen = new Uint8Array(mask.length);
    const outlines: Array<Array<Point>> = [];
    const isSet = (x: number, y: number) =>
        x >= 0 && y >= 0 && x < width && y < height && mask[y * width + x] === 1;

    const markShape = (start: number) => {
        const pending = [start];
        seen[start] = 1;
        while (pending.length > 0) {
            const i = pending.pop()!;
            const x = i % width;
            const y = (i - x) / width;
            for (let direction = 0; direction < 8; direction++) {
                const nextX = x + STEP_X[direction];
                const nextY = y + STEP_Y[direction];
                const next = nextY * width + nextX;
                if (isSet(nextX, nextY) && seen[next] === 0) {
                    seen[next] = 1;
                    pending.push(next);
                }
            }
        }
    };

    /** Walk the boundary clockwise from the shape's first pixel. */
    const trace = (startX: number, startY: number) => {
        const outline: Array<Point> = [];
        let x = startX;
        let y = startY;
        let heading = 7;
        for (;;) {
            let turn = 0;
            let direction = 0;
            for (; turn < 8; turn++) {
                direction = (heading + 6 + turn) % 8;
                if (isSet(x + STEP_X[direction], y + STEP_Y[direction])) break;
            }
            if (turn === 8) return [{x, y}];
            const nextX = x + STEP_X[direction];
            const nextY = y + STEP_Y[direction];
            // A thin shape can pass its first pixel again midway, so the walk
            // ends only when it is about to repeat its first step.
            if (
                outline.length > 1 &&
                x === startX &&
                y === startY &&
                nextX === outline[1].x &&
                nextY === outline[1].y
            ) {
                return outline;
            }
            outline.push({x, y});
            x = nextX;
            y = nextY;
            heading = direction;
        }
    };

    for (let i = 0; i < mask.length; i++) {
        if (mask[i] === 0 || seen[i] === 1) continue;
        markShape(i);
        const x = i % width;
        outlines.push(trace(x, (i - x) / width));
    }
    return outlines;
}

function polygonArea(points: ReadonlyArray<Point>) {
    let doubled = 0;
    let previous = points[points.length - 1];
    for (const point of points) {
        doubled += previous.x * point.y - point.x * previous.y;
        previous = point;
    }
    return Math.abs(doubled) / 2;
}

function perimeter(points: ReadonlyArray<Point>) {
    let total = 0;
    let previous = points[points.length - 1];
    for (const point of points) {
        total += Math.hypot(point.x - previous.x, point.y - previous.y);
        previous = point;
    }
    return total;
}

/** Drop outline points closer than `tolerance` to a straight side. */
function simplify(points: ReadonlyArray<Point>, tolerance: number) {
    const count = points.length;
    const farthestFrom = (origin: number) => {
        let best = 0;
        let bestDistance = -1;
        for (let i = 0; i < count; i++) {
            const distance = Math.hypot(
                points[i].x - points[origin].x,
                points[i].y - points[origin].y,
            );
            if (distance > bestDistance) {
                bestDistance = distance;
                best = i;
            }
        }
        return best;
    };

    const first = farthestFrom(0);
    const second = farthestFrom(first);
    const kept = new Set([first, second]);
    const pending = [
        [first, second],
        [second, first],
    ];
    while (pending.length > 0) {
        const [from, to] = pending.pop()!;
        const start = points[from];
        const end = points[to];
        const length = Math.hypot(end.x - start.x, end.y - start.y) || 1;
        const steps = (to - from + count) % count;
        let farthest = -1;
        let farthestDistance = tolerance;
        for (let step = 1; step < steps; step++) {
            const index = (from + step) % count;
            const point = points[index];
            const distance =
                Math.abs(
                    (end.x - start.x) * (start.y - point.y) -
                        (start.x - point.x) * (end.y - start.y),
                ) / length;
            if (distance > farthestDistance) {
                farthestDistance = distance;
                farthest = index;
            }
        }
        if (farthest < 0) continue;
        kept.add(farthest);
        pending.push([from, farthest], [farthest, to]);
    }
    return [...kept].sort((a, b) => a - b).map((index) => points[index]);
}

/**
 * The outline's extremes along both diagonals, for a page whose outline is
 * too ragged to simplify to four points. Holds for rotations up to 45°.
 */
function extremeCorners(outline: ReadonlyArray<Point>) {
    const lowest = (score: (point: Point) => number) =>
        outline.reduce((best, point) => (score(point) < score(best) ? point : best));
    return [
        lowest((point) => point.x + point.y),
        lowest((point) => point.y - point.x),
        lowest((point) => -(point.x + point.y)),
        lowest((point) => point.x - point.y),
    ];
}

/**
 * Find the largest document-like shape in a grey frame.
 *
 * `areaFraction` is 0 and `bounds` null when nothing large enough is found.
 */
export function detectDocument(
    {data, width, height, rotated}: LumaThumbnail,
    {withCorners = false}: {withCorners?: boolean} = {},
): DetectedDocument {
    const edges = findEdges(blur(data, width, height), width, height);
    // Broken edge lines enclose no area; thickening joins them into a loop.
    const thick = grow(grow(edges, width, height), width, height);
    const outlines = traceOutlines(shrink(thick, width, height), width, height);

    let outline: Array<Point> | null = null;
    let area = 0;
    for (const candidate of outlines) {
        const candidateArea = polygonArea(candidate);
        if (candidateArea > area) {
            area = candidateArea;
            outline = candidate;
        }
    }

    const frameArea = width * height;
    const largestAreaFraction = area / frameArea;
    if (!outline || largestAreaFraction < MIN_AREA_FRACTION) {
        return {
            areaFraction: 0,
            aspectRatio: 0,
            bounds: null,
            corners: null,
            largestAreaFraction,
            contourCount: outlines.length,
            bestPointCount: 0,
        };
    }

    const polygon = simplify(outline, APPROX_EPSILON_RATIO * perimeter(outline));
    const xs = polygon.map((point) => point.x);
    const ys = polygon.map((point) => point.y);
    const left = Math.min(...xs);
    const top = Math.min(...ys);
    const boxWidth = Math.max(...xs) - left + 1;
    const boxHeight = Math.max(...ys) - top + 1;
    const corners = polygon.length === 4 ? polygon : extremeCorners(outline);

    return {
        areaFraction: largestAreaFraction,
        aspectRatio: rotated ? boxHeight / boxWidth : boxWidth / boxHeight,
        bounds: {
            x: left / width,
            y: top / height,
            width: boxWidth / width,
            height: boxHeight / height,
        },
        corners: withCorners
            ? corners.map(({x, y}) => ({x: x / width, y: y / height}))
            : null,
        largestAreaFraction,
        contourCount: outlines.length,
        bestPointCount: polygon.length,
    };
}
