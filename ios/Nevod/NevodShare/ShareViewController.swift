import UIKit
import SwiftUI
import UniformTypeIdentifiers

/// "Nevod" in the system Share menu (WORK_PLAN 25, variant B). The extension never connects to
/// a node: it shows the saved contacts, copies what was shared into the App Group hand-over
/// folder (ShareInbox) and tells the user it goes out when Nevod is opened. The app does the
/// sending — one connection per identity, and the video encode needs more memory than an
/// extension gets.
final class ShareViewController: UIViewController {
    private let model = ShareModel()

    override func viewDidLoad() {
        super.viewDidLoad()
        model.extensionContext = extensionContext
        let host = UIHostingController(rootView: ShareView(model: model))
        addChild(host)
        host.view.frame = view.bounds
        host.view.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        view.addSubview(host.view)
        host.didMove(toParent: self)
    }
}

@MainActor
final class ShareModel: ObservableObject {
    enum Phase { case pick, preparing, done, failed }

    weak var extensionContext: NSExtensionContext?
    @Published var phase: Phase = .pick
    @Published var skipped: [String] = []
    @Published var savedCount = 0
    let contacts: [ShareInbox.ContactName] = ShareInbox.contactNames()
        .sorted { $0.alias.localizedCaseInsensitiveCompare($1.alias) == .orderedAscending }

    func cancel() {
        extensionContext?.cancelRequest(withError: NSError(domain: "NevodShare", code: 0))
    }

    func finish() {
        extensionContext?.completeRequest(returningItems: nil)
    }

    func send(to contact: ShareInbox.ContactName) {
        phase = .preparing
        let providers = (extensionContext?.inputItems as? [NSExtensionItem] ?? [])
            .flatMap { $0.attachments ?? [] }
        Task {
            let ok = await Self.save(providers: providers, cellId: contact.cellId) { [weak self] name in
                Task { @MainActor in self?.skipped.append(name) }
            }
            savedCount = ok
            phase = ok > 0 ? .done : .failed
        }
    }

    /// Copies every attachment into a new share folder; the manifest goes in last, so the app
    /// never picks up a half-written share. Returns how many items were saved.
    nonisolated static func save(providers: [NSItemProvider], cellId: String,
                                 onSkip: @escaping (String) -> Void) async -> Int {
        guard let root = ShareInbox.root else { return 0 }
        let stamp = ISO8601DateFormatter().string(from: Date()).replacingOccurrences(of: ":", with: "-")
        let folder = root.appendingPathComponent("\(stamp)-\(UUID().uuidString.prefix(8))", isDirectory: true)
        do { try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true) }
        catch { return 0 }
        var items: [ShareInbox.Item] = []
        for (i, p) in providers.enumerated() {
            if let item = await saveOne(p, index: i, folder: folder, onSkip: onSkip) { items.append(item) }
        }
        guard !items.isEmpty else {
            try? FileManager.default.removeItem(at: folder)
            return 0
        }
        do {
            try ShareInbox.writeManifest(ShareInbox.Manifest(cellId: cellId, created: Date(), items: items),
                                         in: folder)
        } catch {
            try? FileManager.default.removeItem(at: folder)
            return 0
        }
        return items.count
    }

    nonisolated private static func saveOne(_ p: NSItemProvider, index: Int, folder: URL,
                                            onSkip: @escaping (String) -> Void) async -> ShareInbox.Item? {
        if p.hasItemConformingToTypeIdentifier(UTType.movie.identifier) {
            guard let f = await copyFile(p, type: .movie, index: index, folder: folder) else { return nil }
            return ShareInbox.Item(kind: .video, file: f.file, mime: "video/mp4", name: f.name)
        }
        if p.hasItemConformingToTypeIdentifier(UTType.image.identifier) {
            if let f = await copyFile(p, type: .image, index: index, folder: folder) {
                return ShareInbox.Item(kind: .image, file: f.file, mime: "image/jpeg", name: nil)
            }
            // Some apps (Screenshot editor) hand over only an in-memory image.
            if let data = await loadImageData(p) {
                let file = "\(index).png"
                guard (try? data.write(to: folder.appendingPathComponent(file))) != nil else { return nil }
                return ShareInbox.Item(kind: .image, file: file, mime: "image/jpeg", name: nil)
            }
            return nil
        }
        // A web link (not a file on disk) goes as text.
        if p.hasItemConformingToTypeIdentifier(UTType.url.identifier),
           !p.hasItemConformingToTypeIdentifier(UTType.fileURL.identifier),
           let url = await loadItem(p, type: .url) as? URL {
            return ShareInbox.Item(kind: .text, text: url.absoluteString)
        }
        if p.hasItemConformingToTypeIdentifier(UTType.plainText.identifier),
           !p.hasItemConformingToTypeIdentifier(UTType.fileURL.identifier) {
            let any = await loadItem(p, type: .plainText)
            let text = (any as? String) ?? (any as? Data).flatMap { String(data: $0, encoding: .utf8) }
            guard let text, !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return nil }
            return ShareInbox.Item(kind: .text, text: text)
        }
        let type: UTType = p.hasItemConformingToTypeIdentifier(UTType.fileURL.identifier) ? .item : .data
        guard let f = await copyFile(p, type: type, index: index, folder: folder) else { return nil }
        let size = (try? folder.appendingPathComponent(f.file).resourceValues(forKeys: [.fileSizeKey]))?.fileSize ?? 0
        guard size <= ShareInbox.maxFileBytes else {
            try? FileManager.default.removeItem(at: folder.appendingPathComponent(f.file))
            onSkip(f.name)
            return nil
        }
        let ext = (f.name as NSString).pathExtension
        let mime = UTType(filenameExtension: ext)?.preferredMIMEType ?? "application/octet-stream"
        return ShareInbox.Item(kind: .file, file: f.file, mime: mime, name: f.name)
    }

    /// loadFileRepresentation's URL is deleted when its handler returns — copied inside it.
    nonisolated private static func copyFile(_ p: NSItemProvider, type: UTType, index: Int,
                                             folder: URL) async -> (file: String, name: String)? {
        let id = p.registeredTypeIdentifiers.first { UTType($0)?.conforms(to: type) == true } ?? type.identifier
        return await withCheckedContinuation { cont in
            _ = p.loadFileRepresentation(forTypeIdentifier: id) { url, _ in
                guard let url else { cont.resume(returning: nil); return }
                let name = p.suggestedName.map { n in
                    (n as NSString).pathExtension.isEmpty && !url.pathExtension.isEmpty
                        ? "\(n).\(url.pathExtension)" : n
                } ?? url.lastPathComponent
                let ext = url.pathExtension.isEmpty ? "bin" : url.pathExtension
                let file = "\(index).\(ext)"
                do {
                    try FileManager.default.copyItem(at: url, to: folder.appendingPathComponent(file))
                    cont.resume(returning: (file, name))
                } catch {
                    cont.resume(returning: nil)
                }
            }
        }
    }

    nonisolated private static func loadItem(_ p: NSItemProvider, type: UTType) async -> NSSecureCoding? {
        await withCheckedContinuation { cont in
            p.loadItem(forTypeIdentifier: type.identifier, options: nil) { item, _ in cont.resume(returning: item) }
        }
    }

    nonisolated private static func loadImageData(_ p: NSItemProvider) async -> Data? {
        let any = await loadItem(p, type: .image)
        if let img = any as? UIImage { return img.pngData() }
        if let data = any as? Data { return data }
        return nil
    }
}

