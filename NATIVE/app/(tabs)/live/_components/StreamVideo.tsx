import React from "react";
import {ActivityIndicator, StyleSheet, Text, View} from "react-native";
import {useEvent} from "expo";
import {useVideoPlayer, VideoView} from "expo-video";

import {CARD} from "@/app/_utils/colors";

// Plays one stream full screen. Mounted only for the card on screen, so
// cards off screen download nothing (LS3).
export function StreamVideo({url}: {url: string | null}) {
    const player = useVideoPlayer(url, (videoPlayer) => {
        videoPlayer.play();
    });
    const {status} = useEvent(player, "statusChange", {status: player.status});

    const offline = url === null || status === "error";
    const loading = !offline && status !== "readyToPlay";

    return (
        <View style={StyleSheet.absoluteFill} pointerEvents="none">
            {url !== null && (
                <VideoView
                    player={player}
                    style={StyleSheet.absoluteFill}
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
