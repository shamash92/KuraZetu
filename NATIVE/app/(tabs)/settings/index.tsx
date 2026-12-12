import React, {useCallback, useState} from "react";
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
import {
    ArrowUpRight,
    Bell,
    ChevronRight,
    ClipboardCheck,
    DatabaseIcon,
    FileText,
    Fingerprint,
    LogOut,
    MapPin,
    Moon,
    ScanFace,
    ShieldCheck,
    Trash2,
    User2,
} from "lucide-react-native";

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
    isFaceLabel,
    useBiometricLabel,
} from "@/app/_utils/auth/biometricUnlock";
import {isCancelledPrompt} from "@/app/_utils/auth/lockRules";
import {signOut} from "@/app/_utils/auth/session";
import {perk} from "@/app/_utils/colors";

type SectionProps = {
    title?: string;
    children: React.ReactNode;
};

function Section({title, children}: SectionProps) {
    return (
        <View style={styles.section}>
            {title ? (
                <Text accessibilityRole="header" style={styles.sectionTitle}>
                    {title}
                </Text>
            ) : null}
            <View style={styles.card}>{children}</View>
        </View>
    );
}

type SettingItemProps = {
    icon: React.ReactNode;
    title: string;
    description?: string;
    titleColor?: string | null;
    iconBgColor?: string;
    trailing?: "chevron" | "external";
    toggle?: boolean;
    toggleValue?: boolean;
    onToggle?: (value: boolean) => void;
    onPress?: () => void;
};

function SettingItem({
    icon,
    title,
    description,
    titleColor,
    iconBgColor,
    trailing,
    toggle,
    toggleValue,
    onToggle,
    onPress,
}: SettingItemProps) {
    const content = (
        <>
            <View
                style={[styles.iconTile, iconBgColor ? {backgroundColor: iconBgColor} : null]}
            >
                {icon}
            </View>
            <View style={styles.rowText}>
                <Text
                    style={[
                        styles.rowTitle,
                        titleColor ? {color: titleColor} : null,
                    ]}
                >
                    {title}
                </Text>
                {description ? (
                    <Text style={styles.rowDescription}>{description}</Text>
                ) : null}
            </View>
            {toggle ? (
                <Switch
                    value={toggleValue}
                    onValueChange={onToggle}
                    trackColor={{false: perk.paperVivid, true: perk.green}}
                    ios_backgroundColor={perk.paperVivid}
                    thumbColor={perk.card}
                />
            ) : trailing === "external" ? (
                <ArrowUpRight size={17} color={perk.mute} strokeWidth={2} />
            ) : trailing === "chevron" ? (
                <ChevronRight
                    size={18}
                    color={titleColor ?? perk.mute2}
                    strokeWidth={2}
                />
            ) : null}
        </>
    );

    if (!onPress) {
        return <View style={styles.row}>{content}</View>;
    }

    return (
        <Pressable
            style={({pressed}) => [styles.row, pressed && styles.rowPressed]}
            onPress={onPress}
            accessibilityRole={trailing === "external" ? "link" : "button"}
        >
            {content}
        </Pressable>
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
                    <Text style={styles.subtitle}>Customize your experience</Text>
                </View>

                <Section title="Preferences">
                    <SettingItem
                        icon={<Bell size={18} color={perk.ink} strokeWidth={2} />}
                        title="Push Notifications"
                        description="Receive alerts about important election updates"
                        toggle
                        toggleValue={notificationsEnabled}
                        onToggle={setNotificationsEnabled}
                    />

                    <View style={styles.divider} />

                    <SettingItem
                        icon={<Moon size={18} color={perk.ink} strokeWidth={2} />}
                        title="Dark Mode"
                        description="Switch to dark theme"
                        toggle
                        toggleValue={darkModeEnabled}
                        onToggle={setDarkModeEnabled}
                    />

                    <View style={styles.divider} />

                    <SettingItem
                        icon={<MapPin size={18} color={perk.ink} strokeWidth={2} />}
                        title="Location-Based Results"
                        description="See results for your local elections"
                        toggle
                        toggleValue={locationEnabled}
                        onToggle={setLocationEnabled}
                    />
                </Section>

                <Section title="Account">
                    <SettingItem
                        icon={
                            isFaceLabel(biometricLabel) ? (
                                <ScanFace size={18} color={perk.ink} strokeWidth={2} />
                            ) : (
                                <Fingerprint size={18} color={perk.ink} strokeWidth={2} />
                            )
                        }
                        title={`Unlock with ${biometricLabel}`}
                        description={
                            canUseBiometrics
                                ? `Use ${biometricLabel} instead of your password`
                                : `Set up ${biometricLabel} on this phone first`
                        }
                        toggle
                        toggleValue={biometricUnlock !== "off"}
                        onToggle={(enable) => void handleBiometricToggle(enable)}
                    />

                    <View style={styles.divider} />

                    <SettingItem
                        icon={<User2 size={18} color={perk.ink} strokeWidth={2} />}
                        title="Account Settings"
                        description="Manage your account information"
                        trailing="chevron"
                        onPress={() => console.log("Navigate to account settings")}
                    />

                    <View style={styles.divider} />

                    <SettingItem
                        icon={<DatabaseIcon size={18} color={perk.ink} strokeWidth={2} />}
                        title="Saved Election Data"
                        description="View your data storage settings"
                        trailing="chevron"
                        onPress={() =>
                            console.log("Navigate to data storage settings")
                        }
                    />
                </Section>

                <Section>
                    <SettingItem
                        icon={<LogOut size={18} color={perk.ink} strokeWidth={2} />}
                        iconBgColor={perk.surface}
                        title="Sign out"
                        titleColor={perk.ink}
                        trailing="chevron"
                        onPress={() => handleLogout()}
                    />

                    <View style={styles.divider} />

                    <SettingItem
                        icon={<Trash2 size={18} color={perk.coralDeep} strokeWidth={2} />}
                        iconBgColor={perk.coral}
                        title="Delete account"
                        titleColor={perk.coralDeep}
                        trailing="chevron"
                        onPress={() => void openDeleteAccount()}
                    />
                </Section>

                <Section>
                    <SettingItem
                        icon={<ClipboardCheck size={18} color={perk.ink} strokeWidth={2} />}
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
                    <SettingItem
                        icon={<FileText size={18} color={perk.ink} strokeWidth={2} />}
                        title="Terms of use"
                        trailing="external"
                        onPress={() =>
                            void WebBrowser.openBrowserAsync(
                                `${apiBaseURL}/legal/terms/`,
                            )
                        }
                    />

                    <View style={styles.divider} />

                    <SettingItem
                        icon={<ShieldCheck size={18} color={perk.ink} strokeWidth={2} />}
                        title="Privacy policy"
                        trailing="external"
                        onPress={() =>
                            void WebBrowser.openBrowserAsync(
                                `${apiBaseURL}/legal/privacy/`,
                            )
                        }
                    />
                </Section>

                <View style={styles.appInfo}>
                    <Text style={styles.version}>Kura Zetu v0.1.0</Text>
                    <Text style={styles.copyright}>
                        © 2025 Kura Zetu. All rights reserved.
                    </Text>
                </View>
            </ScrollView>
        </SafeAreaView>
    );
}

