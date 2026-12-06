import ExpoModulesCore

public class IvsBroadcastModule: Module {
  public func definition() -> ModuleDefinition {
    Name("IvsBroadcast")

    View(IvsBroadcastView.self) {
      Events("onStateChange")

      AsyncFunction("start") { (view: IvsBroadcastView, ingestUrl: String, streamKey: String) in
        try view.start(ingestUrl: ingestUrl, streamKey: streamKey)
      }.runOnQueue(.main)

      AsyncFunction("stop") { (view: IvsBroadcastView) in
        view.stop()
      }.runOnQueue(.main)
    }
  }
}
