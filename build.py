from pathlib import Path
import json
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
    ("asb_magmasaur_lava_lizard.ini", "Magmasaur"),
    ("asb_rex_262.ini", "Rex"),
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
    wild_pool = int(payload.get("wildLevelSum") or 0)
    domestic_pool = int(payload.get("domesticLevelSum") or 0)
    if wild_pool + domestic_pool != int(payload.get("level") or 0) - 1:
        raise RuntimeError(
            f"ASB level pools do not add up for {fixture_name}: "
            f"wild={wild_pool}, domestic={domestic_pool}, level={payload.get('level')}"
        )
    for stat in resolved_stats:
        for candidate in stat.get("candidates", []):
            wild = int(candidate.get("wild", -1))
            domestic = int(candidate.get("domestic", -1))
            if wild < 0 or domestic < 0 or wild > wild_pool or domestic > domestic_pool:
                raise RuntimeError(
                    f"ASB returned an out-of-pool candidate for {fixture_name}: "
                    f"{stat.get('name')} {candidate}"
                )
    candidate_report = {
        stat.get("name"): {
            "count": len(stat.get("candidates", [])),
            "wild": [
                min(int(item["wild"]) for item in stat["candidates"]),
                max(int(item["wild"]) for item in stat["candidates"]),
            ],
            "domestic": [
                min(int(item["domestic"]) for item in stat["candidates"]),
                max(int(item["domestic"]) for item in stat["candidates"]),
            ],
        }
        for stat in resolved_stats
    }
    # Verify the application's production inference path uses the same
    # upstream candidate set, not the secondary local approximation.
    source_path = str(ROOT / "src")
    if source_path not in sys.path:
        sys.path.insert(0, source_path)
    from better_breeding.ark_export import parse_export
    from better_breeding.stat_extractor import infer_stat_points

    creature = parse_export(fixture.read_text(encoding="utf-8"), fixture.name)
    app_result = infer_stat_points(creature)
    expected_status = "exact" if payload.get("uniqueResults") else "ambiguous"
    if app_result.get("engine") != "ARK Smart Breeding":
        raise RuntimeError(
            f"Application did not use the ASB engine for {fixture_name}: "
            f"{app_result.get('message')}"
        )
    if app_result.get("status") != expected_status:
        raise RuntimeError(
            f"Application status differs from ASB for {fixture_name}: "
            f"app={app_result.get('status')}, ASB={expected_status}"
        )
    if app_result.get("pool") != wild_pool:
        raise RuntimeError(
            f"Application wild-level pool differs from ASB for {fixture_name}: "
            f"app={app_result.get('pool')}, ASB={wild_pool}"
        )
    for stat in payload.get("stats", []):
        name = stat.get("name", "Unknown")
        pairs = {
            (int(item["wild"]), int(item["domestic"]))
            for item in stat.get("candidates", [])
        }
        if len(pairs) == 1:
            wild, domestic = next(iter(pairs))
            if (app_result.get("wild_points", {}).get(name) != wild
                    or app_result.get("domestic_points", {}).get(name) != domestic):
                raise RuntimeError(
                    f"Application lost an exact ASB result for {fixture_name}: "
                    f"{name} expected {(wild, domestic)}"
                )
        elif len(pairs) > 1:
            wild_values = [pair[0] for pair in pairs]
            domestic_values = [pair[1] for pair in pairs]
            expected_range = {
                "wild": [min(wild_values), max(wild_values)],
                "domestic": [min(domestic_values), max(domestic_values)],
            }
            if app_result.get("ranges", {}).get(name) != expected_range:
                raise RuntimeError(
                    f"Application range differs from ASB for {fixture_name}: "
                    f"{name} expected {expected_range}, got "
                    f"{app_result.get('ranges', {}).get(name)}"
                )

    print(
        f"ASB regression OK: {fixture_name}; species={payload.get('species')}; "
        f"level={payload.get('level')}; wildPool={wild_pool}; domesticPool={domestic_pool}; "
        f"valid={payload.get('validResults')}; unique={payload.get('uniqueResults')}; "
        f"candidates={json.dumps(candidate_report, sort_keys=True)}"
    )

(ROOT / "dist" / "app" / "VERSION").write_text(
    (ROOT / "VERSION").read_text(encoding="utf-8"),
    encoding="utf-8",
)
