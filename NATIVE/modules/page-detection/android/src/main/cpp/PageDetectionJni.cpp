#include <jni.h>

#include "PageDetection.h"

extern "C" JNIEXPORT jdoubleArray JNICALL
Java_expo_modules_pagedetection_PageDetectionModule_detectPage(
    JNIEnv *env, jobject, jobject image, jint width, jint height) {
  const auto *pixels =
      static_cast<const uint8_t *>(env->GetDirectBufferAddress(image));
  double values[PAGE_DETECTION_VALUES] = {};
  if (pixels) detect_page(pixels, width, height, values);

  jdoubleArray result = env->NewDoubleArray(PAGE_DETECTION_VALUES);
  if (result) {
    env->SetDoubleArrayRegion(result, 0, PAGE_DETECTION_VALUES, values);
  }
  return result;
}
