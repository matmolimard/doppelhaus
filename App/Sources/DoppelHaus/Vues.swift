import SwiftUI
import AppKit
import WebKit
import UniformTypeIdentifiers

// MARK: - fenêtre principale

struct Principale: View {
    @EnvironmentObject var biblio: Bibliotheque
    @EnvironmentObject var reglages: Reglages
    @EnvironmentObject var moteur: Moteur
    @Etat private var selection: Selection?
    @Etat private var saisie: Saisie?
    @Etat private var aSupprimer: Selection?
    @Etat private var erreur: String?
    @ObservedObject private var alertes = Alertes.partagees

    /// Ce qu'on est en train de nommer.
    struct Saisie: Identifiable {
        enum Quoi { case projet, etage(UUID), piece(UUID, UUID?) }
        let id = UUID(); let quoi: Quoi; let titre: String
    }
    static let titreProjet = "Nom du projet (ex. « Maison de Lyon »)"
    static let titreEtage = "Nom de l'étage (ex. « Rez-de-chaussée »)"
    static let titrePiece = "Nom de la pièce (ex. « Chambre »)"

    /// Le projet (et l'étage) concernés par la sélection, pour « Ajouter ».
    private var contexte: (projet: Projet, etage: NoeudEtage?)? {
        guard let s = selection else { return biblio.projets.count == 1 ? (biblio.projets[0], nil) : nil }
        switch s {
        case .projet(let pid): return biblio.projets.first { $0.id == pid }.map { ($0, nil) }
        case let .etage(pid, eid): return biblio.projets.first { $0.id == pid }.map { p in (p, p.etages.first { $0.id == eid }) }
        case let .piece(pid, nid):
            guard let p = biblio.projets.first(where: { $0.id == pid }) else { return nil }
            return (p, p.etages.first { $0.pieces.contains { $0.id == nid } })
        }
    }

    init(selection initiale: Selection? = nil) { _selection = Etat(wrappedValue: initiale) }

    var body: some View {
        HStack(spacing: 0) {
            barre.frame(width: 260)
            Divider()
            detail.frame(maxWidth: .infinity, maxHeight: .infinity)
        }
        .sheet(item: $saisie) { s in NommerVue(titre: s.titre) { nom in creer(s.quoi, nom) } }
        .confirmationDialog(aSupprimer.map(titreSuppression) ?? "",
                            isPresented: Binding(get: { aSupprimer != nil }, set: { if !$0 { aSupprimer = nil } }),
                            presenting: aSupprimer) { s in
            Button("Mettre à la Corbeille", role: .destructive) { supprimer(s) }
            Button("Annuler", role: .cancel) {}
        } message: { s in Text(messageSuppression(s)) }
        .alert("Suppression impossible", isPresented: Binding(get: { erreur != nil }, set: { if !$0 { erreur = nil } })) {
            Button("OK") {}
        } message: { Text(erreur ?? "") }
        .alert("Attention", isPresented: Binding(get: { alertes.message != nil }, set: { if !$0 { alertes.message = nil } })) {
            Button("OK") {}
        } message: { Text(alertes.message ?? "") }
    }

    // MARK: suppression d'un étage ou d'une pièce

    private func titreSuppression(_ s: Selection) -> String {
        let nom = biblio.lieu(s)?.nom ?? ""
        if case .etage = s { return "Supprimer l'étage « \(nom) » ?" }
        return "Supprimer la pièce « \(nom) » ?"
    }

    private func messageSuppression(_ s: Selection) -> String {
        let n = biblio.piecesDe(s).count
        let quoi = n == 0 ? "Son dossier" : "L'étage et ses \(n) pièce\(n > 1 ? "s" : "")"
        return quoi + " (scans, photos, essais, balade) part à la Corbeille du Finder : on peut l'y récupérer, mais il disparaît de l'app."
    }

    private func supprimer(_ s: Selection) {
        let lieux = (biblio.lieu(s).map { [$0] } ?? []) + biblio.piecesDe(s)
        // Une pièce sert aussi à son étage : pas de suppression pendant que l'étage l'assemble.
        let parents = biblio.lieu(s).flatMap { Moteur.etageParent($0) }.map { [$0] } ?? []
        if let l = (lieux + parents).first(where: { moteur.travaille($0) }) {
            erreur = "L'agent travaille sur « \(l.nom) ». Arrête-le d'abord (onglet Essais et suivi), puis supprime."
            return
        }
        // Retirées d'abord : une demande restée en file recréerait le dossier qui vient de partir.
        lieux.forEach { moteur.retirer($0) }
        if let e = biblio.supprimer(s) { erreur = e; return }
        // La page ouverte vient de partir (elle-même, ou une pièce de l'étage supprimé) : on revient au projet.
        switch selection {
        case let sel? where sel != .projet(sel.projet) && biblio.lieu(sel) == nil: selection = .projet(s.projet)
        default: break
        }
    }

