# Better Breeding

A Windows desktop companion for ARK: Survival Ascended. Import exported creature INI files by pasting text, selecting files, or watching the game's DinoExports folder. Better Breeding keeps a persistent local creature library and is designed to grow into a full breeding/genetics workspace.

## Implemented in the first development build
- Paste ARK Export Dino INI text.
- Import one or many INI files or an entire folder.
- Live monitoring of DinoExports; new or changed exports are imported after the file remains stable across multiple scans. Monitoring starts by default when the standard Steam path is detected and can be configured in Settings.
- Persistent SQLite library under %LOCALAPPDATA%/BetterBreeding, outside the install folder.
- Search, six color swatches, mutation counters, ancestry data and original raw export.
- Species-aware stat point extraction for bred creatures: wild/inherited and domestic level allocations are inferred from ASA stat formulas, imprint, torpor and total level. Results are marked exact, ambiguous or unavailable; non-bred exports without taming effectiveness are not guessed.
- CSV and complete JSON export of the filtered creature library.
- Dark minimalist UI.
- On-demand ASA species portrait download from the complete community species-images index, with exact species matching and six color-mask channels applied to exported ColorSet values. Portraits are cached locally.
- Separate launcher checks the public GitHub continuous release and updates the app without touching the local database.
- Windows x64 build produced by GitHub Actions after every push to main.

## Developer setup
Python 3.11+ recommended.

    py -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    python -m better_breeding

Build locally: install PyInstaller and run python build.py.

## Auto-import
In Settings choose the folder:
    ARK Survival Ascended\ShooterGame\Saved\DinoExports
The watcher checks the folder and subfolders. The default Steam location varies by drive. The first auto-import scan also imports existing INI exports in the selected folder; duplicate exports update the same creature record by ID rather than creating duplicate entries.

## Data and privacy
Creature data, settings and downloaded portrait assets stay local. No account or cloud upload is required. The app does not read process memory or modify ARK files.

## Portrait asset source
Species images and masks are downloaded on demand from https://github.com/arkutils/species-images. The upstream project states that its content is available under the MIT license. The app stores the upstream license file with the local cache. No game artwork is bundled in this repository.

## Current limitations
This is an early development build, not yet a full replacement for ARK Smart Breeding. Point extraction currently targets bred creatures on official/default ASA stat multipliers; non-bred exports do not contain taming effectiveness, and non-standard server settings or species with custom mutation scaling can make exact extraction unavailable. Mutation lineage reconstruction and advanced breeding recommendations remain future work. Export files only contain the ancestry information ARK writes into them.

## Third-party data
Species stat profiles are derived from ARK Smart Breeding's MIT-licensed values dataset. Attribution and license are included in `THIRD_PARTY_LICENSES/ARKStatsExtractor-MIT.txt`. Species portraits remain on-demand downloads from the separate MIT-licensed `arkutils/species-images` project.

## License
Application code: MIT. Third-party assets/data retain their own licenses.
