import CoreGraphics
import Foundation

struct Pairing {
    let address: URL
    let token: String

    init(_ text: String) throws {
        let text = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard var parts = URLComponents(string: text), parts.scheme == "http",
              let host = parts.host, !host.isEmpty, let port = parts.port, (1...65535).contains(port),
              parts.user == nil, parts.password == nil, parts.query == nil,
              parts.path.isEmpty || parts.path == "/",
              let token = parts.fragment,
              token.range(of: "^[A-Za-z0-9_-]{32}$", options: .regularExpression) != nil else {
            throw SyncError.message("配对地址无效。请扫描 App 电脑端的二维码。")
        }
        parts.fragment = nil
        parts.path = "/"
        guard let url = parts.url else { throw SyncError.message("电脑地址无效。") }
        address = url
        self.token = token
    }

    func verify() async throws {
        let _: Result = try await send(path: "api/ping")
    }

    func locate(_ photo: Data, cursor: CGPoint) async throws -> Result {
        try await send(path: "api/locate", photo: photo, cursor: cursor)
    }

    private func send(path: String, photo: Data? = nil, cursor: CGPoint = .zero) async throws -> Result {
        var request = URLRequest(url: address.appendingPathComponent(path),
                                 timeoutInterval: photo == nil ? 10 : 30)
        request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        if let photo {
            request.httpMethod = "POST"
            request.setValue("image/jpeg", forHTTPHeaderField: "Content-Type")
            request.setValue(String(Double(cursor.x)), forHTTPHeaderField: "X-Cursor-X")
            request.setValue(String(Double(cursor.y)), forHTTPHeaderField: "X-Cursor-Y")
            request.httpBody = photo
        }
        let (data, response) = try await URLSession.shared.data(for: request)
        let payload = try? JSONDecoder().decode(Result.self, from: data)
        guard (response as? HTTPURLResponse)?.statusCode == 200, let payload else {
            throw SyncError.message(payload?.error ?? "电脑接收器返回异常。")
        }
        return payload
    }

    struct Result: Decodable {
        let status: String?
        let message: String?
        let error: String?
    }
}

enum SyncError: LocalizedError {
    case message(String)

    var errorDescription: String? {
        switch self {
        case .message(let message): return message
        }
    }
}