    // Barre latérale faite main : la vue à colonnes de SwiftUI restait vide dans l'app empaquetée.
    private var barre: some View {
        VStack(spacing: 0) {
            ScrollView {
                VStack(alignment: .leading, spacing: 2) {
                    if biblio.projets.isEmpty {
                        VStack(alignment: .leading, spacing: 10) {
                            Text("Aucun projet").font(.title3)
                            Button("Créer un projet") { saisie = .init(quoi: .projet, titre: Self.titreProjet) }.buttonStyle(.borderedProminent)
                        }.padding(12)
                    }
                    ForEach(biblio.projets) { p in
                        ligne(p.nom, "house", .projet(p.id), retrait: 0, gras: true).contextMenu { menuProjet(p, etage: nil) }
                        ForEach(p.etages) { e in
                            ligne(e.nom, "square.3.layers.3d", .etage(projet: p.id, etage: e.id), retrait: 14).contextMenu { menuProjet(p, etage: e) }
                            ForEach(e.pieces) { n in ligne(n.nom, "cube", .piece(projet: p.id, piece: n.id), retrait: 30).contextMenu { menuPiece(p, n) } }
                        }
                        ForEach(p.pieces) { n in ligne(n.nom, "cube", .piece(projet: p.id, piece: n.id), retrait: 14).contextMenu { menuPiece(p, n) } }
                        Spacer().frame(height: 10)
                    }
                }.padding(8)
            }
            Divider()
            HStack {
                Menu {
                    Button("Nouveau projet…") { saisie = .init(quoi: .projet, titre: Self.titreProjet) }
                    if let c = contexte {
                        Divider()
                        Button("Nouvel étage dans « \(c.projet.nom) »…") { saisie = .init(quoi: .etage(c.projet.id), titre: Self.titreEtage) }
                        if let e = c.etage {
                            Button("Nouvelle pièce dans « \(e.nom) »…") { saisie = .init(quoi: .piece(c.projet.id, e.id), titre: Self.titrePiece) }
                        }
                        Button("Nouvelle pièce hors étage…") { saisie = .init(quoi: .piece(c.projet.id, nil), titre: Self.titrePiece) }
                    }
                } label: { Label("Ajouter", systemImage: "plus") }
                .menuStyle(.borderlessButton).fixedSize()
                Spacer()
                SettingsLink { Image(systemName: "gearshape") }.buttonStyle(.borderless).help("Réglages")
            }.padding(10)
        }
        .background(Color(nsColor: .windowBackgroundColor))
    }

    private func ligne(_ nom: String, _ icone: String, _ s: Selection, retrait: CGFloat, gras: Bool = false) -> some View {
        let choisi = selection == s
        let l = biblio.lieu(s)
        return Button { selection = s } label: {
            HStack(spacing: 4) {
                Label(nom, systemImage: icone).font(gras ? .headline : .body)
                Spacer(minLength: 2)
                if let l, moteur.travaille(l) { ProgressView().controlSize(.mini) }
                else if let l, let r = moteur.rang(l) { Label("\(r)", systemImage: "clock").labelStyle(.titleAndIcon).font(.caption).foregroundStyle(.purple) }
            }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.vertical, 5).padding(.leading, 8 + retrait).padding(.trailing, 8)
                .background(RoundedRectangle(cornerRadius: 6).fill(choisi ? Color.accentColor.opacity(0.25) : .clear))
                .contentShape(Rectangle())
        }.buttonStyle(.plain)
    }

    @ViewBuilder private var detail: some View {
        switch selection {
        case .projet(let pid)?:
            if let p = biblio.projets.first(where: { $0.id == pid }) {
                ProjetVue(projet: p,
                          ajouterEtage: { saisie = .init(quoi: .etage(p.id), titre: Self.titreEtage) },
                          ajouterPiece: { saisie = .init(quoi: .piece(p.id, $0), titre: Self.titrePiece) },
                          ouvrir: { selection = $0 },
                          supprimer: { aSupprimer = $0 })
            } else { Accueil() }
        case let s?:
            if let l = biblio.lieu(s) { LieuVue(lieu: l, pieces: biblio.piecesDe(s)).id(l.dossier) } else { Accueil() }
        case nil:
            Accueil()
        }
    }

    @ViewBuilder private func menuProjet(_ p: Projet, etage e: NoeudEtage?) -> some View {
        Button("Nouvel étage…") { saisie = .init(quoi: .etage(p.id), titre: Self.titreEtage) }
        if let e { Button("Nouvelle pièce dans cet étage…") { saisie = .init(quoi: .piece(p.id, e.id), titre: Self.titrePiece) } }
        Button("Nouvelle pièce hors étage…") { saisie = .init(quoi: .piece(p.id, nil), titre: Self.titrePiece) }
        Divider()
        Button("Afficher dans le Finder") { NSWorkspace.shared.activateFileViewerSelecting([biblio.dossier(p)]) }
        if let e {
            Divider()
            Button("Supprimer l'étage…", role: .destructive) { aSupprimer = .etage(projet: p.id, etage: e.id) }
        }
    }

    @ViewBuilder private func menuPiece(_ p: Projet, _ n: NoeudPiece) -> some View {
        let s = Selection.piece(projet: p.id, piece: n.id)
        if let l = biblio.lieu(s) { Button("Afficher dans le Finder") { NSWorkspace.shared.activateFileViewerSelecting([l.dossier]) } }
        Divider()
        Button("Supprimer la pièce…", role: .destructive) { aSupprimer = s }
    }

    private func creer(_ q: Saisie.Quoi, _ nom: String) {
        switch q {
        case .projet: if let p = biblio.nouveauProjet(nom) { selection = .projet(p.id) }
        case .etage(let pid): if let e = biblio.nouvelEtage(nom, dans: pid) { selection = .etage(projet: pid, etage: e.id) }
        case .piece(let pid, let eid): if let n = biblio.nouvellePiece(nom, dans: pid, etage: eid) { selection = .piece(projet: pid, piece: n.id) }
        }
    }
}

