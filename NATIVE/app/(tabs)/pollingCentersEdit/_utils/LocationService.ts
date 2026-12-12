import {IPollingCenterFeature, Location} from "../_types/Location";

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
        return "#10B981";
    }
    if (pollingCenter.properties.pin_location_error) {
        return "#EF4444";
    }
    if (
        pollingCenter.properties.pin_location_error === null &&
        !pollingCenter.properties.is_verified
    ) {
        return "#F59E0B";
    }

    return "#9CA3AF";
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
