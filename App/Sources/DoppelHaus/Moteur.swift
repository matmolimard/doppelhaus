import Foundation

/// Ce que l'on demande à l'agent.
enum Demande: Codable, Equatable {
    case essais                       // première génération : jusqu'aux images d'essai
    case corriger(String)             // les essais ne vont pas : corriger puis refaire les essais
    case valider(String)              // essais validés : fabriquer la balade
    case modifier(String)             // après coup : une modification décrite par l'utilisateur
    case repondre(String)             // réponse aux questions de l'agent
    case reprendre                    // le tour précédent s'est arrêté sans compte rendu
}

/// Une génération en cours ou passée, pour un lieu (pièce ou étage).
@MainActor
final class Tour: ObservableObject {
    @Published var enCours = false
    @Published var lignes: [String] = []          // journal lisible
    @Published var erreur: String?
    @Published var coutTour: Double = 0
    var process: Process?
}

/// Une génération demandée qui attend son tour. Persistée : la file survit à la fermeture de l'app.
struct Attente: Codable, Identifiable, Equatable {
    var id = UUID()
    var demande: Demande
    var nom: String
    var dossier: String
    var estEtage: Bool
    var lieu: Lieu { Lieu(nom: nom, dossier: URL(fileURLWithPath: dossier), estEtage: estEtage) }
}

@MainActor
final class Moteur: ObservableObject {
    private(set) var tours: [String: Tour] = [:]   // pas @Published : tour() en crée pendant le rendu des vues
    /// Les générations demandées et pas encore lancées, dans l'ordre des clics.
    @Published private(set) var file: [Attente] = []
    let reglages: Reglages
    private let fichierFile: URL?

    init(reglages: Reglages, fichierFile: URL? = nil) {
        self.reglages = reglages
        self.fichierFile = fichierFile
        if let f = fichierFile { file = Lieu.lire([Attente].self, f) ?? [] }
        if !file.isEmpty { Task { @MainActor in self.avancer() } }
    }

    // MARK: file d'attente

    /// Le point d'entrée des boutons : la demande part tout de suite si une place est libre, sinon elle attend.
    func demander(_ d: Demande, lieu l: Lieu) {
        guard !occupe(l) else { return }
        file.append(Attente(demande: d, nom: l.nom, dossier: l.dossier.path, estEtage: l.estEtage))
        sauver(); avancer()
    }

    func retirer(_ l: Lieu) { file.removeAll { $0.dossier == l.dossier.path }; sauver() }
    func enFile(_ l: Lieu) -> Bool { file.contains { $0.dossier == l.dossier.path } }
    func occupe(_ l: Lieu) -> Bool { travaille(l) || enFile(l) }
    /// Rang dans la file (1 = le prochain).
    func rang(_ l: Lieu) -> Int? { file.firstIndex { $0.dossier == l.dossier.path }.map { $0 + 1 } }

    /// Les pièces d'un étage, relues sur le disque : tout sous-dossier qui a un piece.json.
    static func piecesSurDisque(_ etage: Lieu) -> [Lieu] {
        let fm = FileManager.default
        return ((try? fm.contentsOfDirectory(at: etage.dossier, includingPropertiesForKeys: nil)) ?? [])
            .compactMap { d in
                guard let f = Lieu.lire(Lieu.FicheDisque.self, d.appendingPathComponent("piece.json")) else { return nil }
                return Lieu(nom: f.nom, dossier: d, estEtage: false)
            }.sorted { $0.dossier.lastPathComponent < $1.dossier.lastPathComponent }
    }

    /// L'étage qui contient cette pièce (son dossier parent porte un etage.json), s'il y en a un.
    static func etageParent(_ l: Lieu) -> Lieu? {
        guard !l.estEtage else { return nil }
        let d = l.dossier.deletingLastPathComponent()
        guard let f = Lieu.lire(Lieu.FicheDisque.self, d.appendingPathComponent("etage.json")) else { return nil }
        return Lieu(nom: f.nom, dossier: d, estEtage: true)
    }

    /// Ce qu'un étage attend encore de ses pièces (vide = il peut partir). Une pièce est prête quand sa balade
    /// est livrée et que rien ne tourne ni n'attend pour elle.
    func piecesNonPretes(_ etage: Lieu) -> [String] {
        Moteur.piecesSurDisque(etage).compactMap { p in
            if travaille(p) { return "\(p.nom) (en cours)" }
            if enFile(p) { return "\(p.nom) (en file)" }
            switch p.etat?.etape {
            case "termine": return nil
            case "essais": return "\(p.nom) (essais à valider)"
            case "bloque": return "\(p.nom) (attend ta réponse)"
            default: return p.existe(p.balade) ? nil : "\(p.nom) (pas encore générée)"
            }
        }
    }