/// La page d'un projet : ce qu'il contient, et les deux boutons pour le remplir.
struct ProjetVue: View {
    let projet: Projet
    let ajouterEtage: () -> Void
    let ajouterPiece: (UUID?) -> Void
    let ouvrir: (Selection) -> Void
    let supprimer: (Selection) -> Void
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                Label(projet.nom, systemImage: "house").font(.largeTitle.bold())
                Text("Un étage regroupe des pièces : chacune se génère seule, puis l'étage les raccorde en une seule balade. Une pièce isolée peut aussi rester hors étage.")
                    .foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                HStack(spacing: 12) {
                    Button(action: ajouterEtage) { Label("Ajouter un étage", systemImage: "square.3.layers.3d") }.controlSize(.large).buttonStyle(.borderedProminent)
                    Button { ajouterPiece(nil) } label: { Label("Ajouter une pièce hors étage", systemImage: "cube") }.controlSize(.large)
                }
                ForEach(projet.etages) { e in
                    GroupBox {
                        VStack(alignment: .leading, spacing: 8) {
                            if e.pieces.isEmpty { Text("Aucune pièce pour l'instant.").foregroundStyle(.secondary) }
                            ForEach(e.pieces) { n in ligneDePiece(n) }
                            HStack {
                                Button { ajouterPiece(e.id) } label: { Label("Ajouter une pièce", systemImage: "plus") }
                                Button { ouvrir(.etage(projet: projet.id, etage: e.id)) } label: { Label("Ouvrir l'étage", systemImage: "arrow.right.circle") }
                                Spacer()
                                Button(role: .destructive) { supprimer(.etage(projet: projet.id, etage: e.id)) } label: { Label("Supprimer l'étage", systemImage: "trash") }
                            }
                        }.frame(maxWidth: .infinity, alignment: .leading)
                    } label: { Label(e.nom, systemImage: "square.3.layers.3d").font(.headline) }
                }
                if !projet.pieces.isEmpty {
                    GroupBox {
                        VStack(alignment: .leading, spacing: 8) {
                            ForEach(projet.pieces) { n in ligneDePiece(n) }
                        }.frame(maxWidth: .infinity, alignment: .leading)
                    } label: { Text("Pièces hors étage").font(.headline) }
                }
            }.padding(30).frame(maxWidth: 720, alignment: .leading)
        }.frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
    }

    private func ligneDePiece(_ n: NoeudPiece) -> some View {
        let s = Selection.piece(projet: projet.id, piece: n.id)
        return HStack {
            Button { ouvrir(s) } label: { Label(n.nom, systemImage: "cube") }.buttonStyle(.link)
            Spacer()
            Button { supprimer(s) } label: { Image(systemName: "trash") }.buttonStyle(.borderless).help("Supprimer la pièce « \(n.nom) »")
        }
    }
}

struct NommerVue: View {
    let titre: String
    let valider: (String) -> Void
    @Etat private var nom = ""
    @Environment(\.dismiss) private var fermer
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(titre).font(.headline)
            TextField("", text: $nom).textFieldStyle(.roundedBorder).frame(width: 320).onSubmit(ok)
            HStack { Spacer(); Button("Annuler") { fermer() }; Button("Créer", action: ok).keyboardShortcut(.defaultAction).disabled(nom.trimmingCharacters(in: .whitespaces).isEmpty) }
        }.padding(20)
    }
    private func ok() { let n = nom.trimmingCharacters(in: .whitespaces); guard !n.isEmpty else { return }; valider(n); fermer() }
}

struct Accueil: View {
    @EnvironmentObject var reglages: Reglages
    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("DoppelHaus").font(.largeTitle.bold())
            Text("1. Crée un projet, puis ses étages et ses pièces (« Ajouter » en bas à gauche, ou clic sur le projet).\n2. Dans chaque pièce, dépose le scan Scaniverse, le scan OpenPlan3D et quelques photos.\n3. « Générer » : l'agent fabrique la maquette et te montre des images d'essai.\n4. Tu valides ou tu corriges ; il livre la balade 3D, à ouvrir ou à envoyer.")
                .fixedSize(horizontal: false, vertical: true)
            if !reglages.manques.isEmpty {
                GroupBox("Avant la première génération, il manque") {
                    VStack(alignment: .leading, spacing: 10) {
                        ForEach(reglages.manques, id: \.self) { Text("• " + $0) }
                        Divider()
                        InstallationVue()
                    }.frame(maxWidth: .infinity, alignment: .leading)
                }
                SettingsLink { Text("Ouvrir les réglages") }
            }
        }.padding(40).frame(maxWidth: 640, maxHeight: .infinity, alignment: .topLeading)
    }
}

// MARK: - une pièce ou un étage

