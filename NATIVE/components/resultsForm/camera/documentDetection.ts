/**
 * Document edge detection for the Form 34A camera.
 *
 * This answers a question the luma metrics cannot: is the *whole* form in
 * frame? The pixel work is native: in JavaScript one frame took over 100 ms.
 */

import {PageDetection} from "@/modules/page-detection";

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

/**
 * Find the largest document-like shape in a grey frame.
 *
 * Returns a result with `areaFraction: 0` when nothing large enough is found,
 * and null only when detection itself failed, so the caller can tell "no form
 * in view" apart from "detection is broken".
 */
export function detectDocument(
    {data, width, height, rotated}: LumaThumbnail,
    {withCorners = false}: {withCorners?: boolean} = {},
): DetectedDocument | null {
    let values: Array<number>;
    try {
        if (!PageDetection) throw new Error("This app build has no page detector");
        values = PageDetection.detect(data, width, height);
    } catch (error) {
        // A detection failure must never take the camera down with it.
        console.warn("[form34a] detection failed", error);
        return null;
    }

    const [area, frameArea, contourCount, pointCount, ...outline] = values;
    const [left, top, boxWidth, boxHeight, ...cornerValues] = outline;
    const largestAreaFraction = frameArea > 0 ? area / frameArea : 0;
    if (largestAreaFraction < MIN_AREA_FRACTION) {
        return {
            areaFraction: 0,
            aspectRatio: 0,
            bounds: null,
            corners: null,
            largestAreaFraction,
            contourCount,
            bestPointCount: 0,
        };
    }

    const corners = [0, 2, 4, 6].map((index) => ({
        x: cornerValues[index] / width,
        y: cornerValues[index + 1] / height,
    }));

    return {
        areaFraction: largestAreaFraction,
        aspectRatio: rotated ? boxHeight / boxWidth : boxWidth / boxHeight,
        bounds: {
            x: left / width,
            y: top / height,
            width: boxWidth / width,
            height: boxHeight / height,
        },
        corners: withCorners ? corners : null,
        largestAreaFraction,
        contourCount,
        bestPointCount: pointCount,
    };
}
