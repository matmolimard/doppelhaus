import Foundation
import Security

/// La clé API Anthropic vit dans le trousseau, jamais dans un fichier.
enum Trousseau {
    private static let service = "DoppelHaus", compte = "anthropic-api-key"
    private static var requete: [String: Any] { requete(service) }
    private static func requete(_ s: String) -> [String: Any] {
        [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: s, kSecAttrAccount as String: compte]
    }
    /// Reprend la clé rangée sous l'ancien nom de l'app, si la nouvelle place est vide.
    static func reprendre(depuis ancien: String) {
        guard lire() == nil else { return }
        var q = requete(ancien); q[kSecReturnData as String] = true; q[kSecMatchLimit as String] = kSecMatchLimitOne
        var r: AnyObject?
        guard SecItemCopyMatching(q as CFDictionary, &r) == errSecSuccess, let d = r as? Data, let cle = String(data: d, encoding: .utf8) else { return }
        if ecrire(cle) == nil { SecItemDelete(requete(ancien) as CFDictionary) }
    }
    static func lire() -> String? {
        var q = requete; q[kSecReturnData as String] = true; q[kSecMatchLimit as String] = kSecMatchLimitOne
        var r: AnyObject?
        guard SecItemCopyMatching(q as CFDictionary, &r) == errSecSuccess, let d = r as? Data else { return nil }
        return String(data: d, encoding: .utf8)
    }
    /// Remplace la clé sans jamais passer par « plus de clé du tout » : mise à jour sur place, ajout seulement si
    /// elle n'existait pas. Une chaîne vide efface. Rend un message si le trousseau refuse.
    static func ecrire(_ cle: String) -> String? {
        guard !cle.isEmpty else {
            let s = SecItemDelete(requete as CFDictionary)
            return s == errSecSuccess || s == errSecItemNotFound ? nil : "Le trousseau n'a pas effacé la clé (\(message(s)))."
        }
        let donnees = [kSecValueData as String: Data(cle.utf8)]
        var s = SecItemUpdate(requete as CFDictionary, donnees as CFDictionary)
        if s == errSecItemNotFound {
            var q = requete; q[kSecValueData as String] = Data(cle.utf8)
            q[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
            s = SecItemAdd(q as CFDictionary, nil)
        }
        return s == errSecSuccess ? nil : "Le trousseau a refusé la clé (\(message(s))) ; l'ancienne est conservée."
    }
    private static func message(_ s: OSStatus) -> String { (SecCopyErrorMessageString(s, nil) as String?) ?? "code \(s)" }
}

/// Modèles proposés ; la maquette aux mesures demande du raisonnement dans l'espace, d'où Opus par défaut.
let MODELES: [(id: String, nom: String)] = [
    ("claude-opus-5-5", "Claude Opus 5.5 — le plus sûr pour la maquette"),
    ("claude-sonnet-5-5", "Claude Sonnet 5.5 — moins cher, à essayer"),
]

@MainActor
final class Reglages: ObservableObject {
    @Published var modele: String { didSet { UserDefaults.standard.set(modele, forKey: "modele") } }
    /// « abonnement » : la connexion de Claude Code (ou un jeton `claude setup-token`) ; « api » : une clé API payée à l'usage.
    @Published var compte: String { didSet { UserDefaults.standard.set(compte, forKey: "compte") } }
    var parAbonnement: Bool { compte != "api" }
    /// Combien de générations tournent en même temps ; les autres attendent dans la file.
    @Published var simultanes: Int { didSet { UserDefaults.standard.set(simultanes, forKey: "simultanes") } }
    /// Cuisson de la balade : « finale » ou « econome » (moins de chaleur, lumière un peu plus granuleuse).
    @Published var cuisson: String { didSet { UserDefaults.standard.set(cuisson, forKey: "cuisson") } }
    @Published var cleRenseignee: Bool
    @Published var blender: URL?
    @Published var pythonBlender: URL?
    @Published var claude: URL?

    init() {
        modele = UserDefaults.standard.string(forKey: "modele") ?? MODELES[0].id
        // La clé API par défaut : c'est la voie prévue par Anthropic pour une app tierce.
        compte = UserDefaults.standard.string(forKey: "compte") ?? "api"
        simultanes = max(1, UserDefaults.standard.integer(forKey: "simultanes"))
        cuisson = UserDefaults.standard.string(forKey: "cuisson") ?? "finale"
        cleRenseignee = Reglages.cle() != nil
        detecter()
    }

    /// Rend un message d'erreur si le trousseau a refusé.
    @discardableResult
    func enregistrerCle(_ cle: String) -> String? {
        let e = Trousseau.ecrire(cle.trimmingCharacters(in: .whitespacesAndNewlines)); cleRenseignee = Reglages.cle() != nil
        return e
    }
    /// Le secret enregistré (clé API, ou jeton d'abonnement facultatif) : le trousseau, ou DOPPELHAUS_CLE (auto-test).
    static func cle() -> String? { ProcessInfo.processInfo.environment["DOPPELHAUS_CLE"] ?? Trousseau.lire() }

    func detecter() {
        let fm = FileManager.default
        let maison = fm.homeDirectoryForCurrentUser
        let apps = ["/Applications/Blender.app", maison.appendingPathComponent("Applications/Blender.app").path]
        blender = nil; pythonBlender = nil
        for a in apps where fm.fileExists(atPath: a + "/Contents/MacOS/Blender") {
            blender = URL(fileURLWithPath: a + "/Contents/MacOS/Blender")
            // Contents/Resources/<version>/python/bin/python3.x
            let res = URL(fileURLWithPath: a + "/Contents/Resources")
            for v in (try? fm.contentsOfDirectory(atPath: res.path)) ?? [] where v.first?.isNumber == true {
                let bin = res.appendingPathComponent(v).appendingPathComponent("python/bin")
                if let py = ((try? fm.contentsOfDirectory(atPath: bin.path)) ?? []).sorted().last(where: { $0.hasPrefix("python3") }) {
                    pythonBlender = bin.appendingPathComponent(py)
                }
            }
            break
        }
        if let c = ProcessInfo.processInfo.environment["DOPPELHAUS_CLAUDE"] { claude = URL(fileURLWithPath: c); return }
        claude = [maison.appendingPathComponent(".local/bin/claude").path, maison.appendingPathComponent(".claude/local/claude").path,
                  "/opt/homebrew/bin/claude", "/usr/local/bin/claude"]
            .first { fm.isExecutableFile(atPath: $0) }.map { URL(fileURLWithPath: $0) }
    }

    /// Le dossier moteur/ : dans l'app empaquetée, ou désigné par DOPPELHAUS_MOTEUR pendant le développement.
    var moteur: URL? {
        if let d = ProcessInfo.processInfo.environment["DOPPELHAUS_MOTEUR"] { return URL(fileURLWithPath: d) }
        if let r = Bundle.main.resourceURL?.appendingPathComponent("moteur"),
           FileManager.default.fileExists(atPath: r.appendingPathComponent("PROCEDURE.md").path) { return r }
        return nil
    }

    /// Ce qui manque pour lancer une génération, en clair.
    var manques: [String] {
        var m: [String] = []
        if !parAbonnement && !cleRenseignee { m.append("la clé API Anthropic (Réglages)") }
        if claude == nil { m.append("Claude Code") }
        if blender == nil { m.append("Blender") }
        if moteur == nil { m.append("le dossier moteur de l'app (réinstaller l'app)") }
        return m
    }
}
