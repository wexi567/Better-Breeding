from pathlib import Path
import shutil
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

# The original WinForms startup loads the mods manifest before Values.LoadValues.
# Expose those two initialization hooks so the headless bridge can reproduce that
# startup sequence without launching the ASB window.
asb_values = asb_root / "ARKBreedingStats" / "values" / "Values.cs"
values_source = asb_values.read_text(encoding="utf-8-sig")
values_source = values_source.replace(
    "        internal void SetModsManifest(ModsManifest mm)",
    "        public void SetModsManifest(ModsManifest mm)",
    1,
)
asb_values.write_text(values_source, encoding="utf-8")

asb_manifest = asb_root / "ARKBreedingStats" / "mods" / "ModsManifest.cs"
manifest_source = asb_manifest.read_text(encoding="utf-8-sig")
manifest_source = manifest_source.replace(
    "        internal void Initialize()",
    "        public void Initialize()",
    1,
)
asb_manifest.write_text(manifest_source, encoding="utf-8")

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

asb_license = asb_root / "LICENSE"
if not asb_license.is_file():
    raise FileNotFoundError("ARK Smart Breeding MIT license file is missing.")
shutil.copy2(asb_license, engine_output / "ARKStatsExtractor-LICENSE.txt")

# Exercise the real ASB parser + extraction engine against sanitized ASA exports.
for fixture_name, expected_species in (
    ("asb_wyvern_cosek.ini", "Wyvern"),
    ("asb_carcha.ini", "Carcharodontosaurus"),
):
    fixture = ROOT / "tests" / "fixtures" / fixture_name
    if not fixture.is_file():
        raise FileNotFoundError(f"Missing ASB integration fixture: {fixture}")
    result = subprocess.run(
        [str(engine_output / "AsbBridge.exe"), str(fixture)],
        cwd=engine_output,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"ASB integration failed for {fixture_name}: "
            f"{result.stdout} {result.stderr}"
        )
    try:
        payload = json.loads(result.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError) as exc:
        raise RuntimeError(
            f"ASB bridge returned invalid JSON for {fixture_name}: "
            f"{result.stdout} {result.stderr}"
        ) from exc
    if not payload.get("ok"):
        raise RuntimeError(
            f"ASB could not parse {fixture_name}: {payload.get('error')}"
        )
    if expected_species.casefold() not in str(payload.get("species", "")).casefold():
        raise RuntimeError(
            f"ASB identified the wrong species for {fixture_name}: "
            f"{payload.get('species')}"
        )
    resolved_stats = [
        stat for stat in payload.get("stats", [])
        if stat.get("candidates")
    ]
    if not payload.get("validResults") or len(resolved_stats) < 3:
        raise RuntimeError(
            f"ASB did not produce a usable level allocation for {fixture_name}. "
            f"validResults={payload.get('validResults')}, "
            f"resolvedStats={[stat.get('name') for stat in resolved_stats]}, "
            f"wildLevelSum={payload.get('wildLevelSum')}"
        )
    print(
        f"ASB integration OK: {fixture_name}; "
        f"species={payload.get('species')}; "
        f"resolved={[stat.get('name') for stat in resolved_stats]}; "
        f"unique={payload.get('uniqueResults')}"
    )

(ROOT / "dist" / "app" / "VERSION").write_text(
    (ROOT / "VERSION").read_text(encoding="utf-8"),
    encoding="utf-8",
)
