import {ArrowRight} from "lucide-react-native";
import {Pressable, ScrollView, StyleSheet, Text, View} from "react-native";
import {SafeAreaView} from "react-native-safe-area-context";
import Svg, {Circle, Path} from "react-native-svg";

import {useRouter} from "expo-router";

import {perk} from "@/app/_utils/colors";

const UNAVAILABLE_TASKS = [
    {
        title: "Map missing centres",
        description: "Centres in your ward with no pin.",
    },
    {
        title: "Update centre info",
        description: "Stream counts and registered voter figures.",
    },
    {
        title: "Report a missing station",
        description: "A station that exists on the ground but is not listed.",
    },
];

export default function PollingCentersLanding() {
    const router = useRouter();

    return (
        <SafeAreaView style={styles.screen} edges={["top"]}>
            <ScrollView
                contentContainerStyle={styles.content}
                showsVerticalScrollIndicator={false}
            >
                <Text accessibilityRole="header" style={styles.title}>
                    Verify polling centres
                </Text>

                <Pressable
                    style={({pressed}) => [styles.lead, pressed && styles.leadPressed]}
                    onPress={() =>
                        router.navigate(
                            "/(tabs)/pollingCentersEdit/PollingCentersNearMe",
                        )
                    }
                    accessibilityRole="button"
                    accessibilityLabel="Start checking centres near me"
                >
                    <MapDrawing />
                    <Text style={styles.leadTitle}>Centres near me</Text>
                    <Text style={styles.leadDescription}>
                        Check that the pins around you are in the right place.
                    </Text>
                    <View style={styles.start}>
                        <Text style={styles.startText}>Start</Text>
                        <ArrowRight size={17} color={perk.limeInk} strokeWidth={2.6} />
                    </View>
                </Pressable>

                <Text accessibilityRole="header" style={styles.groupTitle}>
                    Not available in the app
                </Text>
                {UNAVAILABLE_TASKS.map((task) => (
                    <View key={task.title} style={styles.task}>
                        <Text style={styles.taskTitle}>{task.title}</Text>
                        <Text style={styles.taskDescription}>{task.description}</Text>
                    </View>
                ))}
            </ScrollView>
        </SafeAreaView>
    );
}

/** A pin standing on a folded map, drawn behind the lead task. */
function MapDrawing() {
    return (
        <Svg
            style={styles.drawing}
            width={190}
            height={142}
            viewBox="0 0 120 90"
            fill="none"
            stroke={perk.lime}
            strokeWidth={1.2}
            strokeLinecap="round"
            strokeLinejoin="round"
            accessible={false}
        >
            <Path d="M8 74 L36 62 L64 74 L92 60 L116 70" />
            <Path d="M8 74 L8 46 L36 34 L36 62" />
            <Path d="M36 34 L64 46 L64 74" />
            <Path d="M64 46 L92 32 L92 60" />
            <Circle cx={52} cy={26} r={8} />
            <Path d="M52 34 L52 48" />
            <Circle cx={52} cy={26} r={2.6} fill={perk.lime} />
        </Svg>
    );
}

const styles = StyleSheet.create({
    screen: {
        flex: 1,
        backgroundColor: perk.card,
    },
    content: {
        paddingTop: 20,
        // Clears the floating tab bar.
        paddingBottom: 132,
    },
    title: {
        fontFamily: "PublicSans-ExtraBold",
        fontSize: 34,
        lineHeight: 38,
        letterSpacing: -1,
        color: perk.ink,
        paddingHorizontal: 20,
        paddingBottom: 20,
    },
    lead: {
        backgroundColor: perk.ink,
        paddingHorizontal: 20,
        paddingTop: 150,
        paddingBottom: 24,
        overflow: "hidden",
    },
    leadPressed: {
        backgroundColor: perk.inkSoft,
    },
    drawing: {
        position: "absolute",
        top: 20,
        right: 12,
        opacity: 0.7,
    },
    leadTitle: {
        fontFamily: "PublicSans-ExtraBold",
        fontSize: 28,
        lineHeight: 33,
        letterSpacing: -0.8,
        color: perk.paper,
    },
    leadDescription: {
        marginTop: 6,
        maxWidth: 280,
        fontSize: 16,
        lineHeight: 22,
        color: perk.mute2,
    },
    start: {
        flexDirection: "row",
        alignItems: "center",
        alignSelf: "flex-start",
        gap: 8,
        minHeight: 48,
        marginTop: 20,
        paddingHorizontal: 22,
        borderRadius: 24,
        backgroundColor: perk.lime,
    },
    startText: {
        fontSize: 16,
        fontWeight: "800",
        letterSpacing: -0.2,
        color: perk.limeInk,
    },
    groupTitle: {
        fontFamily: "PublicSans-ExtraBold",
        fontSize: 20,
        lineHeight: 26,
        letterSpacing: -0.4,
        color: perk.ink,
        paddingHorizontal: 20,
        paddingTop: 28,
        paddingBottom: 10,
    },
    task: {
        paddingHorizontal: 20,
        paddingVertical: 14,
        borderTopWidth: StyleSheet.hairlineWidth,
        borderTopColor: perk.rule16,
    },
    taskTitle: {
        fontSize: 16,
        lineHeight: 21,
        fontWeight: "700",
        letterSpacing: -0.15,
        color: perk.mute,
    },
    taskDescription: {
        marginTop: 2,
        fontSize: 14,
        lineHeight: 19,
        color: perk.mute,
    },
});
