/** Clockwise degrees required to put the form's heading at the top. */
export type PageTurn = 0 | 90 | 180 | 270;

/** Locate an upright page position in the uncorrected image. */
export function toStoredPage(turn: PageTurn, u: number, v: number): [number, number] {
    switch (turn) {
        case 0:
            return [u, v];
        case 90:
            return [v, 1 - u];
        case 180:
            return [1 - u, 1 - v];
        case 270:
            return [1 - v, u];
    }
}
