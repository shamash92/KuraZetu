import {useEffect, useState} from "react";

import {apiBaseURL} from "@/app/_utils/apiBaseURL";
import {useAuthStore} from "@/app/_utils/auth/authStore";
import {handleUnauthorized} from "@/app/_utils/auth/handleUnauthorized";

// Everyone signed in may watch; only streamers (agents, observers, staff)
// get the ingest URL and stream key, so only they see Go live.
export type DevChannel =
    | {canStream: false; playbackUrl: string}
    | {canStream: true; playbackUrl: string; ingestUrl: string; streamKey: string};

// The shared dev channel from the server. Null until it loads, or when
// the server is not in DEBUG; cards then show the stream offline. The stream
// key stays in memory only.
export function useDevChannel() {
    const {userToken} = useAuthStore();
    const [channel, setChannel] = useState<DevChannel | null>(null);

    useEffect(() => {
        if (!userToken) return;
        let cancelled = false;

        (async () => {
            try {
                const response = await fetch(`${apiBaseURL}/api/live/dev-channel/`, {
                    headers: {Authorization: `Bearer ${userToken}`},
                });
                if (await handleUnauthorized(response)) return;
                if (!response.ok) return;
                const data = await response.json();
                if (!cancelled && data.playback_url) {
                    setChannel(
                        data.can_stream
                            ? {
                                  canStream: true,
                                  playbackUrl: data.playback_url,
                                  ingestUrl: data.ingest_url,
                                  streamKey: data.stream_key,
                              }
                            : {canStream: false, playbackUrl: data.playback_url},
                    );
                }
            } catch (error) {
                console.error("Error fetching the dev live channel:", error);
            }
        })();

        return () => {
            cancelled = true;
        };
    }, [userToken]);

    return channel;
}