    /// Lance ce qui peut l'être, dans l'ordre, sans dépasser le nombre de générations simultanées.
    /// Un étage ne part qu'une fois toutes ses pièces terminées ; ce qui est derrière lui n'attend pas pour autant.
    func avancer() {
        var actifs = tours.values.filter(\.enCours).count
        var i = 0
        while actifs < max(1, reglages.simultanes), i < file.count {
            let a = file[i], l = a.lieu
            // Un étage attend ses pièces ; une pièce attend que son étage ait fini de l'assembler.
            if travaille(l) || (l.estEtage && !piecesNonPretes(l).isEmpty)
                || (Moteur.etageParent(l).map { travaille($0) } ?? false) { i += 1; continue }
            // La demande ne quitte la file qu'une fois l'agent réellement lancé : un échec de lancement ne la perd pas.
            guard lancer(a.demande, lieu: l, pieces: l.estEtage ? Moteur.piecesSurDisque(l) : []) else { i += 1; continue }
            file.remove(at: i); sauver()
            actifs += 1
        }
    }

    private func sauver() { if let f = fichierFile { Lieu.ecrire(file, f) } }

    func tour(_ l: Lieu) -> Tour {
        if let t = tours[l.dossier.path] { return t }
        let t = Tour(); tours[l.dossier.path] = t; return t
    }

    func travaille(_ l: Lieu) -> Bool { tours[l.dossier.path]?.enCours ?? false }

    func arreter(_ l: Lieu) { tour(l).process?.terminate() }

    /// Le message envoyé à l'agent pour ce tour.
    func message(_ d: Demande, lieu l: Lieu, pieces: [Lieu]) -> String {
        let f = l.fiche
        var fiche = ""
        if !f.hauteurPlafond.isEmpty { fiche += "- hauteur sous plafond : \(f.hauteurPlafond)\n" }
        if !f.resteBlanc.isEmpty { fiche += "- ce qui reste blanc : \(f.resteBlanc)\n" }
        if !f.couleurs.isEmpty { fiche += "- couleurs à essayer : \(f.couleurs)\n" }
        if !f.remarques.isEmpty { fiche += "- remarques : \(f.remarques)\n" }
        let quoi = l.estEtage ? "l'étage « \(l.nom) »" : "la pièce « \(l.nom) »"
        var entrees = ""
        if l.existe(l.scaniverse) { entrees += "- entrees/scaniverse.glb\n" }
        if l.existe(l.openplan) { entrees += "- entrees/openplan3d.zip\n" }
        let ph = l.listePhotos(); if !ph.isEmpty { entrees += "- \(ph.count) photo(s) dans entrees/photos/\n" }
        let tete = """
        Lis d'abord $M3D_MOTEUR/PROCEDURE.md (et les exemples qu'elle cite) si ce n'est pas déjà fait dans cette session.
        Tu travailles sur \(quoi), dans le dossier courant.
        Fichiers fournis :
        \(entrees.isEmpty ? "- aucun\n" : entrees)Fiche de l'utilisateur :
        \(fiche.isEmpty ? "- vide\n" : fiche)
        """
        var piecesTxt = ""
        if l.estEtage {
            piecesTxt = "Pièces de l'étage (dossiers relatifs, et leur état) :\n" + pieces.map {
                "- \($0.nom) : \($0.dossier.lastPathComponent)/ — " + ($0.existe($0.balade) ? "balade livrée" : ($0.etat?.etape ?? "pas encore générée"))
            }.joined(separator: "\n") + "\n"
        }
        switch d {
        case .essais:
            return tete + piecesTxt + (l.estEtage
                ? "Étape : essais de l'étage. Relève le plan RoomPlan, cale chaque pièce dont la balade est livrée, montre la superposition et des vues d'essai, puis arrête-toi (etat.json : essais)."
                : "Étape : essais. Fais les étapes 1 à 7 de la procédure, puis arrête-toi aux images d'essai (etat.json : essais).")
        case .corriger(let t):
            return "Les essais ne conviennent pas. Remarques de l'utilisateur :\n\(t)\nCorrige la maquette, refais les images d'essai, puis arrête-toi (etat.json : essais)."
        case .valider(let t):
            return "L'utilisateur valide les essais." + (t.isEmpty ? "" : " Ses remarques pour la suite :\n\(t)\n") +
                (l.estEtage ? " Fabrique la balade de l'étage (sortie/balade-etage.html) et sortie/apercu.jpg, puis etat.json : termine."
                            : " Fabrique la balade (étape 8 : sortie/balade.html) et sortie/apercu.jpg, puis etat.json : termine.")
        case .modifier(let t):
            return tete + "Étape : modification demandée par l'utilisateur :\n\(t)\n" +
                "Applique-la à la maquette, puis montre-la d'abord en une à trois images d'essai, en brouillon, cadrées sur ce qui change " +
                "(et sur la vue de l'utilisateur s'il en décrit une). Ne recuis PAS la balade : c'est long, et l'utilisateur veut juger avant. " +
                "Arrête-toi (etat.json : essais, images listées) ; la balade ne se refait que quand il valide."
        case .reprendre:
            return "Ton tour précédent s'est terminé sans etat.json — probablement un calcul lancé en arrière-plan, tué à la fin du tour. " +
                "Relis la section « L'environnement » de la procédure, regarde ce qui manque sur le disque, relance ce qui doit l'être en l'attendant au premier plan, " +
                "puis termine l'étape en cours et écris etat.json."
        case .repondre(let t):
            return "Réponses de l'utilisateur à tes questions :\n\(t)\nReprends où tu en étais, en respectant le contrat d'etat.json."
        }
    }

