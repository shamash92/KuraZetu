import NetInfo from "@react-native-community/netinfo";
import {QueryClient, focusManager, onlineManager} from "@tanstack/react-query";
import {AppState, Platform} from "react-native";

import {
    defaultQueryOptions,
    isAppStateFocused,
    isNetInfoOnline,
} from "./queryPolicy";

export {HttpError, querySettings, stationQueryKeys} from "./queryPolicy";

export const queryClient = new QueryClient({
    defaultOptions: {
        queries: defaultQueryOptions,
    },
});

let managersReady = false;

/**
 * Wire TanStack Query's focus and connectivity managers to React Native's
 * AppState and NetInfo so polling pauses in the background and pauses offline
 * without enabling iOS's external reachability probe.
 */
export function setupQueryManagers(): void {
    if (managersReady) return;
    managersReady = true;

    NetInfo.configure({reachabilityShouldRun: () => false});
    onlineManager.setEventListener((setOnline) =>
        NetInfo.addEventListener((state) => setOnline(isNetInfoOnline(state))),
    );

    if (Platform.OS !== "web") {
        focusManager.setEventListener((handleFocus) => {
            handleFocus(isAppStateFocused(AppState.currentState));
            const subscription = AppState.addEventListener("change", (status) => {
                handleFocus(isAppStateFocused(status));
            });
            return () => subscription.remove();
        });
    }
}