struct ShareView: View {
    @ObservedObject var model: ShareModel
    @State private var search = ""

    private var filtered: [ShareInbox.ContactName] {
        let q = search.trimmingCharacters(in: .whitespaces)
        return q.isEmpty ? model.contacts : model.contacts.filter { $0.alias.localizedCaseInsensitiveContains(q) }
    }

    var body: some View {
        NavigationStack {
            Group {
                switch model.phase {
                case .pick:
                    if model.contacts.isEmpty {
                        message("Нет контактов", "Добавьте собеседников в Nevod — во вкладке «Контакты».")
                    } else {
                        List(filtered) { c in
                            Button { model.send(to: c) } label: {
                                HStack(spacing: 12) {
                                    Image(systemName: "person.circle.fill").font(.title2).foregroundStyle(.tint)
                                    Text(verbatim: c.alias.isEmpty ? String(c.cellId.prefix(8)) : c.alias)
                                        .foregroundStyle(.primary)
                                }
                            }
                        }
                        .searchable(text: $search)
                    }
                case .preparing:
                    VStack(spacing: 12) {
                        ProgressView()
                        Text("Подготовка…").foregroundStyle(.secondary)
                    }
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                case .done:
                    VStack(spacing: 16) {
                        Image(systemName: "checkmark.circle.fill").font(.system(size: 48)).foregroundStyle(.green)
                        Text("Отправится, когда вы откроете Nevod")
                            .font(.headline).multilineTextAlignment(.center)
                        skippedList
                        Button("Готово") { model.finish() }.buttonStyle(.borderedProminent)
                    }
                    .padding()
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                case .failed:
                    VStack(spacing: 16) {
                        message("Не удалось подготовить отправку", "")
                        skippedList
                        Button("Закрыть") { model.cancel() }
                    }
                }
            }
            .navigationTitle(Text(verbatim: "Nevod"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                if model.phase == .pick {
                    ToolbarItem(placement: .cancellationAction) {
                        Button("Отмена") { model.cancel() }
                    }
                }
            }
        }
    }

    @ViewBuilder private var skippedList: some View {
        if !model.skipped.isEmpty {
            VStack(spacing: 4) {
                Text("Больше 50 МБ — не отправится:").font(.footnote).foregroundStyle(.secondary)
                ForEach(model.skipped, id: \.self) { Text(verbatim: $0).font(.footnote) }
            }
        }
    }

    private func message(_ title: LocalizedStringKey, _ text: LocalizedStringKey) -> some View {
        VStack(spacing: 8) {
            Text(title).font(.headline)
            Text(text).font(.subheadline).foregroundStyle(.secondary).multilineTextAlignment(.center)
        }
        .padding()
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}
