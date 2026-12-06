export default {
    expo: {
        name: "kurazetu",
        slug: "kurazetu",
        version: "1.0.0",
        orientation: "portrait",
        icon: "./assets/images/icon.png",
        scheme: "kurazetu",
        userInterfaceStyle: "automatic",
        newArchEnabled: true,
        ios: {
            supportsTablet: true,
            bundleIdentifier: "com.kurazetu.app",
            infoPlist: {
                ITSAppUsesNonExemptEncryption: false,
                CADisableMinimumFrameDurationOnPhone: true,
                // react-native-vision-camera ships no config plugin, so its
                // permission strings are declared here rather than generated.
                NSCameraUsageDescription:
                    "Allow $(PRODUCT_NAME) to access your camera to capture polling-station results forms and stream the count live",
                // Live streams send audio as well as video, so iOS must ask
                // for the microphone.
                NSMicrophoneUsageDescription:
                    "Allow $(PRODUCT_NAME) to use your microphone when you stream the count live",
                UIStatusBarStyle: "UIStatusBarStyleDarkContent",
                UIViewControllerBasedStatusBarAppearance: true,
            },
            entitlements: {
                "com.apple.developer.networking.wifi-info": true,
            },
        },
        android: {
            // VisionCamera declares camera hardware support but deliberately
            // leaves the runtime permission to the host application.
            permissions: ["android.permission.CAMERA", "android.permission.RECORD_AUDIO"],
            adaptiveIcon: {
                foregroundImage: "./assets/images/adaptive-icon.png",
                backgroundColor: "#ffffff",
            },
            package: "com.kurazetu.app",
            config: {
                googleMaps: {
                    apiKey: process.env.GOOGLE_MAPS_API_KEY,
                },
            },
            googleServicesFile: process.env.GOOGLE_SERVICES_JSON,
        },
        web: {
            bundler: "metro",
            output: "static",
            favicon: "./assets/images/favicon.png",
        },
        plugins: [
            "expo-router",
            "expo-image",
            "expo-web-browser",
            [
                "expo-splash-screen",
                {
                    image: "./assets/images/splash-icon.png",
                    imageWidth: 200,
                    resizeMode: "contain",
                    backgroundColor: "#f7f6f3",
                    dark: {
                        image: "./assets/images/splash-icon-dark.png",
                        backgroundColor: "#0d0d0d",
                    },
                },
            ],
            [
                "expo-local-authentication",
                {
                    faceIDPermission: "Allow $(PRODUCT_NAME) to use Face ID.",
                },
            ],
            [
                "expo-status-bar",
                {
                    hidden: false,
                    style: "dark",
                },
            ],
            "expo-font",
            [
                "expo-location",
                {
                    locationAlwaysAndWhenInUsePermission:
                        "Allow $(PRODUCT_NAME) to use your location.",

                    locationAlwaysPermission:
                        "Kura Zetu uses your location to show polling centres near you and to check that a results form was photographed at its polling centre.",
                    locationWhenInUsePermission:
                        "Kura Zetu uses your location to show polling centres near you and to check that a results form was photographed at its polling centre.",
                },
            ],
            "expo-secure-store",
            [
                "expo-quick-actions",
                {
                    androidIcons: {
                        help_icon: {
                            foregroundImage: "./assets/images/adaptive-icon.png",
                            backgroundColor: "#29cfc1",
                        },
                    },
                },
            ],
            "./plugins/withAndroidSliderFix",
            [
                "expo-build-properties",
                {
                    // SDK 57 still ships the legacy AppDelegate window setup,
                    // which the iOS 27 SDK rejects. Opting in swaps it for
                    // Expo's EXExpoAppSceneDelegate. Drop this on SDK 58.
                    ios: {
                        enableSceneSupport: true,
                    },
                },
            ],
        ],
        experiments: {
            typedRoutes: true,
        },
        extra: {
            router: {},
            eas: {
                projectId: "60061ad7-298f-4fde-aa66-bf58babca20e",
            },
        },
        updates: {
            url: "https://u.expo.dev/60061ad7-298f-4fde-aa66-bf58babca20e",
        },
        runtimeVersion: {
            policy: "appVersion",
        },
    },
};
