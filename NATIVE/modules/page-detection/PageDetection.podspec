Pod::Spec.new do |s|
  s.name           = 'PageDetection'
  s.version        = '0.1.0'
  s.summary        = 'Finds the edges of a results form in a camera frame'
  s.description    = 'Page edge detection for the results form camera'
  s.author         = ''
  s.homepage       = 'https://github.com/shamash92/KuraZetu'
  s.platforms      = { :ios => '16.4' }
  s.swift_version  = '5.9'
  s.source         = { git: '' }
  s.static_framework = true

  s.dependency 'ExpoModulesCore'

  s.source_files = "ios/**/*.swift", "cpp/**/*.{h,cpp}"
  s.public_header_files = "cpp/PageDetection.h"
  s.pod_target_xcconfig = {
    'DEFINES_MODULE' => 'YES',
    'CLANG_CXX_LANGUAGE_STANDARD' => 'c++17',
    # The detector is far too slow unoptimised, so development builds match.
    'GCC_OPTIMIZATION_LEVEL' => '2',
    'SWIFT_COMPILATION_MODE' => 'wholemodule'
  }
end
