import AVFoundation
import CoreImage
import ImageIO
import SwiftUI

struct LiveMapScan: View {
    let pairing: Pairing
    let matched: () -> Void
    @Environment(\.dismiss) private var dismiss
    @State private var upload: Task<Void, Never>?
    @State private var message = "把游戏 2D 地图和圆形光标拍进画面。"
    @State private var stopped = false

    var body: some View {
        LiveMapCamera(frame: locateFrame, unavailable: cameraUnavailable)
        .accessibilityHidden(true)
        .ignoresSafeArea()
        .background(.black)
        .overlay(alignment: .topTrailing) {
            Button("关闭", systemImage: "xmark") { dismiss() }
                .buttonStyle(.borderedProminent)
                .tint(.black.opacity(0.65))
                .padding()
        }
        .overlay(alignment: .bottom) {
            VStack(spacing: 10) {
                Text(message).multilineTextAlignment(.center)
                if upload != nil { ProgressView() }
            }
            .padding(14)
            .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 14))
            .padding()
        }
        .onDisappear {
            stopped = true
            upload?.cancel()
        }
    }

    private func locateFrame(_ frame: Data, cursor: CGPoint) {
        guard !stopped, upload == nil else { return }
        message = "已识别游戏光标，正在定位…"
        upload = Task {
            defer { upload = nil }
            do {
                let result = try await pairing.locate(frame, cursor: cursor)
                guard !Task.isCancelled else { return }
                if result.status == "matched" {
                    stopped = true
                    matched()
                    dismiss()
                } else {
                    message = "已找到光标，但无法确定地图位置。请缩小 2D 地图，让附近的路口或海岸线入镜。"
                }
            } catch {
                guard !Task.isCancelled else { return }
                stopped = true
                message = error.localizedDescription
            }
        }
    }

    private func cameraUnavailable() {
        stopped = true
        message = "相机暂不可用。关闭实时扫描后重新打开，或从相册选图。"
    }
}

private struct LiveMapCamera: UIViewControllerRepresentable {
    let frame: (Data, CGPoint) -> Void
    let unavailable: () -> Void

    func makeUIViewController(context: Context) -> Controller {
        Controller(frame: frame, unavailable: unavailable)
    }

    func updateUIViewController(_ controller: Controller, context: Context) {}

    final class Controller: UIViewController {
        private let source: FrameSource

        init(frame: @escaping (Data, CGPoint) -> Void, unavailable: @escaping () -> Void) {
            source = FrameSource(frame: frame, unavailable: unavailable)
            super.init(nibName: nil, bundle: nil)
        }

        @available(*, unavailable)
        required init?(coder: NSCoder) { fatalError() }

        override func loadView() {
            let preview = PreviewView()
            preview.previewLayer.session = source.session
            preview.previewLayer.videoGravity = .resizeAspect
            view = preview
        }

        override func viewDidAppear(_ animated: Bool) {
            super.viewDidAppear(animated)
            source.start { [weak self] in self?.updateRotation() }
        }

        override func viewDidLayoutSubviews() {
            super.viewDidLayoutSubviews()
            updateRotation()
        }

        override func viewWillDisappear(_ animated: Bool) {
            source.stop()
            super.viewWillDisappear(animated)
        }

        private func updateRotation() {
            guard let preview = view as? PreviewView,
                  let orientation = view.window?.windowScene?.interfaceOrientation else { return }
            let angle: CGFloat
            switch orientation {
            case .landscapeRight: angle = 0
            case .landscapeLeft: angle = 180
            case .portraitUpsideDown: angle = 270
            default: angle = 90
            }
            if let connection = preview.previewLayer.connection, connection.isVideoRotationAngleSupported(angle) {
                connection.videoRotationAngle = angle
            }
            source.rotateOutput(to: angle)
        }
    }

    private final class PreviewView: UIView {
        override class var layerClass: AnyClass { AVCaptureVideoPreviewLayer.self }
        var previewLayer: AVCaptureVideoPreviewLayer { layer as! AVCaptureVideoPreviewLayer }
    }

