import Foundation

/// App side of the Share menu (WORK_PLAN 25, variant B): sends what the NevodShare extension
/// left in the App Group hand-over folder (see ShareInbox), through the same paths a chat
/// uses — photo downscaled to 1920 px, video re-encoded, files streamed, text as text.
/// Runs when the app becomes active or (re)connects. Each item is dropped from the manifest
/// right after it becomes a message, so an interrupted import never sends anything twice;
/// whatever is left goes out on the next run.
extension AppStore {
    private static var shareImportRunning = false

    func processShareInbox() {
        guard !Self.shareImportRunning, connectionStatus == "connected",
              let root = ShareInbox.root,
              let folders = try? FileManager.default.contentsOfDirectory(
                at: root, includingPropertiesForKeys: nil, options: [.skipsHiddenFiles]),
              !folders.isEmpty else { return }
        Self.shareImportRunning = true
        Task {
            defer { Self.shareImportRunning = false }
            for folder in folders.sorted(by: { $0.lastPathComponent < $1.lastPathComponent }) {
                // No manifest yet: the extension is still writing (or died) — a folder older
                // than a day without one is debris.
                guard var manifest = ShareInbox.readManifest(in: folder) else {
                    let created = (try? folder.resourceValues(forKeys: [.creationDateKey]))?.creationDate ?? Date()
                    if Date().timeIntervalSince(created) > 86_400 { try? FileManager.default.removeItem(at: folder) }
                    continue
                }
                guard let contact = contacts.first(where: { $0.cellId == manifest.cellId }) else {
                    nlog("shareInbox: recipient \(manifest.cellId.prefix(8)) is no longer a contact — dropped \(manifest.items.count) item(s)")
                    try? FileManager.default.removeItem(at: folder)
                    continue
                }
                nlog("shareInbox: \(manifest.items.count) item(s) to \(manifest.cellId.prefix(8))")
                selectedTab = .chats
                pendingChatCellId = contact.cellId
                while let item = manifest.items.first {
                    guard connectionStatus == "connected" else { return }   // rest goes next time
                    await sendSharedItem(item, folder: folder, to: contact)
                    manifest.items.removeFirst()
                    if let f = item.file { try? FileManager.default.removeItem(at: folder.appendingPathComponent(f)) }
                    try? ShareInbox.writeManifest(manifest, in: folder)
                }
                try? FileManager.default.removeItem(at: folder)
            }
        }
    }

    private func sendSharedItem(_ item: ShareInbox.Item, folder: URL, to contact: Contact) async {
        let url = item.file.map { folder.appendingPathComponent($0) }
        do {
            switch item.kind {
            case .text:
                guard let text = item.text else { return }
                _ = try await send(text: text, to: contact)
            case .image:
                guard let url, let data = try? Data(contentsOf: url),
                      let jpeg = MediaSafety.downscaledJPEG(data: data, maxPixels: 1920, quality: 0.72) else {
                    nlog("shareInbox: image unreadable — skipped"); return
                }
                try await send(mediaData: jpeg, mime: "image/jpeg", name: nil, to: contact)
            case .video:
                guard let url else { return }
                guard let out = await ChatView.compressVideo(url) else {
                    storageAlert = String(localized: "Не удалось сжать видео"); return
                }
                defer { try? FileManager.default.removeItem(at: out.deletingLastPathComponent()) }
                let size = (try? out.resourceValues(forKeys: [.fileSizeKey]))?.fileSize ?? 0
                guard size <= ShareInbox.maxFileBytes else {
                    let s = ByteCountFormatter.string(fromByteCount: Int64(size), countStyle: .file)
                    let m = ByteCountFormatter.string(fromByteCount: Int64(ShareInbox.maxFileBytes), countStyle: .file)
                    storageAlert = String(localized: "\(out.lastPathComponent) (\(s))\n\nМаксимальный размер — \(m).")
                    return
                }
                try await send(fileURL: out, mime: "video/mp4", name: out.lastPathComponent, to: contact)
            case .file:
                guard let url else { return }
                try await send(fileURL: url, mime: item.mime ?? "application/octet-stream",
                               name: item.name ?? url.lastPathComponent, to: contact)
            }
        } catch {
            nlog("shareInbox: send failed kind=\(item.kind.rawValue) error=\(error)")
        }
    }
}
