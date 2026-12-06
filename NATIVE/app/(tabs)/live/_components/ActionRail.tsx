import React, {useState} from "react";
import {Pressable, Share, StyleSheet, Text, View} from "react-native";
import {Share2, ThumbsDown, ThumbsUp, type LucideIcon} from "lucide-react-native";

import {CARD, INK} from "@/app/_utils/colors";

import {RAIL_BOTTOM} from "../_utils/layout";

type Reaction = "like" | "dislike" | null;

// Like, Dislike and Share on a card. No counts are shown, so the feed does
// not turn into a contest between streams. Reactions are not saved yet.
export function ActionRail({streamId}: {streamId: string}) {
    const [reaction, setReaction] = useState<Reaction>(null);

    // Tapping the chosen reaction again removes it; the other one switches.
    function react(next: "like" | "dislike") {
        setReaction((current) => (current === next ? null : next));
    }

    function share() {
        // The link carries only the stream id, never the playback URL.
        Share.share({message: `https://www.kurazetu.com/live/${streamId}`}).catch(() => {});
    }

    return (
        <View style={styles.rail}>
            <RailButton
                Icon={ThumbsUp}
                label="Like"
                chosen={reaction === "like"}
                onPress={() => react("like")}
            />
            <RailButton
                Icon={ThumbsDown}
                label="Dislike"
                chosen={reaction === "dislike"}
                onPress={() => react("dislike")}
            />
            <RailButton Icon={Share2} label="Share" chosen={false} onPress={share} />
        </View>
    );
}

function RailButton({
    Icon,
    label,
    chosen,
    onPress,
}: {
    Icon: LucideIcon;
    label: string;
    chosen: boolean;
    onPress: () => void;
}) {
    return (
        <Pressable
            style={styles.item}
            onPress={onPress}
            accessibilityRole="button"
            accessibilityLabel={label}
            accessibilityState={{selected: chosen}}
            hitSlop={6}
        >
            <View style={[styles.circle, chosen && styles.circleChosen]}>
                <Icon color={chosen ? INK : CARD} size={22} />
            </View>
            <Text style={styles.label}>{label}</Text>
        </Pressable>
    );
}

const styles = StyleSheet.create({
    rail: {
        position: "absolute",
        right: 16,
        bottom: RAIL_BOTTOM,
        gap: 16,
    },
    item: {
        alignItems: "center",
    },
    circle: {
        width: 48,
        height: 48,
        borderRadius: 24,
        alignItems: "center",
        justifyContent: "center",
        backgroundColor: "rgba(255,255,255,0.16)",
    },
    circleChosen: {
        backgroundColor: CARD,
    },
    label: {
        color: CARD,
        fontFamily: "Inter-SemiBold",
        fontSize: 12,
        marginTop: 4,
    },
});
