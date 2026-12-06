import React from "react";
import {StyleSheet, Text, View} from "react-native";
import {LinearGradient} from "expo-linear-gradient";

import {CARD, INK_SOFT, RED} from "@/app/_utils/colors";
import {windowHeight} from "@/app/_utils/device/screenDimensions";

import type {SampleStream} from "../_sampleData";
import {ActionRail} from "./ActionRail";
import {StreamVideo} from "./StreamVideo";

// Keeps the details above the floating tab bar on every screen size.
const DETAILS_BOTTOM = windowHeight * 0.14;

// One stream filling the whole feed page. Only the active card plays.
export function LiveCard({
    stream,
    height,
    active,
    playbackUrl,
}: {
    stream: SampleStream;
    height: number;
    active: boolean;
    playbackUrl: string | null;
}) {
    return (
        <View style={[styles.card, {height}]}>
            {active && <StreamVideo url={playbackUrl} />}
            <LinearGradient
                colors={["transparent", "rgba(0,0,0,0.85)"]}
                style={styles.gradient}
                pointerEvents="none"
            />
            <ActionRail streamId={stream.id} />
            <View style={styles.details}>
                <View style={styles.liveBadge}>
                    <View style={styles.liveDot} />
                    <Text style={styles.liveText}>LIVE</Text>
                </View>
                <Text style={styles.centre} numberOfLines={2}>
                    {stream.centreName}
                </Text>
                <Text style={styles.streamNumber}>Stream {stream.streamNumber}</Text>
                <Text style={styles.streamer} numberOfLines={2}>
                    <Text style={styles.streamerName}>{stream.streamerName}</Text>
                    {` · ${stream.role} · ${stream.affiliation}`}
                </Text>
            </View>
        </View>
    );
}

const styles = StyleSheet.create({
    card: {
        width: "100%",
        backgroundColor: INK_SOFT,
        justifyContent: "flex-end",
    },
    gradient: {
        ...StyleSheet.absoluteFill,
        top: "45%",
    },
    details: {
        paddingHorizontal: 16,
        paddingBottom: DETAILS_BOTTOM,
        paddingRight: 88,
    },
    liveBadge: {
        flexDirection: "row",
        alignItems: "center",
        alignSelf: "flex-start",
        backgroundColor: RED,
        borderRadius: 4,
        paddingHorizontal: 6,
        paddingVertical: 2,
        marginBottom: 8,
    },
    liveDot: {
        width: 6,
        height: 6,
        borderRadius: 3,
        backgroundColor: CARD,
        marginRight: 4,
    },
    liveText: {
        color: CARD,
        fontFamily: "Inter-SemiBold",
        fontSize: 11,
    },
    centre: {
        color: CARD,
        fontFamily: "PublicSans-ExtraBold",
        fontSize: 22,
    },
    streamNumber: {
        color: CARD,
        fontFamily: "Inter-SemiBold",
        fontSize: 15,
        marginTop: 2,
    },
    streamer: {
        color: CARD,
        fontFamily: "Inter-Regular",
        fontSize: 13,
        marginTop: 6,
    },
    streamerName: {
        fontFamily: "Inter-SemiBold",
    },
});
