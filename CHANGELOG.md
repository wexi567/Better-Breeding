# Changelog

## 0.1.2 - Portrait matching and stat allocations
- Improve species image matching across ASA naming variants and case differences.
- Display exported level-up point allocations beside each creature stat.
- Add regression coverage for indexed NumberOfLevelUpPoints values.

## 0.1.1 - Reliability and library improvements
- Wait for export files to stabilize before automatic import.
- Disabling auto-import no longer triggers an import scan.
- Avoid accidental record collisions when exports do not contain ARK creature IDs.
- Download and render species portraits in the background to keep the UI responsive.
- Clear stale creature details when a search filter removes the current selection.
- Add complete JSON library export alongside CSV.
- Expand regression tests and compile-check application and launcher modules.

## 0.1.0 - Initial development build
- Public project scaffold.
- ARK Dino Export INI parser.
- Persistent SQLite creature library.
- Paste, file/folder import and automatic export-folder monitoring.
- Dark desktop interface and separate launcher/updater.
- Windows x64 GitHub Actions build pipeline.
