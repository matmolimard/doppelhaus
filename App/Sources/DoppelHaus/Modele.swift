import Foundation

// Le disque est la source de vérité : un projet = un dossier, un étage = un sous-dossier, une pièce = un
// sous-dossier (d'un étage ou du projet). L'ordre et les noms vivent dans projet.json ; tout le reste
// (fichiers déposés, état de la génération) se relit dans les dossiers.

struct Fiche: Codable, Equatable {
    var hauteurPlafond = ""
    var resteBlanc = ""
    var couleurs = ""
    var remarques = ""
}

struct Modification: Codable, Identifiable, Equatable {
    var id = UUID()
    var date = Date()
    var texte: String
    var images: [String]? = nil      // chemins relatifs au dossier du lieu (entrees/references/…)
}

/// Ce que l'agent écrit à la fin de chaque tour (contrat de moteur/PROCEDURE.md).
struct EtatAgent: Codable, Equatable {
    var etape: String           // essais | termine | bloque
    var resume: String?
    var questions: [String]?
    var images: [String]?
}

/// Ce que l'app retient d'une génération : session à reprendre, coût cumulé.
struct Suivi: Codable, Equatable {
    var session: String?
    var coutUSD: Double = 0
}

struct NoeudPiece: Codable, Identifiable, Hashable {
    var id = UUID()
    var nom: String
    var dossier: String
}

struct NoeudEtage: Codable, Identifiable, Hashable {
    var id = UUID()
    var nom: String
    var dossier: String
    var pieces: [NoeudPiece] = []
}

struct Projet: Codable, Identifiable, Hashable {
    var id = UUID()
    var nom: String
    var etages: [NoeudEtage] = []
    var pieces: [NoeudPiece] = []      // pièces hors étage
    var dossier: String = ""           // nom du dossier sous la racine (non stocké dans le JSON)
    enum CodingKeys: String, CodingKey { case id, nom, etages, pieces }
}

/// Ce que la barre latérale peut désigner.
enum Selection: Hashable {
    case projet(UUID)
    case etage(projet: UUID, etage: UUID)
    case piece(projet: UUID, piece: UUID)

    var projet: UUID {
        switch self { case .projet(let p), .etage(let p, _), .piece(let p, _): return p }
    }
}

/// Une pièce ou un étage sur le disque.
struct Lieu: Equatable {
    var nom: String
    var dossier: URL
    var estEtage: Bool

    var entrees: URL { dossier.appendingPathComponent("entrees") }
    var photos: URL { entrees.appendingPathComponent("photos") }
    /// Images jointes à une remarque ou à une modification (inspiration, catalogue, croquis).
    var references: URL { entrees.appendingPathComponent("references") }
    var scaniverse: URL { entrees.appendingPathComponent("scaniverse.glb") }
    var openplan: URL { entrees.appendingPathComponent("openplan3d.zip") }
    var sortie: URL { dossier.appendingPathComponent("sortie") }
    var balade: URL { sortie.appendingPathComponent(estEtage ? "balade-etage.html" : "balade.html") }
    var apercu: URL { sortie.appendingPathComponent("apercu.jpg") }
    var fichierEtat: URL { dossier.appendingPathComponent("etat.json") }
    var fichierSuivi: URL { dossier.appendingPathComponent(".suivi.json") }
    var fichierModifs: URL { dossier.appendingPathComponent("modifications.json") }
    var fichierFiche: URL { dossier.appendingPathComponent(estEtage ? "etage.json" : "piece.json") }
    var journal: URL { dossier.appendingPathComponent("travail/journal.txt") }

    private static let fm = FileManager.default
    func existe(_ u: URL) -> Bool { Lieu.fm.fileExists(atPath: u.path) }

    func listePhotos() -> [URL] {
        ((try? Lieu.fm.contentsOfDirectory(at: photos, includingPropertiesForKeys: nil)) ?? [])
            .filter { ["jpg", "jpeg", "heic", "png"].contains($0.pathExtension.lowercased()) }
            .sorted { $0.lastPathComponent < $1.lastPathComponent }
    }

