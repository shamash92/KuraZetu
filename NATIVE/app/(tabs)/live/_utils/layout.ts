import {windowHeight} from "@/app/_utils/device/screenDimensions";

// Shared by the Go live button and the Like, Dislike and Share buttons, so
// moving or resizing one moves the other with it.
export const GO_LIVE_SIZE = 56;
// Keeps the Go live button above the floating tab bar on every screen size.
export const GO_LIVE_BOTTOM = windowHeight * 0.13;
// The reaction buttons start this far above the Go live button.
const RAIL_GAP = 20;
export const RAIL_BOTTOM = GO_LIVE_BOTTOM + GO_LIVE_SIZE + RAIL_GAP;
