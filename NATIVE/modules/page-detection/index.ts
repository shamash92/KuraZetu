import {requireOptionalNativeModule} from "expo";

type PageDetectionModule = {
    /** The values are described in cpp/PageDetection.h. */
    detect(image: Uint8Array, width: number, height: number): Array<number>;
};

/** Null in an app build made before this module existed. */
export const PageDetection =
    requireOptionalNativeModule<PageDetectionModule>("PageDetection");
