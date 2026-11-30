import Foundation

/// Hand-over folder between the share extension and the app (WORK_PLAN 25, variant B).
/// Compiled into both targets. The extension only picks a recipient and copies what was
/// shared into App Group/share-inbox/<id>/ with a manifest written last; the app sends it
/// (photo downscale, video encode, queue, resume — the same paths as in a chat) the next
/// time it is active and connected, then deletes the folder. Nothing here leaves the phone
/// until the app sends it.
enum ShareInbox {
    static let group = "group.com.avk.Nevod"
    static let folderName = "share-inbox"
    static let manifestName = "manifest.json"
    /// Same hard limit as ChatView's maxFileSizeBytes. Videos are exempt here — the app
    /// re-encodes them first and checks the result.
    static let maxFileBytes = 50 * 1024 * 1024

    struct Item: Codable {
        enum Kind: String, Codable { case image, video, file, text }
        let kind: Kind
        /// File name inside the share's own folder (image/video/file).
        var file: String? = nil
        var mime: String? = nil
        /// Name shown to the recipient (file).
        var name: String? = nil
        /// text / link.
        var text: String? = nil
    }

    struct Manifest: Codable {
        let cellId: String
        let created: Date
        var items: [Item]
    }

    static var root: URL? {
        FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: group)?
            .appendingPathComponent(folderName, isDirectory: true)
    }

    /// The saved contacts the app writes for its extensions (SharedContactNames in the app).
    struct ContactName: Codable, Identifiable {
        let cellId: String
        let alias: String
        var id: String { cellId }
    }

    static func contactNames() -> [ContactName] {
        guard let dir = FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: group),
              let data = try? Data(contentsOf: dir.appendingPathComponent("nevod-contact-names.json")),
              let list = try? JSONDecoder().decode([ContactName].self, from: data) else { return [] }
        return list
    }

    static func writeManifest(_ m: Manifest, in folder: URL) throws {
        let data = try JSONEncoder().encode(m)
        try data.write(to: folder.appendingPathComponent(manifestName),
                       options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
    }

    static func readManifest(in folder: URL) -> Manifest? {
        guard let data = try? Data(contentsOf: folder.appendingPathComponent(manifestName)) else { return nil }
        return try? JSONDecoder().decode(Manifest.self, from: data)
    }
}
