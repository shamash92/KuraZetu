import {distance} from "@turf/distance";

/** Where the phone is, as the device reports it. Accuracy is in metres. */
export interface DeviceFix {
    latitude: number;
    longitude: number;
    accuracy: number;
}

/** The server cannot place an upload with a fix less precise than this. */
export const MAX_ACCURACY_M = 100;

/**
 * The fix to keep after a new reading: the more accurate one while the phone
 * stays in place, and the new one once the phone has moved away.
 */
export function currentFix(kept: DeviceFix | null, next: DeviceFix): DeviceFix {
    if (!kept || next.accuracy < kept.accuracy) return next;

    const movedM = distance(
        [kept.longitude, kept.latitude],
        [next.longitude, next.latitude],
        {units: "meters"},
    );
    // Closer than both errors together, the two can be the same place.
    return movedM > kept.accuracy + next.accuracy ? next : kept;
}

/**
 * The fix an upload carries: where the photo was taken. When that was not
 * precise, the latest fix, so waiting or stepping outside still helps.
 */
export function uploadFix(
    atPhoto: DeviceFix | null,
    latest: DeviceFix | null,
): DeviceFix | null {
    return isPrecise(atPhoto) ? atPhoto : latest;
}

/** Whether the server can grade a fix rather than calling it unknown. */
export function isPrecise(fix: DeviceFix | null): boolean {
    return fix !== null && fix.accuracy <= MAX_ACCURACY_M;
}
