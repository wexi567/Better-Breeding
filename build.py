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

(ROOT / "dist" / "app" / "VERSION").write_text(
    (ROOT / "VERSION").read_text(encoding="utf-8"),
    encoding="utf-8",
)
