import Foundation

struct Job: Decodable, Identifiable {
    let job_id: String
    let status: String
    let title: String?
    let created_at: String?
    var id: String { job_id }
}

struct Clip: Decodable, Identifiable {
    let clip_id: String
    let title: String?
    let streamer: String?
    let duration: Double?
    let score: Double?
    let approval_status: String?
    let rights_confirmed: Bool?
    var id: String { clip_id }
}

struct JobsPayload: Decodable { let jobs: [Job] }
struct ClipsPayload: Decodable { let clips: [Clip] }
struct UploadedMedia: Decodable { let media_id: String }

enum APIError: LocalizedError {
    case invalidURL, invalidResponse, server(String)
    var errorDescription: String? {
        switch self {
        case .invalidURL: return "Backend-Adresse ist ungültig."
        case .invalidResponse: return "Ungültige Antwort vom PC."
        case .server(let message): return message
        }
    }
}

final class APIClient {
    private let baseURL: URL
    private let token: String
    private let session: URLSession

    init(baseURL: String, token: String) throws {
        guard let url = URL(string: baseURL.trimmingCharacters(in: CharacterSet(charactersIn: "/"))),
              url.scheme == "https" || url.host == "127.0.0.1" || url.host == "localhost" else {
            throw APIError.invalidURL
        }
        self.baseURL = url
        self.token = token
        let config = URLSessionConfiguration.default
        config.timeoutIntervalForRequest = 60
        self.session = URLSession(configuration: config)
    }

    private func request(path: String, method: String = "GET", body: Data? = nil, contentType: String? = nil) -> URLRequest {
        var request = URLRequest(url: baseURL.appending(path: path))
        request.httpMethod = method
        request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        request.httpBody = body
        if let contentType { request.setValue(contentType, forHTTPHeaderField: "Content-Type") }
        return request
    }

    private func decode<T: Decodable>(_ data: Data, response: URLResponse, as type: T.Type) throws -> T {
        guard let http = response as? HTTPURLResponse else { throw APIError.invalidResponse }
        guard (200..<300).contains(http.statusCode) else {
            let payload = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any]
            throw APIError.server(payload?["detail"] as? String ?? "PC-Backend meldet HTTP \(http.statusCode).")
        }
        return try JSONDecoder().decode(T.self, from: data)
    }

    private func send<T: Decodable>(_ request: URLRequest, as type: T.Type) async throws -> T {
        let (data, response) = try await session.data(for: request)
        return try decode(data, response: response, as: type)
    }

    func jobs() async throws -> [Job] {
        let payload = try await send(request(path: "jobs"), as: JobsPayload.self)
        return payload.jobs
    }

    func clips() async throws -> [Clip] {
        let payload = try await send(request(path: "clips"), as: ClipsPayload.self)
        return payload.clips
    }

    func uploadAndStart(videoURL: URL, title: String, topic: String) async throws {
        let boundary = "Boundary-\(UUID().uuidString)"
        let multipartURL = FileManager.default.temporaryDirectory
            .appendingPathComponent("autoclipper-\(UUID().uuidString).multipart")
        let filename = videoURL.lastPathComponent.replacingOccurrences(of: "\"", with: "")
        let mime = videoURL.pathExtension.lowercased() == "mov" ? "video/quicktime" : "video/mp4"
        FileManager.default.createFile(atPath: multipartURL.path, contents: nil)
        defer { try? FileManager.default.removeItem(at: multipartURL) }

        let output = try FileHandle(forWritingTo: multipartURL)
        let input = try FileHandle(forReadingFrom: videoURL)
        defer { try? output.close(); try? input.close() }
        let header = "--\(boundary)\r\nContent-Disposition: form-data; name=\"file\"; filename=\"\(filename)\"\r\nContent-Type: \(mime)\r\n\r\n"
        try output.write(contentsOf: Data(header.utf8))
        while let chunk = try input.read(upToCount: 1024 * 1024), !chunk.isEmpty {
            try output.write(contentsOf: chunk)
        }
        try output.write(contentsOf: Data("\r\n--\(boundary)--\r\n".utf8))
        try output.close()

        let uploadRequest = request(path: "media/upload", method: "POST", contentType: "multipart/form-data; boundary=\(boundary)")
        let (data, response) = try await session.upload(for: uploadRequest, fromFile: multipartURL)
        let uploaded = try decode(data, response: response, as: UploadedMedia.self)
        let payload: [String: Any] = ["media_id": uploaded.media_id, "title": title, "topic": topic, "threshold": 0.62]
        let json = try JSONSerialization.data(withJSONObject: payload)
        _ = try await send(request(path: "jobs", method: "POST", body: json, contentType: "application/json"), as: Job.self)
    }

    func approve(_ clip: Clip, rightsConfirmed: Bool) async throws {
        let payload: [String: Bool] = ["approved": true, "rights_confirmed": rightsConfirmed]
        let body = try JSONSerialization.data(withJSONObject: payload)
        let request = self.request(path: "clips/\(clip.clip_id)/approval", method: "POST", body: body, contentType: "application/json")
        struct Result: Decodable { let clip_id: String }
        _ = try await send(request, as: Result.self)
    }
}
