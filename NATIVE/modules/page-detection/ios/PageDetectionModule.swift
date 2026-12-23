import ExpoModulesCore

public class PageDetectionModule: Module {
  public func definition() -> ModuleDefinition {
    Name("PageDetection")

    Function("detect") { (image: Uint8Array, width: Int, height: Int) throws -> [Double] in
      guard width > 0, height > 0, image.byteLength >= width * height else {
        throw ImageTooSmallException()
      }
      var values = [Double](repeating: 0, count: Int(PAGE_DETECTION_VALUES))
      detect_page(
        image.rawPointer.assumingMemoryBound(to: UInt8.self),
        Int32(width),
        Int32(height),
        &values
      )
      return values
    }
  }
}

internal final class ImageTooSmallException: Exception, @unchecked Sendable {
  override var reason: String {
    "The image has fewer pixels than its width and height need"
  }
}
