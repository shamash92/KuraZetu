import {NativeTabs} from "expo-router/unstable-native-tabs";
import {DynamicColorIOS, Platform} from "react-native";

import RegisterPushNotifications from "@/components/registerPushNotifications";

const tabTintColor =
    Platform.OS === "ios"
        ? DynamicColorIOS({
              light: "#1A2C4E",
              dark: "#E9F0FF",
          })
        : "#1A2C4E";

const tabLabelColor =
    Platform.OS === "ios"
        ? DynamicColorIOS({
              light: "#1A2C4E",
              dark: "#FFFFFF",
          })
        : "#1A2C4E";

export default function TabLayout() {
    return (
        <>
            <RegisterPushNotifications />
            <NativeTabs
                tintColor={tabTintColor}
                labelStyle={{
                    color: tabLabelColor,
                    fontFamily: "Inter-Medium",
                    fontSize: 10,
                }}
                indicatorColor="#E9F0FF"
                labelVisibilityMode="labeled"
                tabBarRespectsIMEInsets
                minimizeBehavior="onScrollDown"
            >
                <NativeTabs.Trigger name="index">
                    <NativeTabs.Trigger.Icon
                        sf={{default: "house", selected: "house.fill"}}
                        md="home"
                    />
                    <NativeTabs.Trigger.Label>Home</NativeTabs.Trigger.Label>
                </NativeTabs.Trigger>

                <NativeTabs.Trigger name="communityNotes">
                    <NativeTabs.Trigger.Icon
                        sf={{default: "person.2", selected: "person.2.fill"}}
                        md="groups"
                    />
                    <NativeTabs.Trigger.Label>Agents</NativeTabs.Trigger.Label>
                </NativeTabs.Trigger>

                <NativeTabs.Trigger name="live/index">
                    <NativeTabs.Trigger.Icon sf="dot.radiowaves.left.and.right" md="sensors" />
                    <NativeTabs.Trigger.Label>Live</NativeTabs.Trigger.Label>
                </NativeTabs.Trigger>

                <NativeTabs.Trigger name="pollingCentersEdit">
                    <NativeTabs.Trigger.Icon
                        sf={{default: "checkmark.circle", selected: "checkmark.circle.fill"}}
                        md="check_circle"
                    />
                    <NativeTabs.Trigger.Label>Verify</NativeTabs.Trigger.Label>
                </NativeTabs.Trigger>

                <NativeTabs.Trigger name="settings/index">
                    <NativeTabs.Trigger.Icon sf="slider.horizontal.3" md="tune" />
                    <NativeTabs.Trigger.Label>Profile</NativeTabs.Trigger.Label>
                </NativeTabs.Trigger>
            </NativeTabs>
        </>
    );
}