    /// Lance un tour de l'agent. Rend false si rien n'a démarré (l'erreur est dans le tour).
    @discardableResult
    func lancer(_ d: Demande, lieu l: Lieu, pieces: [Lieu] = []) -> Bool {
        let t = tour(l)
        guard !t.enCours else { return false }
        guard reglages.manques.isEmpty, let claude = reglages.claude, let moteur = reglages.moteur,
              let blender = reglages.blender else {
            t.erreur = "Il manque : " + reglages.manques.joined(separator: ", ") + "."; return false
        }
        let fm = FileManager.default
        var suivi = l.suivi
        let travail = l.dossier.appendingPathComponent("travail")
        do { try fm.createDirectory(at: travail, withIntermediateDirectories: true) }
        catch { t.erreur = "Impossible de créer \(travail.path) : \(error.localizedDescription)"; return false }

        var args = ["-p", message(d, lieu: l, pieces: pieces),
                    "--output-format", "stream-json", "--verbose",
                    "--model", reglages.modele,
                    "--add-dir", moteur.path,
                    "--allowedTools", "Bash,Read,Write,Edit,Glob,Grep,TodoWrite",
                    "--permission-mode", "acceptEdits"]
        // Une première génération repart de zéro ; la suite reprend la même session (elle garde le contexte).
        if case .essais = d { suivi.session = nil }
        if let s = suivi.session { args += ["--resume", s] }

        let p = Process()
        p.executableURL = claude
        p.arguments = args
        p.currentDirectoryURL = l.dossier
        let secret = Reglages.cle()
        p.environment = Moteur.environnement(reglages: reglages, secret: secret, claude: claude, moteur: moteur, blender: blender)
        let sortie = Pipe(), erreurs = Pipe()
        p.standardOutput = sortie; p.standardError = erreurs

        // Le journal est préparé avant de toucher à etat.json : un échec ici ne doit rien laisser à moitié fait.
        let journal = l.journal
        let masque = Masque(secret: secret)
        if !fm.fileExists(atPath: journal.path) { fm.createFile(atPath: journal.path, contents: nil, attributes: [.posixPermissions: 0o600]) }
        else {
            // Un journal d'une version précédente : repassé au masque et remis à 0600. Si ce n'est pas possible, il est
            // supprimé ; s'il ne peut même pas l'être, on ne lance rien plutôt que d'écrire à côté d'une clé exposée.
            do {
                let ancien = try Data(contentsOf: journal)
                let propre = masque.appliquer(ancien)
                if propre != ancien { try propre.write(to: journal, options: .atomic) }
                try fm.setAttributes([.posixPermissions: 0o600], ofItemAtPath: journal.path)
            } catch {
                do { try fm.removeItem(at: journal) }
                catch { t.erreur = "Le journal \(journal.path) n'a pu être ni nettoyé ni supprimé : \(error.localizedDescription)"; return false }
                fm.createFile(atPath: journal.path, contents: nil, attributes: [.posixPermissions: 0o600])
            }
        }
        // L'ancien etat.json est mis de côté (l'agent en réécrit un à la fin du tour), et rétabli si rien ne démarre.
        let etatPrecedent = travail.appendingPathComponent("etat-precedent.json")
        try? fm.removeItem(at: etatPrecedent)
        if fm.fileExists(atPath: l.fichierEtat.path) {
            do { try fm.moveItem(at: l.fichierEtat, to: etatPrecedent) }
            catch { t.erreur = "Impossible de mettre de côté etat.json : \(error.localizedDescription)"; return false }
        }

        let tp = Tampon()
        // La fin du tour attend trois signaux : sortie lue jusqu'au bout, erreurs lues jusqu'au bout, processus terminé.
        // Sans cela, la dernière ligne (« result » : coût, erreur) pouvait arriver après la clôture, ou jamais.
        let fin = Cloture(signaux: 3)
        let envoyer: (Data) -> Void = { [weak self] brute in
            let ligne = masque.appliquer(brute)
            if let f = try? FileHandle(forWritingTo: journal) { f.seekToEndOfFile(); f.write(ligne + Data([0x0A])); try? f.close() }
            // Même file que la clôture (DispatchQueue.main, dans l'ordre) : la dernière ligne est traitée avant la fin du tour.
            DispatchQueue.main.async { MainActor.assumeIsolated { self?.traiter(ligne, tour: t, lieu: l) } }
        }
        sortie.fileHandleForReading.readabilityHandler = { h in
            let d = h.availableData
            guard !d.isEmpty else {
                h.readabilityHandler = nil
                if !tp.donnees.isEmpty { envoyer(tp.donnees); tp.donnees = Data() }   // dernière ligne sans retour
                fin.signaler(); return
            }
            tp.donnees.append(d)
            while let i = tp.donnees.firstIndex(of: 0x0A) {
                let ligne = tp.donnees.subdata(in: tp.donnees.startIndex..<i); tp.donnees.removeSubrange(tp.donnees.startIndex...i)
                envoyer(ligne)
            }
        }
        erreurs.fileHandleForReading.readabilityHandler = { h in
            let d = h.availableData
            guard !d.isEmpty else { h.readabilityHandler = nil; fin.signaler(); return }
            tp.erreursBrutes.append(d)   // masquées une fois assemblées : une clé peut être coupée entre deux lectures
        }
        p.terminationHandler = { _ in
            fin.signaler()
            // Filet : un petit-fils qui garderait la sortie ouverte ne doit pas bloquer la fin du tour.
            DispatchQueue.main.asyncAfter(deadline: .now() + 10) {
                sortie.fileHandleForReading.readabilityHandler = nil; erreurs.fileHandleForReading.readabilityHandler = nil
                fin.forcer()
            }
        }

        do { try p.run() }
        catch {
            sortie.fileHandleForReading.readabilityHandler = nil; erreurs.fileHandleForReading.readabilityHandler = nil
            if fm.fileExists(atPath: etatPrecedent.path) {
                do { try fm.moveItem(at: etatPrecedent, to: l.fichierEtat) }
                catch { Alertes.signaler("L'état précédent est resté dans \(etatPrecedent.path) : \(error.localizedDescription)") }
            }
            t.erreur = "Impossible de lancer Claude Code : \(error.localizedDescription)"
            return false
        }
        t.process = p; l.suivi = suivi
        t.enCours = true; t.erreur = nil; t.coutTour = 0
        objectWillChange.send()
        t.lignes.append("— \(Date().formatted(date: .omitted, time: .shortened)) : nouveau tour —")

        fin.alors {
            MainActor.assumeIsolated {
                t.enCours = false; t.process = nil
                if p.terminationReason == .uncaughtSignal { t.lignes.append("Arrêté.") }
                else if p.terminationStatus != 0 {
                    let e = String(data: masque.appliquer(tp.erreursBrutes), encoding: .utf8) ?? ""
                    t.erreur = "Le moteur s'est arrêté en erreur (code \(p.terminationStatus)). " + String(e.suffix(600))
                } else if l.etat == nil {
                    t.erreur = "Le tour s'est terminé sans écrire etat.json : relance, ou décris le problème dans Modifications."
                }
                self.objectWillChange.send()
                self.avancer()
            }
        }
        return true
    }

