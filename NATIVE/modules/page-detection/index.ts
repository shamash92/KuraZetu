import {requireNativeModule} from "expo";

type PageDetectionModule = {
    /** The values are described in cpp/PageDetection.h. */
    detect(image: Uint8Array, width: number, height: number): Array<number>;
};

export const PageDetection = requireNativeModule<PageDetectionModule>("PageDetection");
