import {StyleSheet, Text, TouchableOpacity, View} from "react-native";
import {Camera as CameraIcon} from "lucide-react-native";

import {CaptureTipArt} from "./CaptureTipArt";
import {perk} from "@/app/_utils/colors";

export function CaptureTips({
    formName,
    onStart,
}: {
    formName: string;
    onStart: () => void;
}) {
    return (
        <View style={styles.container}>
            <CaptureTipArt formName={formName} />
            <Text
                style={styles.heading}
                accessibilityRole="header"
                adjustsFontSizeToFit
                numberOfLines={3}
            >
                Fit {formName}{"\n"}inside the brackets
            </Text>
            <TouchableOpacity
                style={styles.startButton}
                onPress={onStart}
                accessibilityRole="button"
            >
                <CameraIcon size={20} color={perk.limeInk} />
                <Text style={styles.startText} adjustsFontSizeToFit numberOfLines={1}>
                    Start camera
                </Text>
            </TouchableOpacity>
        </View>
    );
}

const styles = StyleSheet.create({
    container: {flex: 1, paddingHorizontal: 16, paddingBottom: 16, gap: 20},
    heading: {
        fontFamily: "PublicSans-ExtraBold",
        fontSize: 28,
        letterSpacing: -0.8,
        textAlign: "center",
        maxHeight: "35%",
        color: perk.ink,
    },
    startButton: {
        minHeight: 56,
        paddingHorizontal: 16,
        paddingVertical: 10,
        borderRadius: 12,
        backgroundColor: perk.lime,
        flexDirection: "row",
        alignItems: "center",
        justifyContent: "center",
        gap: 8,
    },
    startText: {flexShrink: 1, fontSize: 17, fontWeight: "800", color: perk.limeInk},
});
