import SwiftUI

// `@State` est une macro dans le SDK récent : son greffon n'est livré qu'avec Xcode, pas avec les outils en
// ligne de commande. `@Etat` fait la même chose avec un StateObject, pour compiler sans Xcode.
final class Boite<T>: ObservableObject {
    @Published var valeur: T
    init(_ v: T) { valeur = v }
}

@propertyWrapper
struct Etat<T>: DynamicProperty {
    @StateObject private var boite: Boite<T>
    init(wrappedValue: T) { _boite = StateObject(wrappedValue: Boite(wrappedValue)) }
    var wrappedValue: T {
        get { boite.valeur }
        nonmutating set { boite.valeur = newValue }
    }
    var projectedValue: Binding<T> { Binding(get: { boite.valeur }, set: { boite.valeur = $0 }) }
}
