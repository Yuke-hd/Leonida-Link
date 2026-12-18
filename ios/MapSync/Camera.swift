import SwiftUI
import UIKit
import VisionKit

struct Camera: UIViewControllerRepresentable {
    let capture: (UIImage?) -> Void

    func makeCoordinator() -> Coordinator { Coordinator(capture: capture) }

    func makeUIViewController(context: Context) -> UIImagePickerController {
        let picker = UIImagePickerController()
        picker.sourceType = .camera
        picker.cameraCaptureMode = .photo
        picker.delegate = context.coordinator
        return picker
    }

    func updateUIViewController(_ controller: UIImagePickerController, context: Context) {}

    final class Coordinator: NSObject, UIImagePickerControllerDelegate, UINavigationControllerDelegate {
        let capture: (UIImage?) -> Void

        init(capture: @escaping (UIImage?) -> Void) { self.capture = capture }

        func imagePickerController(_ picker: UIImagePickerController,
                                   didFinishPickingMediaWithInfo info: [UIImagePickerController.InfoKey: Any]) {
            capture(info[.originalImage] as? UIImage)
        }

        func imagePickerControllerDidCancel(_ picker: UIImagePickerController) { capture(nil) }
    }
}

struct PairingScanner: UIViewControllerRepresentable {
    let scanned: (String) -> Void
    let invalidCode: () -> Void
    let unavailable: () -> Void

    func makeUIViewController(context: Context) -> Controller {
        Controller(scanned: scanned, invalidCode: invalidCode, unavailable: unavailable)
    }

    func updateUIViewController(_ controller: Controller, context: Context) {}

    final class Controller: UIViewController, DataScannerViewControllerDelegate {
        private let scanned: (String) -> Void
        private let invalidCode: () -> Void
        private let unavailable: () -> Void
        private var finished = false
        private let scanner = DataScannerViewController(
            recognizedDataTypes: [.barcode(symbologies: [.qr])],
            qualityLevel: .accurate,
            recognizesMultipleItems: true,
            isHighFrameRateTrackingEnabled: false,
            isPinchToZoomEnabled: true,
            isGuidanceEnabled: true,
            isHighlightingEnabled: true
        )

        init(scanned: @escaping (String) -> Void, invalidCode: @escaping () -> Void,
             unavailable: @escaping () -> Void) {
            self.scanned = scanned
            self.invalidCode = invalidCode
            self.unavailable = unavailable
            super.init(nibName: nil, bundle: nil)
        }

        @available(*, unavailable)
        required init?(coder: NSCoder) { fatalError() }

        override func viewDidLoad() {
            super.viewDidLoad()
            scanner.delegate = self
            addChild(scanner)
            scanner.view.frame = view.bounds
            scanner.view.autoresizingMask = [.flexibleWidth, .flexibleHeight]
            view.addSubview(scanner.view)
            scanner.didMove(toParent: self)
        }

        override func viewDidAppear(_ animated: Bool) {
            super.viewDidAppear(animated)
            do {
                try scanner.startScanning()
            } catch {
                unavailable()
            }
        }

        override func viewWillDisappear(_ animated: Bool) {
            scanner.stopScanning()
            super.viewWillDisappear(animated)
        }

        func dataScanner(_ dataScanner: DataScannerViewController, didAdd addedItems: [RecognizedItem],
                         allItems: [RecognizedItem]) {
            guard !finished else { return }
            for item in addedItems {
                guard case .barcode(let barcode) = item, let code = barcode.payloadStringValue else { continue }
                guard (try? Pairing(code)) != nil else {
                    invalidCode()
                    continue
                }
                finished = true
                dataScanner.stopScanning()
                scanned(code)
                return
            }
        }

        func dataScanner(_ dataScanner: DataScannerViewController,
                         becameUnavailableWithError error: DataScannerViewController.ScanningUnavailable) {
            if !finished { unavailable() }
        }
    }
}
