# Better Breeding

A Windows desktop companion for ARK: Survival Ascended. Import exported creature INI files by pasting text, selecting files, or watching the game's DinoExports folder. Better Breeding keeps a persistent local creature library and is designed to grow into a full breeding/genetics workspace.

> Early development build. Export parsing and library features come first. Species portraits are shown when compatible artwork/masks are installed; the app never invents missing portraits.

## Features
- Paste ARK Export Dino INI text.
- Import one or many INI files or an entire folder.
- Optional live folder monitoring: newly exported dinos are imported automatically.
- Persistent SQLite library under %LOCALAPPDATA%/BetterBreeding, outside the install folder.
- Search, inspect stats, six color swatches, ancestry counters and raw export.
- Dark minimalist UI.
- Separate launcher checks the public GitHub continuous release and updates the app without touching the local database.
- Windows x64 build produced by GitHub Actions.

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
The watcher checks the folder and subfolders. The default Steam location varies by drive.

## Data and privacy
Creature data stays local in SQLite. No account or cloud upload is required. The app does not read process memory or modify ARK files.

## Portrait assets
See assets/species/README.md. Third-party artwork retains its own licenses and notices.

## License
Application code: MIT. Third-party assets/data retain their own licenses.