    private final class FrameSource: NSObject, AVCaptureVideoDataOutputSampleBufferDelegate {
        let session = AVCaptureSession()
        private let output = AVCaptureVideoDataOutput()
        private let queue = DispatchQueue(label: "GTA map video capture")
        private let context = CIContext(options: [.cacheIntermediates: false])
        private let colorSpace = CGColorSpaceCreateDeviceRGB()
        private let frame: (Data, CGPoint) -> Void
        private let unavailable: () -> Void
        private var configured = false
        private var nextSample = 0.0
        private var nextUpload = 0.0
        private var previousCursor: CGPoint?

        init(frame: @escaping (Data, CGPoint) -> Void, unavailable: @escaping () -> Void) {
            self.frame = frame
            self.unavailable = unavailable
        }

        func start(ready: @escaping () -> Void) {
            queue.async {
                if !self.configured {
                    self.configured = self.configure()
                }
                guard self.configured else {
                    DispatchQueue.main.async(execute: self.unavailable)
                    return
                }
                guard !self.session.isRunning else { return }
                self.nextSample = ProcessInfo.processInfo.systemUptime + 0.7
                self.nextUpload = self.nextSample
                self.previousCursor = nil
                self.session.startRunning()
                DispatchQueue.main.async(execute: self.session.isRunning ? ready : self.unavailable)
            }
        }

        private func configure() -> Bool {
            guard let device = AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: .back),
                  let input = try? AVCaptureDeviceInput(device: device) else { return false }
            session.beginConfiguration()
            defer { session.commitConfiguration() }
            if session.canSetSessionPreset(.hd1920x1080) {
                session.sessionPreset = .hd1920x1080
            }
            guard session.canAddInput(input) else { return false }
            session.addInput(input)
            guard session.canAddOutput(output) else {
                session.removeInput(input)
                return false
            }
            session.addOutput(output)
            output.alwaysDiscardsLateVideoFrames = true
            output.setSampleBufferDelegate(self, queue: queue)
            return true
        }

        func rotateOutput(to angle: CGFloat) {
            queue.async {
                if let connection = self.output.connection(with: .video),
                   connection.isVideoRotationAngleSupported(angle) {
                    connection.videoRotationAngle = angle
                }
            }
        }

        func stop() {
            queue.async {
                if self.session.isRunning { self.session.stopRunning() }
            }
        }

        func captureOutput(_ output: AVCaptureOutput, didOutput sampleBuffer: CMSampleBuffer,
                           from connection: AVCaptureConnection) {
            let now = ProcessInfo.processInfo.systemUptime
            guard now >= nextSample, let pixels = CMSampleBufferGetImageBuffer(sampleBuffer) else { return }
            nextSample = now + 0.30
            let image = CIImage(cvPixelBuffer: pixels)
            let analysisScale = min(1, 1280 / max(image.extent.width, image.extent.height))
            let analysisImage = image.transformed(by: CGAffineTransform(scaleX: analysisScale, y: analysisScale))
            guard let raster = context.createCGImage(analysisImage, from: analysisImage.extent.integral),
                  let cursor = MapCursorDetector.locate(in: raster) else {
                previousCursor = nil
                return
            }
            let previous = previousCursor
            previousCursor = cursor
            guard now >= nextUpload, let previous,
                  hypot(cursor.x - previous.x, cursor.y - previous.y) < 0.034 else { return }
            nextUpload = now + 1.5
            let scale = min(1, 1600 / max(image.extent.width, image.extent.height))
            let resized = image.transformed(by: CGAffineTransform(scaleX: scale, y: scale))
            let quality = CIImageRepresentationOption(rawValue: kCGImageDestinationLossyCompressionQuality as String)
            guard let data = context.jpegRepresentation(of: resized, colorSpace: colorSpace,
                                                        options: [quality: 0.86]) else { return }
            DispatchQueue.main.async { self.frame(data, cursor) }
        }
    }
}
