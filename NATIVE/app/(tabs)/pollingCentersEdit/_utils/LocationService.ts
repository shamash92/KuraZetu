import {IPollingCenterFeature, Location} from "../_types/Location";
import {perk} from "@/app/_utils/colors";

export const updateLocation = (location: Location): Promise<Location> => {
    return new Promise((resolve) => {
        setTimeout(() => {
            resolve({
                ...location,
                lastUpdated: new Date().toISOString().split("T")[0],
            });
        }, 1000);
    });
};

export const getStatusColor = (pollingCenter: IPollingCenterFeature): string => {
    if (pollingCenter.properties.is_verified === true) {
        return perk.greenDeep;
    }
    if (pollingCenter.properties.pin_location_error) {
        return perk.red;
    }
    if (
        pollingCenter.properties.pin_location_error === null &&
        !pollingCenter.properties.is_verified
    ) {
        return perk.copperDeep;
    }

    return perk.mute;
};

export const getStatusText = (location: IPollingCenterFeature): string => {
    if (location.properties.is_verified) {
        return "Verified";
    } else if (location.properties.pin_location_error) {
        return "Error";
    } else if (location.geometry === null) {
        return "Missing";
    }
    return "Unverified";
};

export default {};
