#include "PageDetection.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <utility>
#include <vector>

namespace {

struct Point {
  int x;
  int y;
};

using Image = std::vector<uint8_t>;
using Outline = std::vector<Point>;

// An edge starts above the high contrast and continues above the low one.
constexpr int kEdgeLow = 50;
constexpr int kEdgeHigh = 150;

// Slopes of 22.5 and 67.5 degree lines, which split edge directions.
constexpr double kTan22 = 0.41421356237309503;
constexpr double kTan67 = 2.414213562373095;

// Keeps every pixel index and product of coordinates within an int.
constexpr int kMaxSide = 4096;

// How far simplifying may move the outline, as a share of its perimeter.
constexpr double kSimplifyRatio = 0.02;

// The eight neighbours of a pixel, clockwise from the right.
constexpr int kStepX[8] = {1, 1, 0, -1, -1, -1, 0, 1};
constexpr int kStepY[8] = {0, 1, 1, 1, 0, -1, -1, -1};

int mirror(int index, int size) {
  if (index < 0) return -index;
  return index >= size ? 2 * size - 2 - index : index;
}

/** 5x5 Gaussian blur, as a horizontal then a vertical 1-4-6-4-1 pass. */
Image blur(const uint8_t *source, int width, int height) {
  std::vector<uint16_t> rows(width * height);
  Image out(width * height);

  for (int y = 0; y < height; y++) {
    const uint8_t *in = source + y * width;
    uint16_t *row = rows.data() + y * width;
    const auto weigh = [in](int a, int b, int x, int c, int d) {
      return in[a] + 4 * in[b] + 6 * in[x] + 4 * in[c] + in[d];
    };
    for (int x = 2; x < width - 2; x++) {
      row[x] = weigh(x - 2, x - 1, x, x + 1, x + 2);
    }
    for (int x : {0, 1, width - 2, width - 1}) {
      row[x] = weigh(mirror(x - 2, width), mirror(x - 1, width), x,
                     mirror(x + 1, width), mirror(x + 2, width));
    }
  }

  for (int y = 0; y < height; y++) {
    const uint16_t *a = rows.data() + mirror(y - 2, height) * width;
    const uint16_t *b = rows.data() + mirror(y - 1, height) * width;
    const uint16_t *middle = rows.data() + y * width;
    const uint16_t *c = rows.data() + mirror(y + 1, height) * width;
    const uint16_t *d = rows.data() + mirror(y + 2, height) * width;
    uint8_t *row = out.data() + y * width;
    for (int x = 0; x < width; x++) {
      row[x] = (a[x] + 4 * b[x] + 6 * middle[x] + 4 * c[x] + d[x] + 128) >> 8;
    }
  }
  return out;
}

/** Canny edges as a 0/1 mask. */
Image findEdges(const Image &source, int width, int height) {
  // One pixel of zero padding, so no neighbour lookup needs a bounds check.
  const int stride = width + 2;
  const int size = stride * (height + 2);
  std::vector<int16_t> gradientX(size);
  std::vector<int16_t> gradientY(size);
  std::vector<int16_t> strength(size);

  for (int y = 0; y < height; y++) {
    const uint8_t *above = source.data() + std::max(y - 1, 0) * width;
    const uint8_t *row = source.data() + y * width;
    const uint8_t *below = source.data() + std::min(y + 1, height - 1) * width;
    for (int x = 0; x < width; x++) {
      const int left = std::max(x - 1, 0);
      const int right = std::min(x + 1, width - 1);
      const int gx = above[right] + 2 * row[right] + below[right] -
                     above[left] - 2 * row[left] - below[left];
      const int gy = below[left] + 2 * below[x] + below[right] -
                     above[left] - 2 * above[x] - above[right];
      const int i = (y + 1) * stride + x + 1;
      gradientX[i] = gx;
      gradientY[i] = gy;
      strength[i] = std::abs(gx) + std::abs(gy);
    }
  }

  // Keep only the ridge of each edge: 1 is a weak ridge, 2 a kept edge.
  Image ridge(size);
  std::vector<int> pending;
  for (int y = 1; y <= height; y++) {
    for (int x = 1; x <= width; x++) {
      const int i = y * stride + x;
      const int value = strength[i];
      if (value <= kEdgeLow) continue;
      const int across = std::abs(gradientX[i]);
      const int down = std::abs(gradientY[i]);
      bool isRidge;
      if (down < across * kTan22) {
        isRidge = value > strength[i - 1] && value >= strength[i + 1];
      } else if (down > across * kTan67) {
        isRidge = value > strength[i - stride] && value >= strength[i + stride];
      } else {
        const int lean = (gradientX[i] ^ gradientY[i]) < 0 ? -1 : 1;
        isRidge = value > strength[i - stride - lean] &&
                  value > strength[i + stride + lean];
      }
      if (!isRidge) continue;
      ridge[i] = value > kEdgeHigh ? 2 : 1;
      if (ridge[i] == 2) pending.push_back(i);
    }
  }

  // Weak ridges count only where they touch a kept edge.
  while (!pending.empty()) {
    const int i = pending.back();
    pending.pop_back();
    for (int direction = 0; direction < 8; direction++) {
      const int next = i + kStepY[direction] * stride + kStepX[direction];
      if (ridge[next] == 1) {
        ridge[next] = 2;
        pending.push_back(next);
      }
    }
  }

  Image mask(width * height);
  for (int y = 0; y < height; y++) {
    for (int x = 0; x < width; x++) {
      mask[y * width + x] = ridge[(y + 1) * stride + x + 1] >> 1;
    }
  }
  return mask;
}

/** Grow a 0/1 mask by one pixel in every direction. */
Image grow(const Image &mask, int width, int height) {
  Image rows(mask.size());
  Image out(mask.size());
  for (int y = 0; y < height; y++) {
    for (int x = 0; x < width; x++) {
      const int i = y * width + x;
      rows[i] = mask[i] | (x > 0 ? mask[i - 1] : 0) |
                (x < width - 1 ? mask[i + 1] : 0);
    }
  }
  for (int y = 0; y < height; y++) {
    for (int x = 0; x < width; x++) {
      const int i = y * width + x;
      out[i] = rows[i] | (y > 0 ? rows[i - width] : 0) |
               (y < height - 1 ? rows[i + width] : 0);
    }
  }
  return out;
}

/** Shrink a 0/1 mask by one pixel in every direction. */
Image shrink(Image mask, int width, int height) {
  const auto invert = [](Image &image) {
    for (uint8_t &value : image) value ^= 1;
  };
  invert(mask);
  Image out = grow(mask, width, height);
  invert(out);
  return out;
}

/** The outer outlines of the connected shapes in a 0/1 mask. */
class OutlineTracer {
 public:
  OutlineTracer(const Image &mask, int width, int height)
      : mask_(mask), width_(width), height_(height), seen_(mask.size()) {}

