import "react-native-gesture-handler";
import "react-native-reanimated";

import * as QuickActions from "expo-quick-actions";
import * as SplashScreen from "expo-splash-screen";

import Animated, {
    Easing,
    useAnimatedStyle,
    useReducedMotion,
    useSharedValue,
    withDelay,
    withRepeat,
    withSequence,
    withTiming,
} from "react-native-reanimated";
import {
    INK,
    LIME,
    LIME_INK,
    MUTE,
    MUTE_2,
    PAPER,
    PAPER_DEEP,
    RED,
    RULE_08,
} from "@/app/_utils/colors";
import {
    Image,
    Platform,
    Pressable,
    StyleSheet,
    Text,
    useColorScheme,
    View,
} from "react-native";
import React, {useCallback, useEffect, useRef, useState} from "react";

import {GestureHandlerRootView} from "react-native-gesture-handler";
import {QueryClient, QueryClientProvider} from "@tanstack/react-query";
import LottieView from "lottie-react-native";
import {DarkTheme, DefaultTheme, Stack, ThemeProvider, router} from "expo-router";
import {getFromSecureStore, saveToSecureStore} from "./_utils/device/secureStore";
import {useAuthStore} from "./_utils/auth/authStore";
import {useBackgroundLock} from "./_utils/auth/useBackgroundLock";
import {useTermsCheck} from "./_utils/auth/useTermsCheck";
import {getBiometricUnlock} from "./_utils/auth/biometricUnlock";
import LockCover from "@/components/auth/lockCover";
import {useFonts} from "expo-font";
import {useQuickActionRouting} from "expo-quick-actions/router";

// Hold the native splash until the fonts are ready, so the launch screen never
// flashes unstyled text.
SplashScreen.preventAutoHideAsync();
// Cross-fade the splash out rather than cutting to the launch screen.
SplashScreen.setOptions({duration: 320, fade: true});

// The crowd Lottie is 113 frames at 60fps. Hold the finished frame long enough
// to register before the app takes over.
const CROWD_DURATION_MS = 1883;
const FINISHED_FRAME_HOLD_MS = 600;
const LAUNCH_DURATION_MS = CROWD_DURATION_MS + FINISHED_FRAME_HOLD_MS;
const MARK_LOCKUP_SIZE = 58;
const EASE_OUT = Easing.bezier(0.23, 1, 0.32, 1);
const BOILING_DURATION_MS = 2500;
// Room the scene makes at the bottom for the buttons once the animation ends.
const ACTIONS_LIFT = 78;

type LaunchAnimation = "crowd" | "boiling";
const LAUNCH_ORDER: readonly LaunchAnimation[] = ["crowd", "boiling"];

// Each launch plays the next animation in turn.
async function pickLaunchAnimation(): Promise<LaunchAnimation> {
    let last: string | null = null;
    try {
        last = await getFromSecureStore("lastLaunchAnimation");
    } catch {
        // An unreadable store starts the rotation from a random place.
    }

    const lastIndex = LAUNCH_ORDER.indexOf(last as LaunchAnimation);
    const next =
        lastIndex === -1
            ? LAUNCH_ORDER[Math.floor(Math.random() * LAUNCH_ORDER.length)]
            : LAUNCH_ORDER[(lastIndex + 1) % LAUNCH_ORDER.length];

    saveToSecureStore("lastLaunchAnimation", next).catch(() => {});

    return next;
}

/** Moves the scene up to make room for the buttons once they show. */
function useMakeRoom(isShowingActions: boolean) {
    const lift = useSharedValue(0);

    useEffect(() => {
        lift.set(withTiming(isShowingActions ? 1 : 0, {duration: 320, easing: EASE_OUT}));
    }, [isShowingActions, lift]);

    return useAnimatedStyle(() => ({
        transform: [{translateY: -ACTIONS_LIFT * lift.get()}],
    }));
}

/**
 * Shown under the launch animation once it ends, for anyone not signed in:
 * Sign in and Sign up side by side.
 */
