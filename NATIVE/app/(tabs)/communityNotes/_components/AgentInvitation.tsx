import {Alert, Pressable, ScrollView, StyleSheet, Text, View} from "react-native";
import React, {useState} from "react";

import {AgentMascot} from "./AgentMascot";
import {SafeAreaView} from "react-native-safe-area-context";
import {apiBaseURL} from "@/app/_utils/apiBaseURL";
import {handleUnauthorized} from "@/app/_utils/auth/handleUnauthorized";
import {perk} from "@/app/_utils/colors";
import {useAuthStore} from "@/app/_utils/auth/authStore";

export type Invitation = {id: number; party: string};

type AgentInvitationProps = {
    invitation: Invitation;
    onAccepted: () => void;
    /** The invitation was declined or can no longer be answered. */
    onClosed: () => void;
    onLater: () => void;
};

/**
 * A party's open invitation to be its agent, shown in place of the streams
 * until it is answered or put off.
 */
export function AgentInvitation({
    invitation,
    onAccepted,
    onClosed,
    onLater,
}: AgentInvitationProps) {
    const [isSaving, setIsSaving] = useState(false);
    const {party} = invitation;

    async function answer(choice: "accept" | "decline") {
        setIsSaving(true);
        const {userToken} = useAuthStore.getState();
        const response = await fetch(
            `${apiBaseURL}/api/results/agents/invitations/${invitation.id}/${choice}/`,
            {method: "POST", headers: {Authorization: `Bearer ${userToken}`}},
        ).catch(() => null);
        setIsSaving(false);

        if (response?.status === 204) {
            if (choice === "accept") {
                Alert.alert(`You are now an agent of ${party}`);
                onAccepted();
            } else {
                onClosed();
            }
            return;
        }
        if (response && (await handleUnauthorized(response))) return;

        const body = await response?.json().catch(() => null);
        Alert.alert(
            "Your answer was not saved",
            body?.error ?? "Check your connection and try again.",
        );
        if (response?.status === 409) onClosed();
    }

    function confirmDecline() {
        Alert.alert(
            "Decline this invitation?",
            `${party} cannot invite you again for 30 days. You can still upload results as a voter.`,
            [
                {text: "Cancel", style: "cancel"},
                {
                    text: "Decline",
                    style: "destructive",
                    onPress: () => void answer("decline"),
                },
            ],
        );
    }

    return (
        <SafeAreaView edges={["top"]} style={styles.screen}>
            <ScrollView
                contentContainerStyle={styles.content}
                showsVerticalScrollIndicator={false}
            >
                <AgentMascot />

                <Text accessibilityRole="header" style={styles.title}>
                    {party} invited you to be its agent
                </Text>

                <Text adjustsFontSizeToFit numberOfLines={1} style={styles.description}>
                    Everyone sees your results as soon as you upload them.
                </Text>

                <Pressable
                    accessibilityRole="button"
                    accessibilityState={{disabled: isSaving, busy: isSaving}}
                    disabled={isSaving}
                    onPress={() => void answer("accept")}
                    style={({pressed}) => [
                        styles.accept,
                        pressed && styles.acceptPressed,
                        isSaving && styles.disabled,
                    ]}
                >
                    <Text style={styles.acceptText}>Accept invitation</Text>
                </Pressable>

                <View style={styles.otherAnswers}>
                    <Pressable
                        accessibilityRole="button"
                        disabled={isSaving}
                        onPress={confirmDecline}
                        style={({pressed}) => [
                            styles.other,
                            (pressed || isSaving) && styles.disabled,
                        ]}
                    >
                        <Text style={styles.otherText}>Decline</Text>
                    </Pressable>
                    <Pressable
                        accessibilityRole="button"
                        disabled={isSaving}
                        onPress={onLater}
                        style={({pressed}) => [
                            styles.other,
                            (pressed || isSaving) && styles.disabled,
                        ]}
                    >
                        <Text style={styles.otherText}>Not now</Text>
                    </Pressable>
                </View>
            </ScrollView>
        </SafeAreaView>
    );
}

const styles = StyleSheet.create({
    screen: {
        flex: 1,
        backgroundColor: perk.card,
    },
    content: {
        paddingHorizontal: 20,
        paddingTop: 12,
        // Clears the floating tab bar.
        paddingBottom: 132,
    },
    title: {
        marginTop: 24,
        fontFamily: "PublicSans-ExtraBold",
        fontSize: 20,
        lineHeight: 25,
        letterSpacing: -0.4,
        color: perk.ink,
    },
    description: {
        marginTop: 6,
        fontSize: 14,
        color: perk.inkSoft,
    },
    accept: {
        alignItems: "center",
        justifyContent: "center",
        minHeight: 58,
        marginTop: 28,
        borderRadius: 29,
        backgroundColor: perk.lime,
    },
    acceptPressed: {
        backgroundColor: perk.limeDeep,
        transform: [{scale: 0.98}],
    },
    acceptText: {
        fontSize: 17,
        fontWeight: "800",
        letterSpacing: -0.2,
        color: perk.limeInk,
    },
    otherAnswers: {
        flexDirection: "row",
        marginTop: 8,
    },
    other: {
        flex: 1,
        alignItems: "center",
        justifyContent: "center",
        minHeight: 48,
    },
    otherText: {
        fontSize: 16,
        fontWeight: "600",
        color: perk.ink,
    },
    disabled: {
        opacity: 0.4,
    },
});
