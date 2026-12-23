import {ImageManipulator, SaveFormat} from "expo-image-manipulator";

/** Render from the camera original each time so repeated turns never
 * recompress an earlier JPEG. A zero turn still applies camera orientation
 * before the QR scanner and review screen see the pixels. */
export async function renderPhoto(original: string, degrees: number) {
    const context = ImageManipulator.manipulate(original);
    try {
        if (degrees) context.rotate(degrees);
        const image = await context.renderAsync();
        try {
            return await image.saveAsync({format: SaveFormat.JPEG, compress: 0.95});
        } finally {
            image.release();
        }
    } finally {
        context.release();
    }
}