function LaunchActions({isDark, onDone}: {isDark: boolean; onDone: () => void}) {
    const appear = useSharedValue(0);

    useEffect(() => {
        appear.set(withDelay(120, withTiming(1, {duration: 320, easing: EASE_OUT})));
    }, [appear]);

    const appearStyle = useAnimatedStyle(() => ({
        opacity: appear.get(),
        transform: [{translateY: (1 - appear.get()) * 12}],
    }));
    const outlineColor = isDark ? PAPER : INK;

    return (
        <Animated.View style={[styles.actions, appearStyle]}>
            <Pressable
                style={({pressed}) => [
                    styles.action,
                    styles.signIn,
                    pressed && styles.pressed,
                ]}
                onPress={onDone}
                accessibilityRole="button"
            >
                <Text style={[styles.actionText, styles.signInText]}>Sign in</Text>
            </Pressable>
            <Pressable
                style={({pressed}) => [
                    styles.action,
                    {borderWidth: 1.5, borderColor: outlineColor},
                    pressed && styles.pressed,
                ]}
                onPress={() => {
                    router.push("/auth/signUp");
                    onDone();
                }}
                accessibilityRole="button"
            >
                <Text style={[styles.actionText, {color: outlineColor}]}>Sign up</Text>
            </Pressable>
        </Animated.View>
    );
}

type LaunchProps = {
    onComplete: () => void;
    /** The buttons, once the animation has ended for someone not signed in. */
    actions: React.ReactNode;
};

function LaunchLockup({isDark}: {isDark: boolean}) {
    return (
        <>
            <View style={styles.wordmark}>
                <Image
                    source={
                        isDark
                            ? require("../assets/images/splash-icon-dark.png")
                            : require("../assets/images/splash-icon.png")
                    }
                    style={styles.mark}
                />
                <Text style={[styles.word, {color: isDark ? PAPER : INK}]}>
                    KuraZetu<Text style={styles.dot}>.</Text>
                </Text>
            </View>
            <Text style={[styles.taglineText, {color: isDark ? PAPER_DEEP : MUTE}]}>
                Citizen tally · Not an IEBC system
            </Text>
        </>
    );
}

function EllipsisDot({
    index,
    reduceMotion,
    color,
}: {
    index: number;
    reduceMotion: boolean;
    color: string;
}) {
    const opacity = useSharedValue(reduceMotion ? 1 : 0.2);

    useEffect(() => {
        if (reduceMotion) return;

        opacity.set(
            withDelay(
                index * 180,
                withRepeat(
                    withSequence(
                        withTiming(1, {duration: 360, easing: EASE_OUT}),
                        withTiming(0.2, {
                            duration: 540,
                            easing: Easing.inOut(Easing.quad),
                        }),
                    ),
                    -1,
                ),
            ),
        );
    }, [index, opacity, reduceMotion]);

    const style = useAnimatedStyle(() => ({opacity: opacity.get()}));

    return <Animated.Text style={[styles.caption, {color}, style]}>.</Animated.Text>;
}

