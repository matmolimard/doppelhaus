import Foundation

/// L'app s'appelait « Maison 3D » jusqu'en décembre 2026. Au premier lancement sous son nouveau nom, elle reprend
/// ce que l'ancienne avait laissé : le dossier des projets, la file d'attente, les réglages et la clé du trousseau.
enum Migration {
    static let ancienDossier = "Maison 3D"
    static let ancienDomaine = "fr.maison3d.app"
    static let ancienService = "Maison3D"

    static func lancer() {
        let fm = FileManager.default
        let docs = fm.urls(for: .documentDirectory, in: .userDomainMask)[0]
        let ancien = docs.appendingPathComponent(ancienDossier), neuf = Bibliotheque.racineParDefaut
        if fm.fileExists(atPath: ancien.path) && !fm.fileExists(atPath: neuf.path) {
            do {
                try fm.moveItem(at: ancien, to: neuf)
                // La file d'attente retient des chemins absolus.
                let file = neuf.appendingPathComponent(".file-attente.json")
                if let t = try? String(contentsOf: file, encoding: .utf8) {
                    try t.replacingOccurrences(of: ancien.path, with: neuf.path).write(to: file, atomically: true, encoding: .utf8)
                }
            } catch {
                Alertes.signaler("Les projets de « \(ancien.path) » n'ont pas pu être déplacés vers « \(neuf.path) » : \(error.localizedDescription). Déplace le dossier à la main.")
            }
        }
        if let a = UserDefaults(suiteName: ancienDomaine) {
            for k in ["modele", "compte", "simultanes", "cuisson"] where UserDefaults.standard.object(forKey: k) == nil {
                if let v = a.object(forKey: k) { UserDefaults.standard.set(v, forKey: k) }
            }
        }
        Trousseau.reprendre(depuis: ancienService)
    }
}
