import * as Location from "expo-location";
import {useCallback, useEffect, useRef, useState} from "react";

import {type DeviceFix, currentFix} from "./deviceFix";

type LocationPermission = "checking" | "granted" | "denied";

/**
 * Locate the phone while a submit screen is open. Asks for location
 * permission if it has not been given. `getFix` reads where the phone is now.
 */
export function useDeviceFix(active: boolean) {
    const [permission, setPermission] = useState<LocationPermission>("checking");
    const fixRef = useRef<DeviceFix | null>(null);
    const [attempt, setAttempt] = useState(0);

    useEffect(() => {
        if (!active) return;
        let cancelled = false;
        let subscription: Location.LocationSubscription | null = null;

        void (async () => {
            const {status} = await Location.requestForegroundPermissionsAsync();
            if (cancelled) return;
            if (status !== "granted") {
                setPermission("denied");
                return;
            }
            setPermission("granted");
            fixRef.current = null;
            const watch = await Location.watchPositionAsync(
                {accuracy: Location.Accuracy.Highest, distanceInterval: 0},
                ({coords}) => {
                    if (coords.accuracy === null) return;
                    fixRef.current = currentFix(fixRef.current, {
                        latitude: coords.latitude,
                        longitude: coords.longitude,
                        accuracy: coords.accuracy,
                    });
                },
            );
            if (cancelled) watch.remove();
            else subscription = watch;
        })();

        return () => {
            cancelled = true;
            subscription?.remove();
        };
    }, [active, attempt]);

    const retry = useCallback(() => setAttempt((n) => n + 1), []);

    const getFix = useCallback(() => fixRef.current, []);

    return {permission, getFix, retry};
}