function BoilingLaunchScreen({onComplete, actions}: LaunchProps) {
    const colorScheme = useColorScheme();
    const reduceMotion = useReducedMotion();
    const contentProgress = useSharedValue(0);
    const lockupProgress = useSharedValue(0);
    const isDark = colorScheme === "dark";

    useEffect(() => {
        const completionTimer = setTimeout(
            onComplete,
            reduceMotion ? 900 : BOILING_DURATION_MS,
        );

        if (reduceMotion) {
            contentProgress.set(1);
            lockupProgress.set(1);
        } else {
            contentProgress.set(withTiming(1, {duration: 600, easing: EASE_OUT}));
            lockupProgress.set(
                withDelay(200, withTiming(1, {duration: 500, easing: EASE_OUT})),
            );
        }

        return () => clearTimeout(completionTimer);
    }, [contentProgress, lockupProgress, onComplete, reduceMotion]);

    const contentStyle = useAnimatedStyle(() => ({
        opacity: contentProgress.get(),
        transform: [{translateY: (1 - contentProgress.get()) * 8}],
    }));
    const lockupStyle = useAnimatedStyle(() => ({opacity: lockupProgress.get()}));
    const sceneStyle = useMakeRoom(actions !== null);

    return (
        <View
            style={[styles.launch, {backgroundColor: isDark ? INK : PAPER}]}
            accessibilityLabel="KuraZetu is loading"
        >
            <Animated.View style={[StyleSheet.absoluteFill, sceneStyle]}>
                <LottieView
                    source={
                        isDark
                            ? require("../assets/lottie/launch-aroma-dark.json")
                            : require("../assets/lottie/launch-aroma-light.json")
                    }
                    autoPlay={!reduceMotion}
                    loop
                    resizeMode="contain"
                    style={[styles.aroma, {opacity: isDark ? 0.2 : 0.35}]}
                />
                <Animated.View
                    style={[styles.boilingContent, contentStyle]}
                    pointerEvents="none"
                >
                    <LottieView
                        source={
                            isDark
                                ? require("../assets/lottie/launch-boiling-dark.json")
                                : require("../assets/lottie/launch-boiling-light.json")
                        }
                        autoPlay={!reduceMotion}
                        loop
                        resizeMode="contain"
                        style={styles.cup}
                    />
                    <View style={styles.captionRow}>
                        <Text style={[styles.caption, {color: isDark ? MUTE_2 : MUTE}]}>
                            Things are boiling nicely
                        </Text>
                        {[0, 1, 2].map((index) => (
                            <EllipsisDot
                                key={index}
                                index={index}
                                reduceMotion={reduceMotion}
                                color={isDark ? MUTE_2 : MUTE}
                            />
                        ))}
                    </View>
                </Animated.View>
                <Animated.View
                    style={[styles.lockupArea, lockupStyle]}
                    pointerEvents="none"
                >
                    <LaunchLockup isDark={isDark} />
                </Animated.View>
            </Animated.View>
            {actions}
        </View>
    );
}

function LaunchScreen({onComplete, actions}: LaunchProps) {
    const colorScheme = useColorScheme();
    const reduceMotion = useReducedMotion();
    const crowd = useRef<LottieView>(null);
    const lockupProgress = useSharedValue(0);
    const ruleProgress = useSharedValue(0);
    const isDark = colorScheme === "dark";

    useEffect(() => {
        const completionTimer = setTimeout(
            onComplete,
            reduceMotion ? 900 : LAUNCH_DURATION_MS,
        );

        if (reduceMotion) {
            lockupProgress.set(1);
            ruleProgress.set(1);
        } else {
            crowd.current?.play();
            lockupProgress.set(withTiming(1, {duration: 500, easing: EASE_OUT}));
            ruleProgress.set(
                withTiming(1, {duration: CROWD_DURATION_MS, easing: Easing.linear}),
            );
        }

        return () => clearTimeout(completionTimer);
    }, [lockupProgress, onComplete, reduceMotion, ruleProgress]);

    const lockupStyle = useAnimatedStyle(() => ({opacity: lockupProgress.get()}));
    const ruleFillStyle = useAnimatedStyle(() => ({
        transform: [{scaleX: ruleProgress.get()}],
    }));
    const sceneStyle = useMakeRoom(actions !== null);

    return (
        <View
            style={[styles.launch, {backgroundColor: isDark ? INK : PAPER}]}
            accessibilityLabel="KuraZetu is loading"
        >
            <Animated.View style={[StyleSheet.absoluteFill, sceneStyle]}>
                <LottieView
                    ref={crowd}
                    source={
                        isDark
                            ? require("../assets/lottie/launch-crowd-dark.json")
                            : require("../assets/lottie/launch-crowd-light.json")
                    }
                    autoPlay={false}
                    loop={false}
                    resizeMode="contain"
                    style={styles.crowd}
                />
                <Animated.View
                    style={[styles.lockupArea, lockupStyle]}
                    pointerEvents="none"
                >
                    <LaunchLockup isDark={isDark} />
                </Animated.View>
            </Animated.View>
            {actions ?? (
                <View
                    style={[styles.rule, {backgroundColor: isDark ? MUTE_2 : RULE_08}]}
                    pointerEvents="none"
                >
                    <Animated.View
                        style={[
                            styles.ruleFill,
                            {backgroundColor: isDark ? PAPER : INK},
                            ruleFillStyle,
                        ]}
                    />
                </View>
            )}
        </View>
    );
}