const styles = StyleSheet.create({
    screen: {
        flex: 1,
        backgroundColor: perk.paper,
    },
    scroll: {
        flex: 1,
    },
    content: {
        paddingHorizontal: 20,
        paddingTop: 16,
    },
    header: {
        marginBottom: 24,
    },
    title: {
        fontFamily: "PublicSans-ExtraBold",
        fontSize: 30,
        lineHeight: 38,
        letterSpacing: -0.7,
        color: perk.ink,
    },
    subtitle: {
        marginTop: 4,
        fontSize: 15,
        lineHeight: 21,
        color: perk.mute,
    },
    section: {
        marginBottom: 24,
    },
    sectionTitle: {
        fontFamily: "SpaceMono-Regular",
        fontSize: 11,
        lineHeight: 14,
        letterSpacing: 1.8,
        textTransform: "uppercase",
        color: perk.mute,
        marginBottom: 8,
        marginLeft: 4,
    },
    card: {
        backgroundColor: perk.card,
        borderRadius: 16,
        borderWidth: 1,
        borderColor: perk.rule08,
        overflow: "hidden",
    },
    row: {
        flexDirection: "row",
        alignItems: "center",
        gap: 14,
        minHeight: 60,
        paddingVertical: 14,
        paddingHorizontal: 16,
        backgroundColor: perk.card,
    },
    rowPressed: {
        backgroundColor: perk.surface,
    },
    iconTile: {
        width: 36,
        height: 36,
        borderRadius: 10,
        backgroundColor: perk.surface,
        alignItems: "center",
        justifyContent: "center",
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
        color: perk.ink,
    },
    rowDescription: {
        marginTop: 2,
        fontSize: 13.5,
        lineHeight: 19,
        color: perk.mute,
    },
    divider: {
        height: StyleSheet.hairlineWidth,
        backgroundColor: perk.rule08,
        marginLeft: 66,
    },
    appInfo: {
        marginTop: 8,
        alignItems: "center",
        gap: 4,
    },
    version: {
        fontFamily: "SpaceMono-Regular",
        fontSize: 11,
        letterSpacing: 0.6,
        color: perk.mute,
    },
    copyright: {
        fontSize: 12,
        color: perk.mute2,
    },
});
