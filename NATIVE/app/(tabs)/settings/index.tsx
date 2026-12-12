import {
    Alert,
    ScrollView,
    StyleSheet,
    Switch,
    Text,
    TouchableOpacity,
    useWindowDimensions,
    View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import {
    AlertCircle,
    Bell,
    ClipboardCheck,
    DatabaseIcon,
    FileText,
    Fingerprint,
    LogOut,
    Moon,
    ScanFace,
    ShieldCheck,
    Trash2,
    User2,
} from "lucide-react-native";
import {NEUTRAL, PRIMARY, perk} from "../../_utils/colors";
import React, {useCallback, useState} from "react";

import {router, useFocusEffect} from "expo-router";
import * as WebBrowser from "expo-web-browser";
import {statusBarHeight} from "@/app/_utils/device/screenDimensions";
import {useAuthStore} from "@/app/_utils/auth/authStore";
import {apiBaseURL} from "@/app/_utils/apiBaseURL";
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

interface SettingItemProps {
    icon: React.ReactNode;
    title: string;
    description?: string;
    titleColor?: string | null;
    iconBgColor?: string;
    toggle?: boolean;
    toggleValue?: boolean;
    onToggle?: (value: boolean) => void;
    onPress?: () => void;
}

const SettingItem = ({
    icon,
    title,

    description,
    titleColor,
    toggle,
    toggleValue,
    onToggle,
    onPress,
    iconBgColor,
}: SettingItemProps) => (
    <TouchableOpacity
        style={{
            flexDirection: "row",
            alignItems: "center",
            padding: 16,
            backgroundColor: "white",
        }}
        onPress={onPress}
        activeOpacity={onPress ? 0.5 : 1}
    >
        <View
            style={[styles.settingIcon, iconBgColor ? {backgroundColor: iconBgColor} : null]}
        >
            {icon}
        </View>
        <View style={styles.settingContent}>
            <Text
                style={{
                    fontFamily: "Inter-Medium",
                    fontSize: 16,
                    color: titleColor || NEUTRAL[500],
                    marginBottom: 2,
                }}
            >
                {title}
            </Text>
            {description && (
                <Text
                    style={{
                        fontFamily: "Inter-Regular",
                        fontSize: 13,
                    }}
                >
                    {description}
                </Text>
            )}
        </View>
        {toggle && (
            <Switch
                value={toggleValue}
                onValueChange={onToggle}
                trackColor={{false: NEUTRAL[300], true: PRIMARY[400]}}
                thumbColor="white"
            />
        )}
    </TouchableOpacity>
);

export default function ProfileScreen() {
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
        <SafeAreaView style={styles.container}>
            <View style={styles.header}>
                <Text style={styles.title}>Profile</Text>
                <Text style={styles.subtitle}>Customize your experience</Text>
            </View>

            <ScrollView
                style={styles.scrollView}
                contentContainerStyle={styles.content}
            >
                <View style={styles.section}>
                    <Text style={styles.sectionTitle}>Preferences</Text>

                    <View style={styles.card}>
                        <SettingItem
                            icon={<Bell size={22} color={PRIMARY[600]} />}
                            title="Push Notifications"
                            description="Receive alerts about important election updates"
                            toggle
                            toggleValue={notificationsEnabled}
                            onToggle={setNotificationsEnabled}
                        />

                        <View style={styles.divider} />

                        <SettingItem
                            icon={<Moon size={22} color={PRIMARY[600]} />}
                            title="Dark Mode"
                            description="Switch to dark theme"
                            toggle
                            toggleValue={darkModeEnabled}
                            onToggle={setDarkModeEnabled}
                        />

                        <View style={styles.divider} />

                        <SettingItem
                            icon={<AlertCircle size={22} color={PRIMARY[600]} />}
                            title="Location-Based Results"
                            description="See results for your local elections"
                            toggle
                            toggleValue={locationEnabled}
                            onToggle={setLocationEnabled}
                        />
                    </View>
                </View>

                <View style={styles.section}>
                    <Text style={styles.sectionTitle}>Account</Text>

                    <View style={styles.card}>
                        <SettingItem
                            icon={
                                isFaceLabel(biometricLabel) ? (
                                    <ScanFace size={22} color={PRIMARY[600]} />
                                ) : (
                                    <Fingerprint size={22} color={PRIMARY[600]} />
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
                            icon={<User2 size={22} color={PRIMARY[600]} />}
                            title="Account Settings"
                            description="Manage your account information"
                            onPress={() => console.log("Navigate to account settings")}
                        />

                        <View style={styles.divider} />

                        <SettingItem
                            icon={<DatabaseIcon size={22} color={PRIMARY[600]} />}
                            title="Saved Election Data"
                            description="View your data storage settings"
                            onPress={() =>
                                console.log("Navigate to data storage settings")
                            }
                        />
                    </View>
                </View>

                <View style={styles.section}>
                    <View style={styles.card}>
                        <SettingItem
                            icon={<LogOut size={22} color={perk.ink} />}
                            iconBgColor={perk.surface}
                            title="Sign out"
                            titleColor={perk.ink}
                            onPress={() => handleLogout()}
                        />

                        <View style={styles.divider} />

                        <SettingItem
                            icon={<Trash2 size={22} color={perk.coralDeep} />}
                            iconBgColor={perk.coral}
                            title="Delete account"
                            titleColor={perk.coralDeep}
                            onPress={() => void openDeleteAccount()}
                        />
                    </View>
                </View>

                <View style={styles.section}>
                    <View style={styles.card}>
                        <SettingItem
                            icon={<ClipboardCheck size={22} color={PRIMARY[600]} />}
                            title="Review results forms"
                            description={width < 768 ? "Get the link for a laptop or tablet" : "Apply or continue reviewing"}
                            onPress={openReviewerDashboard}
                        />
                    </View>
                </View>

                <View style={styles.section}>
                    <Text style={styles.sectionTitle}>About</Text>

                    <View style={styles.card}>
                        <SettingItem
                            icon={<FileText size={22} color={PRIMARY[600]} />}
                            title="Terms of use"
                            onPress={() =>
                                void WebBrowser.openBrowserAsync(
                                    `${apiBaseURL}/legal/terms/`,
                                )
                            }
                        />

                        <View style={styles.divider} />

                        <SettingItem
                            icon={<ShieldCheck size={22} color={PRIMARY[600]} />}
                            title="Privacy policy"
                            onPress={() =>
                                void WebBrowser.openBrowserAsync(
                                    `${apiBaseURL}/legal/privacy/`,
                                )
                            }
                        />
                    </View>
                </View>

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
    container: {
        flex: 1,
        backgroundColor: "#F8FAFC",
        paddingTop: statusBarHeight,
    },
    header: {
        padding: 16,
        marginBottom: 8,
    },
    title: {
        fontFamily: "Inter-SemiBold",
        fontSize: 30,
        color: PRIMARY[700],
        marginBottom: 4,
    },
    subtitle: {
        fontFamily: "Inter-Regular",
        fontSize: 16,
        color: NEUTRAL[600],
    },
    scrollView: {
        flex: 1,
    },
    content: {
        padding: 16,
        paddingBottom: 100,
    },
    section: {
        marginBottom: 24,
    },
    sectionTitle: {
        fontFamily: "Inter-SemiBold",
        fontSize: 18,
        color: NEUTRAL[800],
        marginBottom: 12,
        marginLeft: 4,
    },
    card: {
        backgroundColor: "white",
        borderRadius: 16,
        overflow: "hidden",
        shadowColor: "#000",
        shadowOffset: {width: 0, height: 2},
        shadowOpacity: 0.05,
        shadowRadius: 8,
        elevation: 2,
    },
    settingItem: {
        flexDirection: "row",
        alignItems: "center",
        padding: 16,
    },
    settingIcon: {
        width: 40,
        height: 40,
        borderRadius: 20,
        backgroundColor: PRIMARY[50],
        alignItems: "center",
        justifyContent: "center",
        marginRight: 12,
    },
    settingContent: {
        flex: 1,
    },
    settingTitle: {
        fontFamily: "Inter-Medium",
        fontSize: 16,
        color: NEUTRAL[800],
        marginBottom: 2,
    },
    settingDescription: {
        fontFamily: "Inter-Regular",
        fontSize: 13,
        color: NEUTRAL[500],
    },
    divider: {
        height: 1,
        backgroundColor: NEUTRAL[200],
        marginHorizontal: 16,
    },
    appInfo: {
        marginTop: 24,
        alignItems: "center",
        paddingBottom: 16,
    },
    version: {
        fontFamily: "Inter-Medium",
        fontSize: 14,
        color: NEUTRAL[600],
        marginBottom: 4,
    },
    copyright: {
        fontFamily: "Inter-Regular",
        fontSize: 12,
        color: NEUTRAL[500],
    },
});