function RootLayoutNav() {
    const {isLoggedIn, isLocked, shouldCreateAccount, termsOutdated} = useAuthStore();
    const colorScheme = useColorScheme();
    const isAway = useBackgroundLock();
    useTermsCheck();
    const isCovered = isLocked || (isAway && isLoggedIn);

    return (
        <ThemeProvider value={colorScheme === "dark" ? DarkTheme : DefaultTheme}>
            <Stack>
                <Stack.Protected guard={!isLoggedIn}>
                    <Stack.Screen
                        name="auth"
                        options={{headerShown: false, animation: "fade_from_bottom"}}
                    />
                    <Stack.Protected guard={shouldCreateAccount}>
                        <Stack.Screen name="auth/signUp" />
                    </Stack.Protected>
                </Stack.Protected>
                <Stack.Protected guard={isLoggedIn && !termsOutdated}>
                    <Stack.Screen name="(tabs)" options={{headerShown: false}} />
                    <Stack.Screen name="deleteAccount" options={{headerShown: false}} />
                    <Stack.Screen
                        name="goLive"
                        options={{headerShown: false, presentation: "fullScreenModal"}}
                    />
                </Stack.Protected>
                <Stack.Protected guard={isLoggedIn && termsOutdated}>
                    <Stack.Screen
                        name="acceptTerms"
                        options={{headerShown: false, gestureEnabled: false}}
                    />
                </Stack.Protected>
            </Stack>
            {isCovered ? <LockCover isLocked={isLocked} /> : null}
        </ThemeProvider>
    );
}

/** Server requests that are asked again, such as a photo's reading. */
const queryClient = new QueryClient();

// Export the complete component with provider
export default function AuthenticatedLayout() {
    // playing: the launch animation runs alone.
    // choosing: it has ended for someone not signed in; the app is ready
    //   underneath and the buttons show over the finished animation.
    // done: the app.
    const [phase, setPhase] = useState<"playing" | "choosing" | "done">("playing");
    const colorScheme = useColorScheme();
    const [launchAnimation, setLaunchAnimation] = useState<LaunchAnimation | null>(
        null,
    );

    const [fontsLoaded, fontError] = useFonts({
        "SpaceMono-Regular": require("../assets/fonts/SpaceMono-Regular.ttf"),
        "Inter-Black": require("../assets/fonts/Inter-Regular.ttf"),
        "Poppins-Regular": require("../assets/fonts/Poppins-Regular.ttf"),
        "Sora-Regular": require("../assets/fonts/Sora-Regular.ttf"),
        "PublicSans-ExtraBold": require("../assets/fonts/PublicSans-ExtraBold.ttf"),
    });

    useEffect(() => {
        void pickLaunchAnimation().then(setLaunchAnimation);
        // A cold start with biometric unlock on opens behind the lock cover.
        void getBiometricUnlock().then((state) => {
            if (state === "on") useAuthStore.getState().lock();
        });
    }, []);

    const isLaunchReady =
        (fontsLoaded || fontError !== null) &&
        launchAnimation !== null;

    useEffect(() => {
        if (isLaunchReady) void SplashScreen.hideAsync();
    }, [isLaunchReady]);

    // Phones with Face ID or fingerprint unlock on go to the lock screen;
    // everyone else is offered Sign in and Sign up.
    const finishLaunch = useCallback(() => {
        setPhase(useAuthStore.getState().isLocked ? "done" : "choosing");
    }, []);
    const enterApp = useCallback(() => setPhase("done"), []);

    useQuickActionRouting();
    useEffect(() => {
        QuickActions.setItems([
            {
                title: "Are you sure?",
                subtitle: "Unataka hawa watu washinde?",
                icon:
                    Platform.OS === "ios"
                        ? "symbol:person.crop.circle.badge.questionmark"
                        : undefined,
                id: "0",
                params: {href: "/help"},
            },
        ]);
    }, []);

    if (!isLaunchReady || !launchAnimation) {
        return null;
    }

    const isDark = colorScheme === "dark";
    const actions =
        phase === "choosing" ? (
            <LaunchActions isDark={isDark} onDone={enterApp} />
        ) : null;

    return (
        <GestureHandlerRootView style={{flex: 1}}>
            {/* The slots keep their places so the launch screen is not
                remounted when the app appears underneath it. */}
            {phase === "playing" ? null : (
                <QueryClientProvider client={queryClient}>
                    <RootLayoutNav />
                </QueryClientProvider>
            )}
            {phase === "done" ? null : (
                <View style={StyleSheet.absoluteFill}>
                    {launchAnimation === "boiling" ? (
                        <BoilingLaunchScreen onComplete={finishLaunch} actions={actions} />
                    ) : (
                        <LaunchScreen onComplete={finishLaunch} actions={actions} />
                    )}
                </View>
            )}
        </GestureHandlerRootView>
    );
}

