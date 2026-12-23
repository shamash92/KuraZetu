import React, {useCallback, useEffect, useState} from "react";
import {
    Alert,
    Pressable,
    ScrollView,
    StyleSheet,
    Switch,
    Text,
    useWindowDimensions,
    View,
} from "react-native";
import {SafeAreaView, useSafeAreaInsets} from "react-native-safe-area-context";
import {router, useFocusEffect} from "expo-router";
import * as WebBrowser from "expo-web-browser";
import {ArrowUpRight, ChevronRight, LogOut} from "lucide-react-native";

import {apiBaseURL} from "@/app/_utils/apiBaseURL";
import {useAuthStore} from "@/app/_utils/auth/authStore";
import {
    BiometricUnlock,
    canUseBiometricUnlock,
    capitalizeLabel,
    confirmWithBiometrics,
    disableBiometricUnlock,
    enableBiometricUnlock,
    getBiometricUnlock,
    useBiometricLabel,
} from "@/app/_utils/auth/biometricUnlock";
import {handleUnauthorized} from "@/app/_utils/auth/handleUnauthorized";
import {isCancelledPrompt} from "@/app/_utils/auth/lockRules";
import {signOut} from "@/app/_utils/auth/session";
import {perk} from "@/app/_utils/colors";
import {toTitleCase} from "@/app/_utils/toTitleCase";

type HomeCentre = {
    name: string;
    ward: string | null;
    constituency: string | null;
};

/** The signed-in account's polling centre, or null until it loads. */
function useHomeCentre(userToken: string | null) {
    const [centre, setCentre] = useState<HomeCentre | null>(null);

    useEffect(() => {
        if (!userToken) return;

        async function fetchCentre() {
            try {
                const response = await fetch(
                    `${apiBaseURL}/api/stations/community-notes/polling-center-info/`,
                    {headers: {Authorization: `Bearer ${userToken}`}},
                );
                if (await handleUnauthorized(response)) return;
                if (!response.ok) return;
                const body = await response.json();
                setCentre(body.data ?? null);
            } catch (error) {
                console.error("Error fetching polling center info:", error);
            }
        }

        void fetchCentre();
    }, [userToken]);

    return centre;
}

function Section({title, children}: {title: string; children: React.ReactNode}) {
    return (
        <View style={styles.section}>
            <Text accessibilityRole="header" style={styles.sectionTitle}>
                {title}
            </Text>
            {children}
        </View>
    );
}

type RowProps = {
    title: string;
    description?: string;
    trailing?: "chevron" | "external" | "signOut";
    onPress: () => void;
};

/** A row that opens something. */
function Row({title, description, trailing = "chevron", onPress}: RowProps) {
    return (
        <Pressable
            style={({pressed}) => [styles.row, pressed && styles.rowPressed]}
            onPress={onPress}
            accessibilityRole={trailing === "external" ? "link" : "button"}
        >
            <RowText title={title} description={description} color={perk.ink} />
            {trailing === "external" ? (
                <ArrowUpRight size={18} color={perk.mute} strokeWidth={2.2} />
            ) : trailing === "signOut" ? (
                <LogOut size={18} color={perk.ink} strokeWidth={2.2} />
            ) : (
                <ChevronRight size={18} color={perk.mute} strokeWidth={2.2} />
            )}
        </Pressable>
    );
}

type ToggleRowProps = {
    title: string;
    description: string;
    value: boolean;
    onValueChange: (value: boolean) => void;
};

function ToggleRow({title, description, value, onValueChange}: ToggleRowProps) {
    return (
        <View style={styles.row}>
            <RowText title={title} description={description} color={perk.ink} />
            <Switch
                value={value}
                onValueChange={onValueChange}
                trackColor={{false: perk.paperVivid, true: perk.green}}
                ios_backgroundColor={perk.paperVivid}
                thumbColor={perk.card}
                accessibilityLabel={title}
            />
        </View>
    );
}

function RowText({
    title,
    description,
    color,
}: {
    title: string;
    description?: string;
    color: string;
}) {
    return (
        <View style={styles.rowText}>
            <Text style={[styles.rowTitle, {color}]}>{title}</Text>
            {description ? (
                <Text style={styles.rowDescription}>{description}</Text>
            ) : null}
        </View>
    );
}

