import SwiftUI
import AppKit

/// `DoppelHaus --capture <dossier>` : rend la fenêtre principale en PNG, sans écran, sur une bibliothèque
/// d'exemple — pour vérifier la mise en page à distance. Les contrôles AppKit (champs, menus) y
/// apparaissent comme des cases jaunes : seule la disposition fait foi.
@MainActor
enum Capture {
    static func lancer(_ dossier: String) -> Int32 {
        let fm = FileManager.default
        let tmp = fm.temporaryDirectory.appendingPathComponent("doppelhaus-capture-\(UUID().uuidString.prefix(6))")
        defer { try? fm.removeItem(at: tmp) }
        let b = Bibliotheque(racine: tmp)
        let p = b.nouveauProjet("Maison de campagne")!
        let e = b.nouvelEtage("Premier étage", dans: p.id)!
        let n = b.nouvellePiece("Chambre", dans: p.id, etage: e.id)!
        b.nouvellePiece("Couloir", dans: p.id, etage: e.id)
        b.nouvellePiece("Garage", dans: p.id, etage: nil)
        let r = Reglages(), m = Moteur(reglages: r)
        func png(_ s: Selection?, _ nom: String) {
            let v = Principale(selection: s).environmentObject(b).environmentObject(r).environmentObject(m)
                .frame(width: 1200, height: 760).background(Color(nsColor: .windowBackgroundColor))
            let rd = ImageRenderer(content: v); rd.scale = 1
            guard let im = rd.nsImage, let t = im.tiffRepresentation, let bm = NSBitmapImageRep(data: t),
                  let d = bm.representation(using: .png, properties: [:]) else { print("rien rendu : \(nom)"); return }
            try? d.write(to: URL(fileURLWithPath: dossier).appendingPathComponent(nom + ".png")); print("ok \(nom)")
        }
        png(nil, "1-accueil")
        png(.projet(p.id), "2-projet")
        png(.etage(projet: p.id, etage: e.id), "3-etage")
        png(.piece(projet: p.id, piece: n.id), "4-piece")
        return 0
    }
}
