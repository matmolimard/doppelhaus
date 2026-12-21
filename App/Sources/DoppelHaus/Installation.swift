import Foundation
import CryptoKit
import AppKit
import SwiftUI

/// Ce que l'app sait installer seule, pour qu'un Mac neuf n'ait rien à faire à la main :
/// Blender (version épinglée : celle sur laquelle le moteur est rodé, empreinte vérifiée) et Claude Code.
enum Sources {
    static let blenderVersion = "5.1.2"
    static let blenderDMG = URL(string: "https://download.blender.org/release/Blender5.1/blender-5.1.2-macos-arm64.dmg")!
    static let blenderSHA256 = "f104ffee2ba6aee32328e5c203b7e4608d8a1745f7bbcf2766f3b9777e8fbe17"
    static let blenderTaille = "335 Mo"
    /// L'installateur officiel de Claude Code. Il n'est pas épinglé (il suit les versions publiées) : on le télécharge
    /// en entier, on vérifie que c'est bien un script, puis on le lance, et on contrôle le résultat.
    static let claudeInstall = URL(string: "https://claude.ai/install.sh")!
}

@MainActor
final class Installateur: ObservableObject {
    @Published var enCours: String?          // ce qui s'installe
    @Published var etape = ""
    @Published var progression: Double?      // 0…1 pendant un téléchargement
    @Published var erreur: String?

    /// Télécharge Blender, vérifie son empreinte, le copie dans `dossier` (~/Applications par défaut).
    func installerBlender(dans dossier: URL? = nil) async -> Bool {
        let fm = FileManager.default
        let cible = (dossier ?? fm.homeDirectoryForCurrentUser.appendingPathComponent("Applications"))
        enCours = "Blender"; erreur = nil; progression = 0
        defer { enCours = nil; progression = nil }
        let tmp = fm.temporaryDirectory.appendingPathComponent("doppelhaus-blender-\(UUID().uuidString.prefix(6))")
        try? fm.createDirectory(at: tmp, withIntermediateDirectories: true)
        defer { try? fm.removeItem(at: tmp) }
        do {
            etape = "Téléchargement de Blender \(Sources.blenderVersion) (\(Sources.blenderTaille))…"
            let dmg = try await Telechargement(source: Sources.blenderDMG) { p in Task { @MainActor in self.progression = p } }.lancer()
            progression = nil
            etape = "Vérification du fichier…"
            let empreinte = try await Task.detached { try Installateur.sha256(dmg) }.value
            guard empreinte == Sources.blenderSHA256 else { throw Echec("le fichier téléchargé ne correspond pas à celui publié par blender.org (empreinte différente) ; réessaie") }
            etape = "Installation dans \(cible.path)…"
            let mnt = tmp.appendingPathComponent("volume")
            try await Installateur.commande("/usr/bin/hdiutil", ["attach", "-nobrowse", "-readonly", "-noverify", "-mountpoint", mnt.path, dmg.path])
            do {
                try fm.createDirectory(at: cible, withIntermediateDirectories: true)
                let app = cible.appendingPathComponent("Blender.app")
                if fm.fileExists(atPath: app.path) { try fm.removeItem(at: app) }
                try await Installateur.commande("/usr/bin/ditto", [mnt.appendingPathComponent("Blender.app").path, app.path])
            } catch {
                try? await Installateur.commande("/usr/bin/hdiutil", ["detach", "-force", mnt.path]); throw error
            }
            try? await Installateur.commande("/usr/bin/hdiutil", ["detach", "-force", mnt.path])
            try? fm.removeItem(at: dmg)
            etape = "Blender \(Sources.blenderVersion) installé."
            return true
        } catch {
            erreur = "Blender n'a pas pu s'installer : \(error.localizedDescription)"
            return false
        }
    }

    /// L'installateur officiel de Claude Code (dans ~/.local/bin, sans mot de passe administrateur).
    func installerClaude() async -> Bool {
        enCours = "Claude Code"; erreur = nil; etape = "Installation de Claude Code…"
        defer { enCours = nil }
        let script = FileManager.default.temporaryDirectory.appendingPathComponent("doppelhaus-claude-install-\(UUID().uuidString).sh")
        defer { try? FileManager.default.removeItem(at: script) }
        do {
            let (donnees, reponse) = try await URLSession.shared.data(from: Sources.claudeInstall)
            guard (reponse as? HTTPURLResponse)?.statusCode == 200, donnees.starts(with: Data("#!".utf8)) else {
                throw Echec("l'installateur téléchargé n'est pas un script (réponse inattendue de claude.ai)")
            }
            try donnees.write(to: script)
            try await Installateur.commande("/bin/bash", [script.path])
            let installe = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent(".local/bin/claude")
            guard FileManager.default.isExecutableFile(atPath: installe.path) else {
                throw Echec("l'installateur s'est terminé, mais \(installe.path) est introuvable")
            }
            try await Installateur.commande(installe.path, ["--version"])
            etape = "Claude Code installé."
            return true
        } catch {
            erreur = "Claude Code n'a pas pu s'installer : \(error.localizedDescription)"
            return false
        }
    }

    /// La connexion à l'abonnement se fait dans Claude Code lui-même (navigateur) : on l'ouvre dans le Terminal.
    static func ouvrirConnexion(claude: URL) {
        let f = FileManager.default.temporaryDirectory.appendingPathComponent("Connexion Claude.command")
        let script = """
        #!/bin/bash
        clear
        echo "Connexion de DoppelHaus à ton compte Claude."
        echo "Claude Code va s'ouvrir : suis les instructions (choisis ton abonnement), puis tape /exit et ferme cette fenêtre."
        echo
        exec \(Installateur.shellQuote(claude.path))
        """
        try? script.write(to: f, atomically: true, encoding: .utf8)
        try? FileManager.default.setAttributes([.posixPermissions: 0o755], ofItemAtPath: f.path)
        NSWorkspace.shared.open(f)
    }

