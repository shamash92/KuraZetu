cmake_minimum_required(VERSION 3.13)
project(pagedetection CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

add_library(pagedetection SHARED
  ../cpp/PageDetection.cpp
  src/main/cpp/PageDetectionJni.cpp
)
target_include_directories(pagedetection PRIVATE ../cpp)
# The detector is far too slow unoptimised, so development builds match.
target_compile_options(pagedetection PRIVATE -O2 -fvisibility=hidden)
target_link_options(pagedetection PRIVATE -Wl,--gc-sections)