struct LieuVue: View {
    let lieu: Lieu
    let pieces: [Lieu]
    @EnvironmentObject var moteur: Moteur
    @Etat private var onglet = 0
    @Etat private var rafraichir = 0

    var body: some View {
        let t = moteur.tour(lieu)
        VStack(spacing: 0) {
            HStack {
                Image(systemName: lieu.estEtage ? "square.3.layers.3d" : "cube").font(.title2)
                Text(lieu.nom).font(.title2.bold())
                Spacer()
                EtatBadge(lieu: lieu, tour: t)
            }.padding()
            Picker("", selection: $onglet) {
                Text("Fichiers").tag(0); Text("Essais et suivi").tag(1); Text("Modifications").tag(2); Text("Rendu").tag(3)
            }.pickerStyle(.segmented).labelsHidden().padding(.horizontal)
            Divider().padding(.top, 8)
            Group {
                switch onglet {
                case 0: FichiersVue(lieu: lieu, pieces: pieces) { onglet = 1 }
                case 1: SuiviVue(lieu: lieu, pieces: pieces, tour: t) { onglet = 3 }
                case 2: ModificationsVue(lieu: lieu, pieces: pieces) { onglet = 1 }
                default: RenduVue(lieu: lieu)
                }
            }.frame(maxWidth: .infinity, maxHeight: .infinity)
        }
        .id(rafraichir)
        .onReceive(t.$enCours) { _ in rafraichir += 1 }
    }
}

struct EtatBadge: View {
    let lieu: Lieu
    @ObservedObject var tour: Tour
    @EnvironmentObject var moteur: Moteur
    var body: some View {
        let (texte, couleur): (String, Color) = {
            if tour.enCours { return ("L'agent travaille…", .blue) }
            if let r = moteur.rang(lieu) { return ("En file d'attente (\(r))", .purple) }
            if tour.erreur != nil { return ("Erreur", .red) }
            switch lieu.etat?.etape {
            case "essais": return ("Essais à valider", .orange)
            case "termine": return ("Balade prête", .green)
            case "bloque": return ("L'agent attend une réponse", .orange)
            default: return (lieu.existe(lieu.balade) ? "Balade prête" : "Pas encore généré", .secondary)
            }
        }()
        HStack(spacing: 6) {
            if tour.enCours { ProgressView().controlSize(.small) }
            Text(texte).foregroundStyle(couleur)
            let c = lieu.suivi.coutUSD
            if c > 0 { Text(String(format: "· %.2f $", c)).foregroundStyle(.secondary).help("Coût cumulé pour ce lieu, au tarif de l'API (avec un abonnement, c'est un équivalent : il pèse sur tes limites d'usage)") }
        }
    }
}

// MARK: - onglet Fichiers

