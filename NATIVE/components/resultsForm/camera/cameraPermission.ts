export interface CameraPermissionRecovery {
    action: "request" | "settings";
    message: string;
    buttonLabel: string;
}

export function getCameraPermissionRecovery(
    canRequestPermission: boolean,
): CameraPermissionRecovery {
    if (canRequestPermission) {
        return {
            action: "request",
            message: "We need camera permission to capture the results form",
            buttonLabel: "Grant Permission",
        };
    }

    return {
        action: "settings",
        message:
            "Camera access is turned off. Enable it in Settings to capture the results form.",
        buttonLabel: "Open Settings",
    };
}
