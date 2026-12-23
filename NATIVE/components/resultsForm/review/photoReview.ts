import type {StreamCheck} from "./streamCheck";

type Photo = {uri: string; width: number; height: number};
type Scan = (uri: string) => Promise<{check: StreamCheck; degrees: number}>;

/** Keep the original until acceptance so each turn costs just one JPEG encode.
 * Closing or retaking during a render also discards its eventual result. */
export function photoReview(
    original: string,
    render: (uri: string, degrees: number) => Promise<Photo>,
    remove: (uri: string) => void,
) {
    let current: Photo | null = null;
    let degrees = 0;
    let busy = false;
    let closed = false;

    async function prepare(scan?: Scan) {
        if (closed || busy) return null;
        busy = true;
        let next: Photo | null = null;
        try {
            let angle = current ? (degrees + 90) % 360 : 0;
            next = await render(original, angle);
            if (closed) return null;
            const result = scan ? await scan(next.uri) : null;
            if (closed) return null;
            if (result?.degrees) {
                angle = result.degrees;
                remove(next.uri);
                next = null;
                next = await render(original, angle);
                if (closed) return null;
            }
            if (current) remove(current.uri);
            current = next;
            degrees = angle;
            next = null;
            return {photo: current, check: result?.check};
        } finally {
            if (next) remove(next.uri);
            busy = false;
        }
    }

    function discard() {
        if (closed) return;
        closed = true;
        remove(original);
        if (current) remove(current.uri);
    }

    function accept() {
        if (closed || busy || !current) return null;
        closed = true;
        remove(original);
        return current.uri;
    }

    return {prepare, discard, accept};
}