    // --- lecture / écriture JSON ---
    /// Fichier absent : nil, en silence. Présent mais illisible ou invalide : nil, et l'utilisateur en est averti.
    static func lire<T: Decodable>(_ t: T.Type, _ u: URL) -> T? {
        guard fm.fileExists(atPath: u.path) else { return nil }
        do {
            let dec = JSONDecoder(); dec.dateDecodingStrategy = .iso8601
            return try dec.decode(t, from: Data(contentsOf: u))
        } catch {
            Alertes.signaler("« \(u.path) » est illisible ou abîmé (\(error.localizedDescription)). L'app fait comme s'il était vide : ne le modifie pas avant de l'avoir réparé ou mis de côté.", cle: u.path)
            return nil
        }
    }
    @discardableResult
    static func ecrire<T: Encodable>(_ v: T, _ u: URL) -> Bool {
        do {
            let enc = JSONEncoder(); enc.outputFormatting = [.prettyPrinted, .sortedKeys]; enc.dateEncodingStrategy = .iso8601
            try fm.createDirectory(at: u.deletingLastPathComponent(), withIntermediateDirectories: true)
            try enc.encode(v).write(to: u, options: .atomic)
            return true
        } catch {
            Alertes.signaler("Impossible d'enregistrer « \(u.lastPathComponent) » : \(error.localizedDescription). Ce changement sera perdu à la fermeture de l'app.")
            return false
        }
    }

    struct FicheDisque: Codable { var nom: String; var fiche: Fiche }
    var fiche: Fiche {
        get { Lieu.lire(FicheDisque.self, fichierFiche)?.fiche ?? Fiche() }
        nonmutating set { ecrireFiche(newValue) }
    }
    /// La fiche porte aussi le nom, et sa présence fait d'un dossier une pièce ou un étage (file d'attente, verrous).
    @discardableResult
    func ecrireFiche(_ f: Fiche) -> Bool { Lieu.ecrire(FicheDisque(nom: nom, fiche: f), fichierFiche) }
    var etat: EtatAgent? { Lieu.lire(EtatAgent.self, fichierEtat) }
    var suivi: Suivi {
        get { Lieu.lire(Suivi.self, fichierSuivi) ?? Suivi() }
        nonmutating set { Lieu.ecrire(newValue, fichierSuivi) }
    }
    var modifications: [Modification] {
        get { Lieu.lire([Modification].self, fichierModifs) ?? [] }
        nonmutating set { Lieu.ecrire(newValue, fichierModifs) }
    }

    /// Ce qu'il manque pour lancer une génération.
    var manque: [String] {
        if estEtage { return existe(openplan) ? [] : ["le scan OpenPlan3D de l'étage (.zip)"] }
        return existe(scaniverse) ? [] : ["le scan Scaniverse (.glb)"]
    }

    /// Range un fichier déposé à sa place ; rend un message d'erreur s'il n'est pas du bon type.
    func deposer(_ source: URL, comme genre: Genre) -> String? {
        let ext = source.pathExtension.lowercased()
        let cible: URL
        switch genre {
        case .scaniverse:
            guard ext == "glb" else { return "Le scan Scaniverse doit être un fichier .glb (export GLB, sans raw data)." }
            cible = scaniverse
        case .openplan:
            guard ext == "zip" else { return "Le scan OpenPlan3D doit être le .zip « Full Dataset »." }
            cible = openplan
        case .photo:
            guard ["jpg", "jpeg", "heic", "png"].contains(ext) else { return "« \(source.lastPathComponent) » n'est pas une photo (jpg, heic, png)." }
            cible = photos.appendingPathComponent(source.lastPathComponent)
        }
        // Déposer le fichier qui est déjà à sa place : rien à faire (le supprimer d'abord le perdrait).
        if source.standardizedFileURL.resolvingSymlinksInPath() == cible.standardizedFileURL.resolvingSymlinksInPath() { return nil }
        // Copie à côté, puis remplacement : l'ancien fichier ne disparaît qu'une fois le nouveau complet.
        let provisoire = cible.deletingLastPathComponent().appendingPathComponent(".depot-\(UUID().uuidString)-" + cible.lastPathComponent)
        do {
            try Lieu.fm.createDirectory(at: cible.deletingLastPathComponent(), withIntermediateDirectories: true)
            try Lieu.fm.copyItem(at: source, to: provisoire)
            if Lieu.fm.fileExists(atPath: cible.path) { _ = try Lieu.fm.replaceItemAt(cible, withItemAt: provisoire) }
            else { try Lieu.fm.moveItem(at: provisoire, to: cible) }
            return nil
        } catch {
            try? Lieu.fm.removeItem(at: provisoire)
            return "Copie impossible : \(error.localizedDescription)"
        }
    }
    enum Genre { case scaniverse, openplan, photo }

