import Foundation

/// Auto-test : bibliothèque jetable, un projet, un étage, une pièce, dépôt de fichiers, puis un tour de moteur
/// avec un FAUX agent (script shell qui imite la sortie stream-json de Claude Code et écrit etat.json).
/// Vérifie la mécanique de l'app, pas la qualité de l'agent. Sortie 0 si tout passe.
@MainActor
enum Verification {
    static var echecs = 0
    static func verifier(_ ok: Bool, _ quoi: String) { print((ok ? "ok     " : "ÉCHEC  ") + quoi); if !ok { echecs += 1 } }

    static func lancer() async -> Int32 {
        let fm = FileManager.default
        let tmp = fm.temporaryDirectory.appendingPathComponent("doppelhaus-verif-\(UUID().uuidString.prefix(8))")
        defer { try? fm.removeItem(at: tmp) }
        try? fm.createDirectory(at: tmp, withIntermediateDirectories: true)

        // faux agent
        let faux = tmp.appendingPathComponent("faux-claude.sh")
        try? """
        #!/bin/bash
        # imite claude -p … --output-format stream-json
        echo "$@" > travail/arguments.txt
        env | grep '^M3D_' > travail/env.txt
        env | grep -oE '^(ANTHROPIC_API_KEY|CLAUDE_CODE_OAUTH_TOKEN|DOPPELHAUS_[A-Z]+|CLAUDE_CODE_SUBPROCESS_ENV_SCRUB)=' >> travail/env.txt
        echo "{\"type\":\"assistant\",\"message\":{\"content\":[{\"type\":\"text\",\"text\":\"diag ${ANTHROPIC_API_KEY:-aucune}\"}]}}"
        echo '{"type":"system","subtype":"init","session_id":"sess-123"}'
        echo '{"type":"assistant","session_id":"sess-123","message":{"content":[{"type":"text","text":"Je lis la procédure."},{"type":"tool_use","name":"Bash","input":{"command":"ls","description":"Inventaire du dossier"}}]}}'
        mkdir -p sortie/essais && printf 'P6 1 1 255 abc' > sortie/essais/vue.ppm
        cat > etat.json <<J
        {"etape":"essais","resume":"Trois vues d'essai.","questions":["La porte est-elle à gauche ?"],"images":["sortie/essais/vue.ppm"]}
        J
        echo '{"type":"result","subtype":"success","session_id":"sess-123","total_cost_usd":0.42,"is_error":false}'
        """.write(to: faux, atomically: true, encoding: .utf8)
        try? fm.setAttributes([.posixPermissions: 0o755], ofItemAtPath: faux.path)
        setenv("DOPPELHAUS_CLAUDE", faux.path, 1)
        setenv("DOPPELHAUS_CLE", "sk-ant-test", 1)
        if ProcessInfo.processInfo.environment["DOPPELHAUS_MOTEUR"] == nil {
            // depuis le dépôt : App/.build/…/DoppelHaus → moteur/ à la racine
            var d = URL(fileURLWithPath: CommandLine.arguments[0]).resolvingSymlinksInPath()
            for _ in 0..<6 { d.deleteLastPathComponent(); if fm.fileExists(atPath: d.appendingPathComponent("moteur/PROCEDURE.md").path) { break } }
            setenv("DOPPELHAUS_MOTEUR", d.appendingPathComponent("moteur").path, 1)
        }

        let b = Bibliotheque(racine: tmp.appendingPathComponent("bib"))
        b.sansCorbeille = true   // l'auto-test ne remplit pas la Corbeille de l'utilisateur
        let p = b.nouveauProjet("Maison de Lyon")!
        verifier(b.projets.count == 1 && fm.fileExists(atPath: b.dossier(p).appendingPathComponent("projet.json").path), "projet créé sur le disque")
        let e = b.nouvelEtage("Rez-de-chaussée", dans: p.id)!
        let n = b.nouvellePiece("Chambre d'amis", dans: p.id, etage: e.id)!
        let n2 = b.nouvellePiece("Chambre d'amis", dans: p.id, etage: e.id)!
        verifier(n.dossier == "chambre-d-amis" && n2.dossier == "chambre-d-amis-2", "dossiers lisibles et uniques (\(n.dossier), \(n2.dossier))")
        b.recharger()
        verifier(b.projets.first?.etages.first?.pieces.count == 2, "arborescence relue depuis projet.json")
        guard let l = b.lieu(.piece(projet: p.id, piece: n.id)) else { verifier(false, "pièce retrouvée"); return 1 }
        verifier(b.piecesDe(.etage(projet: p.id, etage: e.id)).count == 2, "pièces de l'étage")

        verifier(l.manque == ["le scan Scaniverse (.glb)"], "génération refusée sans scan")
        let glb = tmp.appendingPathComponent("Scaniverse 2026-12-12.glb"); try? Data("glTF".utf8).write(to: glb)
        let mauvais = tmp.appendingPathComponent("scan.obj"); try? Data().write(to: mauvais)
        verifier(l.deposer(mauvais, comme: .scaniverse) != nil, "un .obj est refusé comme scan Scaniverse")
        verifier(l.deposer(glb, comme: .scaniverse) == nil && l.existe(l.scaniverse), "scan rangé sous entrees/scaniverse.glb")
        let photo = tmp.appendingPathComponent("porte.HEIC"); try? Data().write(to: photo)
        verifier(l.deposer(photo, comme: .photo) == nil && l.listePhotos().count == 1, "photo rangée")
        verifier(l.manque.isEmpty, "plus rien ne manque côté pièce")
        verifier(l.deposer(l.scaniverse, comme: .scaniverse) == nil && l.existe(l.scaniverse), "redéposer le scan déjà en place ne l'efface pas")
        let glb2 = tmp.appendingPathComponent("autre.glb"); try? Data("glTF-2".utf8).write(to: glb2)
        verifier(l.deposer(glb2, comme: .scaniverse) == nil && (try? Data(contentsOf: l.scaniverse)) == Data("glTF-2".utf8), "remplacer le scan")
        let absent = tmp.appendingPathComponent("disparu.glb")
        verifier(l.deposer(absent, comme: .scaniverse) != nil && (try? Data(contentsOf: l.scaniverse)) == Data("glTF-2".utf8),
                 "copie ratée : l'ancien scan reste intact")
        l.fiche = Fiche(hauteurPlafond: "2,45 m", resteBlanc: "plafond", couleurs: "sauge", remarques: "")
        verifier(l.fiche.hauteurPlafond == "2,45 m", "fiche enregistrée")

        let r = Reglages(); r.compte = "api"
        verifier(r.moteur != nil, "dossier moteur trouvé (\(r.moteur?.path ?? "—"))")
        if r.blender == nil { print("note   Blender absent : le test fournit un faux chemin") ; r.blender = URL(fileURLWithPath: "/usr/bin/true") }
        let m = Moteur(reglages: r)
        let msg = m.message(.essais, lieu: l, pieces: [])
        verifier(msg.contains("2,45 m") && msg.contains("entrees/scaniverse.glb") && msg.contains("1 photo"), "message de l'agent : fiche et fichiers")

        // un journal laissé par une version précédente : clé en clair, lisible par tous
        try? fm.createDirectory(at: l.journal.deletingLastPathComponent(), withIntermediateDirectories: true)
        try? Data("ancien sk-ant-test\n".utf8).write(to: l.journal)
        try? fm.setAttributes([.posixPermissions: 0o644], ofItemAtPath: l.journal.path)
        m.lancer(.essais, lieu: l)
        let t = m.tour(l)
        verifier(t.enCours, "tour lancé")
        for _ in 0..<100 where t.enCours { try? await Task.sleep(nanoseconds: 100_000_000) }
        try? await Task.sleep(nanoseconds: 300_000_000)
        verifier(!t.enCours && t.erreur == nil, "tour terminé sans erreur \(t.erreur ?? "")")
        verifier(l.etat?.etape == "essais" && l.etat?.questions?.count == 1, "etat.json lu : essais + 1 question")
        verifier(l.suivi.session == "sess-123", "session retenue pour reprendre")
        verifier(abs(l.suivi.coutUSD - 0.42) < 0.001, "coût cumulé (\(l.suivi.coutUSD) $)")
        verifier(t.lignes.contains("Je lis la procédure.") && t.lignes.contains { $0.contains("Inventaire du dossier") }, "journal lisible")
        let args = (try? String(contentsOf: l.dossier.appendingPathComponent("travail/arguments.txt"), encoding: .utf8)) ?? ""
        verifier(args.contains("--model claude-opus-5-5") && !args.contains("--resume"), "premier tour : modèle, sans reprise")
        let env = (try? String(contentsOf: l.dossier.appendingPathComponent("travail/env.txt"), encoding: .utf8)) ?? ""
        verifier(env.contains("M3D_MOTEUR=") && env.contains("M3D_BLENDER=") && env.contains("M3D_PYTHON=") && env.contains("M3D_CUISSON=finale"), "variables M3D_* transmises (cuisson finale par défaut)")
        verifier(env.contains("ANTHROPIC_API_KEY=") && !env.contains("CLAUDE_CODE_OAUTH_TOKEN="), "mode clé API : la clé passe, pas de jeton")
        verifier(fm.fileExists(atPath: l.journal.path), "journal brut écrit dans travail/")
        verifier(!env.contains("DOPPELHAUS_") && env.contains("CLAUDE_CODE_SUBPROCESS_ENV_SCRUB="), "environnement de l'agent : pas de variable de l'app, identifiants retirés aux commandes")
        let brut = (try? String(contentsOf: l.journal, encoding: .utf8)) ?? ""
        verifier(brut.contains("ancien [clé masquée]") && brut.contains("diag [clé masquée]") && !brut.contains("sk-ant-test") && !t.lignes.contains { $0.contains("sk-ant-test") },
                 "clé affichée par l'agent : masquée dans le journal et à l'écran")
        verifier(String(data: Masque(secret: nil).appliquer(Data("x sk-ant-api03-AbCdEfGh123 y".utf8)), encoding: .utf8) == "x [clé masquée] y",
                 "toute clé Anthropic est masquée, même inconnue")
        verifier(String(decoding: Masque(secret: "sk-ant-test").appliquer(Data([0xFF]) + Data(" sk-ant-test".utf8)), as: UTF8.self).hasSuffix(" [clé masquée]"),
                 "un octet invalide ne fait pas passer la clé en clair")
        let attr = try? fm.attributesOfItem(atPath: l.journal.path)
        verifier((attr?[.posixPermissions] as? Int) == 0o600, "journal lisible par son seul propriétaire")

        m.lancer(.valider("plus clair"), lieu: l)
        for _ in 0..<100 where t.enCours { try? await Task.sleep(nanoseconds: 100_000_000) }
        try? await Task.sleep(nanoseconds: 300_000_000)
        let args2 = (try? String(contentsOf: l.dossier.appendingPathComponent("travail/arguments.txt"), encoding: .utf8)) ?? ""
        verifier(args2.contains("--resume sess-123") && args2.contains("plus clair"), "validation : reprise de la session, remarques passées")
        verifier(abs(l.suivi.coutUSD - 0.84) < 0.001, "coût cumulé sur deux tours")

        r.compte = "abonnement"; setenv("DOPPELHAUS_CLE", "sk-ant-oat01-test", 1); setenv("ANTHROPIC_API_KEY", "heritee", 1)
        m.lancer(.repondre("oui"), lieu: l)
        for _ in 0..<100 where t.enCours { try? await Task.sleep(nanoseconds: 100_000_000) }
        try? await Task.sleep(nanoseconds: 300_000_000)
        let env3 = (try? String(contentsOf: l.dossier.appendingPathComponent("travail/env.txt"), encoding: .utf8)) ?? ""
        verifier(env3.contains("CLAUDE_CODE_OAUTH_TOKEN=") && !env3.contains("ANTHROPIC_API_KEY="), "mode abonnement : jeton passé, clé API héritée retirée")
        unsetenv("DOPPELHAUS_CLE")
        verifier(r.manques.isEmpty || !r.manques.contains { $0.contains("clé API") }, "mode abonnement : aucune clé exigée")

        verifier(m.message(.reprendre, lieu: l, pieces: []).contains("arrière-plan"), "reprise : message qui explique l'arrêt")
        let img = tmp.appendingPathComponent("inspiration cuisine.png"); try? Data("png".utf8).write(to: img)
        let ch = l.joindre([img])
        verifier(ch.count == 1 && ch[0].hasPrefix("entrees/references/") && l.existe(l.dossier.appendingPathComponent(ch[0])), "image jointe copiée dans le dossier (\(ch.first ?? "—"))")
        let avec = Lieu.avecImages("refais la cuisine", ch)
        verifier(avec.contains("refais la cuisine") && avec.contains(ch[0]) && avec.contains("Read"), "message : images jointes listées pour l'agent")
        let msgM = m.message(.modifier("une lampe"), lieu: l, pieces: [])
        verifier(msgM.contains("Ne recuis PAS") && msgM.contains("etat.json : essais"), "modification : images d'essai d'abord, balade après validation")
        verifier(fm.fileExists(atPath: r.moteur!.appendingPathComponent("PROCEDURE.md").path) &&
                 ((try? String(contentsOf: r.moteur!.appendingPathComponent("PROCEDURE.md"), encoding: .utf8)) ?? "").contains("Ne termine JAMAIS ton tour"),
                 "procédure : interdiction de finir un tour pendant un calcul")
        verifier(((try? String(contentsOf: r.moteur!.appendingPathComponent("PROCEDURE.md"), encoding: .utf8)) ?? "").contains("$M3D_CUISSON"),
                 "procédure : brouillon pour les essais, cuisson selon le réglage")

        let le = b.lieu(.etage(projet: p.id, etage: e.id))!
        verifier(le.manque == ["le scan OpenPlan3D de l'étage (.zip)"], "étage : réclame le scan OpenPlan3D")
        let msgE = m.message(.essais, lieu: le, pieces: b.piecesDe(.etage(projet: p.id, etage: e.id)))
        verifier(msgE.contains("chambre-d-amis/") && msgE.contains("Étape : essais de l'étage"), "étage : message liste les pièces")

        // --- file d'attente : tout lancer d'un coup, une génération à la fois, l'étage après ses pièces ---
        let l2 = b.lieu(.piece(projet: p.id, piece: n2.id))!
        try? fm.removeItem(at: l.fichierEtat); try? fm.removeItem(at: l2.fichierEtat)
        r.simultanes = 1
        let fichierFile = tmp.appendingPathComponent("file.json")
        let mf = Moteur(reglages: r, fichierFile: fichierFile)
        func attendre(_ l: Lieu) async { for _ in 0..<100 where mf.travaille(l) { try? await Task.sleep(nanoseconds: 100_000_000) }; try? await Task.sleep(nanoseconds: 300_000_000) }
        verifier(Moteur.piecesSurDisque(le).count == 2, "file : pièces de l'étage relues sur le disque")
        mf.demander(.essais, lieu: le)
        mf.demander(.essais, lieu: l)
        mf.demander(.essais, lieu: l2)
        verifier(!mf.travaille(le) && mf.travaille(l) && mf.rang(le) == 1 && mf.rang(l2) == 2,
                 "file : l'étage attend ses pièces, la 1re pièce part, la 2e attend")
        verifier((Lieu.lire([Attente].self, fichierFile) ?? []).count == 2, "file : enregistrée sur le disque")
        let copie = tmp.appendingPathComponent("file-copie.json"); try? fm.copyItem(at: fichierFile, to: copie)
        let relu = Moteur(reglages: r, fichierFile: copie).file
        verifier(relu.count == 2 && relu.map(\.nom) == [le.nom, l2.nom], "file : relue au redémarrage, dans l'ordre")
        mf.demander(.essais, lieu: l2)
        verifier(mf.file.count == 2, "file : pas de doublon")
        await attendre(l)
        verifier(mf.rang(l2) == nil && (mf.travaille(l2) || l2.etat != nil) && !mf.travaille(le), "file : la 2e pièce part toute seule quand la 1re finit")
        await attendre(l2)
        verifier(mf.rang(le) == 1 && !mf.travaille(le) && mf.piecesNonPretes(le).count == 2, "file : pièces aux essais → l'étage attend toujours")
        for x in [l, l2] { try? #"{"etape":"termine"}"#.write(to: x.fichierEtat, atomically: true, encoding: .utf8) }
        mf.avancer()
        verifier(mf.travaille(le) && mf.file.isEmpty, "file : pièces terminées → l'étage part")
        await attendre(le)
        mf.demander(.essais, lieu: l); mf.demander(.essais, lieu: l2); mf.retirer(l2)
        await attendre(l)
        verifier(!mf.travaille(l2) && mf.file.isEmpty, "file : une demande retirée ne part pas")

        // --- une pièce attend que son étage ait fini ; une demande qui ne démarre pas reste dans la file ---
        verifier(Moteur.etageParent(l)?.dossier == le.dossier && Moteur.etageParent(le) == nil, "étage parent d'une pièce")
        for x in [l, l2] { try? #"{"etape":"termine"}"#.write(to: x.fichierEtat, atomically: true, encoding: .utf8) }
        mf.demander(.essais, lieu: le)
        verifier(mf.travaille(le), "l'étage tourne")
        mf.demander(.modifier("rideaux"), lieu: l)
        verifier(!mf.travaille(l) && mf.rang(l) == 1, "une pièce attend que son étage ait fini")
        await attendre(le); await attendre(l)
        verifier(mf.file.isEmpty && l.etat != nil, "puis elle part")
        setenv("DOPPELHAUS_CLAUDE", tmp.appendingPathComponent("introuvable").path, 1); r.detecter()
        try? #"{"etape":"termine"}"#.write(to: l.fichierEtat, atomically: true, encoding: .utf8)
        mf.demander(.modifier("lampe"), lieu: l)
        verifier(!mf.travaille(l) && mf.rang(l) == 1 && mf.tour(l).erreur != nil, "lancement impossible : la demande reste dans la file, l'erreur est dite")
        verifier(l.etat?.etape == "termine", "lancement impossible : etat.json précédent rétabli")
        mf.retirer(l); setenv("DOPPELHAUS_CLAUDE", faux.path, 1); r.detecter()

        // --- suppression d'une pièce et d'un étage ---
        let hors = b.nouvellePiece("Garage", dans: p.id, etage: nil)!
        let dHors = b.lieu(.piece(projet: p.id, piece: hors.id))!.dossier
        verifier(b.supprimer(.piece(projet: p.id, piece: hors.id)) == nil && !fm.fileExists(atPath: dHors.path) && b.projets[0].pieces.isEmpty,
                 "pièce hors étage supprimée (dossier à la Corbeille)")
        verifier(b.supprimer(.piece(projet: p.id, piece: n2.id)) == nil && b.projets[0].etages[0].pieces.count == 1, "pièce d'étage supprimée")
        verifier(b.supprimer(.etage(projet: p.id, etage: e.id)) == nil && b.projets[0].etages.isEmpty && !fm.fileExists(atPath: le.dossier.path),
                 "étage supprimé avec ses pièces")
        b.recharger()
        verifier(b.projets[0].etages.isEmpty && b.lieu(.piece(projet: p.id, piece: n.id)) == nil, "suppressions relues depuis projet.json")
        verifier(b.supprimer(.projet(p.id)) != nil, "un projet ne se supprime pas depuis l'app")

        // --- fichier abîmé : signalé, pas avalé ---
        let abime = tmp.appendingPathComponent("abime.json"); try? Data("{pas du json".utf8).write(to: abime)
        verifier(Lieu.lire(Fiche.self, abime) == nil, "JSON abîmé : lu comme absent")
        try? await Task.sleep(nanoseconds: 200_000_000)
        verifier(Alertes.partagees.message?.contains("abime.json") == true, "JSON abîmé : l'utilisateur est averti")

        print(echecs == 0 ? "\nTout passe." : "\n\(echecs) échec(s).")
        return echecs == 0 ? 0 : 1
    }
}
