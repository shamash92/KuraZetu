package expo.modules.ivsbroadcast

import expo.modules.kotlin.functions.Queues
import expo.modules.kotlin.modules.Module
import expo.modules.kotlin.modules.ModuleDefinition

class IvsBroadcastModule : Module() {
  override fun definition() = ModuleDefinition {
    Name("IvsBroadcast")

    View(IvsBroadcastView::class) {
      Events("onStateChange")

      AsyncFunction("start") { view: IvsBroadcastView, ingestUrl: String, streamKey: String ->
        view.start(ingestUrl, streamKey)
      }.runOnQueue(Queues.MAIN)

      AsyncFunction("stop") { view: IvsBroadcastView ->
        view.stop()
      }.runOnQueue(Queues.MAIN)

      OnViewDestroys { view: IvsBroadcastView ->
        view.release()
      }
    }
  }
}