    // MARK: outils

    struct Echec: LocalizedError { let m: String; init(_ m: String) { self.m = m }; var errorDescription: String? { m } }

    /// Un argument sûr pour un script shell : entre apostrophes, les apostrophes du texte échappées.
    nonisolated static func shellQuote(_ s: String) -> String { "'" + s.replacingOccurrences(of: "'", with: "'\\''") + "'" }

    nonisolated static func sha256(_ u: URL) throws -> String {
        let h = try FileHandle(forReadingFrom: u); defer { try? h.close() }
        var s = SHA256()
        while let d = try h.read(upToCount: 8 << 20), !d.isEmpty { s.update(data: d) }
        return s.finalize().map { String(format: "%02x", $0) }.joined()
    }

    @discardableResult
    nonisolated static func commande(_ exe: String, _ args: [String]) async throws -> String {
        // La sortie va dans un fichier, pas dans un tube : un tube plein bloquerait la commande, qui attendrait un lecteur.
        let journal = FileManager.default.temporaryDirectory.appendingPathComponent("doppelhaus-commande-\(UUID().uuidString).log")
        FileManager.default.createFile(atPath: journal.path, contents: nil)
        let h = try FileHandle(forWritingTo: journal)
        defer { try? h.close(); try? FileManager.default.removeItem(at: journal) }
        return try await withCheckedThrowingContinuation { (c: CheckedContinuation<String, Error>) in
            let p = Process(); p.executableURL = URL(fileURLWithPath: exe); p.arguments = args
            p.standardOutput = h; p.standardError = h
            p.terminationHandler = { pr in
                let s = (try? String(contentsOf: journal, encoding: .utf8)) ?? ""
                if pr.terminationStatus == 0 { c.resume(returning: s) }
                else { c.resume(throwing: Echec("\(URL(fileURLWithPath: exe).lastPathComponent) a échoué : " + String(s.suffix(400)))) }
            }
            do { try p.run() } catch { c.resume(throwing: error) }
        }
    }
}

/// Un téléchargement avec progression (URLSession, fichier gardé hors du dossier temporaire du système).
final class Telechargement: NSObject, URLSessionDownloadDelegate, @unchecked Sendable {
    let source: URL
    let progression: (Double) -> Void
    private var suite: CheckedContinuation<URL, Error>?
    init(source: URL, progression: @escaping (Double) -> Void) { self.source = source; self.progression = progression }

    func lancer() async throws -> URL {
        try await withCheckedThrowingContinuation { c in
            suite = c
            let s = URLSession(configuration: .default, delegate: self, delegateQueue: nil)
            s.downloadTask(with: source).resume()
        }
    }
    func urlSession(_ s: URLSession, downloadTask: URLSessionDownloadTask, didWriteData _: Int64, totalBytesWritten t: Int64, totalBytesExpectedToWrite e: Int64) {
        if e > 0 { progression(Double(t) / Double(e)) }
    }
    func urlSession(_ s: URLSession, downloadTask: URLSessionDownloadTask, didFinishDownloadingTo lieu: URL) {
        if let r = downloadTask.response as? HTTPURLResponse, r.statusCode != 200 {
            suite?.resume(throwing: Installateur.Echec("le serveur a répondu \(r.statusCode)")); suite = nil; return
        }
        let garde = FileManager.default.temporaryDirectory.appendingPathComponent("doppelhaus-\(UUID().uuidString).dmg")
        do { try FileManager.default.moveItem(at: lieu, to: garde); suite?.resume(returning: garde) }
        catch { suite?.resume(throwing: error) }
        suite = nil; s.finishTasksAndInvalidate()
    }
    func urlSession(_ s: URLSession, task: URLSessionTask, didCompleteWithError e: Error?) {
        if let e { suite?.resume(throwing: e); suite = nil }
        s.finishTasksAndInvalidate()
    }
}

/// Le panneau « il manque… » avec un bouton par outil : utilisé sur l'accueil et dans les réglages.
struct InstallationVue: View {
    @EnvironmentObject var reglages: Reglages
    @StateObject private var inst = Installateur()

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            if reglages.blender == nil {
                HStack {
                    Text("Blender (le logiciel de 3D, gratuit)")
                    Spacer()
                    Button("Installer (\(Sources.blenderTaille))") { Task { _ = await inst.installerBlender(); reglages.detecter() } }
                        .disabled(inst.enCours != nil)
                }
            }
            if reglages.claude == nil {
                HStack {
                    Text("Claude Code (l'agent qui fabrique la maquette)")
                    Spacer()
                    Button("Installer") { Task { _ = await inst.installerClaude(); reglages.detecter() } }
                        .disabled(inst.enCours != nil)
                }
            }
            if let c = reglages.claude, reglages.parAbonnement {
                HStack {
                    Text("Connexion à ton abonnement Claude (une fois)").foregroundStyle(.secondary)
                    Spacer()
                    Button("Se connecter…") { Installateur.ouvrirConnexion(claude: c) }
                }
            }
            if inst.enCours != nil || !inst.etape.isEmpty {
                HStack {
                    if inst.enCours != nil {
                        if let p = inst.progression { ProgressView(value: p).frame(width: 160) } else { ProgressView().controlSize(.small) }
                    }
                    Text(inst.etape).font(.caption).foregroundStyle(.secondary)
                }
            }
            if let e = inst.erreur { Text(e).foregroundStyle(.red).font(.caption).textSelection(.enabled) }
        }
    }
}