    /// Copie des images jointes sous entrees/references/ ; rend leurs chemins relatifs au dossier du lieu.
    func joindre(_ urls: [URL]) -> [String] {
        try? Lieu.fm.createDirectory(at: references, withIntermediateDirectories: true)
        let f = DateFormatter(); f.dateFormat = "yyyyMMdd-HHmmss"; let t = f.string(from: Date())
        return urls.enumerated().compactMap { i, u in
            let nom = "\(t)-\(i + 1)-" + u.lastPathComponent.replacingOccurrences(of: " ", with: "-")
            let c = references.appendingPathComponent(nom)
            do { try Lieu.fm.copyItem(at: u, to: c) }
            catch { Alertes.signaler("Image « \(u.lastPathComponent) » non jointe : \(error.localizedDescription)"); return nil }
            return "entrees/references/" + nom
        }
    }

    /// Le texte envoyé à l'agent, avec les images jointes à regarder.
    static func avecImages(_ texte: String, _ chemins: [String]) -> String {
        guard !chemins.isEmpty else { return texte }
        return (texte.isEmpty ? "(pas de texte : tout est dans les images)" : texte) +
            "\n\nImages jointes par l'utilisateur — regarde-les avec Read avant d'agir :\n" + chemins.map { "- " + $0 }.joined(separator: "\n")
    }
}

@MainActor
final class Bibliotheque: ObservableObject {
    @Published var projets: [Projet] = []
    let racine: URL
    /// Pour l'auto-test seulement : supprimer sans passer par la Corbeille.
    var sansCorbeille = false
    private let fm = FileManager.default

    nonisolated static var racineParDefaut: URL {
        FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("DoppelHaus")
    }

    init(racine: URL? = nil) {
        self.racine = racine ?? Bibliotheque.racineParDefaut
        creerDossier(self.racine)
        recharger()
    }

    @discardableResult
    private func creerDossier(_ u: URL) -> Bool {
        do { try fm.createDirectory(at: u, withIntermediateDirectories: true); return true }
        catch { Alertes.signaler("Impossible de créer le dossier « \(u.path) » : \(error.localizedDescription)"); return false }
    }

    func recharger() {
        let dossiers = (try? fm.contentsOfDirectory(at: racine, includingPropertiesForKeys: nil)) ?? []
        projets = dossiers.compactMap { d in
            guard var p = Lieu.lire(Projet.self, d.appendingPathComponent("projet.json")) else { return nil }
            p.dossier = d.lastPathComponent; return p
        }.sorted { $0.nom.localizedCompare($1.nom) == .orderedAscending }
    }

    func dossier(_ p: Projet) -> URL { racine.appendingPathComponent(p.dossier) }
    /// N'adopte en mémoire que ce qui a été écrit sur le disque : sinon l'app montrerait un projet qui disparaît au redémarrage.
    @discardableResult
    private func enregistrer(_ p: Projet) -> Bool {
        guard Lieu.ecrire(p, dossier(p).appendingPathComponent("projet.json")) else { return false }
        if let i = projets.firstIndex(where: { $0.id == p.id }) { projets[i] = p }
        return true
    }

