from pathlib import Path
import PyInstaller.__main__
ROOT = Path(__file__).parent
PyInstaller.__main__.run([
    str(ROOT / "src/better_breeding/__main__.py"),
    "--name=BetterBreeding", "--onefile", "--windowed", "--clean",
    "--paths=" + str(ROOT / "src"),
    "--distpath=" + str(ROOT / "dist/app"),
    "--workpath=" + str(ROOT / "build/app"),
])
PyInstaller.__main__.run([
    str(ROOT / "launcher/launcher.py"),
    "--name=BetterBreedingLauncher", "--onefile", "--windowed", "--clean",
    "--distpath=" + str(ROOT / "dist"),
    "--workpath=" + str(ROOT / "build/launcher"),
])
(ROOT / "dist/app").mkdir(parents=True, exist_ok=True)
(ROOT / "dist/app/VERSION").write_text((ROOT / "VERSION").read_text(encoding="utf-8"), encoding="utf-8")
