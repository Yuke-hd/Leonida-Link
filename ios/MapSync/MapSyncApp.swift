import AVFoundation
import PhotosUI
import SwiftUI
import VisionKit

@main
struct MapSyncApp: App {
    var body: some Scene {
        WindowGroup { ContentView().preferredColorScheme(.dark) }
    }
}

struct ContentView: View {
    @AppStorage("pairedReceiver") private var receiver = ""
    @State private var address = ""
    @State private var showingCamera = false
    @State private var showingLiveMap = false
    @State private var showingPairing = false
    @State private var showingScanner = false
    @State private var scannedAddress: String?
    @State private var scannerHint = ""
    @State private var libraryPhoto: PhotosPickerItem?
    @State private var photo: UIImage?
    @State private var cursor: CGPoint?
    @State private var busy = false
    @State private var pairingBusy = false
    @State private var status = ""
    @State private var pairingStatus = ""
    @State private var failure = false

    // Leonida sunset palette: neon pink, sunset orange and gold on a night-purple sky.
    private let neon = Color(red: 1.0, green: 0.24, blue: 0.55)
    private let orange = Color(red: 1.0, green: 0.54, blue: 0.24)
    private let gold = Color(red: 1.0, green: 0.82, blue: 0.40)
    private let background = Color(red: 0.07, green: 0.035, blue: 0.12)
    private let card = Color(red: 0.15, green: 0.07, blue: 0.22)
    private var sunset: LinearGradient {
        LinearGradient(colors: [neon, orange, gold], startPoint: .leading, endPoint: .trailing)
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 22) {
                    Button {
                        address = receiver
                        pairingStatus = ""
                        showingPairing = true
                    } label: {
                        Label(receiver.isEmpty ? "连接电脑" : "管理电脑配对",
                              systemImage: receiver.isEmpty ? "desktopcomputer" : "link")
                            .font(.subheadline.weight(.semibold))
                    }
                    .disabled(busy)

                    if let photo {
                        Text("点一下游戏光标中心")
                            .font(.title2.bold())
                        Text("点选后会立即发送到电脑。")
                            .foregroundStyle(.secondary)
                        photoPreview(photo)
                    } else {
                        VStack(alignment: .leading, spacing: 12) {
                            Image(systemName: "scope")
                                .font(.system(size: 42, weight: .light))
                                .foregroundStyle(sunset)
                                .accessibilityHidden(true)
                            Text("拍摄游戏地图").font(.title2.weight(.heavy).italic())
                                .foregroundStyle(gold)
                            Text("打开 GTA VI 的 2D 地图，把圆形光标移到目标位置。拍摄时保留光标周围的道路和地标。")
                                .foregroundStyle(.secondary)
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(24)
                        .background(card, in: RoundedRectangle(cornerRadius: 22))
                        .overlay(alignment: .top) {
                            sunset.frame(height: 3)
                                .clipShape(UnevenRoundedRectangle(topLeadingRadius: 22, topTrailingRadius: 22))
                        }
                        .shadow(color: neon.opacity(0.25), radius: 18, y: 8)
                    }

                    if !status.isEmpty {
                        HStack(spacing: 10) {
                            if busy { ProgressView() }
                            Text(status).foregroundStyle(failure ? orange : gold)
                        }
                        .accessibilityElement(children: .combine)
                    }

                    Button {
                        if receiver.isEmpty {
                            showingPairing = true
                        } else {
                            openCamera(live: true)
                        }
                    } label: {
                        Label("实时扫描地图", systemImage: "viewfinder")
                            .frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.borderedProminent)
                    .controlSize(.large)
                    .disabled(busy)

                    Button {
                        if receiver.isEmpty {
                            showingPairing = true
                        } else {
                            openCamera(live: false)
                        }
                    } label: {
                        Label(photo == nil ? "拍照后点选光标" : "重新拍摄", systemImage: "camera")
                            .frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.bordered)
                    .controlSize(.large)
                    .disabled(busy)

                    PhotosPicker(selection: $libraryPhoto, matching: .images) {
                        Label("从相册选图", systemImage: "photo").frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.bordered)
                    .controlSize(.large)
                    .disabled(busy)
                }
                .padding(22)
            }
            .background {
                ZStack(alignment: .top) {
                    background
                    RadialGradient(colors: [neon.opacity(0.35), .clear], center: .top, startRadius: 0, endRadius: 420)
                        .frame(height: 520)
                }
                .ignoresSafeArea()
            }
            .navigationTitle("Leonida Link")
            .sheet(isPresented: $showingPairing) { pairingSheet }
            .fullScreenCover(isPresented: $showingLiveMap) {
                if let pairing = try? Pairing(receiver) {
                    LiveMapScan(pairing: pairing) {
                        setStatus("已定位。在电脑上查看 GTABase 地图。")
                    }
                }
            }
            .fullScreenCover(isPresented: $showingCamera) {
                Camera { image in
                    showingCamera = false
                    if let image { setPhoto(image) }
                }
                .ignoresSafeArea()
            }
            .task(id: libraryPhoto) {
                guard let item = libraryPhoto else { return }
                if let data = try? await item.loadTransferable(type: Data.self),
                   let image = UIImage(data: data), !Task.isCancelled {
                    setPhoto(image)
                } else if !Task.isCancelled {
                    setStatus("无法打开这张照片。", failure: true)
                }
                if !Task.isCancelled { libraryPhoto = nil }
            }
        }
        .tint(neon)
    }

    private var pairingSheet: some View {
        NavigationStack {
            Form {
                Section {
                    Button("扫描电脑上的配对码", systemImage: "qrcode.viewfinder") {
                        openScanner()
                    }
                    .disabled(pairingBusy)
                    TextField("粘贴电脑显示的配对地址", text: $address)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .keyboardType(.URL)
                    Button("连接") { Task { await connect(address) } }
                        .disabled(address.isEmpty || pairingBusy)
                } footer: {
                    Text("请让 iPhone 和电脑使用同一个 Wi-Fi。电脑接收器重启后，请使用新的配对码。")
                }
                if pairingBusy { ProgressView("正在连接电脑…") }
                if !pairingStatus.isEmpty { Text(pairingStatus).foregroundStyle(.orange) }
            }
            .navigationTitle("电脑配对")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("关闭") { showingPairing = false }
                }
            }
            .fullScreenCover(isPresented: $showingScanner, onDismiss: connectScannedAddress) { scanner }
        }
    }

    private var scanner: some View {
        NavigationStack {
            PairingScanner(scanned: { code in
                scannedAddress = code
                showingScanner = false
            }, invalidCode: {
                scannerHint = "这个二维码不含配对地址。请对准电脑接收页上的二维码。"
            }, unavailable: {
                showingScanner = false
                pairingStatus = "扫码相机暂时不可用。可以在电脑接收页复制配对地址，再粘贴到这里。"
            })
            .ignoresSafeArea(edges: .bottom)
            .overlay(alignment: .bottom) {
                Text(scannerHint)
                    .font(.callout)
                    .padding(12)
                    .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 12))
                    .padding()
                    .allowsHitTesting(false)
            }
            .navigationTitle("扫描配对码")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("取消") { showingScanner = false }
                }
            }
        }
    }

    private func openCamera(live: Bool) {
        Task {
            guard UIImagePickerController.isSourceTypeAvailable(.camera) else {
                setStatus("此设备没有可用相机。", failure: true)
                return
            }
            guard await AVCaptureDevice.requestAccess(for: .video) else {
                setStatus("请在 iPhone 设置中允许相机访问。", failure: true)
                return
            }
            if live {
                showingLiveMap = true
            } else {
                showingCamera = true
            }
        }
    }

    private func openScanner() {
        Task {
            guard DataScannerViewController.isSupported else {
                pairingStatus = "此设备无法实时扫码，请粘贴电脑显示的配对地址。"
                return
            }
            guard await AVCaptureDevice.requestAccess(for: .video) else {
                pairingStatus = "请在 iPhone 设置中允许相机访问，或粘贴配对地址。"
                return
            }
            guard DataScannerViewController.isAvailable else {
                pairingStatus = "扫码相机暂时不可用，请粘贴电脑显示的配对地址。"
                return
            }
            scannerHint = "对准电脑接收页的二维码，会自动识别。"
            showingScanner = true
        }
    }

    private func connectScannedAddress() {
        guard let code = scannedAddress else { return }
        scannedAddress = nil
        address = code
        Task { await connect(code) }
    }

    private func connect(_ code: String) async {
        guard !pairingBusy else { return }
        pairingBusy = true
        pairingStatus = ""
        defer { pairingBusy = false }
        do {
            let pairing = try Pairing(code)
            try await pairing.verify()
            receiver = code
            showingPairing = false
            setStatus("电脑已连接。")
            if let cursor, photo != nil { await submit(cursor) }
        } catch let error as URLError {
            if error.code == .appTransportSecurityRequiresSecureConnection {
                pairingStatus = "iPhone 拒绝了这个本地连接。请使用电脑接收页显示的局域网配对地址。"
            } else {
                pairingStatus = "已读取配对地址，但无法连接电脑。请确认两台设备在同一个 Wi-Fi，接收器在线，并允许本地网络访问。"
            }
        } catch {
            pairingStatus = error.localizedDescription
        }
    }

    private func setPhoto(_ image: UIImage) {
        let scale = min(1, 1600 / max(image.size.width, image.size.height))
        let size = CGSize(width: image.size.width * scale, height: image.size.height * scale)
        let format = UIGraphicsImageRendererFormat()
        format.scale = 1
        format.opaque = true
        photo = UIGraphicsImageRenderer(size: size, format: format).image { _ in
            image.draw(in: CGRect(origin: .zero, size: size))
        }
        cursor = nil
        setStatus("")
    }

    private func photoPreview(_ photo: UIImage) -> some View {
        let aspect = photo.size.width / photo.size.height
        return GeometryReader { geometry in
            Image(uiImage: photo)
                .resizable()
                .overlay(alignment: .topLeading) {
                    if let cursor {
                        Circle()
                            .strokeBorder(neon, lineWidth: 2)
                            .frame(width: 22, height: 22)
                            .shadow(color: .black, radius: 2)
                            .position(x: cursor.x * geometry.size.width, y: cursor.y * geometry.size.height)
                            .allowsHitTesting(false)
                    }
                }
                .contentShape(Rectangle())
                .onTapGesture { point in
                    guard !busy else { return }
                    let target = CGPoint(x: point.x / geometry.size.width, y: point.y / geometry.size.height)
                    cursor = target
                    if receiver.isEmpty {
                        showingPairing = true
                    } else {
                        Task { await submit(target) }
                    }
                }
                .accessibilityLabel("游戏地图照片")
                .accessibilityHint("在照片上点选游戏光标中心")
        }
        .aspectRatio(aspect, contentMode: .fit)
        .clipShape(RoundedRectangle(cornerRadius: 14))
    }

    private func submit(_ cursor: CGPoint) async {
        guard !busy, let data = photo?.jpegData(compressionQuality: 0.88) else { return }
        busy = true
        setStatus("电脑正在识别地图…")
        defer { busy = false }
        do {
            let pairing = try Pairing(receiver)
            let result = try await pairing.locate(data, cursor: cursor)
            if result.status == "matched" {
                setStatus("已定位。在电脑上查看 GTABase 地图。")
            } else {
                setStatus(result.message ?? "无法定位，请重拍。", failure: true)
            }
        } catch {
            setStatus(error.localizedDescription, failure: true)
        }
    }

    private func setStatus(_ text: String, failure: Bool = false) {
        status = text
        self.failure = failure
    }

}
