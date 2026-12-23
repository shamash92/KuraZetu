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
      detectPage(image.toDirectBuffer(), width, height) ?: throw PageDetectionException()
    }
  }

  private external fun detectPage(image: ByteBuffer, width: Int, height: Int): DoubleArray?

  companion object {
    init {
      System.loadLibrary("pagedetection")
    }
  }
}

private class PageDetectionException :
  CodedException("The image does not match its size, or memory ran out")
