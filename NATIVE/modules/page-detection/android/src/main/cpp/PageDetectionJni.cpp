#include <jni.h>

#include "PageDetection.h"

/** Returns null when detection failed. */
extern "C" JNIEXPORT jdoubleArray JNICALL
Java_expo_modules_pagedetection_PageDetectionModule_detectPage(
    JNIEnv *env, jobject, jobject image, jint width, jint height) {
  const auto *pixels =
      static_cast<const uint8_t *>(env->GetDirectBufferAddress(image));
  const jlong length = env->GetDirectBufferCapacity(image);
  double values[PAGE_DETECTION_VALUES];
  if (!detect_page(pixels, length, width, height, values)) return nullptr;

  jdoubleArray result = env->NewDoubleArray(PAGE_DETECTION_VALUES);
  if (result) {
    env->SetDoubleArrayRegion(result, 0, PAGE_DETECTION_VALUES, values);
  }
  return result;
}