  std::vector<Outline> trace() {
    std::vector<Outline> outlines;
    for (int y = 0; y < height_; y++) {
      for (int x = 0; x < width_; x++) {
        if (!isSet(x, y) || seen_[y * width_ + x]) continue;
        markShape(x, y);
        outlines.push_back(walk(x, y));
      }
    }
    return outlines;
  }

 private:
  bool isSet(int x, int y) const {
    return x >= 0 && y >= 0 && x < width_ && y < height_ &&
           mask_[y * width_ + x] == 1;
  }

  void markShape(int startX, int startY) {
    std::vector<Point> pending = {{startX, startY}};
    seen_[startY * width_ + startX] = 1;
    while (!pending.empty()) {
      const Point point = pending.back();
      pending.pop_back();
      for (int direction = 0; direction < 8; direction++) {
        const int x = point.x + kStepX[direction];
        const int y = point.y + kStepY[direction];
        if (isSet(x, y) && !seen_[y * width_ + x]) {
          seen_[y * width_ + x] = 1;
          pending.push_back({x, y});
        }
      }
    }
  }

  /** Walks the boundary clockwise from the shape's first pixel. */
  Outline walk(int startX, int startY) const {
    Outline outline;
    Point at = {startX, startY};
    int heading = 7;
    for (;;) {
      int turn = 0;
      int direction = 0;
      for (; turn < 8; turn++) {
        direction = (heading + 6 + turn) % 8;
        if (isSet(at.x + kStepX[direction], at.y + kStepY[direction])) break;
      }
      if (turn == 8) return {at};
      const Point next = {at.x + kStepX[direction], at.y + kStepY[direction]};
      // A thin shape can pass its first pixel again midway, so the walk ends
      // only when it is about to repeat its first step.
      if (outline.size() > 1 && at.x == startX && at.y == startY &&
          next.x == outline[1].x && next.y == outline[1].y) {
        return outline;
      }
      outline.push_back(at);
      at = next;
      heading = direction;
    }
  }

