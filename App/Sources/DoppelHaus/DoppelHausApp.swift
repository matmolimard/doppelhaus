import SwiftUI
import AppKit

struct DoppelHausApp: App {
    @StateObject private var biblio = Bibliotheque()
    @StateObject private var reglages: Reglages
    @StateObject private var moteur: Moteur

    init() {
        Migration.lancer()   // avant tout le reste : les réglages et la bibliothèque lisent ce qu'elle a déplacé
        let r = Reglages()
        _reglages = StateObject(wrappedValue: r)
        _moteur = StateObject(wrappedValue: Moteur(reglages: r, fichierFile: Bibliotheque.racineParDefaut.appendingPathComponent(".file-attente.json")))
        // lancé depuis le terminal (swift run) : passer au premier plan comme une vraie app
        NSApplication.shared.setActivationPolicy(.regular)
    }

    var body: some Scene {
        WindowGroup("DoppelHaus") {
            Principale()
                .environmentObject(biblio).environmentObject(reglages).environmentObject(moteur)
                .frame(minWidth: 980, minHeight: 640)
        }
        Settings {
            ReglagesVue().environmentObject(reglages).frame(width: 600, height: 640)
        }
    }
}