    /// Nom de dossier lisible et unique.
    private func slug(_ nom: String, dans parent: URL) -> String {
        let base = nom.folding(options: [.diacriticInsensitive, .caseInsensitive], locale: .current)
            .lowercased().map { $0.isLetter || $0.isNumber ? String($0) : "-" }.joined()
            .split(separator: "-").joined(separator: "-")
        var s = base.isEmpty ? "sans-nom" : base, n = 2
        while fm.fileExists(atPath: parent.appendingPathComponent(s).path) { s = "\(base)-\(n)"; n += 1 }
        return s
    }

    /// Défait une création ratée ; si même ça échoue, le dire : le dossier resterait visible pour la file d'attente.
    private func retirerFantome(_ d: URL) {
        guard fm.fileExists(atPath: d.path) else { return }
        do { try fm.removeItem(at: d) }
        catch { Alertes.signaler("Création annulée, mais le dossier « \(d.path) » n'a pas pu être retiré : supprime-le à la main (\(error.localizedDescription)).") }
    }

    @discardableResult
    func nouveauProjet(_ nom: String) -> Projet? {
        var p = Projet(nom: nom); p.dossier = slug(nom, dans: racine)
        guard creerDossier(dossier(p)), Lieu.ecrire(p, dossier(p).appendingPathComponent("projet.json")) else { return nil }
        recharger(); return p
    }

    @discardableResult
    func nouvelEtage(_ nom: String, dans pid: UUID) -> NoeudEtage? {
        guard var p = projets.first(where: { $0.id == pid }) else { return nil }
        let e = NoeudEtage(nom: nom, dossier: slug(nom, dans: dossier(p)))
        // La fiche d'abord : sans etage.json, l'étage ne serait pas reconnu comme tel par la file d'attente.
        let d = dossier(p).appendingPathComponent(e.dossier)
        guard creerDossier(d), lieuEtage(p, e).ecrireFiche(Fiche()) else { retirerFantome(d); return nil }
        p.etages.append(e)
        // Pas dans projet.json : le dossier repart, sinon il serait reconnu sur le disque sans exister dans l'app.
        guard enregistrer(p) else { retirerFantome(d); return nil }
        return e
    }

    @discardableResult
    func nouvellePiece(_ nom: String, dans pid: UUID, etage eid: UUID?) -> NoeudPiece? {
        guard var p = projets.first(where: { $0.id == pid }) else { return nil }
        var parent = dossier(p)
        if let eid, let e = p.etages.first(where: { $0.id == eid }) { parent = parent.appendingPathComponent(e.dossier) }
        let n = NoeudPiece(nom: nom, dossier: slug(nom, dans: parent))
        let d = parent.appendingPathComponent(n.dossier)
        guard creerDossier(d.appendingPathComponent("entrees/photos")),
              Lieu(nom: nom, dossier: d, estEtage: false).ecrireFiche(Fiche()) else { retirerFantome(d); return nil }
        if let eid, let i = p.etages.firstIndex(where: { $0.id == eid }) { p.etages[i].pieces.append(n) } else { p.pieces.append(n) }
        // Pas dans projet.json : le dossier repart, sinon une pièce fantôme bloquerait son étage dans la file.
        guard enregistrer(p) else { retirerFantome(d); return nil }
        return n
    }

