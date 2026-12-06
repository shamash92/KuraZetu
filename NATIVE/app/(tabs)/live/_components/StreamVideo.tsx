import React, {useEffect, useState} from "react";
import {ActivityIndicator, StyleSheet, Text, View} from "react-native";
import {useEvent} from "expo";
import {useVideoPlayer, VideoView} from "expo-video";

import {CARD} from "@/app/_utils/colors";

// A stream that has not started playing by now is treated as offline. An
// offline channel answers "not found" so fast that the error can arrive
// before the status listener is attached.
const OFFLINE_AFTER_MS = 10_000;

// Plays one stream full screen. Mounted only for the card on screen, so
// cards off screen download nothing.
export function StreamVideo({url}: {url: string | null}) {
    const player = useVideoPlayer(url, (videoPlayer) => {
        videoPlayer.play();
    });
    const {status} = useEvent(player, "statusChange", {status: player.status});
    const [timedOut, setTimedOut] = useState(false);

    const playing = status === "readyToPlay";

    useEffect(() => {
        if (url === null || playing) return;
        const timer = setTimeout(() => setTimedOut(true), OFFLINE_AFTER_MS);
        return () => clearTimeout(timer);
    }, [url, playing]);

    const offline = url === null || status === "error" || (timedOut && !playing);
    const loading = !offline && !playing;

    return (
        <View style={StyleSheet.absoluteFill} pointerEvents="none">
            {url !== null && (
                <VideoView
                    player={player}
                    // Hidden until it plays, so iOS's crossed-out play icon
                    // never shows over the offline message.
                    style={[StyleSheet.absoluteFill, !playing && styles.hidden]}
                    contentFit="cover"
                    nativeControls={false}
                />
            )}
            {loading && (
                <View style={styles.centre}>
                    <ActivityIndicator color={CARD} />
                </View>
            )}
            {offline && (
                <View style={styles.centre}>
                    <Text style={styles.offline}>Stream offline</Text>
                </View>
            )}
        </View>
    );
}

const styles = StyleSheet.create({
    hidden: {
        opacity: 0,
    },
    centre: {
        ...StyleSheet.absoluteFill,
        alignItems: "center",
        justifyContent: "center",
    },
    offline: {
        color: CARD,
        fontFamily: "Inter-SemiBold",
        fontSize: 15,
    },
});
