import * as Device from "expo-device";
import {Platform} from "react-native";

const djangoPort = 8000;

const getApiBaseURL = (): string => {
    const ANDROID_SIMULATOR_BASE_URL = "http://10.0.2.2" + ":" + djangoPort; // Android emulator
    const IOS_SIMULATOR_BASE_URL = "http://127.0.0.1" + ":" + djangoPort; // iOS simulator

    // Find the development IP with `ipconfig getifaddr en0` on macOS or `ipconfig` on Windows.
    const DEVELOPMENT_BASE_URL =
        process.env.EXPO_PUBLIC_DEVELOPMENT_IP_ADDRESS !== undefined
            ? "http://" +
              process.env.EXPO_PUBLIC_DEVELOPMENT_IP_ADDRESS +
              ":" +
              djangoPort
            : ANDROID_SIMULATOR_BASE_URL;
    const PRODUCTION_BASE_URL =
        process.env.EXPO_PUBLIC_PRODUCTION_BASE_URL || "https://";

    console.log(ANDROID_SIMULATOR_BASE_URL, "android");
    console.log(IOS_SIMULATOR_BASE_URL, "ios");

    if (typeof __DEV__ !== "undefined" && __DEV__) {

        if (typeof Platform !== "undefined" && Platform.OS === "ios") {
            // A physical device cannot reach the Mac on 127.0.0.1, it needs the LAN IP.
            return Device.isDevice ? DEVELOPMENT_BASE_URL : IOS_SIMULATOR_BASE_URL;
        }
        if (typeof Platform !== "undefined" && Platform.OS === "android") {
            return DEVELOPMENT_BASE_URL; // because it will default to ANDROID_SIMULATOR_BASE_URL is not in environment
        }
        return DEVELOPMENT_BASE_URL;
    }

    return PRODUCTION_BASE_URL;
};

export const apiBaseURL = getApiBaseURL();


export default getApiBaseURL;
