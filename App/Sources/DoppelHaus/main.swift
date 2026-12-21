import Foundation

// `DoppelHaus --verifier` : auto-test sans interface ni réseau (voir Verification.swift) ; sinon l'app.
if let i = CommandLine.arguments.firstIndex(of: "--capture"), i + 1 < CommandLine.arguments.count {
    let d = CommandLine.arguments[i + 1]
    exit(MainActor.assumeIsolated { Capture.lancer(d) })
} else if let i = CommandLine.arguments.firstIndex(of: "--installer-blender"), i + 1 < CommandLine.arguments.count {
    // essai de l'installation de Blender dans un dossier jetable (sans toucher à ~/Applications)
    let d = URL(fileURLWithPath: CommandLine.arguments[i + 1])
    Task { @MainActor in
        let inst = Installateur()
        let ok = await inst.installerBlender(dans: d)
        print(ok ? inst.etape : (inst.erreur ?? "échec")); exit(ok ? 0 : 1)
    }
    RunLoop.main.run()
} else if CommandLine.arguments.contains("--verifier") {
    Task { @MainActor in exit(await Verification.lancer()) }
    RunLoop.main.run()
} else {
    DoppelHausApp.main()
}