struct FichiersVue: View {
    let lieu: Lieu
    let pieces: [Lieu]
    let apresLancement: () -> Void
    @EnvironmentObject var moteur: Moteur
    @EnvironmentObject var reglages: Reglages
    @Etat private var fiche = Fiche()
    @Etat private var message: String?
    @Etat private var version = 0

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                if lieu.estEtage {
                    Depot(titre: "Scan OpenPlan3D de tout l'étage", aide: "OpenPlan3D → Export → « Full Dataset (ZIP) ». Un seul passage lent sur tout l'étage, portes ouvertes, sans prendre l'escalier.",
                          present: lieu.existe(lieu.openplan), types: [.zip], plusieurs: false) { deposer($0, .openplan) }
                    GroupBox("Pièces de l'étage") {
                        VStack(alignment: .leading, spacing: 6) {
                            if pieces.isEmpty { Text("Aucune pièce : clic droit sur l'étage → « Nouvelle pièce dans cet étage ».").foregroundStyle(.secondary) }
                            ForEach(pieces, id: \.dossier) { p in
                                HStack {
                                    Text(p.nom); Spacer()
                                    let (t, c): (String, Color) = moteur.travaille(p) ? ("en cours", .blue)
                                        : moteur.enFile(p) ? ("en file d'attente", .purple)
                                        : p.etat?.etape == "essais" ? ("essais à valider", .orange)
                                        : p.etat?.etape == "bloque" ? ("attend ta réponse", .orange)
                                        : p.existe(p.balade) ? ("balade prête ✓", .green) : ("à générer d'abord", .secondary)
                                    Text(t).foregroundStyle(c)
                                }
                            }
                            Text("Chaque pièce se génère d'abord seule ; l'étage les raccorde ensuite sur le plan. Tu peux tout lancer d'un coup : l'étage attend dans la file que ses pièces soient terminées.").font(.caption).foregroundStyle(.secondary)
                        }.frame(maxWidth: .infinity, alignment: .leading)
                    }
                } else {
                    Depot(titre: "Scan Scaniverse (obligatoire)", aide: "Scaniverse, mode Mesh, traitement Area : un scan lent en aller-retour, lumières allumées, plafond et angles visés. Export GLB, sans raw data.",
                          present: lieu.existe(lieu.scaniverse), types: [UTType(filenameExtension: "glb") ?? .data], plusieurs: false) { deposer($0, .scaniverse) }
                    Depot(titre: "Scan OpenPlan3D (conseillé)", aide: "Pour les cotes : OpenPlan3D → Export → « Full Dataset (ZIP) ».",
                          present: lieu.existe(lieu.openplan), types: [.zip], plusieurs: false) { deposer($0, .openplan) }
                    Depot(titre: "Photos (\(lieu.listePhotos().count))", aide: "Ce que le scan rend mal : portes, fenêtres, verrières, luminaires, tableaux, papier peint.",
                          present: !lieu.listePhotos().isEmpty, types: [.image], plusieurs: true) { deposer($0, .photo) }
                }
                GroupBox("Ce qui ne se voit pas sur le scan") {
                    Form {
                        TextField("Hauteur sous plafond", text: $fiche.hauteurPlafond, prompt: Text("ex. 2,45 m"))
                        TextField("Ce qui reste blanc", text: $fiche.resteBlanc, prompt: Text("ex. plafond, menuiseries, mur du fond"))
                        TextField("Couleurs à essayer", text: $fiche.couleurs, prompt: Text("ex. sauge, bleu-gris, terracotta"))
                        TextField("Remarques", text: $fiche.remarques, prompt: Text("ex. porte coulissante à gauche de l'entrée"), axis: .vertical).lineLimit(2...5)
                    }.onChange(of: fiche) { _, f in lieu.fiche = f }
                }
                if let m = message { Text(m).foregroundStyle(.red) }
                if let r = moteur.rang(lieu) {
                    let attend = lieu.estEtage ? moteur.piecesNonPretes(lieu) : []
                    Label(attend.isEmpty ? "En file d'attente (\(r)) : il partira dès qu'une place se libère."
                                         : "En file d'attente : l'étage partira quand ses pièces seront terminées — " + attend.joined(separator: ", ") + ".",
                          systemImage: "clock").foregroundStyle(.purple).fixedSize(horizontal: false, vertical: true)
                }
                HStack {
                    let manques = lieu.manque + reglages.manques
                    Button {
                        moteur.demander(.essais, lieu: lieu); apresLancement()
                    } label: { Label(lieu.etat == nil && !lieu.existe(lieu.balade) ? "Générer" : "Tout regénérer", systemImage: "wand.and.stars") }
                    .controlSize(.large).buttonStyle(.borderedProminent)
                    .disabled(!manques.isEmpty || moteur.occupe(lieu))
                    if !manques.isEmpty { Text("Il manque : " + manques.joined(separator: ", ")).foregroundStyle(.secondary) }
                }
            }.padding().id(version)
        }
        .onAppear { fiche = lieu.fiche }
    }

    private func deposer(_ urls: [URL], _ g: Lieu.Genre) {
        message = nil
        for u in urls { if let e = lieu.deposer(u, comme: g) { message = e } }
        version += 1
    }
}

/// Une zone où l'on dépose (ou choisit) un fichier.
struct Depot: View {
    let titre: String, aide: String, present: Bool
    let types: [UTType]
    let plusieurs: Bool
    let recevoir: ([URL]) -> Void
    @Etat private var survol = false

    var body: some View {
        HStack(alignment: .top, spacing: 12) {
            Image(systemName: present ? "checkmark.circle.fill" : "arrow.down.doc").font(.title).foregroundStyle(present ? .green : .secondary)
            VStack(alignment: .leading, spacing: 4) {
                Text(titre).font(.headline)
                Text(aide).font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }
            Spacer()
            Button(present && !plusieurs ? "Remplacer…" : "Choisir…") {
                let o = NSOpenPanel(); o.allowedContentTypes = types; o.allowsMultipleSelection = plusieurs
                if o.runModal() == .OK { recevoir(o.urls) }
            }
        }
        .padding(12)
        .background(RoundedRectangle(cornerRadius: 10).strokeBorder(style: StrokeStyle(lineWidth: 1.5, dash: [6])).foregroundStyle(survol ? Color.accentColor : .secondary.opacity(0.5)))
        .onDrop(of: [.fileURL], isTargeted: $survol) { fournisseurs in
            var urls: [URL] = []
            let g = DispatchGroup()
            for f in fournisseurs {
                g.enter()
                _ = f.loadObject(ofClass: URL.self) { u, _ in if let u { DispatchQueue.main.async { urls.append(u) } }; g.leave() }
            }
            g.notify(queue: .main) { if !urls.isEmpty { recevoir(plusieurs ? urls : [urls[0]]) } }
            return true
        }
    }
}

