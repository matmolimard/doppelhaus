# DoppelHaus

*[English version](README.en.md)*

Une app Mac qui transforme les scans d'une pièce (ou d'un étage) faits à l'iPhone en **balade 3D** :
une page web autonome où l'on se promène dans la pièce et où l'on essaie des couleurs de murs ou des papiers
peints. Un agent Claude fabrique la maquette aux mesures dans Blender, montre des images d'essai, puis livre
la balade.

## Ce qu'il faut

| | |
|---|---|
| **Mac** | Apple Silicon (M1 ou plus récent), macOS 14 ou plus. 24 Go de mémoire conseillés pour les rendus. |
| **iPhone** | un modèle **Pro** (capteur LiDAR, depuis l'iPhone 12 Pro) avec **Scaniverse** et **OpenPlan3D** (gratuits). |
| **Blender** | gratuit ; l'app l'installe elle-même au premier lancement (bouton « Installer » : Blender 5.1.2, celui sur lequel le moteur est rodé, empreinte vérifiée, dans ~/Applications). |
| **Claude Code** | idem, bouton « Installer » (l'installateur officiel, téléchargé depuis claude.ai). |
| **Clé API Anthropic** | sur [console.anthropic.com](https://console.anthropic.com/settings/keys), payée à l'usage ; à coller dans Réglages (elle va dans le trousseau). C'est le mode par défaut. Le mode « abonnement » passe par ton propre Claude Code connecté à ton compte : vérifie que les conditions d'Anthropic le permettent pour ton usage. |

## Installer l'app

Décompresser `DoppelHaus.zip`, glisser **DoppelHaus** dans Applications. L'app n'est pas notarisée : au premier
lancement, clic droit → **Ouvrir** → **Ouvrir** (ou Réglages système → Confidentialité et sécurité →
« Ouvrir quand même »).

## S'en servir

1. **Projet** → **étages** et/ou **pièces** (« Ajouter » en bas de la barre latérale, ou clic droit).
   Pour en retirer un : clic droit sur l'étage ou la pièce dans la barre latérale → **Supprimer…**, ou la
   corbeille sur la page du projet. Le dossier part à la Corbeille du Finder (un étage emporte ses pièces) ;
   impossible tant que l'agent y travaille.
2. Dans une pièce, onglet **Fichiers** : déposer
   - le scan **Scaniverse** : mode Mesh, traitement Area, un scan lent en aller-retour, lumières allumées,
     plafond et angles visés ; export **GLB** sans raw data ;
   - le scan **OpenPlan3D** (conseillé) : export **Full Dataset (ZIP)** ;
   - des **photos** de ce que le scan rend mal (portes, verrières, luminaires, tableaux) ;
   - et remplir « ce qui ne se voit pas » : hauteur sous plafond, ce qui reste blanc, couleurs à essayer.
3. **Générer**. L'agent travaille (de quelques minutes à une heure) ; l'onglet **Essais et suivi** montre son
   journal, puis des **images d'essai**. On valide (« C'est bon, fais la balade ») ou on corrige.
4. Onglet **Rendu** : la balade, à ouvrir dans le navigateur ou à envoyer (un seul fichier HTML).
5. Onglet **Modifications** : décrire un changement (une couleur, des rails, un meuble) ; l'agent reprend
   la même session.

**Un étage entier** : un passage OpenPlan3D sur tout l'étage, portes ouvertes, sans prendre l'escalier
(déposé sur l'étage) + un scan Scaniverse par pièce, commencé et fini dans l'embrasure de la porte. Chaque
pièce se génère d'abord seule ; l'étage les raccorde ensuite sur le plan en une seule balade.

**La file d'attente** : on peut tout lancer d'un coup. Une génération tourne à la fois (réglable), les
autres attendent dans l'ordre des clics (horloge violette dans la barre latérale) ; un étage ne part
qu'une fois toutes ses pièces terminées, essais validés. La file survit à la fermeture de l'app.

Les projets vivent dans `~/Documents/DoppelHaus/`.

## Ce que coûte une génération

Le coût API cumulé s'affiche à côté de l'état de chaque pièce. Une pièce demande beaucoup d'allers-retours
(mesures, maquette, essais, cuisson de la lumière) : compter plusieurs dollars avec Opus, moins avec Sonnet
(réglable). Le premier vrai projet donnera le chiffre.

## Sous le capot

- `App/` : l'app SwiftUI (Swift Package, compile sans Xcode : `xcode-select --install` suffit).
- `moteur/PROCEDURE.md` : la consigne de l'agent — la méthode, rodée à la main sur un couloir, une chambre et
  leur raccord en étage. `moteur/exemples/` : les scripts de ces pièces, que l'agent lit avant d'écrire les
  siens. `moteur/outils/` : relevés (niveaux, calage, élévations, plan RoomPlan). `moteur/three/` : three.js
  (MIT). `moteur/textures/` : textures Poly Haven (CC0).
- L'app lance `claude -p` dans le dossier de la pièce, avec la clé de l'utilisateur, et lit `etat.json` que
  l'agent écrit à la fin de chaque tour (contrat dans la procédure).

```bash
scripts/empaqueter.sh                      # → build/DoppelHaus.app et build/DoppelHaus.zip
"build/DoppelHaus.app/Contents/MacOS/DoppelHaus" --verifier   # auto-test sans réseau (faux agent)
```

## Ce que l'agent peut faire sur ton Mac

L'agent lance Blender et ses propres scripts **sans rien demander** (`Bash`, `Write`, `Edit` autorisés) : c'est
ce qui lui permet de travailler une heure seul. La procédure lui dit de rester dans le dossier de la pièce, mais
**rien ne l'y enferme** : il a les droits de ta session macOS, réseau compris. Ce qui est fait pour limiter les
dégâts :

- il ne reçoit qu'un environnement réduit (pas les variables de ton terminal), et Claude Code retire la clé
  Anthropic aux commandes qu'il lance (`CLAUDE_CODE_SUBPROCESS_ENV_SCRUB`) ;
- la clé, et tout ce qui ressemble à une clé Anthropic, est masquée dans le journal (`travail/journal.txt`,
  lisible par toi seul) et à l'écran ;
- ce qu'il lit vient de toi (tes scans, tes photos, tes remarques) et du moteur livré avec l'app.

Ne dépose donc pas de fichiers dont tu ignores l'origine, et ne lance pas l'app sur un compte macOS qui
contient des données sensibles que tu ne veux pas exposer à un agent. Un vrai confinement (bac à sable macOS)
est à faire.

## Licence

[MIT](LICENSE). Composants tiers inclus : three.js r187 (MIT, [moteur/three/LICENSE](moteur/three/LICENSE)) et
des textures Poly Haven (CC0, [moteur/textures/SOURCES.md](moteur/textures/SOURCES.md)). Blender (GPL) et
Claude Code ne sont pas inclus : l'app les télécharge depuis leurs sites officiels.
