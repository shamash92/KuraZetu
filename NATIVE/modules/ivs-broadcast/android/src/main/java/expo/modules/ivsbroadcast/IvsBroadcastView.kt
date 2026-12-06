package expo.modules.ivsbroadcast

import android.content.Context
import android.view.ViewGroup
import com.amazonaws.ivs.broadcast.BroadcastConfiguration
import com.amazonaws.ivs.broadcast.BroadcastException
import com.amazonaws.ivs.broadcast.BroadcastSession
import com.amazonaws.ivs.broadcast.Device
import com.amazonaws.ivs.broadcast.ImageDevice
import com.amazonaws.ivs.broadcast.Presets
import expo.modules.kotlin.AppContext
import expo.modules.kotlin.viewevent.EventDispatcher
import expo.modules.kotlin.views.ExpoView

// Shows the back camera and publishes it with the microphone to an IVS
// channel. The session lives as long as the view.
class IvsBroadcastView(context: Context, appContext: AppContext) : ExpoView(context, appContext) {
  override val shouldUseAndroidLayout = true

  private val onStateChange by EventDispatcher()
  private var session: BroadcastSession? = null

  private val listener = object : BroadcastSession.Listener() {
    override fun onStateChanged(state: BroadcastSession.State) {
      onStateChange(mapOf("state" to state.name.lowercase()))
    }

    override fun onError(exception: BroadcastException) {
      onStateChange(mapOf("state" to "error", "message" to (exception.message ?: "")))
    }
  }

  init {
    setBackgroundColor(android.graphics.Color.BLACK)
    try {
      // 720p at up to 2.5 Mbps, lowering itself on a weak network.
      val config = BroadcastConfiguration.with(Presets.Configuration.STANDARD_PORTRAIT) {
        it.video.size = BroadcastConfiguration.Vec2(720f, 1280f)
        it.video.maxBitrate = 2_500_000
        it.video.initialBitrate = 1_500_000
        it.video.minBitrate = 300_000
        it
      }
      val newSession = BroadcastSession(context, listener, config, Presets.Devices.BACK_CAMERA(context))
      session = newSession
      newSession.awaitDeviceChanges { post { attachPreview() } }
    } catch (exception: Exception) {
      onStateChange(mapOf("state" to "error", "message" to (exception.message ?: "")))
    }
  }

  private fun attachPreview() {
    val camera = session?.listAttachedDevices()
      ?.firstOrNull { it.descriptor.type == Device.Descriptor.DeviceType.CAMERA } as? ImageDevice
      ?: return
    val preview = camera.getPreviewView(BroadcastConfiguration.AspectMode.FILL)
    addView(
      preview,
      0,
      ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
    )
  }

  fun start(ingestUrl: String, streamKey: String) {
    val current = session ?: throw IllegalStateException("The camera session is not ready")
    current.start(ingestUrl, streamKey)
  }

  fun stop() {
    session?.stop()
  }

  fun release() {
    session?.stop()
    session?.release()
    session = null
  }
}