export default function ProfileScreen() {
    const insets = useSafeAreaInsets();
    const {width} = useWindowDimensions();
    const reviewerURL = `${apiBaseURL}/ui/review/`;

    function openReviewerDashboard() {
        if (width < 768) {
            Alert.alert(
                "Review on a larger screen",
                `Open this address on a laptop or tablet and sign in with your Kura Zetu account to apply or continue reviewing.\n\n${reviewerURL}`,
            );
            return;
        }
        void WebBrowser.openBrowserAsync(reviewerURL);
    }

    const [notificationsEnabled, setNotificationsEnabled] = useState(true);
    const [darkModeEnabled, setDarkModeEnabled] = useState(false);
    const [locationEnabled, setLocationEnabled] = useState(true);

    const [biometricUnlock, setBiometricUnlock] = useState<BiometricUnlock>("off");
    const biometricLabel = useBiometricLabel();
    const canUseBiometrics = canUseBiometricUnlock();

    const {userToken} = useAuthStore();
    const centre = useHomeCentre(userToken);
    const place = centre
        ? [
              centre.ward ? `${toTitleCase(centre.ward)} Ward` : null,
              centre.constituency ? toTitleCase(centre.constituency) : null,
          ]
              .filter(Boolean)
              .join(" · ")
        : "";

    // Sign-in can turn biometric unlock on after this tab has mounted.
    useFocusEffect(
        useCallback(() => {
            void getBiometricUnlock().then(setBiometricUnlock);
        }, []),
    );

    const handleBiometricToggle = async (enable: boolean) => {
        if (enable && !canUseBiometrics) {
            Alert.alert(
                `${capitalizeLabel(biometricLabel)} isn't set up`,
                `Set up ${biometricLabel} in your phone's settings first.`,
            );
            return;
        }

        try {
            if (enable && userToken) {
                await enableBiometricUnlock(userToken);
                setBiometricUnlock("on");
            } else if (!enable) {
                await disableBiometricUnlock();
                setBiometricUnlock("off");
            }
        } catch (error) {
            if (!isCancelledPrompt(error)) {
                Alert.alert(`Couldn't turn on ${biometricLabel}`, "Please try again.");
            }
        }
    };

    const handleLogout = async () => {
        try {
            // Revoke the token on the server before signing out here. A 401
            // means it is already expired or revoked.
            const response = await fetch(`${apiBaseURL}/api/accounts/native/logout/`, {
                method: "POST",
                headers: {Authorization: `Bearer ${userToken}`},
            }).catch(() => null);
            if (!response || (!response.ok && response.status !== 401)) {
                Alert.alert(
                    "Couldn't log out",
                    "Unable to connect to the server. Check your connection and try again.",
                );
                return;
            }
            // Keep Face ID on: the next password sign-in stores the new token.
            await signOut("expire");
        } catch (error) {
            console.error("Logout failed:", error);
            Alert.alert("Error", "Failed to log out. Please try again.");
        }
    };

    const openDeleteAccount = async () => {
        const confirmed = await confirmWithBiometrics("Delete your account").catch(
            () => false,
        );
        if (confirmed) router.push("/deleteAccount");
    };

    return (
        <SafeAreaView style={styles.screen} edges={["top"]}>
            <ScrollView
                style={styles.scroll}
                contentContainerStyle={[
                    styles.content,
                    {paddingBottom: Math.max(insets.bottom + 96, 132)},
                ]}
                showsVerticalScrollIndicator={false}
            >
                <View style={styles.header}>
                    <Text accessibilityRole="header" style={styles.title}>
                        Profile
                    </Text>
                    {centre ? (
                        <View style={styles.centre}>
                            <Text style={styles.centreName} numberOfLines={2}>
                                {toTitleCase(centre.name)}
                            </Text>
                            <Text style={styles.centrePlace}>{place}</Text>
                        </View>
                    ) : null}
                </View>

                <Section title="Preferences">
                    <ToggleRow
                        title="Push notifications"
                        description="Alerts about important election updates"
                        value={notificationsEnabled}
                        onValueChange={setNotificationsEnabled}
                    />
                    <ToggleRow
                        title="Dark mode"
                        description="Switch to dark theme"
                        value={darkModeEnabled}
                        onValueChange={setDarkModeEnabled}
                    />
                    <ToggleRow
                        title="Location-based results"
                        description="See results for your local elections"
                        value={locationEnabled}
                        onValueChange={setLocationEnabled}
                    />
                </Section>

                <Section title="Account">
                    <ToggleRow
                        title={`Unlock with ${biometricLabel}`}
                        description={
                            canUseBiometrics
                                ? `Use ${biometricLabel} instead of your password`
                                : `Set up ${biometricLabel} on this phone first`
                        }
                        value={biometricUnlock !== "off"}
                        onValueChange={(enable) => void handleBiometricToggle(enable)}
                    />
                    <Row
                        title="Account settings"
                        description="Manage your account information"
                        onPress={() => console.log("Navigate to account settings")}
                    />
                    <Row
                        title="Saved election data"
                        description="View your data storage settings"
                        onPress={() =>
                            console.log("Navigate to data storage settings")
                        }
                    />
                    <Row
                        title="Review results forms"
                        description={
                            width < 768
                                ? "Get the link for a laptop or tablet"
                                : "Apply or continue reviewing"
                        }
                        trailing={width < 768 ? "chevron" : "external"}
                        onPress={openReviewerDashboard}
                    />
                </Section>

                <Section title="About">
                    <Row
                        title="Terms of use"
                        trailing="external"
                        onPress={() =>
                            void WebBrowser.openBrowserAsync(
                                `${apiBaseURL}/legal/terms/`,
                            )
                        }
                    />
                    <Row
                        title="Privacy policy"
                        trailing="external"
                        onPress={() =>
                            void WebBrowser.openBrowserAsync(
                                `${apiBaseURL}/legal/privacy/`,
                            )
                        }
                    />
                </Section>

                <View style={styles.leave}>
                    <Row
                        title="Sign out"
                        trailing="signOut"
                        onPress={() => void handleLogout()}
                    />
                </View>

                <Text style={styles.version}>
                    Kura Zetu 0.1.0 · Citizen tally, not an IEBC system
                </Text>

                <Pressable
                    style={({pressed}) => [
                        styles.deleteAccount,
                        pressed && styles.rowPressed,
                    ]}
                    onPress={() => void openDeleteAccount()}
                    accessibilityRole="button"
                >
                    <Text style={styles.deleteAccountText}>Delete account</Text>
                </Pressable>
            </ScrollView>
        </SafeAreaView>
    );
}

