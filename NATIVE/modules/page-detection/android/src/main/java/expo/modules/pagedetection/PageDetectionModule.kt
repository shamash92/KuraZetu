package expo.modules.pagedetection

import expo.modules.kotlin.exception.CodedException
import expo.modules.kotlin.modules.Module
import expo.modules.kotlin.modules.ModuleDefinition
import expo.modules.kotlin.typedarray.Uint8Array
import java.nio.ByteBuffer

class PageDetectionModule : Module() {
  override fun definition() = ModuleDefinition {
    Name("PageDetection")

    Function("detect") { image: Uint8Array, width: Int, height: Int ->
      if (width <= 0 || height <= 0 || image.byteLength < width * height) {
        throw ImageTooSmallException()
      }
      detectPage(image.toDirectBuffer(), width, height)
    }
  }

  private external fun detectPage(image: ByteBuffer, width: Int, height: Int): DoubleArray

  companion object {
    init {
      System.loadLibrary("pagedetection")
    }
  }
}

private class ImageTooSmallException :
  CodedException("The image has fewer pixels than its width and height need")