/// Des images jointes à une remarque : vignettes, retrait, « Joindre… » ou glisser-déposer.
struct PiecesJointes: View {
    @Binding var images: [URL]
    @Etat private var survol = false
    var body: some View {
        HStack(spacing: 8) {
            ForEach(images, id: \.self) { u in
                ZStack(alignment: .topTrailing) {
                    if let im = NSImage(contentsOf: u) { Image(nsImage: im).resizable().scaledToFill().frame(width: 64, height: 64).clipShape(RoundedRectangle(cornerRadius: 6)) }
                    Button { images.removeAll { $0 == u } } label: { Image(systemName: "xmark.circle.fill") }.buttonStyle(.plain).padding(2)
                }.help(u.lastPathComponent)
            }
            Button {
                let o = NSOpenPanel(); o.allowedContentTypes = [.image]; o.allowsMultipleSelection = true
                if o.runModal() == .OK { images += o.urls }
            } label: { Label(images.isEmpty ? "Joindre des images…" : "Ajouter", systemImage: "photo.badge.plus") }
            if images.isEmpty { Text("ou glisse-les ici (inspiration, catalogue, croquis)").font(.caption).foregroundStyle(.secondary) }
            Spacer()
        }
        .padding(6)
        .background(RoundedRectangle(cornerRadius: 8).strokeBorder(style: StrokeStyle(lineWidth: 1, dash: [4])).foregroundStyle(survol ? Color.accentColor : .secondary.opacity(0.4)))
        .onDrop(of: [.fileURL], isTargeted: $survol) { fournisseurs in
            for f in fournisseurs {
                _ = f.loadObject(ofClass: URL.self) { u, _ in
                    if let u, ["jpg", "jpeg", "png", "heic", "webp", "gif", "tiff"].contains(u.pathExtension.lowercased()) {
                        DispatchQueue.main.async { images.append(u) }
                    }
                }
            }
            return true
        }
    }
}

// MARK: - onglet Essais et suivi

struct SuiviVue: View {
    let lieu: Lieu
    let pieces: [Lieu]
    @ObservedObject var tour: Tour
    let versRendu: () -> Void
    @EnvironmentObject var moteur: Moteur
    @Etat private var remarques = ""
    @Etat private var jointes: [URL] = []
    @Etat private var zoom: URL?

    /// Remarques + images jointes (copiées dans le dossier du lieu), puis on vide le formulaire.
    private func envoi() -> String {
        let t = Lieu.avecImages(remarques.trimmingCharacters(in: .whitespacesAndNewlines), lieu.joindre(jointes))
        remarques = ""; jointes = []; return t
    }

    var body: some View {
        HSplitView {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    if let r = moteur.rang(lieu) {
                        GroupBox {
                            VStack(alignment: .leading, spacing: 8) {
                                Label(r == 1 ? "En file d'attente : c'est le prochain." : "En file d'attente : \(r - 1) génération(s) avant.", systemImage: "clock")
                                let attend = lieu.estEtage ? moteur.piecesNonPretes(lieu) : []
                                if !attend.isEmpty {
                                    Text("L'étage partira quand ses pièces seront terminées : " + attend.joined(separator: ", ") + ".")
                                        .foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                                }
                                Button("Retirer de la file") { moteur.retirer(lieu) }
                            }.frame(maxWidth: .infinity, alignment: .leading)
                        }
                    }
                    if let e = tour.erreur {
                        Text(e).foregroundStyle(.red).textSelection(.enabled)
                        if !moteur.occupe(lieu) && lieu.suivi.session != nil {
                            Button { moteur.demander(.reprendre, lieu: lieu) } label: { Label("Reprendre où il en était", systemImage: "arrow.clockwise") }
                                .buttonStyle(.borderedProminent)
                        }
                    } else if !moteur.occupe(lieu) && lieu.etat == nil && lieu.suivi.session != nil && lieu.existe(lieu.journal) {
                        Text("Le dernier tour s'est arrêté sans compte rendu (l'app a peut-être été fermée pendant qu'il tournait).").foregroundStyle(.orange)
                        Button { moteur.demander(.reprendre, lieu: lieu) } label: { Label("Reprendre où il en était", systemImage: "arrow.clockwise") }
                            .buttonStyle(.borderedProminent)
                    }
                    if let etat = lieu.etat, !moteur.occupe(lieu) {
                        if let r = etat.resume { Text(r).font(.title3).fixedSize(horizontal: false, vertical: true) }
                        let images = (etat.images ?? []).map { lieu.dossier.appendingPathComponent($0) }.filter { lieu.existe($0) }
                        if !images.isEmpty {
                            LazyVGrid(columns: [GridItem(.adaptive(minimum: 260))], spacing: 10) {
                                ForEach(images, id: \.self) { u in
                                    if let im = NSImage(contentsOf: u) {
                                        Image(nsImage: im).resizable().scaledToFit().clipShape(RoundedRectangle(cornerRadius: 6))
                                            .onTapGesture { zoom = u }.help(u.lastPathComponent)
                                    }
                                }
                            }
                        }
                        if let q = etat.questions, !q.isEmpty {
                            GroupBox("L'agent te demande") { VStack(alignment: .leading) { ForEach(q, id: \.self) { Text("• " + $0) } }.frame(maxWidth: .infinity, alignment: .leading) }
                        }
                        switch etat.etape {
                        case "essais":
                            Text("Tes remarques (facultatif) :").font(.headline)
                            TextEditor(text: $remarques).frame(minHeight: 70).border(.quaternary)
                            PiecesJointes(images: $jointes)
                            HStack {
                                Button { moteur.demander(.valider(envoi()), lieu: lieu) } label: { Label("C'est bon, fais la balade", systemImage: "checkmark") }
                                    .buttonStyle(.borderedProminent)
                                Button { moteur.demander(.corriger(envoi()), lieu: lieu) } label: { Label("Corrige et refais les essais", systemImage: "arrow.uturn.backward") }
                                    .disabled(remarques.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty && jointes.isEmpty)
                            }
                        case "bloque":
                            TextEditor(text: $remarques).frame(minHeight: 70).border(.quaternary)
                            PiecesJointes(images: $jointes)
                            Button("Répondre") { moteur.demander(.repondre(envoi()), lieu: lieu) }
                                .disabled(remarques.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty && jointes.isEmpty)
                        case "termine":
                            Button { versRendu() } label: { Label("Voir la balade", systemImage: "play.circle") }.buttonStyle(.borderedProminent)
                        default: EmptyView()
                        }
                    } else if !moteur.occupe(lieu) && lieu.etat == nil && lieu.suivi.session == nil {
                        Text("Rien en cours. Lance la génération depuis l'onglet Fichiers.").foregroundStyle(.secondary)
                    }
                    if tour.enCours {
                        HStack { ProgressView(); Text("L'agent travaille. Une pièce prend de quelques minutes à une heure, rendus compris ; tu peux laisser l'app tourner.") }
                        Button("Arrêter", role: .destructive) { moteur.arreter(lieu) }
                    }
                }.padding().frame(maxWidth: .infinity, alignment: .leading)
            }.frame(minWidth: 420)
            Journal(tour: tour).frame(minWidth: 260, idealWidth: 340)
        }
        .sheet(item: $zoom) { u in
            VStack { if let im = NSImage(contentsOf: u) { Image(nsImage: im).resizable().scaledToFit() }; Button("Fermer") { zoom = nil }.keyboardShortcut(.cancelAction) }
                .padding().frame(minWidth: 900, minHeight: 620)
        }
    }
}

