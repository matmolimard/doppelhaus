# DoppelHaus

*[Version française](README.md) — the app and its code are in French.*

A macOS app that turns iPhone LiDAR scans of a room (or a whole floor) into a **3D walkthrough**: a single,
self-contained web page where you walk around the room and try out wall colours or wallpapers. A Claude agent
rebuilds the room to measure in Blender, shows test renders for you to approve, then delivers the walkthrough.

## Requirements

| | |
|---|---|
| **Mac** | Apple Silicon, macOS 14+. 24 GB of RAM recommended for rendering. |
| **iPhone** | a **Pro** model (LiDAR, iPhone 12 Pro or later) with **Scaniverse** and **OpenPlan3D** (free). |
| **Blender** | free; the app installs it on first launch (Blender 5.1.2, the version the engine is tuned for, SHA-256 checked, into ~/Applications). |
| **Claude Code** | installed by the app too (official installer from claude.ai). |
| **Anthropic API key** | from [console.anthropic.com](https://console.anthropic.com/settings/keys), pay-as-you-go; paste it in Settings (stored in the Keychain). This is the default. A "subscription" mode uses your own Claude Code logged into your account — check that Anthropic's terms allow it for your use. |

## Install

Unzip `DoppelHaus.zip` and drag **DoppelHaus** to Applications. The app is not notarized: on first launch,
right-click → **Open** → **Open**.

Build from source (Command Line Tools are enough, no Xcode needed):

```bash
scripts/empaqueter.sh                                        # → build/DoppelHaus.app and build/DoppelHaus.zip
"build/DoppelHaus.app/Contents/MacOS/DoppelHaus" --verifier     # offline self-test with a fake agent
```

## Usage

1. Create a **project**, then **floors** and/or **rooms** (“Ajouter” at the bottom of the sidebar, or right-click).
   Right-click → “Supprimer…” moves a floor or room folder to the Trash.
2. In a room, **Fichiers** tab: drop the Scaniverse scan (Mesh mode, Area processing, GLB export), optionally the
   OpenPlan3D scan (“Full Dataset” ZIP), photos of what the scan renders poorly, and fill in what the scan can't
   see (ceiling height, what stays white, colours to try).
3. **Générer**. The agent works for minutes to an hour; the **Essais et suivi** tab shows its log, then test
   renders. Approve or ask for corrections.
4. **Rendu** tab: the walkthrough, one HTML file you can open or send.
5. **Modifications** tab: describe a change; the agent resumes the same session.

A **whole floor**: one OpenPlan3D pass over the floor plus one Scaniverse scan per room. Each room is generated
alone first; the floor then fits them onto the plan in a single walkthrough. Generations queue up; a floor waits
for its rooms. Projects live in `~/Documents/DoppelHaus/`.

## What the agent can do on your Mac

The agent runs Blender and its own scripts **without asking** (`Bash`, `Write`, `Edit` allowed) — that is what
lets it work unattended. Its instructions keep it inside the room's folder, but **nothing enforces that**: it runs
with your macOS user's rights, network included. Mitigations: it gets a minimal environment (not your shell's
variables), Claude Code strips Anthropic credentials from the commands it runs
(`CLAUDE_CODE_SUBPROCESS_ENV_SCRUB`), and API keys are masked in the log and on screen. Don't feed it files you
don't trust, and don't run it on a macOS account holding data you wouldn't expose to an agent. Real sandboxing
is still to do.

## How it works

- `App/`: the SwiftUI app (Swift package).
- `moteur/PROCEDURE.md`: the agent's instructions — the method, worked out by hand on a corridor, a bedroom and
  joining them into a floor. `moteur/exemples/`: those rooms' scripts, which the agent reads before writing its
  own. `moteur/outils/`: survey helpers (levels, alignment, elevations, RoomPlan plan).
- The app runs `claude -p` in the room's folder and reads the `etat.json` the agent writes at the end of each turn.

## License

[MIT](LICENSE). Bundled third-party components: three.js r187 (MIT, [moteur/three/LICENSE](moteur/three/LICENSE))
and Poly Haven textures (CC0, [moteur/textures/SOURCES.md](moteur/textures/SOURCES.md)). Blender (GPL) and
Claude Code are not bundled; the app downloads them from their official sites.
