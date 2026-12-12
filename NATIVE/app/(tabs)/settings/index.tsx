import React, {useCallback, useState} from "react";
import {
    ActivityIndicator,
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
import Constants from "expo-constants";
import {router, useFocusEffect} from "expo-router";
import {StatusBar} from "expo-status-bar";
import * as WebBrowser from "expo-web-browser";
import {
    ArrowUpRight,
    ChevronRight,
    ClipboardCheck,
    FileText,
    Fingerprint,
    Info,
    LogOut,
    ScanFace,
    ShieldCheck,
    Trash2,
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

type SectionTone = "default" | "danger";

type SectionProps = {
    title: string;
    tone?: SectionTone;
    children: React.ReactNode;
};

function Section({title, tone = "default", children}: SectionProps) {
    const isDanger = tone === "danger";

    return (
        <View style={styles.section}>
            <Text
                accessibilityRole="header"
                style={[styles.sectionTitle, isDanger && styles.sectionTitleDanger]}
            >
                {title}
            </Text>
            <View style={[styles.card, isDanger && styles.cardDanger]}>{children}</View>
        </View>
    );
}

type SettingRowProps = {
    icon: React.ReactNode;
    title: string;
    description?: string;
    value?: string;
    tone?: SectionTone;
    trailing?: "chevron" | "external";
    toggle?: boolean;
    toggleValue?: boolean;
    onToggle?: (value: boolean) => void;
    onPress?: () => void;
    disabled?: boolean;
    busy?: boolean;
};

function SettingRow({
    icon,
    title,
    description,
    value,
    tone = "default",
    trailing,
    toggle = false,
    toggleValue = false,
    onToggle,
    onPress,
    disabled = false,
    busy = false,
}: SettingRowProps) {
    const isDanger = tone === "danger";
    const isDisabled = disabled || busy;

    const rowBody = (
        <>
            <View style={[styles.iconTile, isDanger && styles.iconTileDanger]}>{icon}</View>
            <View style={styles.rowText}>
                <Text style={[styles.rowTitle, isDanger && styles.rowTitleDanger]}>
                    {title}
                </Text>
                {description ? (
                    <Text style={styles.rowDescription}>{description}</Text>
                ) : null}
            </View>
            {toggle ? (
                <Switch
                    accessible={false}
                    accessibilityElementsHidden
                    importantForAccessibility="no"
                    value={toggleValue}
                    onValueChange={onToggle}
                    disabled={isDisabled}
                    trackColor={{false: perk.paperVivid, true: perk.green}}
                    ios_backgroundColor={perk.paperVivid}
                    thumbColor={perk.card}
                />
            ) : busy ? (
                <ActivityIndicator size="small" color={perk.mute} />
            ) : value ? (
                <Text style={styles.rowValue}>{value}</Text>
            ) : trailing === "external" ? (
                <ArrowUpRight size={17} color={perk.mute} strokeWidth={2} />
            ) : trailing === "chevron" ? (
                <ChevronRight
                    size={18}
                    color={isDanger ? perk.coralDeep : perk.mute2}
                    strokeWidth={2}
                />
            ) : null}
        </>
    );

    if (toggle) {
        return (
            <Pressable
                accessibilityRole="switch"
                accessibilityLabel={title}
                accessibilityHint={description}
                accessibilityState={{checked: toggleValue, disabled: isDisabled}}
                disabled={isDisabled}
                onPress={() => onToggle?.(!toggleValue)}
                style={({pressed}) => [
                    styles.row,
                    pressed && !isDisabled && styles.rowPressed,
                    isDisabled && styles.rowDisabled,
                ]}
            >
                {rowBody}
            </Pressable>
        );
    }

    if (!onPress) {
        return <View style={styles.row}>{rowBody}</View>;
    }

    return (
        <Pressable
            accessibilityRole={trailing === "external" ? "link" : "button"}
            accessibilityLabel={title}
            accessibilityHint={description}
            accessibilityState={{disabled: isDisabled, busy}}
            disabled={isDisabled}
            onPress={onPress}
            style={({pressed}) => [
                styles.row,
                pressed && !isDisabled && styles.rowPressed,
                isDisabled && styles.rowDisabled,
            ]}
        >
            {rowBody}
        </Pressable>
    );
}

export default function ProfileScreen() {
    const insets = useSafeAreaInsets();
    const {width} = useWindowDimensions();
    const isLargeScreen = width >= 768;
    const reviewerURL = `${apiBaseURL}/ui/review/`;
    const appVersion = Constants.expoConfig?.version ?? "1.0.0";

    const [biometricUnlock, setBiometricUnlock] = useState<BiometricUnlock>("off");
    const [isUpdatingBiometrics, setIsUpdatingBiometrics] = useState(false);
    const [isSigningOut, setIsSigningOut] = useState(false);
    const [isConfirmingDelete, setIsConfirmingDelete] = useState(false);

    const biometricLabel = useBiometricLabel();
    const canUseBiometrics = canUseBiometricUnlock();
    const {userToken} = useAuthStore();

    // Sign-in can turn biometric unlock on after this tab has mounted.
    useFocusEffect(
        useCallback(() => {
            let active = true;
            void getBiometricUnlock().then((state) => {
                if (active) setBiometricUnlock(state);
            });
            return () => {
                active = false;
            };
        }, []),
    );

    function openReviewerDashboard() {
        if (!isLargeScreen) {
            Alert.alert(
                "Review on a larger screen",
                `Open this address on a laptop or tablet and sign in with your Kura Zetu account to apply or continue reviewing.\n\n${reviewerURL}`,
            );
            return;
        }
        void WebBrowser.openBrowserAsync(reviewerURL);
    }

    async function handleBiometricToggle(enable: boolean) {
        if (isUpdatingBiometrics) return;
        if (enable && !canUseBiometrics) {
            Alert.alert(
                `${capitalizeLabel(biometricLabel)} isn't set up`,
                `Set up ${biometricLabel} in your phone's settings first.`,
            );
            return;
        }

        setIsUpdatingBiometrics(true);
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
        } finally {
            setIsUpdatingBiometrics(false);
        }
    }

    async function handleLogout() {
        if (isSigningOut) return;
        setIsSigningOut(true);
        try {
            // Revoke the token on the server before signing out here. A 401
            // means it is already expired or revoked.
            const response = await fetch(`${apiBaseURL}/api/accounts/native/logout/`, {
                method: "POST",
                headers: {Authorization: `Bearer ${userToken}`},
            }).catch(() => null);
            if (!response || (!response.ok && response.status !== 401)) {
                Alert.alert(
                    "Couldn't sign out",
                    "Unable to connect to the server. Check your connection and try again.",
                );
                return;
            }
            // Keep Face ID on: the next password sign-in stores the new token.
            await signOut("expire");
        } catch (error) {
            console.error("Logout failed:", error);
            Alert.alert("Couldn't sign out", "Failed to sign out. Please try again.");
        } finally {
            setIsSigningOut(false);
        }
    }

    async function openDeleteAccount() {
        if (isConfirmingDelete) return;
        setIsConfirmingDelete(true);
        try {
            const confirmed = await confirmWithBiometrics("Delete your account").catch(
                () => false,
            );
            if (confirmed) router.push("/deleteAccount");
        } finally {
            setIsConfirmingDelete(false);
        }
    }

    const BiometricIcon = isFaceLabel(biometricLabel) ? ScanFace : Fingerprint;

    return (
        <SafeAreaView style={styles.screen} edges={["top"]}>
            <StatusBar style="dark" />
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
                </View>

                <Section title="Security">
                    <SettingRow
                        icon={<BiometricIcon size={18} color={perk.ink} strokeWidth={2} />}
                        title={`Unlock with ${biometricLabel}`}
                        description={
                            canUseBiometrics
                                ? `Use ${biometricLabel} instead of your password`
                                : `Set up ${biometricLabel} in your phone's settings first`
                        }
                        toggle
                        toggleValue={biometricUnlock !== "off"}
                        disabled={isUpdatingBiometrics}
                        onToggle={(enable) => void handleBiometricToggle(enable)}
                    />
                </Section>

                <Section title="Reviewing">
                    <SettingRow
                        icon={<ClipboardCheck size={18} color={perk.ink} strokeWidth={2} />}
                        title="Review results forms"
                        description={
                            isLargeScreen
                                ? "Apply or continue reviewing"
                                : "Get the link for a laptop or tablet"
                        }
                        trailing={isLargeScreen ? "external" : "chevron"}
                        onPress={openReviewerDashboard}
                    />
                </Section>

                <Section title="About">
                    <SettingRow
                        icon={<FileText size={18} color={perk.ink} strokeWidth={2} />}
                        title="Terms of use"
                        trailing="external"
                        onPress={() =>
                            void WebBrowser.openBrowserAsync(`${apiBaseURL}/legal/terms/`)
                        }
                    />
                    <View style={styles.divider} />
                    <SettingRow
                        icon={<ShieldCheck size={18} color={perk.ink} strokeWidth={2} />}
                        title="Privacy policy"
                        trailing="external"
                        onPress={() =>
                            void WebBrowser.openBrowserAsync(`${apiBaseURL}/legal/privacy/`)
                        }
                    />
                    <View style={styles.divider} />
                    <SettingRow
                        icon={<Info size={18} color={perk.ink} strokeWidth={2} />}
                        title="Version"
                        value={`v${appVersion}`}
                    />
                </Section>

                <Section title="Account">
                    <SettingRow
                        icon={<LogOut size={18} color={perk.ink} strokeWidth={2} />}
                        title={isSigningOut ? "Signing out…" : "Sign out"}
                        description="End your session on this phone"
                        trailing="chevron"
                        busy={isSigningOut}
                        onPress={() => void handleLogout()}
                    />
                </Section>

                <Section title="Danger zone" tone="danger">
                    <SettingRow
                        icon={<Trash2 size={18} color={perk.coralDeep} strokeWidth={2} />}
                        title="Delete account"
                        description="Erase your personal data and sign out everywhere"
                        tone="danger"
                        trailing="chevron"
                        disabled={isConfirmingDelete}
                        onPress={() => void openDeleteAccount()}
                    />
                </Section>

                <View style={styles.footer}>
                    <Text style={styles.disclaimer}>
                        Citizen tally · Not an IEBC system
                    </Text>
                    <Text style={styles.license}>Open source · MIT license</Text>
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
        marginBottom: 20,
    },
    title: {
        fontFamily: "PublicSans-ExtraBold",
        fontSize: 30,
        lineHeight: 38,
        letterSpacing: -0.7,
        color: perk.ink,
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
        color: perk.copperDeep,
        marginBottom: 8,
        marginLeft: 4,
    },
    sectionTitleDanger: {
        color: perk.coralDeep,
    },
    card: {
        backgroundColor: perk.card,
        borderRadius: 16,
        borderWidth: 1,
        borderColor: perk.rule08,
        overflow: "hidden",
    },
    cardDanger: {
        borderColor: perk.coral,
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
    rowDisabled: {
        opacity: 0.55,
    },
    iconTile: {
        width: 36,
        height: 36,
        borderRadius: 10,
        backgroundColor: perk.surface,
        alignItems: "center",
        justifyContent: "center",
    },
    iconTileDanger: {
        backgroundColor: perk.coral,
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
    rowTitleDanger: {
        color: perk.coralDeep,
    },
    rowDescription: {
        marginTop: 2,
        fontSize: 13.5,
        lineHeight: 19,
        color: perk.mute,
    },
    rowValue: {
        fontFamily: "SpaceMono-Regular",
        fontSize: 12,
        color: perk.mute,
        fontVariant: ["tabular-nums"],
    },
    divider: {
        height: StyleSheet.hairlineWidth,
        backgroundColor: perk.rule08,
        marginLeft: 66,
    },
    footer: {
        alignItems: "center",
        paddingTop: 8,
        gap: 4,
    },
    disclaimer: {
        fontFamily: "SpaceMono-Regular",
        fontSize: 10.5,
        lineHeight: 15,
        letterSpacing: 1.1,
        textTransform: "uppercase",
        color: perk.copperDeep,
        textAlign: "center",
    },
    license: {
        fontFamily: "SpaceMono-Regular",
        fontSize: 10.5,
        lineHeight: 15,
        letterSpacing: 0.8,
        textTransform: "uppercase",
        color: perk.mute,
        textAlign: "center",
    },
});
