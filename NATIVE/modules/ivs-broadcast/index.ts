import type {Ref} from "react";
import type {ViewProps} from "react-native";
import {requireNativeView} from "expo";

export type BroadcastState = "invalid" | "disconnected" | "connecting" | "connected" | "error";

export type BroadcastStateEvent = {state: BroadcastState; message?: string};

export type IvsBroadcastViewRef = {
    start(ingestUrl: string, streamKey: string): Promise<void>;
    stop(): Promise<void>;
};

type Props = ViewProps & {
    ref?: Ref<IvsBroadcastViewRef>;
    onStateChange?: (event: {nativeEvent: BroadcastStateEvent}) => void;
};

// Back camera preview that publishes to an Amazon IVS channel over RTMPS.
export const IvsBroadcastView = requireNativeView<Props>("IvsBroadcast");
