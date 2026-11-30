from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent

def run_pyinstaller(script, name, distpath, workpath, specpath, extra=()):
    for relative in (distpath, workpath, specpath):
        (ROOT / relative).mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable, "-m", "PyInstaller",
        str(ROOT / script),
        "--name", name,
        "--onefile",
        "--windowed",
        "--clean",
        "--noconfirm",
        "--distpath", str(ROOT / distpath),
        "--workpath", str(ROOT / workpath),
        "--specpath", str(ROOT / specpath),
        *extra,
    ]
    subprocess.run(command, cwd=ROOT, check=True)

run_pyinstaller(
    "src/better_breeding/__main__.py",
    "BetterBreeding",
    "dist/app",
    "build/app",
    "build/specs/app",
    (
        "--paths", str(ROOT / "src"),
        "--add-data", f"{ROOT / 'src/better_breeding/species_stats_asa.json'};better_breeding",
        "--add-data", f"{ROOT / 'src/better_breeding/ark_colors_asa.json'};better_breeding",
    ),
)
run_pyinstaller(
    "launcher/launcher.py",
    "BetterBreedingLauncher",
    "dist",
    "build/launcher",
    "build/specs/launcher",
)

# Build the pinned upstream ARK Smart Breeding extraction engine as a
# headless JSON bridge. The upstream parser is internal to its WinForms app,
# so expose only that parser entry point in the local submodule working tree.
asb_root = ROOT / "third_party" / "ARKStatsExtractor"
asb_parser = asb_root / "ARKBreedingStats" / "importExported" / "ImportExported.cs"
if not asb_parser.is_file():
    raise FileNotFoundError(f"ARK Smart Breeding submodule is missing: {asb_root}")
parser_source = asb_parser.read_text(encoding="utf-8-sig")
parser_source = parser_source.replace(
    "    static class ImportExported",
    "    public static class ImportExported",
    1,
)
asb_parser.write_text(parser_source, encoding="utf-8")
engine_output = ROOT / "dist" / "app" / "engine"
engine_output.mkdir(parents=True, exist_ok=True)
subprocess.run(
    [
        "dotnet", "publish",
        str(ROOT / "engine" / "AsbBridge" / "AsbBridge.csproj"),
        "--configuration", "Release",
        "--runtime", "win-x64",
        "--self-contained", "true",
        "--output", str(engine_output),
    ],
    cwd=ROOT,
    check=True,
)
asb_json = asb_root / "ARKBreedingStats" / "json"
if not asb_json.is_dir():
    raise FileNotFoundError(f"ARK Smart Breeding data folder is missing: {asb_json}")
copy_result = subprocess.run(
    ["robocopy", str(asb_json), str(engine_output / "json"), "/E"],
    check=False,
)
# Robocopy exit codes 0..7 indicate success.
if copy_result.returncode > 7:
    raise subprocess.CalledProcessError(copy_result.returncode, copy_result.args)
(ROOT / "dist" / "app" / "VERSION").write_text(
    (ROOT / "VERSION").read_text(encoding="utf-8"),
    encoding="utf-8",
)