const styles = StyleSheet.create({
    screen: {
        flex: 1,
        backgroundColor: perk.card,
    },
    scroll: {
        flex: 1,
    },
    content: {
        paddingTop: 20,
    },
    header: {
        paddingHorizontal: 20,
        paddingBottom: 20,
    },
    title: {
        fontFamily: "PublicSans-ExtraBold",
        fontSize: 34,
        lineHeight: 40,
        letterSpacing: -1,
        color: perk.ink,
    },
    centre: {
        marginTop: 14,
    },
    centreName: {
        fontSize: 17,
        lineHeight: 22,
        fontWeight: "700",
        letterSpacing: -0.2,
        color: perk.ink,
    },
    centrePlace: {
        marginTop: 2,
        fontSize: 14,
        lineHeight: 19,
        color: perk.mute,
    },
    section: {
        paddingTop: 24,
        borderTopWidth: 8,
        borderTopColor: perk.paper,
    },
    sectionTitle: {
        fontFamily: "PublicSans-ExtraBold",
        fontSize: 20,
        lineHeight: 26,
        letterSpacing: -0.4,
        color: perk.ink,
        paddingHorizontal: 20,
        paddingBottom: 8,
    },
    row: {
        flexDirection: "row",
        alignItems: "center",
        gap: 16,
        minHeight: 56,
        paddingVertical: 13,
        paddingHorizontal: 20,
        borderTopWidth: StyleSheet.hairlineWidth,
        borderTopColor: perk.rule16,
    },
    rowPressed: {
        backgroundColor: perk.surface,
    },
    rowText: {
        flex: 1,
        minWidth: 0,
    },
    rowTitle: {
        fontSize: 16,
        lineHeight: 21,
        fontWeight: "700",
        letterSpacing: -0.15,
    },
    rowDescription: {
        marginTop: 2,
        fontSize: 14,
        lineHeight: 19,
        color: perk.mute,
    },
    leave: {
        borderTopWidth: 8,
        borderTopColor: perk.paper,
        borderBottomWidth: StyleSheet.hairlineWidth,
        borderBottomColor: perk.rule16,
    },
    version: {
        marginTop: 20,
        paddingHorizontal: 20,
        fontSize: 13,
        lineHeight: 18,
        color: perk.mute,
    },
    // Only as wide as its words, so a stray tap beside it does nothing.
    deleteAccount: {
        alignSelf: "flex-start",
        marginTop: 48,
        marginLeft: 20,
        paddingVertical: 6,
    },
    deleteAccountText: {
        fontSize: 13,
        lineHeight: 18,
        fontWeight: "600",
        color: perk.coralDeep,
    },
});