  const Image &mask_;
  const int width_;
  const int height_;
  Image seen_;
};

double distanceBetween(Point a, Point b) {
  return std::hypot(b.x - a.x, b.y - a.y);
}

double areaOf(const Outline &outline) {
  int64_t doubled = 0;
  Point previous = outline.back();
  for (const Point &point : outline) {
    doubled += static_cast<int64_t>(previous.x) * point.y -
               static_cast<int64_t>(point.x) * previous.y;
    previous = point;
  }
  return std::abs(static_cast<double>(doubled)) / 2;
}

double perimeterOf(const Outline &outline) {
  double total = 0;
  Point previous = outline.back();
  for (const Point &point : outline) {
    total += distanceBetween(previous, point);
    previous = point;
  }
  return total;
}

/** Drops outline points closer than `tolerance` to a straight side. */
Outline simplify(const Outline &outline, double tolerance) {
  const int count = static_cast<int>(outline.size());
  const auto farthestFrom = [&](int origin) {
    int best = 0;
    double bestDistance = -1;
    for (int i = 0; i < count; i++) {
      const double distance = distanceBetween(outline[origin], outline[i]);
      if (distance > bestDistance) {
        bestDistance = distance;
        best = i;
      }
    }
    return best;
  };

  const int first = farthestFrom(0);
  const int second = farthestFrom(first);
  std::vector<bool> kept(count);
  kept[first] = kept[second] = true;
  std::vector<std::pair<int, int>> pending = {{first, second}, {second, first}};
  while (!pending.empty()) {
    const auto [from, to] = pending.back();
    pending.pop_back();
    const Point start = outline[from];
    const Point end = outline[to];
    const double length = std::max(distanceBetween(start, end), 1.0);
    const int steps = (to - from + count) % count;
    int farthest = -1;
    double farthestDistance = tolerance;
    for (int step = 1; step < steps; step++) {
      const int index = (from + step) % count;
      const Point point = outline[index];
      const double distance = std::abs((end.x - start.x) * (start.y - point.y) -
                                       (start.x - point.x) * (end.y - start.y)) /
                              length;
      if (distance > farthestDistance) {
        farthestDistance = distance;
        farthest = index;
      }
    }
    if (farthest < 0) continue;
    kept[farthest] = true;
    pending.push_back({from, farthest});
    pending.push_back({farthest, to});
  }

  Outline polygon;
  for (int i = 0; i < count; i++) {
    if (kept[i]) polygon.push_back(outline[i]);
  }
  return polygon;
}

/**
 * The outline's extremes along both diagonals, for a page whose outline is
 * too ragged to simplify to four points. Holds for rotations up to 45 degrees.
 */
Outline extremeCorners(const Outline &outline) {
  const auto lowest = [&](int alongX, int alongY) {
    return *std::min_element(
        outline.begin(), outline.end(), [=](const Point &a, const Point &b) {
          return alongX * a.x + alongY * a.y < alongX * b.x + alongY * b.y;
        });
  };
  return {lowest(1, 1), lowest(-1, 1), lowest(-1, -1), lowest(1, -1)};
}

void detect(const uint8_t *image, int width, int height, double *values) {
  // The blur reads two pixels past each side.
  if (width < 4 || height < 4) return;
  values[1] = static_cast<double>(width) * height;

  const Image edges = findEdges(blur(image, width, height), width, height);
  // Broken edge lines enclose no area; thickening joins them into a loop.
  Image thick = grow(grow(edges, width, height), width, height);
  const Image shapes = shrink(std::move(thick), width, height);
  const std::vector<Outline> outlines =
      OutlineTracer(shapes, width, height).trace();
  values[2] = static_cast<double>(outlines.size());

  const Outline *largest = nullptr;
  for (const Outline &outline : outlines) {
    const double area = areaOf(outline);
    if (area > values[0]) {
      values[0] = area;
      largest = &outline;
    }
  }
  if (!largest) return;

  const Outline polygon =
      simplify(*largest, kSimplifyRatio * perimeterOf(*largest));
  values[3] = static_cast<double>(polygon.size());

  int left = width, top = height, right = 0, bottom = 0;
  for (const Point &point : polygon) {
    left = std::min(left, point.x);
    top = std::min(top, point.y);
    right = std::max(right, point.x);
    bottom = std::max(bottom, point.y);
  }
  values[4] = left;
  values[5] = top;
  values[6] = right - left + 1;
  values[7] = bottom - top + 1;

  const Outline corners =
      polygon.size() == 4 ? polygon : extremeCorners(*largest);
  for (int i = 0; i < 4; i++) {
    values[8 + 2 * i] = corners[i].x;
    values[9 + 2 * i] = corners[i].y;
  }
}

}  // namespace

int detect_page(const uint8_t *image, int64_t length, int width, int height,
                double *values) {
  std::fill(values, values + PAGE_DETECTION_VALUES, 0.0);
  if (!image || width < 1 || height < 1 || width > kMaxSide ||
      height > kMaxSide || length < static_cast<int64_t>(width) * height) {
    return 0;
  }
  try {
    detect(image, width, height, values);
    return 1;
  } catch (...) {
    // An exception that reached Kotlin or Swift would close the app.
    return 0;
  }
}
