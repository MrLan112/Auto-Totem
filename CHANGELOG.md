# Changelog

## 2.1.1

- One jar now supports a whole range of API-compatible Minecraft versions instead of
  one build per release. 12 range builds cover all 26 stable Fabric versions from
  1.20 to 26.4.1: `1.20-1.20.1`, `1.20.2-1.20.4`, `1.20.5-1.20.6`, `1.21-1.21.4`,
  `1.21.5`, `1.21.6-1.21.8`, `1.21.9-1.21.10`, `1.21.11`, `26.1-26.1.2`, `26.2`,
  `26.3`, `26.4-26.4.1`. Each range has its own branch and tag `v2.1.1-mc<range>`.
- Every build's `fabric.mod.json` accepts its full supported Minecraft range
  (for example `>=1.21 <=1.21.4`), not just the version it was compiled against.
- Fixed the 2.1.0 mismatch where the `1.21.1-1.21.4` build was compiled for 1.21.1
  with `~1.21.1`. The `1.21-1.21.4` jar is now built from one codebase whose bytecode
  is identical across 1.21 through 1.21.4 and is verified on each of those releases.
- API compatibility across all eras: HUD rendering (HudRenderCallback and the newer
  HudElementRegistry), settings screen input/background APIs, key mapping categories
  and the 26.x KeyMappingHelper, sound engine play result changes, 2D matrix stack
  changes in 1.21.6, the 26.x container click rename, and the 26.4 `setVisible` change.
- Default toggle key is `O` on 1.20-26.2 and `J` on 26.3+.
- Existing config files (`config/autototem.json`, configVersion 2) and
  `config/autototem/custom_sound.*` keep working unchanged.

## 2.1.0 (Minecraft 26.4)

- Ported to Minecraft 26.4.
- Updated to Fabric Loader 0.20.1, Fabric API 0.169.3+26.4 and Mod Menu 22.0.0-rc.1.
- Updated to Gradle 9.9.4 and Fabric Loom 1.20.1.
- The mod now loads on later 26.x releases while the Minecraft API remains compatible.

## 2.1.0 (Minecraft 26.3)

New
- Equip delay: choose how many ticks to wait before the totem goes to your offhand (0 = as fast as possible).
- Health threshold mode (off by default). The totem is moved to your offhand only when your health drops to the
  threshold you set, and goes back to its slot once you have healed. Optional "equip after first hit" on top of that.
- Custom notification sound: import a WAV, AIFF or AU file from your computer. While it is in use, the normal totem
  sound is muted so the two don't overlap. Volume is adjustable.
- The settings screen is now a single page split into boxes. Both HUDs are visible and draggable at the same time.

Changed
- The stats HUD is off by default. Existing configs are switched off once on first launch of this version.

Fixed
- The dark background of the settings screen was drawn on top of the buttons.
- The HUD "size" setting scaled the box but not the text. Now both scale.
- The key category showed up as a raw translation key in the controls menu.
- The stats HUD used hard-coded Russian units regardless of the game language.
- Respawning or changing dimension could count as a totem being used.
- The auto-equip no longer fires in creative and spectator mode, where it only caused desyncs.

## 2.0.1

- Settings screen, Mod Menu support, stats HUD and notification HUD.