const styles = StyleSheet.create({
    launch: {
        flex: 1,
        overflow: "hidden",
    },
    crowd: {
        position: "absolute",
        // Anchored to the bottom, not a top percentage, so the gap above the
        // lockup stays constant from SE-class screens up to the tallest Pro.
        bottom: 190,
        left: "-7%",
        width: "114%",
        aspectRatio: 406 / 300,
    },
    aroma: {
        position: "absolute",
        top: -104,
        left: "-22.5%",
        width: "145%",
        aspectRatio: 1,
    },
    boilingContent: {
        position: "absolute",
        // Anchored above the lockup, like the crowd, so short screens keep the gap.
        bottom: 260,
        right: 0,
        left: 0,
        alignItems: "center",
    },
    cup: {
        width: "44%",
        aspectRatio: 1,
    },
    captionRow: {
        marginTop: 8,
        flexDirection: "row",
    },
    caption: {
        fontSize: 15,
        lineHeight: 20,
        fontWeight: "500",
    },
    lockupArea: {
        position: "absolute",
        right: 0,
        bottom: 82,
        left: 0,
        alignItems: "center",
        gap: 14,
    },
    wordmark: {
        flexDirection: "row",
        alignItems: "center",
        gap: 12,
    },
    mark: {
        width: MARK_LOCKUP_SIZE,
        height: MARK_LOCKUP_SIZE,
    },
    word: {
        fontFamily: "PublicSans-ExtraBold",
        fontSize: 30,
        letterSpacing: -1.05,
        lineHeight: 32,
    },
    dot: {
        color: RED,
    },
    taglineText: {
        fontFamily: "SpaceMono-Regular",
        fontSize: 10.5,
        letterSpacing: 1.2,
        textAlign: "center",
        textTransform: "uppercase",
    },
    rule: {
        position: "absolute",
        right: 26,
        bottom: 34,
        left: 26,
        height: 2,
        borderRadius: 2,
        overflow: "hidden",
    },
    actions: {
        position: "absolute",
        right: 24,
        bottom: 34,
        left: 24,
        flexDirection: "row",
        gap: 12,
    },
    action: {
        flex: 1,
        height: 60,
        alignItems: "center",
        justifyContent: "center",
        borderRadius: 999,
    },
    actionText: {
        fontSize: 18,
        fontWeight: "800",
    },
    signIn: {
        backgroundColor: LIME,
    },
    signInText: {
        color: LIME_INK,
    },
    pressed: {
        transform: [{scale: 0.97}],
    },
    ruleFill: {
        width: "100%",
        height: "100%",
        borderRadius: 2,
        transformOrigin: "left center",
    },
});
