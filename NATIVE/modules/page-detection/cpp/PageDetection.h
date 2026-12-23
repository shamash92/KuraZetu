#pragma once

#include <stdint.h>

/** How many numbers detect_page writes. */
#define PAGE_DETECTION_VALUES 16

#ifdef __cplusplus
extern "C" {
#endif

/**
 * Finds the largest outline in a tightly packed grey image.
 *
 * Writes: 0 the outline's area and 1 the image's area, in pixels; 2 how many
 * outlines were found; 3 how many corners the outline simplifies to; 4-7 its
 * box as left, top, width and height; 8-15 its four corners as x, y pairs.
 * The outline's values are zero when there is none, and every value is zero
 * for an image smaller than 4 by 4.
 *
 * Returns 1, or 0 when detection failed: `length` bytes cannot hold the image,
 * a side is not between 1 and 4096, or memory ran out. It never throws.
 */
int detect_page(const uint8_t *image, int64_t length, int width, int height,
                double *values);

#ifdef __cplusplus
}
#endif