extension URL: @retroactive Identifiable { public var id: String { absoluteString } }

struct Journal: View {
    @ObservedObject var tour: Tour
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text("Journal de l'agent").font(.headline).padding(8)
            ScrollViewReader { lecteur in
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 4) {
                        ForEach(Array(tour.lignes.enumerated()), id: \.offset) { i, l in
                            Text(l).font(l.hasPrefix("  · ") ? .caption.monospaced() : .callout).foregroundStyle(l.hasPrefix("  · ") ? .secondary : .primary)
                                .textSelection(.enabled).id(i)
                        }
                    }.padding(8)
                }
                .onChange(of: tour.lignes.count) { _, n in if n > 0 { lecteur.scrollTo(n - 1, anchor: .bottom) } }
            }
        }.background(Color(nsColor: .textBackgroundColor))
    }
}

// MARK: - onglet Modifications

struct ModificationsVue: View {
    let lieu: Lieu
    let pieces: [Lieu]
    let apresLancement: () -> Void
    @EnvironmentObject var moteur: Moteur
    @Etat private var texte = ""
    @Etat private var jointes: [URL] = []
    @Etat private var liste: [Modification] = []

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Décris ce que tu veux changer : une couleur à ajouter, des rails, un meuble à retirer, une porte mal placée, un autre papier peint…")
                .foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            TextEditor(text: $texte).frame(minHeight: 110).border(.quaternary)
            PiecesJointes(images: $jointes)
            HStack {
                Button {
                    let t = texte.trimmingCharacters(in: .whitespacesAndNewlines), chemins = lieu.joindre(jointes)
                    let m = Modification(texte: t, images: chemins.isEmpty ? nil : chemins)
                    liste.insert(m, at: 0); lieu.modifications = liste
                    moteur.demander(.modifier(Lieu.avecImages(t, chemins)), lieu: lieu); texte = ""; jointes = []; apresLancement()
                } label: { Label("Envoyer à l'agent", systemImage: "paperplane") }
                .buttonStyle(.borderedProminent)
                .disabled((texte.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty && jointes.isEmpty) || moteur.occupe(lieu) || lieu.suivi.session == nil)
                if lieu.suivi.session == nil { Text("Génère d'abord la pièce (onglet Fichiers).").foregroundStyle(.secondary) }
            }
            Divider()
            Text("Historique").font(.headline)
            List(liste) { m in
                VStack(alignment: .leading) {
                    Text(m.date.formatted(date: .abbreviated, time: .shortened)).font(.caption).foregroundStyle(.secondary)
                    Text(m.texte)
                    if let im = m.images, !im.isEmpty {
                        HStack { ForEach(im, id: \.self) { c in
                            if let i = NSImage(contentsOf: lieu.dossier.appendingPathComponent(c)) {
                                Image(nsImage: i).resizable().scaledToFill().frame(width: 48, height: 48).clipShape(RoundedRectangle(cornerRadius: 4))
                            }
                        } }
                    }
                }
            }
        }.padding()
        .onAppear { liste = lieu.modifications }
    }
}

// MARK: - onglet Rendu

struct RenduVue: View {
    let lieu: Lieu
    var body: some View {
        if lieu.existe(lieu.balade) {
            VStack(spacing: 0) {
                HStack {
                    Button { NSWorkspace.shared.open(lieu.balade) } label: { Label("Ouvrir dans le navigateur", systemImage: "safari") }
                    Button { NSWorkspace.shared.activateFileViewerSelecting([lieu.balade]) } label: { Label("Afficher dans le Finder", systemImage: "folder") }
                    Spacer()
                    Text("Un seul fichier : il s'envoie tel quel (AirDrop, mail) et s'ouvre dans n'importe quel navigateur.").font(.caption).foregroundStyle(.secondary)
                }.padding(8)
                PageWeb(url: lieu.balade)
            }
        } else {
            Text("Pas encore de balade : génère la pièce, valide les essais, et elle apparaîtra ici.").foregroundStyle(.secondary)
        }
    }
}