    /// L'environnement de l'agent, construit de zéro : rien n'est hérité du lanceur à part le strict nécessaire
    /// (pas de jetons ou de clés qui traîneraient dans l'environnement de l'utilisateur), et Claude Code retire
    /// lui-même les identifiants Anthropic aux commandes qu'il lance (CLAUDE_CODE_SUBPROCESS_ENV_SCRUB).
    static func environnement(reglages: Reglages, secret: String?, claude: URL, moteur: URL, blender: URL) -> [String: String] {
        let herite = ProcessInfo.processInfo.environment
        var env: [String: String] = [:]
        for k in ["HOME", "USER", "LOGNAME", "TMPDIR", "LANG", "LC_ALL", "LC_CTYPE", "SHELL", "TERM", "__CF_USER_TEXT_ENCODING"] {
            if let v = herite[k] { env[k] = v }
        }
        env["PATH"] = [claude.deletingLastPathComponent().path, "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"].joined(separator: ":")
        env["CLAUDE_CODE_SUBPROCESS_ENV_SCRUB"] = "1"
        // Identité : abonnement = la connexion de Claude Code (trousseau), ou le jeton longue durée s'il a été collé ;
        // API = la clé de l'utilisateur.
        if reglages.parAbonnement { if let s = secret, s.hasPrefix("sk-ant-oat") { env["CLAUDE_CODE_OAUTH_TOKEN"] = s } }
        else if let s = secret { env["ANTHROPIC_API_KEY"] = s }
        env["M3D_MOTEUR"] = moteur.path
        env["M3D_BLENDER"] = blender.path
        env["M3D_CUISSON"] = reglages.cuisson == "econome" ? "econome" : "finale"
        env["M3D_PYTHON"] = reglages.pythonBlender?.path ?? "/usr/bin/python3"
        return env
    }

