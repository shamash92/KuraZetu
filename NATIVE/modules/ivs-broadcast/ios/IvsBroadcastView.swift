import AmazonIVSBroadcast
import ExpoModulesCore

// Shows the back camera and publishes it with the microphone to an IVS
// channel. The session lives as long as the view.
class IvsBroadcastView: ExpoView, IVSBroadcastSession.Delegate {
  let onStateChange = EventDispatcher()
  private var session: IVSBroadcastSession?

  required init(appContext: AppContext? = nil) {
    super.init(appContext: appContext)
    clipsToBounds = true
    backgroundColor = .black
    setUpSession()
  }

  deinit {
    session?.stop()
  }

  private func setUpSession() {
    do {
      // 720p at up to 2.5 Mbps, lowering itself on a weak network.
      let config = IVSPresets.configurations().standardPortrait()
      try config.video.setSize(CGSize(width: 720, height: 1280))
      try config.video.setMaxBitrate(2_500_000)
      try config.video.setInitialBitrate(1_500_000)
      try config.video.setMinBitrate(300_000)
      let session = try IVSBroadcastSession(
        configuration: config,
        descriptors: IVSPresets.devices().backCamera(),
        delegate: self
      )
      self.session = session
      session.awaitDeviceChanges { [weak self] in
        DispatchQueue.main.async { self?.attachPreview() }
      }
    } catch {
      onStateChange(["state": "error", "message": error.localizedDescription])
    }
  }

  private func attachPreview() {
    guard
      let session,
      let camera = session.listAttachedDevices().compactMap({ $0 as? IVSImageDevice }).first,
      let preview = try? camera.previewView(with: .fill)
    else { return }
    preview.frame = bounds
    preview.autoresizingMask = [.flexibleWidth, .flexibleHeight]
    insertSubview(preview, at: 0)
  }

  func start(ingestUrl: String, streamKey: String) throws {
    guard let session, let url = URL(string: ingestUrl) else {
      throw Exception(name: "BroadcastUnavailable", description: "The camera session is not ready")
    }
    try session.start(with: url, streamKey: streamKey)
  }

  func stop() {
    session?.stop()
  }

  func broadcastSession(_ session: IVSBroadcastSession, didChange state: IVSBroadcastSession.State) {
    let name: String
    switch state {
    case .connecting: name = "connecting"
    case .connected: name = "connected"
    case .disconnected: name = "disconnected"
    case .error: name = "error"
    default: name = "invalid"
    }
    onStateChange(["state": name])
  }

  func broadcastSession(_ session: IVSBroadcastSession, didEmitError error: Error) {
    onStateChange(["state": "error", "message": error.localizedDescription])
  }
}
