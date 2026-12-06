import {useEffect, useState} from "react";

import {apiBaseURL} from "@/app/_utils/apiBaseURL";
import useAuthStore from "@/app/_utils/auth/authStore";
import {handleUnauthorized} from "@/app/_utils/auth/handleUnauthorized";

// The dev channel's playback link from the server (P2). Null until it loads,
// or when the server is not in DEBUG; the cards then show the stream offline.
export function useDevChannel() {
    const {userToken} = useAuthStore();
    const [playbackUrl, setPlaybackUrl] = useState<string | null>(null);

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
                if (!cancelled && data.playback_url) setPlaybackUrl(data.playback_url);
            } catch (error) {
                console.error("Error fetching the dev live channel:", error);
            }
        })();

        return () => {
            cancelled = true;
        };
    }, [userToken]);

    return playbackUrl;
}
