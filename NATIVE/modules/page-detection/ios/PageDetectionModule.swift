import ExpoModulesCore

public class PageDetectionModule: Module {
  public func definition() -> ModuleDefinition {
    Name("PageDetection")

    Function("detect") { (image: Uint8Array, width: Int, height: Int) throws -> [Double] in
      var values = [Double](repeating: 0, count: Int(PAGE_DETECTION_VALUES))
      let detected = detect_page(
        image.rawPointer.assumingMemoryBound(to: UInt8.self),
        Int64(image.byteLength),
        Int32(clamping: width),
        Int32(clamping: height),
        &values
      )
      guard detected == 1 else {
        throw PageDetectionException()
      }
      return values
    }
  }
}

internal final class PageDetectionException: Exception, @unchecked Sendable {
  override var reason: String {
    "The image does not match its size, or memory ran out"
  }
}
