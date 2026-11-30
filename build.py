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
        "--add-data", f"{ROOT / 'src/better_breeding/color_regions_asa.json'};better_breeding",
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

# The original WinForms startup loads and initializes the mods manifest before
# Values.LoadValues. Expose the required initialization hooks so the headless
# bridge can reproduce that startup sequence without launching the ASB window.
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
    ("asb_magmasaur_lava_lizard.ini", "Magmasaur"),
    ("asb_rex_262.ini", "Rex"),
    ("asb_carcha.ini", "Carcharodontosaurus"),
    ("asb_maeguana_akagami.ini", "Maeguana"),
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

    if fixture_name == "asb_wyvern_cosek.ini":
        wyvern_expected = {
            "Health": (2, 3),
            "Stamina": (40, 4),
            "Weight": (20, 1),
            "Melee Damage": (256, 50),
        }
        actual_selected = {
            stat["name"]: (
                int(stat["selected"]["wild"]) + int(stat["selected"].get("mutation", 0)),
                int(stat["selected"]["domestic"]),
            )
            for stat in payload.get("stats", [])
            if stat.get("selected") is not None
        }
        for stat_name, expected_pair in wyvern_expected.items():
            if actual_selected.get(stat_name) != expected_pair:
                raise RuntimeError(
                    f"ASB desktop-selection regression for Wyvern {stat_name}: "
                    f"expected {expected_pair}, got {actual_selected.get(stat_name)}"
                )
    if fixture_name == "asb_maeguana_akagami.ini":
        maeguana_expected = {
            "Health": (0, 21),
            "Stamina": (0, 32),
            "Food": (314, 0),
            "Weight": (47, 3),
        }
        actual_selected = {
            stat["name"]: (
                int(stat["selected"]["wild"]) + int(stat["selected"].get("mutation", 0)),
                int(stat["selected"]["domestic"]),
            )
            for stat in payload.get("stats", [])
            if stat.get("selected") is not None
        }
        if wild_pool != 361 or domestic_pool != 56:
            raise RuntimeError(
                f"Maeguana level pools differ from ASB reference: "
                f"wild={wild_pool}, domestic={domestic_pool}"
            )
        for stat_name, expected_pair in maeguana_expected.items():
            if actual_selected.get(stat_name) != expected_pair:
                raise RuntimeError(
                    f"ASB desktop-selection regression for Maeguana {stat_name}: "
                    f"expected {expected_pair}, got {actual_selected.get(stat_name)}"
                )

    # Verify the application's production inference path uses the same
    # upstream candidate set, not the secondary local approximation.
    source_path = str(ROOT / "src")
    if source_path not in sys.path:
        sys.path.insert(0, source_path)
    from better_breeding.ark_export import parse_export

    # parse_export calls the same inference entry point used by the app UI.
    creature = parse_export(fixture.read_text(encoding="utf-8"), fixture.name)
    app_status = creature.stat_point_status
    app_message = creature.stat_point_message
    if "ARK Smart Breeding" not in app_message:
        raise RuntimeError(
            f"Application did not use the ASB engine for {fixture_name}: {app_message}"
        )
    expected_status = "exact" if payload.get("uniqueResults") else "ambiguous"
    if app_status != expected_status:
        raise RuntimeError(
            f"Application status differs from ASB for {fixture_name}: "
            f"app={app_status}, ASB={expected_status}"
        )
    if creature.stat_point_pool != wild_pool:
        raise RuntimeError(
            f"Application wild-level pool differs from ASB for {fixture_name}: "
            f"app={creature.stat_point_pool}, ASB={wild_pool}"
        )
    for stat in payload.get("stats", []):
        name = stat.get("name", "Unknown")
        pairs = {
            (int(item["wild"]), int(item["domestic"]))
            for item in stat.get("candidates", [])
        }
        selected = stat.get("selected")
        if selected is not None:
            expected_pair = (
                int(selected["wild"]) + int(selected.get("mutation", 0)),
                int(selected["domestic"]),
            )
            if (creature.stat_points.get(name) != expected_pair[0]
                    or creature.domestic_points.get(name) != expected_pair[1]):
                raise RuntimeError(
                    f"Application selected level differs from desktop ASB for "
                    f"{fixture_name}: {name} expected {expected_pair}, got "
                    f"{(creature.stat_points.get(name), creature.domestic_points.get(name))}"
                )
        elif len(pairs) == 1:
            wild, domestic = next(iter(pairs))
            if (creature.stat_points.get(name) != wild
                    or creature.domestic_points.get(name) != domestic):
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
            if creature.stat_point_ranges.get(name) != expected_range:
                raise RuntimeError(
                    f"Application range differs from ASB for {fixture_name}: "
                    f"{name} expected {expected_range}, got "
                    f"{creature.stat_point_ranges.get(name)}"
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
