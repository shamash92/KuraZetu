// Runs the app's page detector on one grey image, for the tests.
// Usage: detectPage <width> <height> < pixels
#include <cstdio>
#include <cstdlib>
#include <vector>

#include "../../modules/page-detection/cpp/PageDetection.h"

int main(int argc, char **argv) {
  if (argc != 3) return 1;
  const int width = std::atoi(argv[1]);
  const int height = std::atoi(argv[2]);
  std::vector<uint8_t> image(static_cast<size_t>(width) * height);
  if (std::fread(image.data(), 1, image.size(), stdin) != image.size()) return 1;

  double values[PAGE_DETECTION_VALUES];
  detect_page(image.data(), width, height, values);
  for (double value : values) std::printf("%.17g\n", value);
  return 0;
}
