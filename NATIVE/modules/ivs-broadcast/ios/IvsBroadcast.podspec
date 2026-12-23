Pod::Spec.new do |s|
  s.name           = 'IvsBroadcast'
  s.version        = '0.1.0'
  s.summary        = 'Camera preview and RTMPS publishing to Amazon IVS'
  s.description    = 'A thin bridge from the app to the Amazon IVS Broadcast SDK'
  s.author         = ''
  s.homepage       = 'https://github.com/shamash92/KuraZetu'
  s.platforms      = { :ios => '16.4' }
  s.swift_version  = '5.9'
  s.source         = { git: '' }
  s.static_framework = true

  s.dependency 'ExpoModulesCore'
  s.dependency 'AmazonIVSBroadcast', '~> 1.38.0'

  s.source_files = "**/*.{h,m,swift}"
  s.pod_target_xcconfig = {
    'DEFINES_MODULE' => 'YES',
    'SWIFT_COMPILATION_MODE' => 'wholemodule'
  }
end
