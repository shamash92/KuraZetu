import React, {useEffect, useRef, useState} from "react";
import {Pressable, StyleSheet, Text, View} from "react-native";
import {useKeepAwake} from "expo-keep-awake";
import {router} from "expo-router";
import {useSafeAreaInsets} from "react-native-safe-area-context";
import {useCameraPermission, useMicrophonePermission} from "react-native-vision-camera";

import {
    IvsBroadcastView,
    type BroadcastState,
    type IvsBroadcastViewRef,
} from "@/modules/ivs-broadcast";
import {CARD, INK, RED} from "@/app/_utils/colors";

import {useDevChannel} from "./(tabs)/live/_hooks/useDevChannel";

function elapsed(seconds: number) {
    const minutes = Math.floor(seconds / 60);
    const rest = seconds % 60;
    return `${minutes}:${rest.toString().padStart(2, "0")}`;
}

// Go live: camera preview, Start, a running timer and End. Streams to
// the shared dev channel until the server hands out channels.
export default function GoLiveScreen() {
    useKeepAwake();
    const insets = useSafeAreaInsets();
    const channel = useDevChannel();
    const camera = useCameraPermission();
    const microphone = useMicrophonePermission();
    const broadcast = useRef<IvsBroadcastViewRef>(null);

    const [state, setState] = useState<BroadcastState>("disconnected");
    const [error, setError] = useState<string | null>(null);
    const [startedAt, setStartedAt] = useState<number | null>(null);
    const [seconds, setSeconds] = useState(0);

    useEffect(() => {
        if (camera.canRequestPermission) camera.requestPermission();
        if (microphone.canRequestPermission) microphone.requestPermission();
    }, [camera, microphone]);

    useEffect(() => {
        if (startedAt === null) return;
        const timer = setInterval(() => setSeconds(Math.floor((Date.now() - startedAt) / 1000)), 1000);
        return () => clearInterval(timer);
    }, [startedAt]);

    const allowed = camera.hasPermission && microphone.hasPermission;
    const live = state === "connected";
    const connecting = state === "connecting";

    function onStateChange(next: BroadcastState, message?: string) {
        setState(next);
        if (next === "connected" && startedAt === null) setStartedAt(Date.now());
        if (next === "error") setError(message || "The stream stopped. Try again.");
    }

    async function start() {
        if (!channel?.canStream) return;
        setError(null);
        try {
            await broadcast.current?.start(channel.ingestUrl, channel.streamKey);
        } catch (startError) {
            setError(startError instanceof Error ? startError.message : "Could not start the stream.");
        }
    }

    async function end() {
        await broadcast.current?.stop().catch(() => {});
        router.back();
    }

    return (
        <View style={styles.screen}>
            {allowed ? (
                <IvsBroadcastView
                    ref={broadcast}
                    style={StyleSheet.absoluteFill}
                    onStateChange={(event) =>
                        onStateChange(event.nativeEvent.state, event.nativeEvent.message)
                    }
                />
            ) : (
                <View style={styles.centre}>
                    <Text style={styles.message}>
                        Allow the camera and microphone to go live. If you said no before, turn
                        them on in Settings.
                    </Text>
                </View>
            )}

            <View style={[styles.top, {paddingTop: insets.top + 8}]}>
                {live ? (
                    <View style={styles.liveBadge}>
                        <Text style={styles.liveText}>LIVE {elapsed(seconds)}</Text>
                    </View>
                ) : (
                    <Text style={styles.status}>{connecting ? "Connecting…" : "Not live"}</Text>
                )}
            </View>

            <View style={[styles.bottom, {paddingBottom: insets.bottom + 24}]}>
                {error && <Text style={styles.error}>{error}</Text>}
                {live || connecting ? (
                    <Pressable style={styles.endButton} onPress={end} accessibilityRole="button">
                        <Text style={styles.buttonText}>End</Text>
                    </Pressable>
                ) : (
                    <View style={styles.row}>
                        <Pressable style={styles.closeButton} onPress={end} accessibilityRole="button">
                            <Text style={styles.buttonText}>Close</Text>
                        </Pressable>
                        <Pressable
                            style={[styles.startButton, (!allowed || !channel?.canStream) && styles.disabled]}
                            onPress={start}
                            disabled={!allowed || !channel?.canStream}
                            accessibilityRole="button"
                        >
                            <Text style={styles.buttonText}>Start</Text>
                        </Pressable>
                    </View>
                )}
            </View>
        </View>
    );
}

const styles = StyleSheet.create({
    screen: {
        flex: 1,
        backgroundColor: INK,
    },
    centre: {
        flex: 1,
        alignItems: "center",
        justifyContent: "center",
        paddingHorizontal: 32,
    },
    message: {
        color: CARD,
        fontFamily: "Inter-Regular",
        fontSize: 15,
        textAlign: "center",
    },
    top: {
        position: "absolute",
        top: 0,
        left: 0,
        right: 0,
        alignItems: "center",
    },
    status: {
        color: CARD,
        fontFamily: "Inter-SemiBold",
        fontSize: 15,
    },
    liveBadge: {
        backgroundColor: RED,
        borderRadius: 4,
        paddingHorizontal: 8,
        paddingVertical: 3,
    },
    liveText: {
        color: CARD,
        fontFamily: "Inter-SemiBold",
        fontSize: 14,
    },
    bottom: {
        position: "absolute",
        left: 0,
        right: 0,
        bottom: 0,
        alignItems: "center",
        paddingHorizontal: 24,
    },
    error: {
        color: CARD,
        fontFamily: "Inter-Regular",
        fontSize: 14,
        textAlign: "center",
        marginBottom: 12,
    },
    row: {
        flexDirection: "row",
        gap: 12,
    },
    startButton: {
        backgroundColor: RED,
        borderRadius: 999,
        paddingHorizontal: 36,
        paddingVertical: 14,
    },
    endButton: {
        backgroundColor: RED,
        borderRadius: 999,
        paddingHorizontal: 44,
        paddingVertical: 14,
    },
    closeButton: {
        backgroundColor: "rgba(255,255,255,0.16)",
        borderRadius: 999,
        paddingHorizontal: 28,
        paddingVertical: 14,
    },
    disabled: {
        opacity: 0.4,
    },
    buttonText: {
        color: CARD,
        fontFamily: "Inter-SemiBold",
        fontSize: 16,
    },
});