struct PageWeb: NSViewRepresentable {
    let url: URL
    func makeNSView(context: Context) -> Silencieux {
        let w = WKWebView(); w.loadFileURL(url, allowingReadAccessTo: url.deletingLastPathComponent())
        let c = Silencieux(); w.translatesAutoresizingMaskIntoConstraints = false; c.addSubview(w)
        NSLayoutConstraint.activate([w.leadingAnchor.constraint(equalTo: c.leadingAnchor), w.trailingAnchor.constraint(equalTo: c.trailingAnchor),
                                     w.topAnchor.constraint(equalTo: c.topAnchor), w.bottomAnchor.constraint(equalTo: c.bottomAnchor)])
        return c
    }
    func updateNSView(_ c: Silencieux, context: Context) {}

    /// Une touche que la page ne retient pas (les flèches, pour marcher) remonte de la vue web vers la fenêtre,
    /// qui la refuse d'un « tac » système à chaque répétition. Ce conteneur l'absorbe.
    final class Silencieux: NSView {
        override func keyDown(with e: NSEvent) {}
        override func keyUp(with e: NSEvent) {}
    }
}

// MARK: - réglages

struct ReglagesVue: View {
    @EnvironmentObject var reglages: Reglages
    @Etat private var cle = ""
    @Etat private var erreurCle: String?
    var body: some View {
        Form {
            Section("Compte Claude") {
                Picker("Payer avec", selection: $reglages.compte) {
                    Text("Une clé API (à l'usage)").tag("api")
                    Text("Mon abonnement Claude (Pro, Max), par mon Claude Code").tag("abonnement")
                }.pickerStyle(.radioGroup)
                if reglages.parAbonnement {
                    Text("L'app passe par Claude Code connecté à ton abonnement. S'il ne l'est pas : dans le Terminal, tape « claude » puis « /login ». Facultatif : un jeton longue durée (« claude setup-token » dans le Terminal), à coller ici.")
                        .font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                    SecureField("sk-ant-oat… (facultatif)", text: $cle)
                } else {
                    SecureField("sk-ant-…", text: $cle)
                    Link("Créer une clé sur console.anthropic.com", destination: URL(string: "https://console.anthropic.com/settings/keys")!)
                }
                HStack {
                    Button("Enregistrer dans le trousseau") { erreurCle = reglages.enregistrerCle(cle); if erreurCle == nil { cle = "" } }.disabled(cle.isEmpty)
                    if reglages.cleRenseignee { Button("Effacer") { erreurCle = reglages.enregistrerCle("") } }
                    Text(reglages.cleRenseignee ? (reglages.parAbonnement ? "Jeton enregistré ✓" : "Clé enregistrée ✓")
                         : (reglages.parAbonnement ? "Connexion de Claude Code" : "Aucune clé"))
                        .foregroundStyle(reglages.cleRenseignee || reglages.parAbonnement ? .green : .secondary)
                }
                if let e = erreurCle { Text(e).foregroundStyle(.red) }
            }
            Section("Modèle") {
                Picker("Modèle", selection: $reglages.modele) { ForEach(MODELES, id: \.id) { Text($0.nom).tag($0.id) } }
                Picker("Cuisson de la balade", selection: $reglages.cuisson) {
                    Text("Finale — la plus belle lumière").tag("finale")
                    Text("Économe — trois fois moins de calcul, le Mac chauffe moins").tag("econome")
                }
                Text("Les images d'essai sont toujours en brouillon rapide ; ce réglage ne joue que sur la balade validée.")
                    .font(.caption).foregroundStyle(.secondary)
                Picker("Générations en même temps", selection: $reglages.simultanes) { ForEach(1...3, id: \.self) { Text("\($0)").tag($0) } }
                Text("Les autres attendent dans la file, dans l'ordre des clics. Chaque génération lance Blender : au-delà d'une, le Mac chauffe et chaque rendu ralentit.")
                    .font(.caption).foregroundStyle(.secondary)
            }
            Section("Outils") {
                Ligne(nom: "Blender", url: reglages.blender, aide: "Bouton « Installer » ci-dessous, ou depuis blender.org.")
                Ligne(nom: "Claude Code", url: reglages.claude, aide: "Bouton « Installer » ci-dessous.")
                Ligne(nom: "Moteur", url: reglages.moteur, aide: "Fourni avec l'app.")
                InstallationVue()
                Button("Vérifier à nouveau") { reglages.detecter() }
            }
        }.formStyle(.grouped).padding()
    }
    struct Ligne: View {
        let nom: String, url: URL?, aide: String
        var body: some View {
            VStack(alignment: .leading, spacing: 2) {
                HStack { Text(nom); Spacer(); Text(url == nil ? "introuvable" : "trouvé ✓").foregroundStyle(url == nil ? .red : .green) }
                Text(url?.path ?? aide).font(.caption).foregroundStyle(.secondary).textSelection(.enabled)
            }
        }
    }
}