    /// Une ligne stream-json de Claude Code → journal lisible, session, coût.
    private func traiter(_ ligne: Data, tour t: Tour, lieu l: Lieu) {
        guard let o = try? JSONSerialization.jsonObject(with: ligne) as? [String: Any] else { return }
        var s = l.suivi
        if let id = o["session_id"] as? String, s.session != id { s.session = id; l.suivi = s }
        switch o["type"] as? String {
        case "assistant":
            let contenu = ((o["message"] as? [String: Any])?["content"] as? [[String: Any]]) ?? []
            for c in contenu {
                if c["type"] as? String == "text", let x = c["text"] as? String, !x.isEmpty { t.lignes.append(x) }
                if c["type"] as? String == "tool_use" { t.lignes.append("  · " + Moteur.resumeOutil(c)) }
            }
        case "result":
            if let c = o["total_cost_usd"] as? Double { t.coutTour = c; s = l.suivi; s.coutUSD += c; l.suivi = s }
            if o["is_error"] as? Bool == true, let r = o["result"] as? String { t.erreur = r }
        default: break
        }
        if t.lignes.count > 400 { t.lignes.removeFirst(t.lignes.count - 400) }
    }

    static func resumeOutil(_ c: [String: Any]) -> String {
        let nom = c["name"] as? String ?? "?"
        let entree = c["input"] as? [String: Any] ?? [:]
        switch nom {
        case "Bash": return "commande : " + String(((entree["description"] as? String) ?? (entree["command"] as? String) ?? "").prefix(140))
        case "Read": return "lit " + ((entree["file_path"] as? String).map { URL(fileURLWithPath: $0).lastPathComponent } ?? "")
        case "Write", "Edit": return "écrit " + ((entree["file_path"] as? String).map { URL(fileURLWithPath: $0).lastPathComponent } ?? "")
        default: return nom
        }
    }
}

/// Ce qui ne doit jamais atteindre le journal ni l'écran : la clé ou le jeton de l'utilisateur, et tout ce qui
/// ressemble à une clé Anthropic.
struct Masque: Sendable {
    let secret: String?
    private static let motif = try! NSRegularExpression(pattern: "sk-ant-[A-Za-z0-9_-]{8,}")
    func appliquer(_ d: Data) -> Data {
        var s = String(decoding: d, as: UTF8.self)   // un octet invalide ne doit pas faire passer tout le reste en clair
        if let secret, secret.count >= 8 { s = s.replacingOccurrences(of: secret, with: "[clé masquée]") }
        s = Masque.motif.stringByReplacingMatches(in: s, range: NSRange(s.startIndex..., in: s), withTemplate: "[clé masquée]")
        return Data(s.utf8)
    }
}

/// Attend un nombre de signaux (venus de n'importe quel fil), puis exécute une seule fois la suite sur le fil principal.
final class Cloture: @unchecked Sendable {
    private var restant: Int
    private var faite = false
    private var suite: (() -> Void)?
    init(signaux: Int) { restant = signaux }
    func alors(_ f: @escaping () -> Void) { DispatchQueue.main.async { self.suite = f; self.verifier() } }
    func signaler() { DispatchQueue.main.async { self.restant -= 1; self.verifier() } }
    func forcer() { DispatchQueue.main.async { self.restant = 0; self.verifier() } }
    private func verifier() {
        guard !faite, restant <= 0, let f = suite else { return }
        faite = true; f()
    }
}

/// Tampons partagés avec les gestionnaires de lecture (appelés hors du fil principal, un à la fois).
final class Tampon: @unchecked Sendable {
    var donnees = Data()
    var erreursBrutes = Data()
}