    /// Supprime un étage ou une pièce : son dossier part à la Corbeille (récupérable depuis le Finder), avec tout ce
    /// qu'il contient — les pièces d'un étage comprises —, puis le nœud quitte projet.json. Rend un message d'erreur.
    func supprimer(_ s: Selection) -> String? {
        guard var p = projets.first(where: { $0.id == s.projet }) else { return nil }
        let racineProjet = dossier(p)
        var cible: URL?
        switch s {
        case .projet: return "Un projet se supprime depuis le Finder."
        case let .etage(_, eid):
            guard let i = p.etages.firstIndex(where: { $0.id == eid }) else { return nil }
            cible = racineProjet.appendingPathComponent(p.etages[i].dossier)
            p.etages.remove(at: i)
        case let .piece(_, nid):
            if let i = p.pieces.firstIndex(where: { $0.id == nid }) {
                cible = racineProjet.appendingPathComponent(p.pieces[i].dossier)
                p.pieces.remove(at: i)
            } else if let ie = p.etages.firstIndex(where: { $0.pieces.contains { $0.id == nid } }),
                      let i = p.etages[ie].pieces.firstIndex(where: { $0.id == nid }) {
                cible = racineProjet.appendingPathComponent(p.etages[ie].dossier).appendingPathComponent(p.etages[ie].pieces[i].dossier)
                p.etages[ie].pieces.remove(at: i)
            }
        }
        if let cible, fm.fileExists(atPath: cible.path) {
            do { if sansCorbeille { try fm.removeItem(at: cible) } else { try fm.trashItem(at: cible, resultingItemURL: nil) } }
            catch { return "Impossible de mettre « \(cible.lastPathComponent) » à la Corbeille : \(error.localizedDescription)" }
        }
        // Le dossier est déjà à la Corbeille : si projet.json ne s'écrit pas, le dire plutôt que laisser un nœud fantôme.
        return enregistrer(p) ? nil : "Le dossier est à la Corbeille, mais le projet n'a pas pu être mis à jour."
    }

    func lieuEtage(_ p: Projet, _ e: NoeudEtage) -> Lieu {
        Lieu(nom: e.nom, dossier: dossier(p).appendingPathComponent(e.dossier), estEtage: true)
    }

    func lieu(_ s: Selection) -> Lieu? {
        switch s {
        case .projet: return nil
        case let .etage(pid, eid):
            guard let p = projets.first(where: { $0.id == pid }), let e = p.etages.first(where: { $0.id == eid }) else { return nil }
            return lieuEtage(p, e)
        case let .piece(pid, nid):
            guard let p = projets.first(where: { $0.id == pid }) else { return nil }
            if let n = p.pieces.first(where: { $0.id == nid }) {
                return Lieu(nom: n.nom, dossier: dossier(p).appendingPathComponent(n.dossier), estEtage: false)
            }
            for e in p.etages { if let n = e.pieces.first(where: { $0.id == nid }) {
                return Lieu(nom: n.nom, dossier: dossier(p).appendingPathComponent(e.dossier).appendingPathComponent(n.dossier), estEtage: false)
            } }
            return nil
        }
    }

    /// Les pièces d'un étage, pour la génération de l'étage.
    func piecesDe(_ s: Selection) -> [Lieu] {
        guard case let .etage(pid, eid) = s, let p = projets.first(where: { $0.id == pid }),
              let e = p.etages.first(where: { $0.id == eid }) else { return [] }
        return e.pieces.map { Lieu(nom: $0.nom, dossier: dossier(p).appendingPathComponent(e.dossier).appendingPathComponent($0.dossier), estEtage: false) }
    }
}

/// Les erreurs qui ne doivent pas passer en silence (enregistrement raté, fichier abîmé) : l'app les affiche.
@MainActor
final class Alertes: ObservableObject {
    static let partagees = Alertes()
    @Published var message: String?
    private var dejaDites: Set<String> = []

    /// Appelable de partout ; `cle` évite de répéter la même alerte à chaque relecture d'un même fichier abîmé.
    nonisolated static func signaler(_ m: String, cle: String? = nil) {
        FileHandle.standardError.write(Data(("DoppelHaus : " + m + "\n").utf8))
        Task { @MainActor in
            let a = partagees
            if let cle { guard !a.dejaDites.contains(cle) else { return }; a.dejaDites.insert(cle) }
            a.message = a.message.map { $0 + "\n\n" + m } ?? m
        }
    }
}
